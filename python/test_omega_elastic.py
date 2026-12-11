import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import closing
from omega_elastic import Campaign
from omega_performance_memory import PerformanceMemory
from omega_scheduler import preview_schedule
from omega_workbench import run_plan,verify_report


def plan(i):
    return [dict(id='a',operation='dot',parameters=dict(left=[i,2],right=[1,3]))]


class TestTuner:
    def __init__(self): self.reasons=[]
    def snapshot(self): return dict(profile='eco',reasons=self.reasons,sensors={})
    def execute(self,p,*,budget): return run_plan(p,budget=budget)


class ElasticTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.source=self.root/'input.jsonl';self.db=self.root/'checkpoint.db'
        self.source.write_text(''.join(json.dumps(plan(i))+'\n' for i in range(20)),encoding='utf-8')
        self.tuner=TestTuner();self.c=Campaign(self.db,self.tuner)

    def test_resume_and_export(self):
        with patch('omega_elastic._disk_ok',return_value=True):
            self.assertEqual(self.c.run(self.source,max_plans=7)['completed'],7)
            reopened=Campaign(self.db,self.tuner)
            result=reopened.run(self.source,max_plans=100)
            self.assertEqual(result['reason'],'complete')
            self.assertEqual(result['processed'],13)
            self.assertEqual(reopened.run(self.source)['processed'],0)
        out=self.root/'output.jsonl'
        self.assertEqual(reopened.export(out),20)
        records=[json.loads(line) for line in out.read_text().splitlines()]
        self.assertEqual([r['sequence'] for r in records],list(range(1,21)))
        for i,row in enumerate(records):
            self.assertTrue(verify_report(row['report']))
            self.assertEqual(row['report'],run_plan(plan(i)))
        with self.assertRaises(FileExistsError): reopened.export(out)

    def test_pressure_and_changed_source(self):
        self.tuner.reasons=['critical_memory']
        self.assertEqual(self.c.run(self.source)['reason'],'resource_pressure')
        self.assertEqual(self.c.status()['completed'],0)
        self.tuner.reasons=[]
        with patch('omega_elastic._disk_ok',return_value=True):
            self.c.run(self.source,max_plans=2)
        self.source.write_text(json.dumps(plan(99))+'\n')
        with self.assertRaises(ValueError): self.c.run(self.source)
        self.assertEqual(self.c.status()['completed'],2)

    def test_corruption_rejected(self):
        with patch('omega_elastic._disk_ok',return_value=True):
            self.c.run(self.source,max_plans=1)
        with closing(self.c.connect()) as db,db:
            db.execute("UPDATE campaign_results SET payload='{}'")
        with self.assertRaises(ValueError): self.c.run(self.source)
        out=self.root/'bad.jsonl'
        with self.assertRaises(ValueError): self.c.export(out)
        self.assertFalse(out.exists())

    def test_malformed_input_no_execution(self):
        self.source.write_text('{"a":1,"a":2}\n')
        with self.assertRaises(ValueError): self.c.run(self.source)
        self.assertEqual(self.c.status()['completed'],0)

    def test_memory_route_learning(self):
        m=PerformanceMemory();k=m.key(plan(1),'workstation',16)
        self.assertEqual(m.choose(k),('serial_cpu','baseline'))
        for _ in range(2): m.record(k,'serial_cpu',2.)
        self.assertEqual(m.choose(k),('parallel_cpu','controlled_trial'))
        for _ in range(2): m.record(k,'parallel_cpu',1.)
        self.assertEqual(m.choose(k),('parallel_cpu','observed_advantage'))
        for _ in range(5): m.record(k,'parallel_cpu',3.)
        self.assertEqual(m.choose(k),('serial_cpu','observed_cost'))
        for i in range(70): m.record(str(i),'serial_cpu',1.)
        self.assertEqual(m.summary()['learned_plans'],64)

    def test_elastic_scheduler_cap(self):
        plans=[dict(id=str(i),operation='linear_system',parameters=dict(matrix=[[2]],rhs=[4])) for i in range(16)]
        with self.assertRaises(ValueError): preview_schedule(plans,16)
        with patch('omega_scheduler._worker_count',return_value=16):
            schedule=preview_schedule(plans,16,worker_cap=16,batch_credit_limit=128)
        self.assertEqual(len(schedule['batches']),1)
        self.assertEqual(len(schedule['batches'][0]['ids']),16)
