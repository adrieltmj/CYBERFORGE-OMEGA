import json
import math
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from omega_numerics import damped_oscillator
from omega_control import ReportStore, create_server
from omega_workbench import run_plan, verify_report


class VisualizationTests(unittest.TestCase):
    def test_trajectory_reference(self):
        r=damped_oscillator(1,1,2,1,0,.01,100, sample_every=7)
        p=r['trajectory']
        self.assertEqual(p[0],[0.,1.,0.])
        self.assertEqual(p[-1],[r['time_s'],r['position_m'],r['velocity_m_s']])
        for t,x,v in p:
            self.assertAlmostEqual(x,(1+t)*math.exp(-t),places=8)
            self.assertAlmostEqual(v,-t*math.exp(-t),places=8)

    def test_sampling_budget(self):
        for stride in (0,True,101,1.5):
            with self.assertRaises(ValueError): damped_oscillator(1,1,2,1,0,.01,100,stride)
        with self.assertRaises(ValueError): damped_oscillator(1,1,2,1,0,.01,4096,1)
        self.assertEqual(len(damped_oscillator(1,1,2,1,0,.01,256,1)['trajectory']),257)

    def test_legacy_result(self):
        args=(1,1,2,1,0,.01,100)
        a=damped_oscillator(*args); b=damped_oscillator(*args,10)
        self.assertNotIn('trajectory',a); b.pop('trajectory'); self.assertEqual(a,b)

    def test_plan(self):
        plan=[dict(id='physics',operation='damped_oscillator',parameters=dict(mass=1,stiffness=1,damping=2,position=1,velocity=0,dt=.01,steps=100,sample_every=10))]
        r=run_plan(plan); self.assertTrue(verify_report(r)); self.assertEqual(len(r['report']['results'][0]['result']['trajectory']),11)

    def test_benchmark_history(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'
            with create_server(0,path) as server:
                thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
                base=f'http://127.0.0.1:{server.server_port}'
                try:
                    req=Request(base+'/api/benchmark',data=b'{"repeats":1}',headers={'Origin':base,'Content-Type':'application/json'})
                    with urlopen(req,timeout=5) as response: report=json.load(response)
                    with urlopen(base+'/api/benchmarks',timeout=5) as response: self.assertEqual(json.load(response),[report])
                    self.assertTrue(report['passed']); self.assertIn('date',report)
                finally: server.shutdown(); thread.join(5)
            self.assertEqual(ReportStore(path).history('benchmark'),[report])
