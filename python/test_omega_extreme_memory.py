import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import Mock,patch
from omega_control import ReportStore
from omega_compute_cache import ComputeCache,audit_cache,memory_cache_profile
from omega_cpu_policy import AdmissionPaused
from omega_stream_stats import stream_statistics,parse
from omega_workbench import run_plan
from test_omega_release import running


def plan(i=2):
    return [dict(id='a',operation='dot',parameters=dict(left=[i],right=[3]))]


class MemoryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.store=ReportStore(self.root/'db')
        self.tuner=Mock()
        self.tuner.snapshot.return_value=dict(profile='eco',reasons=[],sensors={})
        self.tuner.execute.side_effect=lambda p,**kw:run_plan(p,budget=kw['budget'])
        self.cache=ComputeCache(self.store)

    def test_reuse_and_restart(self):
        a,state=self.cache.execute(plan(),self.tuner,budget=128)
        self.assertEqual(state,'miss')
        b,state=self.cache.execute(plan(),self.tuner,budget=128)
        self.assertEqual((b,state),(a,'hit'))
        self.tuner.execute.assert_called_once()
        reopened=ComputeCache(self.store)
        self.assertEqual(reopened.execute(plan(),self.tuner,budget=128),(a,'hit'))
        with patch('omega_compute_cache.engine_identity',return_value='f'*64):
            new=ComputeCache(self.store)
            self.assertEqual(new.status('eco')['entries'],0)

    def test_capacity_and_budget(self):
        for i in range(12): self.cache.execute(plan(i),self.tuner,budget=128)
        self.assertEqual(self.cache.status('eco')['entries'],8)
        self.assertEqual(self.cache.execute(plan(11),self.tuner,budget=128)[1],'hit')
        self.assertEqual(self.cache.execute(plan(0),self.tuner,budget=128)[1],'miss')
        with self.assertRaises(ValueError): self.cache.execute(plan(),self.tuner,budget=0)
        with self.assertRaises(ValueError):
            self.cache.execute([dict(id='x',operation='gpu_matmul',parameters=dict(left=[[1]],right=[[2]]))],self.tuner,budget=128)
        with self.assertRaises(ValueError): self.cache.clear(False)
        self.cache.clear(True)
        self.assertEqual(self.cache.status('eco')['entries'],0)

    def test_adaptive_cache_retention(self):
        self.tuner.snapshot.return_value=dict(profile='workstation',hardware={'available_bytes':4*1024**3})
        for i in range(12): self.cache.execute(plan(i),self.tuner,budget=128)
        self.assertEqual(self.cache.status('workstation')['entries'],12)
        self.tuner.snapshot.return_value=dict(profile='workstation',hardware={'available_bytes':1024**3})
        self.assertEqual(self.cache.execute(plan(11),self.tuner,budget=128)[1],'hit')
        self.assertEqual(self.cache.status('workstation')['entries'],8)
        self.tuner.snapshot.return_value=dict(profile='workstation',hardware={'available_bytes':511*1024**2})
        with self.assertRaises(AdmissionPaused):self.cache.execute(plan(11),self.tuner,budget=128)
    def test_memory_profile_boundaries(self):
        for mib,expected in ((512,'eco'),(1535,'eco'),(1536,'balanced'),(3071,'balanced'),(3072,'workstation')):
            self.assertEqual(memory_cache_profile(dict(profile='workstation',hardware={'available_bytes':mib*1024**2})),expected)
        self.assertEqual(memory_cache_profile(dict(profile='workstation')),'eco')
        with self.assertRaises(AdmissionPaused):
            memory_cache_profile(dict(profile='eco',mobile_runtime={'pause_reasons':['android_memory_critical']}))
    def test_corruption(self):
        self.cache.execute(plan(),self.tuner,budget=128)
        with closing(self.store.connect()) as db,db:
            self.assertEqual(audit_cache(db)['entries'],1)
            db.execute("UPDATE omega_compute_cache SET payload='{}'")
        with self.assertRaises(ValueError): self.cache.execute(plan(),self.tuner,budget=128)
        with closing(self.store.connect()) as db:
            with self.assertRaises(ValueError): audit_cache(db)

    def test_failed_calculation_not_cached(self):
        p=[dict(id='x',operation='dot',parameters=dict(left=[],right=[]))]
        report,state=self.cache.execute(p,self.tuner,budget=128)
        self.assertEqual(state,'miss')
        self.assertEqual(report['report']['results'][0]['status'],'error')
        self.assertEqual(self.cache.status('eco')['entries'],0)

    def test_stream_exact(self):
        f=self.root/'data.txt'
        f.write_text('0.1\n0.2\n0.3\n',encoding='ascii')
        r=stream_statistics(f,self.tuner)
        self.assertEqual(r['mean'],'1/5')
        self.assertEqual(r['variance'],'1/150')
        self.assertEqual(r['sum'],'3/5')
        self.assertEqual(r['count'],3)
        for raw in (b'NaN',b'1e3',b'0.1234567',b'1000000.1',b''):
            with self.assertRaises(ValueError): parse(raw)
        f.write_text('1000000\n1000000\n',encoding='ascii')
        self.assertEqual(stream_statistics(f,self.tuner)['variance'],'0')
        self.tuner.snapshot.return_value=dict(profile='eco',reasons=['critical_memory'],sensors={})
        with self.assertRaises(ValueError): stream_statistics(f,self.tuner)

    def test_http_cache(self):
        with running(self.root/'http.db') as req:
            first=req('/api/plan/cache',dict(plan=plan()))
            second=req('/api/plan/cache',dict(plan=plan()))
            self.assertEqual(first['cache'],'miss')
            self.assertEqual(second['cache'],'hit')
            self.assertEqual(first['report'],second['report'])
            self.assertEqual(req('/api/cache')['hits'],1)
            self.assertEqual(req('/api/cache/clear',dict(confirm=True))['removed'],1)
            self.assertEqual(len(req('/api/plans')),2)
