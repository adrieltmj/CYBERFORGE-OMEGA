import unittest
from unittest.mock import Mock,MagicMock,patch
from omega_cpu_policy import AdmissionPaused
from omega_titan_parallel import preview,run,_one

def spec(workers=2):
    return dict(left=[[1,2,3],[4,5,6],[7,8,9]],right=[[1,0],[0,1],[1,1]],
                workers=workers,block_rows=1,repeats=1,compare=False)
def state(w=2,free=4*1024**3):
    return dict(limits=dict(workers=w),hardware=dict(available_bytes=free))
def tuner():
    t=Mock();t.snapshot.return_value=state();return t

class ParallelTests(unittest.TestCase):
    def setUp(self):
        self.cap=patch('omega_titan_parallel.cpu_capacity',return_value={'effective_cpus':2})
        self.cap.start();self.addCleanup(self.cap.stop)
    def test_real_spawn_and_reference(self):
        q=spec();p=preview(q,state());self.assertTrue(p['admissible'])
        self.assertFalse(p['executed']);self.assertEqual(p['blocks'],[[0,1],[1,2],[2,3]])
        r=run(tuner(),q,p['execution_sha256'],True)
        self.assertEqual(r['values'],[[4.,5.],[10.,11.],[16.,17.]])
        self.assertTrue(r['full_reference_match']);self.assertEqual(r['backend'],'python_spawn_blocks')
        self.assertIsNone(r['observed_speedup'])
    def test_serial_benchmark(self):
        q=spec(1);q.update(repeats=2,compare=True)
        p=preview(q,state());r=run(tuner(),q,p['execution_sha256'],True)
        self.assertEqual(len(r['elapsed_seconds']),2);self.assertEqual(len(r['serial_seconds']),2)
        self.assertGreater(r['observed_speedup'],0)
        self.assertEqual(r['timing_scope'],'wall_time_including_pool_lifecycle_and_full_reference')
    def test_resource_refusal_and_changed_hash(self):
        q=spec();p=preview(q,state())
        self.assertFalse(preview(q,state(1))['admissible'])
        self.assertFalse(preview(q,state(free=None))['admissible'])
        t=tuner();t.snapshot.return_value=state(1)
        with self.assertRaises(AdmissionPaused):run(t,q,p['execution_sha256'],True)
        with self.assertRaises(ValueError):run(tuner(),q,'a'*64,True)
        with self.assertRaises(ValueError):run(tuner(),q,p['execution_sha256'],False)
    def test_bad_inputs(self):
        for bad in [dict(spec(),workers=True),dict(spec(),block_rows=0),dict(spec(),repeats=2),
                    dict(spec(),left=[[1,2],[1]]),dict(spec(),left=[[True,2,3]])]:
            with self.assertRaises(ValueError):preview(bad,state())
        self.assertFalse(preview(dict(spec(),block_rows=3),state())['admissible'])
    def test_worker_failure_or_corruption(self):
        q=spec();p=preview(q,state());factory=MagicMock()
        pool=factory.return_value.__enter__.return_value
        pool.submit.return_value.result.side_effect=RuntimeError('failed')
        with self.assertRaises(ValueError):run(tuner(),q,p['execution_sha256'],True,pool_factory=factory)
        pool.submit.return_value.result.side_effect=None
        pool.submit.return_value.result.return_value=(99,[[0.,0.]])
        with self.assertRaises(ValueError):run(tuner(),q,p['execution_sha256'],True,pool_factory=factory)
    def test_pressure_during_blocks(self):
        q=spec(1);guard=Mock(side_effect=[None,None,AdmissionPaused('pressure')])
        with self.assertRaises(AdmissionPaused):_one(q,guard,Mock())
    def test_crosscheck_rejects_wrong_values(self):
        q=spec(1);p=preview(q,state())
        with patch('omega_titan_parallel._one',return_value=[[0.,0.]]*3):
            with self.assertRaises(ValueError):run(tuner(),q,p['execution_sha256'],True)
