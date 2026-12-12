import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from contextlib import closing
from omega_control import ReportStore
from omega_athena_acquisition import AcquisitionStore,audit_acquisition,_path,_query,_fetch,MAX_RESPONSE

CROSS=json.dumps(dict(message=dict(items=[{'DOI':'10.1234/Example','title':['Physics example'],'container-title':['Journal'],'published':{'date-parts':[[2024]]},'author':[{'given':'A','family':'B'}],'type':'journal-article'}]))).encode()
PMC=json.dumps(dict(resultList=dict(result=[dict(source='MED',id='123',title='Example',pubYear='2025',authorString='C D')]))).encode()
class AcquisitionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.store=ReportStore(Path(t.name)/'db');self.clock=Mock(return_value=0);self.a=AcquisitionStore(self.store,self.clock)
        self.t=Mock();self.t.snapshot.return_value=dict(limits=dict(workers=1))
    def search(self,provider='crossref',raw=CROSS):
        return self.a.search(self.t,provider,'physics & mathematics',1,True,fetch=lambda *a:raw)
    def test_search_register_restart(self):
        r=self.search();self.assertFalse(r['source_verified']);self.assertEqual(self.a.history()['batches'],[])
        x=r['batch']['records'][0];self.assertEqual(x['doi'],'10.1234/example');self.assertEqual(x['year'],2024)
        self.a.register(self.t,r['ticket'],r['batch']['id'],True)
        self.a=AcquisitionStore(self.store,self.clock)
        self.assertEqual(self.a.get(r['batch']['id'])['batch'],r['batch'])
    def test_europe_pmc(self):
        r=self.search('europe_pmc',PMC)
        self.assertEqual(r['batch']['records'][0]['source_url'],'https://europepmc.org/article/MED/123')
    def test_fixed_hosts_and_query_encoding(self):
        host,path=_path(_query('crossref','x&rows=99',1))
        self.assertEqual(host,'api.crossref.org');self.assertIn('x%26rows%3D99',path)
        with self.assertRaises(ValueError):_query('https://localhost','x',1)
    def test_consent_and_expiry(self):
        f=Mock()
        with self.assertRaises(ValueError):self.a.search(self.t,'crossref','test',1,False,fetch=f)
        f.assert_not_called();r=self.search()
        with self.assertRaises(ValueError):self.a.register(self.t,r['ticket'],'0'*64,True)
        self.clock.return_value=180
        with self.assertRaises(ValueError):self.a.register(self.t,r['ticket'],r['batch']['id'],True)
    def test_rate_limit_and_size(self):
        self.search()
        with self.assertRaises(ValueError):self.search()
        self.clock.return_value=3
        with self.assertRaises(ValueError):self.search(raw=b'x'*(MAX_RESPONSE+1))
    def test_invalid_provider_schema(self):
        with self.assertRaises(ValueError):self.search(raw=b'{}')
    def test_no_redirect(self):
        with patch('omega_athena_acquisition.http.client.HTTPSConnection') as conn:
            response=conn.return_value.getresponse.return_value;response.status=302
            with self.assertRaises(ValueError):_fetch('api.crossref.org','/works')
            conn.return_value.request.assert_called_once();conn.return_value.close.assert_called_once()
    def test_corruption(self):
        r=self.search();self.a.register(self.t,r['ticket'],r['batch']['id'],True)
        with closing(self.store.connect()) as db,db:db.execute("UPDATE athena_acquisitions SET payload='{}'")
        with closing(self.store.connect()) as db:
            with self.assertRaises(ValueError):audit_acquisition(db)
