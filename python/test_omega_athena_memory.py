import json
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock
from omega_control import ReportStore
from omega_workbench import run_plan
from omega_athena_learning import LearningStore
from omega_athena_acquisition import AcquisitionStore
from omega_athena_sources import SourceChecks
from omega_athena_memory import KnowledgeMemory,audit_memory

class MemoryTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.store=ReportStore(Path(t.name)/'db')
        self.t=Mock();self.t.snapshot.return_value=dict(limits=dict(workers=1))
        self.clock=Mock(return_value=0)
        self.a=AcquisitionStore(self.store,self.clock);self.l=LearningStore(self.store)
        self.s=SourceChecks(self.store);self.m=KnowledgeMemory(self.store)
    def doc(self,provider='crossref',year=2024):
        if provider=='crossref':
            raw=dict(message=dict(items=[{'DOI':'10.1234/example','title':['Physics study'],'published':{'date-parts':[[year]]}}]))
        else:
            raw=dict(resultList=dict(result=[dict(source='MED',id='123',doi='10.1234/example',title='Physics study',pubYear=str(year))]))
        self.clock.return_value+=3
        r=self.a.search(self.t,provider,'physics',1,True,fetch=lambda *x:json.dumps(raw).encode())
        self.a.register(self.t,r['ticket'],r['batch']['id'],True)
        return dict(kind='document',key=r['batch']['id'],source_id=r['batch']['records'][0]['source_id'])
    def calculation(self):
        r=run_plan([dict(id='a',operation='dot',parameters=dict(left=[1,2],right=[3,4]))])
        self.store.save('plan',r);p=self.l.preview(self.t,r['sha256'],'a')
        v=self.l.register(self.t,r['sha256'],'a',p['candidate_sha256'],True)
        return dict(kind='calculation',key=v['id']),v
    def put(self,ref,labels=['physics'],enabled=True,previous=None):
        p=self.m.preview(self.t,ref,labels,enabled,previous)
        return self.m.register(self.t,ref,labels,enabled,previous,p['event']['sha256'],True)['event']
    def search(self,query='',kind='all',disabled=False):
        return self.m.search(self.t,query,kind,disabled,16)
    def test_search_and_relations_restart(self):
        a=self.put(self.doc());ref,v=self.calculation();b=self.put(ref,['Physics','mathematics'])
        self.m=KnowledgeMemory(self.store)
        self.assertEqual(self.search('PHYSICS')['total_matches'],2)
        self.assertEqual(self.search('mathematics','calculation')['total_matches'],1)
        r=self.m.read(self.t,a['node'])
        self.assertEqual(r['related'][0]['node'],b['node'])
        self.assertFalse(r['scientific_truth_inferred'])
    def test_live_activation_status(self):
        ref,v=self.calculation();e=self.put(ref)
        self.assertEqual(self.m.read(self.t,e['node'])['record']['status'],'checked_inactive')
        self.l.activate(self.t,v['topic'],v['id'],None,True)
        self.assertEqual(self.m.read(self.t,e['node'])['record']['status'],'checked_active')
    def test_version_disable_restore(self):
        ref=self.doc();a=self.put(ref)
        b=self.put(ref,['mechanics'],False,a['sha256'])
        self.assertEqual(self.search()['total_matches'],0)
        self.assertEqual(self.search(disabled=True)['total_matches'],1)
        c=self.put(ref,['physics'],True,b['sha256'])
        self.assertEqual(len(self.m.read(self.t,c['node'])['history']),3)
    def test_metadata_disagreement(self):
        a=self.put(self.doc());b=self.put(self.doc('europe_pmc',2025),['biology'])
        r=self.m.read(self.t,a['node'])['related'][0]
        self.assertEqual(r['node'],b['node']);self.assertIn('different_metadata_year',r['review_flags'])
    def test_source_check_link(self):
        a=self.doc();b=self.doc('europe_pmc')
        refs=[dict(batch=x['key'],source_id=x['source_id']) for x in (a,b)]
        r=self.s.preview(self.t,refs)['report'];self.s.register(self.t,refs,r['id'],True)
        e=self.put(dict(kind='source_check',key=r['id']))
        self.assertEqual(self.m.read(self.t,e['node'])['record']['status'],'metadata_corroborated')
    def test_stale_and_consent(self):
        ref=self.doc();p=self.m.preview(self.t,ref,['physics'],True,None)
        with self.assertRaises(ValueError):self.m.register(self.t,ref,['physics'],True,None,p['event']['sha256'],False)
        a=self.put(ref)
        with self.assertRaises(ValueError):self.put(ref,['new'],True,None)
        with self.assertRaises(ValueError):self.put(ref,['physics'],True,a['sha256'])
    def test_corruption(self):
        self.put(self.doc())
        with closing(self.store.connect()) as db,db:
            self.assertEqual(audit_memory(db),1)
            db.execute("UPDATE athena_memory_events SET payload='{}'")
        with self.assertRaises(ValueError):self.search()
    def test_missing_and_invalid_reference(self):
        with self.assertRaises(ValueError):self.put(dict(kind='calculation',key='0'*64))
        with self.assertRaises(ValueError):self.put(self.doc(),['\x00'])
