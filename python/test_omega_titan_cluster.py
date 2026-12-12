import copy
import hashlib
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock,patch
from omega_titan_cluster import Cluster,execute_task,node_key
from omega_distributed import run_shard,_sign
from omega_distributed_cli import write_json,read_json,write_new
from omega_titan_cluster_cli import main
from omega_workbench import canonical,run_plan
from omega_cpu_policy import AdmissionPaused

MASTER=b'm'*32
PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2,3],right=[4,5])),
      dict(id='b',operation='polynomial',parameters=dict(coefficients=[1,2],x=3))]
def tuner():
    t=Mock();t.snapshot.return_value=dict(limits=dict(workers=1),hardware=dict(available_bytes=4*1024**3));return t

class ClusterTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.path=self.root/'jobs.db'
        self.c=Cluster.create(self.path,MASTER,PLAN,2,True)
    def results(self):
        return [execute_task(t,k,tuner(),True) for t,k in (self.c.export_task(i,True) for i in range(2))]
    def test_durable_out_of_order_and_idempotence(self):
        results=self.results()
        first=self.c.accept(results[1],True);self.assertEqual(first['missing_shards'],[0])
        self.c=Cluster(self.path,MASTER)
        self.assertTrue(self.c.accept(results[1],True)['duplicate'])
        with self.assertRaises(ValueError):self.c.finalize(True)
        self.assertTrue(self.c.accept(results[0],True)['complete'])
        self.assertEqual(self.c.finalize(True)['report'],run_plan(PLAN))
    def test_key_isolation_and_wrong_master(self):
        t0,k0=self.c.export_task(0,True);t1,k1=self.c.export_task(1,True)
        self.assertNotEqual(k0,k1);self.assertNotEqual(k0,MASTER)
        with self.assertRaises(ValueError):run_shard(t1,k0)
        body=run_shard(t1,k1)['body']
        with self.assertRaises(ValueError):self.c.accept(_sign(body,k0),True)
        with self.assertRaises(ValueError):Cluster(self.path,b'x'*32).status()
    def test_authenticated_wrong_math_rejected(self):
        t,k=next((t,k) for t,k in (self.c.export_task(i,True) for i in range(2)) if t['body']['plan'][0]['operation']=='dot')
        body=run_shard(t,k)['body']
        report=body['report'];record=report['report']['results'][0]
        record['result']['dot']=999
        report['sha256']=hashlib.sha256(canonical(report['report']).encode()).hexdigest()
        with self.assertRaises(ValueError):self.c.accept(_sign(body,k),True)
        self.assertEqual(self.c.status()['verified_shards'],[])
    def test_foreign_run_and_tampering(self):
        other=Cluster.create(self.root/'other.db',MASTER,PLAN,2,True)
        t,k=other.export_task(0,True)
        with self.assertRaises(ValueError):self.c.accept(run_shard(t,k),True)
        r=self.results()[0];r['body']['task_digest']='0'*64
        with self.assertRaises(ValueError):self.c.accept(r,True)
    def test_store_corruption_is_detected(self):
        self.c.accept(self.results()[0],True)
        with closing(sqlite3.connect(self.path)) as db, db:db.execute("UPDATE results SET payload='{}'")
        with self.assertRaises(ValueError):self.c.status()
    def test_worker_pressure_and_authorization(self):
        t,k=self.c.export_task(0,True);bad=tuner()
        bad.snapshot.return_value=dict(limits=dict(workers=1),energy=dict(pause_long_work=True))
        with self.assertRaises(AdmissionPaused):execute_task(t,k,bad,True)
        with self.assertRaises(ValueError):execute_task(t,k,tuner(),False)
        with self.assertRaises(ValueError):self.c.export_task(0,False)
        with self.assertRaises(ValueError):self.c.accept(self.results()[0],False)
        with self.assertRaises(FileExistsError):Cluster.create(self.path,MASTER,PLAN,2,True)
    def test_cli_roundtrip(self):
        key=self.root/'master';write_new(key,MASTER)
        plan=self.root/'plan.json';write_json(plan,PLAN)
        db=self.root/'cli.db';master=['--master',str(key),'--confirm']
        self.assertEqual(main(['create',str(db),str(plan),'--workers','2',*master]),0)
        for i in range(2):
            task=self.root/f'task-{i}';nk=self.root/f'key-{i}';result=self.root/f'result-{i}'
            self.assertEqual(main(['export',str(db),str(i),str(task),str(nk),*master]),0)
            with patch('omega_titan_cluster_cli.AutoTuner',return_value=tuner()):
                self.assertEqual(main(['worker',str(task),str(result),'--node-key',str(nk),'--confirm']),0)
            self.assertEqual(main(['accept',str(db),str(result),*master]),0)
        out=self.root/'merged.json'
        self.assertEqual(main(['finalize',str(db),str(out),*master]),0)
        self.assertEqual(read_json(out)['report'],run_plan(PLAN))
