import copy
import tempfile
import unittest
from pathlib import Path
from omega_distributed import split_plan,run_shard,assemble,_sign
from omega_distributed_cli import main,read_json,write_json
from omega_workbench import run_plan,canonical,verify_report
import hashlib

KEY=b'k'*32
PLAN=[
    dict(id='a',operation='describe',parameters=dict(values=[1,2,3])),
    dict(id='b',operation='dot',parameters=dict(left=[2,3],right=[4,5])),
    dict(id='c',operation='polynomial',parameters=dict(coefficients=[1,2],x=3)),
    dict(id='d',operation='linear_system',parameters=dict(matrix=[[2]],rhs=[4])),
]


class DistributedTests(unittest.TestCase):
    def test_scatter_gather(self):
        m,t=split_plan(PLAN,3,KEY)
        self.assertEqual(len(t),3)
        responses=[run_shard(task,KEY) for task in t]
        output=assemble(m,list(reversed(responses)),KEY)
        self.assertEqual(output['report'],run_plan(PLAN))
        self.assertTrue(verify_report(output['report']))
        self.assertEqual(output['distribution']['shards'],3)

    def test_authentication_and_binding(self):
        m,t=split_plan(PLAN,2,KEY)
        results=[run_shard(task,KEY) for task in t]
        with self.assertRaises(ValueError): run_shard(t[0],b'z'*32)
        with self.assertRaises(ValueError): assemble(m,results[:1],KEY)
        with self.assertRaises(ValueError): assemble(m,[results[0]]*2,KEY)
        other,other_tasks=split_plan(PLAN,2,KEY)
        with self.assertRaises(ValueError): assemble(other,results,KEY)
        tampered=copy.deepcopy(t[0]);tampered['body']['plan'][0]['id']='changed'
        with self.assertRaises(ValueError): run_shard(tampered,KEY)

    def test_authenticated_wrong_result(self):
        m,t=split_plan([PLAN[1]],1,KEY)
        body=run_shard(t[0],KEY)['body']
        report=body['report']
        report['report']['results'][0]['result']['dot']=999
        report['sha256']=hashlib.sha256(canonical(report['report']).encode()).hexdigest()
        with self.assertRaises(ValueError): assemble(m,[_sign(body,KEY)],KEY)

    def test_admission(self):
        with self.assertRaises(ValueError): split_plan(PLAN,9,KEY)
        with self.assertRaises(ValueError): split_plan(PLAN,2,b'bad')
        dependent=[PLAN[0],dict(id='x',operation='polynomial',parameters=dict(coefficients=[1],x={'$ref':'a','field':'mean'}))]
        with self.assertRaises(ValueError): split_plan(dependent,2,KEY)
        with self.assertRaises(ValueError): split_plan([dict(id='x',operation='gpu_matmul',parameters=dict(left=[[1]],right=[[1]]))],1,KEY)
        with self.assertRaises(ValueError): split_plan(PLAN,2,KEY,budget=1)

    def test_cli_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);key=root/'key';plan=root/'plan.json';jobs=root/'jobs'
            self.assertEqual(main(['keygen',str(key)]),0)
            write_json(plan,PLAN)
            self.assertEqual(main(['split',str(plan),str(jobs),'--key',str(key),'--workers','2']),0)
            responses=[]
            for task in sorted(jobs.glob('task-*.json')):
                output=root/('result-'+task.name)
                self.assertEqual(main(['worker',str(task),str(output),'--key',str(key)]),0)
                responses.append(str(output))
            merged=root/'merged.json'
            self.assertEqual(main(['merge',str(jobs/'manifest.json'),str(merged),*responses,'--key',str(key)]),0)
            self.assertEqual(read_json(merged)['report'],run_plan(PLAN))
            with self.assertRaises(SystemExit): main(['keygen',str(key)])
