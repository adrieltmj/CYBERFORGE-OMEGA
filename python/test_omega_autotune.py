import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_autotune import AutoTuner,decide,_cgroups,GIB,MIB
from omega_workbench import run_plan,verify_report
from test_omega_release import running


def hardware(cores=16,total=16*GIB,free=8*GIB):
    return dict(effective_cpus=cores,total_bytes=total,available_bytes=free)


PLAN=[
    dict(id='a',operation='linear_system',parameters=dict(matrix=[[2]],rhs=[4])),
    dict(id='b',operation='linear_system',parameters=dict(matrix=[[3]],rhs=[9])),
]


class AutoTuneTests(unittest.TestCase):
    def make_tuner(self,host=None,sensors=None):
        self.now=0
        self.sensor=Mock();self.sensor.sample.return_value=sensors if sensors is not None else {'cpu_soc_temperature_c':45}
        self.host=Mock(return_value=host or hardware())
        return AutoTuner(self.sensor,self.host,lambda:self.now)

    def tick(self,tuner):
        self.now+=4
        return tuner.snapshot()

    def test_capacity_and_pressure(self):
        self.assertEqual(decide(hardware(),{})[0],3)
        self.assertEqual(decide(hardware(2,2*GIB,GIB),{})[0],0)
        self.assertEqual(decide(hardware(8,8*GIB,4*GIB),{})[0],2)
        self.assertEqual(decide(hardware(free=None),{})[0],1)
        self.assertEqual(decide(hardware(free=128*MIB),{})[0],0)
        self.assertEqual(decide(hardware(),{'cpu_soc_temperature_c':86})[0],0)
        self.assertEqual(decide(hardware(),{'battery_percent':18})[0],0)
        self.assertEqual(decide(hardware(),{'host_cpu_percent':95})[0],0)

    def test_immediate_reduction_and_delayed_recovery(self):
        tuner=self.make_tuner()
        self.assertEqual(tuner.snapshot()['limits']['workers'],15)
        self.sensor.sample.return_value={'cpu_soc_temperature_c':90}
        self.assertEqual(self.tick(tuner)['profile'],'eco')
        self.assertEqual(tuner.snapshot()['limits']['workers'],1)
        self.sensor.sample.return_value={'cpu_soc_temperature_c':60}
        self.assertEqual(self.tick(tuner)['profile'],'eco')
        self.assertEqual(self.tick(tuner)['profile'],'eco')
        self.assertEqual(self.tick(tuner)['profile'],'eco')
        self.assertEqual(self.tick(tuner)['profile'],'eco')
        self.assertEqual(self.tick(tuner)['profile'],'balanced')
        for _ in range(6): state=self.tick(tuner)
        self.assertEqual(state['profile'],'workstation')

    def test_cache_snapshot_isolation(self):
        tuner=self.make_tuner()
        first=tuner.snapshot();first['limits']['workers']=999
        self.assertEqual(tuner.snapshot()['limits']['workers'],15)
        self.assertEqual(self.sensor.sample.call_count,1)
        self.tick(tuner)
        self.assertEqual(self.sensor.sample.call_count,2)

    def test_cgroup_nested_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);base=root/'sys/fs/cgroup';child=base/'slice'
            child.mkdir(parents=True);(root/'proc/self').mkdir(parents=True)
            (root/'proc/self/cgroup').write_text('0::/slice\n')
            (base/'cpu.max').write_text('800000 100000')
            (child/'cpu.max').write_text('250000 100000')
            (base/'memory.max').write_text(str(8*GIB))
            (base/'memory.current').write_text(str(7*GIB))
            (child/'memory.max').write_text(str(4*GIB))
            (child/'memory.current').write_text(str(GIB))
            c=_cgroups(root)
            self.assertEqual(c['cpu_quota'],2)
            self.assertEqual(c['memory_limit'],4*GIB)
            self.assertEqual(c['memory_remaining'],GIB)

    def test_route_selection_preserves_results(self):
        tuner=self.make_tuner()
        expected=run_plan(PLAN)
        key=tuner.memory.key(PLAN,'workstation',15)
        with patch('omega_scheduler._worker_count',return_value=4),patch('omega_autotune.run_parallel_plan') as parallel:
            self.assertEqual(tuner.execute(PLAN,budget=128),expected)
            parallel.assert_not_called()
        tuner.memory.record(key,'serial_cpu',2.)
        tuner.memory.record(key,'serial_cpu',2.)
        with patch('omega_scheduler._worker_count',return_value=4),patch('omega_autotune.run_parallel_plan',return_value=expected) as parallel:
            self.assertEqual(tuner.execute(PLAN,budget=128),expected)
            parallel.assert_called_once()
            self.assertEqual(tuner.snapshot()['last_execution']['route'],'parallel_cpu')
        with patch('omega_autotune.run_parallel_plan') as parallel:
            self.assertEqual(tuner.execute(PLAN,budget=128,mode='serial'),expected)
            parallel.assert_not_called()
        self.assertTrue(verify_report(expected))
        self.assertEqual(tuner.snapshot()['last_execution']['route'],'serial_cpu')
        self.sensor.sample.return_value={'host_cpu_percent':95}
        self.tick(tuner)
        with patch('omega_autotune.run_parallel_plan') as parallel:
            self.assertEqual(tuner.execute(PLAN,budget=128),expected)
            parallel.assert_not_called()

    def test_http_startup_and_auto_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            with running(Path(tmp)/'db') as req:
                state=req('/api/autotune')
                self.assertIn(state['profile'],('eco','balanced','performance','workstation'))
                self.assertTrue(1<=state['limits']['workers']<=16)
                self.assertIn('autotune',req('/api/live'))
                result=req('/api/plan/auto',dict(plan=PLAN,mode='serial'))
                self.assertEqual(result,run_plan(PLAN))
                self.assertTrue(verify_report(result))
                self.assertEqual(req('/api/autotune')['last_execution']['route'],'serial_cpu')
