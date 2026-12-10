import tempfile
import threading
import unittest
import json
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
from omega_science_plus import exact_polynomial, heat_diffusion, bootstrap_mean, evaluate_linear, batch_statistics
from omega_workbench import run_plan, verify_report
from omega_control import create_server


class SciencePlusTests(unittest.TestCase):
    def test_exact(self):
        self.assertEqual(exact_polynomial([1,2,3],1,2),{'value':'11/4','derivative':'5'})
        with self.assertRaises(ValueError): exact_polynomial([1],1,0)

    def test_heat(self):
        self.assertEqual(heat_diffusion([0,100,0],.25,1)['temperature'],[0,50,0])
        self.assertEqual(heat_diffusion([5,5,5],.5,512)['temperature'],[5,5,5])
        with self.assertRaises(ValueError): heat_diffusion([0,1,0],.51)

    def test_bootstrap(self):
        a=bootstrap_mean([1,2,3,4,5]); self.assertEqual(a,bootstrap_mean([1,2,3,4,5]))
        self.assertLessEqual(a['lower'],3); self.assertGreaterEqual(a['upper'],3)
        self.assertEqual(bootstrap_mean([7,7])['lower'],7)

    def test_holdout(self):
        args=([[-2],[-1],[0],[1],[2]],[-3,-1,1,3,5])
        self.assertLess(evaluate_linear(*args,[[-3],[3]],[-5,7])['test_mse'],1e-6)
        with self.assertRaises(ValueError): evaluate_linear(*args,[[0]],[1])

    def test_batch(self):
        self.assertEqual(batch_statistics([[1,2,3],[4,5,6]],1)['results'],batch_statistics([[1,2,3],[4,5,6]],4)['results'])
        with self.assertRaises(ValueError): batch_statistics([[1]],5)

    def test_reference(self):
        p=[dict(id='a',operation='describe',parameters={'values':[1,2,3]}),dict(id='b',operation='polynomial',parameters={'coefficients':[1,2],'x':{'$ref':'a','field':'mean'}})]
        r=run_plan(p); self.assertTrue(verify_report(r)); self.assertEqual(r['report']['results'][1]['result']['value'],5)
        p[1]['parameters']['x']['field']='missing'; self.assertEqual(run_plan(p)['report']['results'][1]['status'],'error')
        with self.assertRaises(ValueError): run_plan(p[::-1])

    def test_audit(self):
        with tempfile.TemporaryDirectory() as d, create_server(0,Path(d)/'db') as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            url=f'http://127.0.0.1:{server.server_port}/api/audit'
            try:
                server.store.save('mission',{'test':1})
                with urlopen(url,timeout=5) as r: self.assertEqual(json.load(r)['report_counts']['mission'],1)
                from contextlib import closing
                with closing(server.store.connect()) as db,db: db.execute("UPDATE omega_reports SET payload='{}'")
                with self.assertRaises(HTTPError) as ctx: urlopen(url,timeout=5)
                self.assertEqual(ctx.exception.code,500)
            finally: server.shutdown(); thread.join(5)
