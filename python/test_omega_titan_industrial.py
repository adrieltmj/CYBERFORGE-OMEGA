import tempfile
import unittest
import threading
import json
from pathlib import Path
from unittest.mock import Mock,patch
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from omega_control import create_server
from omega_titan_industrial import IndustrialDispatch,inventory
from omega_cpu_policy import AdmissionPaused

def state():
    return dict(profile='workstation',limits=dict(workers=4,batch_credit_limit=128),
                hardware=dict(effective_cpus=8,total_bytes=16*1024**3,available_bytes=8*1024**3),
                sensors=dict(power_source='external',battery_percent=90,cpu_soc_temperature_c=40))
DOT=dict(id='d',operation='dot',parameters=dict(left=[1,2],right=[3,4]))
CPU=dict(plan=[DOT],mode='serial',workers=1)
MATRIX=dict(left=[[1,2],[3,4]],right=[[1],[2]],workers=1,block_rows=1,repeats=1,compare=False)
SCALE=dict(coefficients=[0,0,1],lower=0,upper=1,steps=100)
ADAPT=dict(left=MATRIX['left'],right=MATRIX['right'],max_workers=1)
RESOURCE=dict(max_tasks=1,max_seconds=10,cpu_seconds=5,min_battery=25,max_temperature=76,max_credits=16)

class IndustrialTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.s=create_server(0,Path(t.name)/'db');self.addCleanup(self.s.server_close)
        self.s.autotune=Mock();self.s.autotune.snapshot.return_value=state()
        self.d=self.s.titan_industrial
    def prepare(self,a,s):return self.d.prepare(self.s,dict(action=a,spec=s))
    def execute(self,p,confirm=True):return self.d.run(self.s,p['ticket'],p['approval_sha256'],confirm)['result']
    def test_cpu_and_matrix_real(self):
        p=self.prepare('cpu_plan',CPU)
        self.assertEqual(self.s.store.history('plan'),[])
        self.assertTrue(self.execute(p)['all_operations_succeeded'])
        with self.assertRaises(ValueError):self.execute(p)
        self.assertEqual(self.execute(self.prepare('matrix_blocks',MATRIX))['values'],[[5.],[11.]])
    def test_checkpoint_resume(self):
        r=self.execute(self.prepare('scalable_start',SCALE))
        q=dict(key=r['id'],expected_sha256=r['sha256'],max_chunks=1,max_seconds=5)
        p=self.prepare('scalable_resume',q);out=self.execute(p)
        self.assertTrue(out['report']['complete'])
        with self.assertRaises(ValueError):self.prepare('scalable_resume',q)
    def test_adaptive_real(self):
        self.assertFalse(self.prepare('adaptive_run',ADAPT)['admissible'])
        self.execute(self.prepare('adaptive_benchmark',ADAPT))
        out=self.execute(self.prepare('adaptive_run',ADAPT))
        self.assertEqual(out['report']['values'],[[5.],[11.]])
    def test_resource_queue_real(self):
        self.s.tasks.enqueue([DOT])
        self.assertEqual(self.execute(self.prepare('resource_queue',RESOURCE))['processed'],1)
    def test_validation_real(self):
        p=self.prepare('validation',dict(repeats=1,workers=1,include_rust=False))
        self.assertTrue(self.execute(p)['all_executed_verified'])
    def test_acceleration_cpu_and_missing_gpu(self):
        q=dict(left=[[2]],right=[[3]],backend='cpu',device=None,memory_mib=64,repeats=1,compare=False)
        self.assertEqual(self.execute(self.prepare('acceleration',q))['values'],[[6.]])
        q['backend']='gpu'
        with patch('omega_titan_acceleration.gpu_capabilities',return_value=dict(available=False,devices=[])):
            self.assertIsNone(self.prepare('acceleration',q)['ticket'])
    def test_expiry_pressure_and_changed_context(self):
        clock=Mock(return_value=0);self.d=IndustrialDispatch(clock)
        p=self.prepare('matrix_blocks',MATRIX);clock.return_value=180
        with self.assertRaises(ValueError):self.execute(p)
        p=self.prepare('matrix_blocks',MATRIX)
        self.s.autotune.snapshot.return_value=dict(state(),profile='eco')
        with self.assertRaises(ValueError):self.execute(p)
        self.s.autotune.snapshot.return_value=state();p=self.prepare('matrix_blocks',MATRIX)
        self.s.autotune.snapshot.return_value=dict(state(),energy=dict(pause_long_work=True))
        with self.assertRaises(AdmissionPaused):self.execute(p)
    def test_consent_inventory_and_cli_not_web(self):
        self.assertEqual(len(inventory()['local_actions']),9)
        with self.assertRaises(ValueError):self.prepare('disk_statistics',dict(path='/tmp/x'))
        p=self.prepare('matrix_blocks',MATRIX)
        with self.assertRaises(ValueError):self.execute(p,False)
        self.assertEqual(self.execute(p)['values'],[[5.],[11.]])
    def test_http_origin_and_one_use(self):
        thread=threading.Thread(target=self.s.serve_forever,daemon=True);thread.start()
        url=f'http://127.0.0.1:{self.s.server_port}'
        def post(path,body,origin=url):
            req=Request(url+path,data=json.dumps(body).encode(),headers={'Content-Type':'application/json','Origin':origin})
            with urlopen(req,timeout=10) as r:return json.loads(r.read())
        try:
            inv=post('/api/titan/industrial/inventory',{})
            self.assertEqual(len(inv['local_actions']),9)
            body=dict(action='matrix_blocks',spec=MATRIX)
            with self.assertRaises(HTTPError) as e:post('/api/titan/industrial/prepare',body,'https://example.org')
            self.assertEqual(e.exception.code,403)
            p=post('/api/titan/industrial/prepare',body)
            call=dict(ticket=p['ticket'],approval_sha256=p['approval_sha256'],confirm=True)
            self.assertEqual(post('/api/titan/industrial/run',call)['result']['values'],[[5.],[11.]])
            with self.assertRaises(HTTPError) as e:post('/api/titan/industrial/run',call)
            self.assertEqual(e.exception.code,400)
        finally:self.s.shutdown();thread.join(5)
