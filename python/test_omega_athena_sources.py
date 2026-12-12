import json
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from omega_control import ReportStore
from omega_athena_acquisition import AcquisitionStore
from omega_athena_sources import SourceChecks,audit_sources

class SourceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.store=ReportStore(Path(t.name)/'db');self.clock=Mock(return_value=0)
        self.a=AcquisitionStore(self.store,self.clock);self.s=SourceChecks(self.store)
        self.t=Mock();self.t.snapshot.return_value=dict(limits=dict(workers=1))
    def save(self,provider,item):
        raw=json.dumps(dict(message=dict(items=[item])) if provider=='crossref' else dict(resultList=dict(result=[item]))).encode()
        self.clock.return_value+=3
        r=self.a.search(self.t,provider,'physics',1,True,fetch=lambda *x:raw)
        self.a.register(self.t,r['ticket'],r['batch']['id'],True)
        return dict(batch=r['batch']['id'],source_id=r['batch']['records'][0]['source_id'])
    def pair(self,**changes):
        a=self.save('crossref',{'DOI':'10.1234/example','title':['A study of physics'],'published':{'date-parts':[[2024]]}})
        item=dict(source='MED',id='123',doi='10.1234/example',title='A Study of Physics.',pubYear='2024')
        item.update(changes)
        return [a,self.save('europe_pmc',item)]
    def test_corroboration_and_restart(self):
        refs=self.pair();r=self.s.preview(self.t,refs)['report']
        self.assertEqual(r['status'],'metadata_corroborated');self.assertFalse(r['scientific_claims_verified'])
        self.assertEqual(self.s.preview(self.t,list(reversed(refs)))['report']['id'],r['id'])
        self.s.register(self.t,refs,r['id'],True)
        self.assertTrue(self.s.register(self.t,refs,r['id'],True)['duplicate'])
        self.s=SourceChecks(self.store);self.assertEqual(self.s.get(self.t,r['id'])['report'],r)
    def test_conflicting_year(self):
        self.assertEqual(self.s.preview(self.t,self.pair(pubYear='2025'))['report']['status'],'metadata_disagreement')
    def test_different_doi(self):
        self.assertEqual(self.s.preview(self.t,self.pair(doi='10.1234/other'))['report']['status'],'identity_unconfirmed')
    def test_missing_doi(self):
        self.assertEqual(self.s.preview(self.t,self.pair(doi=None))['report']['identity'],'missing_doi')
    def test_retraction_alert(self):
        r=self.s.preview(self.t,self.pair(pubType='Retracted Publication'))['report']
        self.assertEqual(r['status'],'review_required');self.assertFalse(r['retraction_status_verified'])
    def test_same_provider_rejected(self):
        refs=self.pair()
        with self.assertRaises(ValueError):self.s.preview(self.t,[refs[0],refs[0]])
    def test_confirmation_and_corruption(self):
        refs=self.pair();r=self.s.preview(self.t,refs)['report']
        with self.assertRaises(ValueError):self.s.register(self.t,refs,r['id'],False)
        with self.assertRaises(ValueError):self.s.register(self.t,refs,'0'*64,True)
        self.s.register(self.t,refs,r['id'],True)
        with closing(self.store.connect()) as db,db:
            self.assertEqual(audit_sources(db),1)
            db.execute("UPDATE athena_source_checks SET payload='{}'")
        with self.assertRaises(ValueError):self.s.history(self.t)
    def test_missing_source(self):
        refs=self.pair();refs[0]['source_id']='missing'
        with self.assertRaises(ValueError):self.s.preview(self.t,refs)
