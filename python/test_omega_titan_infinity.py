import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import create_server
from omega_cpu_policy import AdmissionPaused
from omega_titan_infinity import ComputeApprovals,run,plan_compute
from omega_scheduler import preview_schedule,run_parallel_plan,ELASTIC_WORKERS

def state(workers=2,free=4*1024**3):
    return dict(profile='balanced',limits=dict(workers=workers,batch_credit_limit=24),
                hardware=dict(available_bytes=free),energy={},reasons=[])

def matrix():
    return dict(id='m',operation='matrix_product',parameters=dict(left=[[1,2]],right=[[3],[4]]))
def dots():
    return [dict(id=str(i),operation='dot',parameters=dict(left=[1,2],right=[3,4])) for i in range(2)]

class TitanTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=create_server(0,Path(self.tmp.name)/'db')
        self.server.autotune=Mock();self.server.autotune.snapshot.return_value=state()
    def tearDown(self):
        self.server.server_close();self.tmp.cleanup()
    def prepare(self,plan=None,mode='serial',workers=1):
        return self.server.titan_approvals.prepare(self.server,dict(plan=[matrix()] if plan is None else plan,mode=mode,workers=workers))
    def execute(self,p,confirm=True):
        return run(self.server,p['ticket'],p['execution_sha256'],confirm)
    def test_serial_report_and_one_use(self):
        p=self.prepare();self.assertEqual(p['normalized_plan'][0]['parameters']['backend'],'python')
        self.assertFalse(p['executed']);self.assertEqual(self.server.store.history('plan'),[])
        with self.assertRaises(ValueError):self.execute(p,False)
        r=self.execute(p);self.assertTrue(r['all_operations_succeeded'])
        e=self.server.store.history('plan')[-1]
        self.assertEqual(e['report']['results'][0]['result']['values'],[[11.]])
        self.assertEqual(e['sha256'],r['report_sha256'])
        self.assertEqual(r['audit_status'],'completed')
        with self.assertRaises(ValueError):self.execute(p)
    def test_native_no_fallback_and_gpu_rejection(self):
        m=matrix();m['parameters']['backend']='auto'
        with self.assertRaises(ValueError):self.prepare([m])
        m['parameters']['backend']='rust'
        with patch('omega_titan_infinity.capabilities',return_value={'rust_executable_present':False}):
            p=self.prepare([m]);self.assertFalse(p['admissible']);self.assertIsNone(p['ticket'])
        m['operation']='gpu_matmul'
        with self.assertRaises(ValueError):self.prepare([m])
    def test_nested_pool_and_signature(self):
        m=dict(id='b',operation='batch_statistics',parameters=dict(samples=[[1,2]],workers=2))
        with self.assertRaises(ValueError):self.prepare([m])
        m=matrix();m['parameters'].pop('left')
        with self.assertRaises(TypeError):self.prepare([m])
    def test_parallel_selection_and_resource_change(self):
        with patch('omega_scheduler.cpu_capacity',return_value={'effective_cpus':2}):
            p=self.prepare(dots(),'parallel',2)
            self.assertTrue(p['admissible']);self.assertEqual(p['route'],'parallel_cpu')
            self.server.autotune.snapshot.return_value=state(1)
            with self.assertRaises(AdmissionPaused):self.execute(p)
            self.assertEqual(self.server.store.history('plan'),[])
    def test_actual_parallel_order(self):
        with patch('omega_scheduler.cpu_capacity',return_value={'effective_cpus':2}):
            p=self.prepare(dots(),'parallel',2);r=self.execute(p)
        self.assertEqual(r['route'],'parallel_cpu')
        self.assertTrue(r['all_operations_succeeded'])
        self.assertEqual([x['id'] for x in r['operations']],['0','1'])
    def test_explicit_parallel_requires_exact_effective_worker_budget(self):
        self.server.autotune.snapshot.return_value=state(4)
        with patch('omega_scheduler.cpu_capacity',return_value={'effective_cpus':2}):
            p=self.prepare(dots(),'parallel',4)
        self.assertFalse(p['admissible'])
        self.assertIsNone(p['ticket'])
    def test_schedule_change_rejected(self):
        with patch('omega_scheduler.cpu_capacity',return_value={'effective_cpus':2}):
            s=preview_schedule(dots(),2,worker_cap=ELASTIC_WORKERS)
        with patch('omega_scheduler.cpu_capacity',return_value={'effective_cpus':1}):
            with self.assertRaises(ValueError):run_parallel_plan(dots(),2,worker_cap=ELASTIC_WORKERS,expected_schedule=s)
    def test_expiry_pressure_and_audit_failure(self):
        clock=Mock(return_value=0);self.server.titan_approvals=ComputeApprovals(clock)
        p=self.prepare();clock.return_value=300
        with self.assertRaises(ValueError):self.execute(p)
        self.server.autotune.snapshot.return_value=state(free=100)
        self.assertIsNone(self.prepare()['ticket'])
        self.server.autotune.snapshot.return_value=state()
        p=self.prepare()
        with patch('omega_titan_infinity.audit_report',side_effect=ValueError('audit budget')):
            r=self.execute(p)
        self.assertEqual(r['audit_status'],'unavailable')
        self.assertTrue(r['report_saved'])
        self.assertEqual(len(self.server.store.history('plan')),1)
