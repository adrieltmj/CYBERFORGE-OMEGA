import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_cpu_policy import (cpu_capacity,cpu_quota,worker_budget,batch_credit_budget,
                              check_admission,AdmissionPaused,execution_summary,MIB)
from omega_workbench import run_plan
from omega_scheduler import run_parallel_plan

PLAN=[dict(id='a',operation='linear_system',parameters=dict(matrix=[[2]],rhs=[4])),
      dict(id='b',operation='linear_system',parameters=dict(matrix=[[3]],rhs=[9]))]

class CPUPolicyTests(unittest.TestCase):
    def test_nested_quota_affinity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            cg=root/'sys/fs/cgroup'; child=cg/'job'
            child.mkdir(parents=True)
            (root/'proc/self').mkdir(parents=True)
            (root/'proc/self/cgroup').write_text('0::/job\n')
            (cg/'cpu.max').write_text('800000 100000')
            (child/'cpu.max').write_text('250000 100000')
            self.assertEqual(cpu_quota(root),2)
            with patch('omega_cpu_policy.os.cpu_count',return_value=16),patch('omega_cpu_policy.os.process_cpu_count',return_value=16,create=True),patch('omega_cpu_policy.os.sched_getaffinity',return_value={0,1,2,3},create=True):
                self.assertEqual(cpu_capacity(root)['effective_cpus'],2)
    def test_worker_memory_budget(self):
        self.assertEqual(worker_budget(dict(effective_cpus=16,available_bytes=8*1024*MIB),16)['workers'],15)
        self.assertEqual(worker_budget(dict(effective_cpus=16,available_bytes=1024*MIB),16)['workers'],2)
        self.assertEqual(worker_budget(dict(effective_cpus=16,available_bytes=None),16)['workers'],1)
        self.assertEqual(batch_credit_budget(16,1024*MIB),24)
        self.assertEqual(batch_credit_budget(16,8*1024*MIB),128)
    def test_guard_critical_and_reduced_capacity(self):
        state=dict(limits=dict(workers=2),reasons=[],energy={})
        check_admission(state,2)
        with self.assertRaises(AdmissionPaused): check_admission(state,3)
        with self.assertRaises(AdmissionPaused): check_admission(dict(state,reasons=['critical_memory']))
        with self.assertRaises(AdmissionPaused): check_admission(dict(state,energy={'pause_long_work':True}))
    def test_serial_guard_between_operations_and_no_report(self):
        calls=[]
        def guard(n):
            calls.append(n)
            if len(calls)==2: raise AdmissionPaused('fixture')
        with self.assertRaises(AdmissionPaused): run_plan(PLAN,admission_guard=guard)
        self.assertEqual(calls,[1,1])
        self.assertEqual(run_plan(PLAN),run_plan(PLAN,admission_guard=lambda n:None))
    def test_parallel_guard_precedes_execution(self):
        with patch('omega_scheduler._execute') as execute:
            def guard(n): raise AdmissionPaused('fixture')
            with self.assertRaises(AdmissionPaused): run_parallel_plan(PLAN,2,admission_guard=guard)
            execute.assert_not_called()
    def test_telemetry(self):
        value=execution_summary('serial_cpu',1,'eco','serial_default','paused',1.25)
        self.assertEqual(value['status'],'paused')
        self.assertEqual(value['elapsed_seconds'],1.25)
        self.assertEqual(value['timing_scope'],'wall_time_not_cpu_time')
