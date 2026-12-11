import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import ReportStore
from omega_persistent_tasks import PersistentTasks,QueueChanged
from omega_cpu_policy import AdmissionPaused
from omega_distributed import split_plan,run_shard,shard_progress,assemble
from omega_workbench import run_plan

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3])),
      dict(id='b',operation='describe',parameters=dict(values=[1,2,3]))]
KEY=b'k'*32

class OrchestrationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.store=ReportStore(Path(tmp.name)/'db')
        self.queue=PersistentTasks(self.store)
        self.tuner=Mock()
        self.tuner.snapshot.return_value=dict(limits=dict(workers=1),reasons=[],energy={})
    def test_preview_and_priority(self):
        a,b=self.queue.enqueue(PLAN),self.queue.enqueue(PLAN)
        self.queue.prioritize(b['id'],2)
        with patch('omega_persistent_tasks.run_plan') as run:
            p=self.queue.preview()
            run.assert_not_called()
        self.assertEqual([t['id'] for t in p['tasks']],[b['id'],a['id']])
        self.assertEqual(p['total_credits'],4)
    def test_bounded_batch(self):
        for _ in range(3): self.queue.enqueue(PLAN)
        r=self.queue.run_batch(self.store,self.tuner,max_tasks=2,clock=lambda:0)
        self.assertEqual((r['processed'],r['remaining'],r['reason']),(2,1,'task_budget'))
        self.assertEqual(len(self.store.history('plan')),2)
    def test_pressure_keeps_task(self):
        self.queue.enqueue(PLAN)
        self.tuner.snapshot.side_effect=[
            dict(limits=dict(workers=1),reasons=[],energy={}),
            dict(limits=dict(workers=1),reasons=[],energy={}),
            dict(limits=dict(workers=1),reasons=['critical_memory'],energy={})]
        r=self.queue.run_batch(self.store,self.tuner,clock=lambda:0)
        self.assertEqual((r['processed'],r['remaining'],r['reason']),(0,1,'resource_pressure'))
        self.assertEqual(self.store.history('plan'),[])
    def test_budget_and_queue_change(self):
        self.queue.enqueue(PLAN)
        with self.assertRaises(QueueChanged): self.queue.run_next(self.store,expected_id=999)
        r=self.queue.run_batch(self.store,self.tuner,max_seconds=1,clock=Mock(side_effect=[0,2]))
        self.assertEqual(r['reason'],'invocation_budget')
        self.assertEqual(r['remaining'],1)
    def test_partial_shard_progress(self):
        m,t=split_plan(PLAN,2,KEY)
        r=run_shard(t[0],KEY)
        self.assertEqual(shard_progress(m,[],KEY)['missing_shards'],[0,1])
        p=shard_progress(m,[r],KEY)
        self.assertEqual(p['verified_shards'],[0])
        self.assertFalse(p['complete'])
        with self.assertRaises(ValueError): assemble(m,[r],KEY)
        with self.assertRaises(ValueError): shard_progress(m,[r,r],KEY)
        results=[r,run_shard(t[1],KEY)]
        self.assertTrue(shard_progress(m,results,KEY)['complete'])
        self.assertEqual(assemble(m,results,KEY)['report'],run_plan(PLAN))
    def test_worker_pause_before_solver(self):
        _,t=split_plan(PLAN,1,KEY)
        with patch('omega_distributed._execute') as run:
            def guard(n): raise AdmissionPaused('fixture')
            with self.assertRaises(AdmissionPaused): run_shard(t[0],KEY,admission_guard=guard)
            run.assert_not_called()
