import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import ReportStore
from omega_persistent_tasks import PersistentTasks
from omega_titan_resources import preview,run,policy

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[1,2],right=[3,4]))]
SPEC=dict(max_tasks=4,max_seconds=10,cpu_seconds=5,min_battery=25,max_temperature=76,max_credits=64)
def state(**sensors):
    return dict(profile='workstation',limits=dict(workers=4,batch_credit_limit=128),
                hardware=dict(available_bytes=4*1024**3),
                sensors=dict(dict(power_source='external',battery_percent=80,cpu_soc_temperature_c=45),**sensors))

class ResourceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.store=ReportStore(Path(t.name)/'db');self.q=PersistentTasks(self.store)
        self.t=Mock();self.t.snapshot.return_value=state()
    def prep(self,spec=SPEC):return preview(self.q,spec,self.t.snapshot())
    def execute(self,p=None,**kw):return run(self.q,self.t,SPEC,(p or self.prep())['approval_sha256'],True,**kw)
    def test_real_queue_execution(self):
        self.q.enqueue(PLAN);self.q.enqueue(PLAN)
        r=self.execute();self.assertEqual(r['processed'],2)
        self.assertEqual(r['remaining'],0);self.assertEqual(len(self.store.history('plan')),2)
        self.assertFalse(r['energy_measured'])
    def test_battery_and_unknown_caps(self):
        s=state(power_source='battery',battery_percent=20)
        self.assertEqual(policy(SPEC,s)['reason'],'battery_reserve')
        p=policy(SPEC,state(power_source='unknown',battery_percent=None,cpu_soc_temperature_c=None))
        self.assertEqual((p['max_tasks'],p['cpu_seconds'],p['max_credits']),(1,2,8))
    def test_thermal_forecast(self):
        s=state();s['thermal']=dict(projected_20s_c=77,trend_c_per_min=2)
        self.assertEqual(policy(SPEC,s)['reason'],'rising_temperature')
    def test_credit_and_unsupported_head(self):
        self.q.enqueue(PLAN+[dict(PLAN[0],id='b')])
        p=self.prep(dict(SPEC,max_credits=1))
        self.assertFalse(p['admissible'])
        self.q.cancel(1);self.q.enqueue([dict(id='a',operation='matrix_product',parameters=dict(left=[[1]],right=[[1]]))])
        self.assertEqual(self.prep()['blocked'],'unsupported_or_inadmissible_plan')
    def test_stale_queue_refused(self):
        self.q.enqueue(PLAN);p=self.prep();self.q.cancel(1)
        with self.assertRaises(ValueError):self.execute(p)
    def test_cpu_budget_before_commit_rolls_back(self):
        self.q.enqueue(PLAN);p=self.prep()
        cpu=Mock(side_effect=[0,0,0,6,6])
        r=self.execute(p,cpu_clock=cpu)
        self.assertEqual(r['reason'],'process_cpu_budget')
        self.assertEqual(r['processed'],0);self.assertEqual(len(self.q.snapshot()['pending']),1)
        self.assertEqual(self.store.history('plan'),[])
    def test_pressure_after_operation_rolls_back(self):
        self.q.enqueue(PLAN);p=self.prep()
        self.t.snapshot.side_effect=[state(),state(),state(),state(cpu_soc_temperature_c=80)]
        r=self.execute(p)
        self.assertEqual(r['reason'],'temperature_limit')
        self.assertEqual(r['remaining'],1);self.assertEqual(self.store.history('plan'),[])
    def test_consent_and_digest(self):
        self.q.enqueue(PLAN);p=self.prep()
        with self.assertRaises(ValueError):run(self.q,self.t,SPEC,p['approval_sha256'],False)
        with self.assertRaises(ValueError):run(self.q,self.t,SPEC,'0'*64,True)
