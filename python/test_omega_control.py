import json
from contextlib import closing
import sqlite3
import tempfile
import threading
import time
import math
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from omega_control import ReportStore, calculate, create_server
from omega_workbench import run_plan, verify_report

PLAN=[{'id':'math','operation':'polynomial','parameters':{'coefficients':[1,3,2],'x':2}}]


class ControlTests(unittest.TestCase):
    def test_adapters(self):
        self.assertEqual(calculate('CORE','1,2,3')['moyenne'],2)
        self.assertEqual(calculate('TITAN','1,2;3,4')['produit'],11)
        self.assertEqual(calculate('NEWTON','2,3,1;2'),{'evaluation':15.,'derivee':11.})

    def test_store_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'; value=run_plan(PLAN)
            ReportStore(path).save('plan',value)
            self.assertEqual(ReportStore(path).history('plan'),[value])

    def test_corruption(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'; store=ReportStore(path); store.save('plan',run_plan(PLAN))
            with closing(sqlite3.connect(path)) as db, db: db.execute("UPDATE omega_reports SET payload='{}'")
            with self.assertRaises(ValueError): store.history('plan')

    def test_retention(self):
        with tempfile.TemporaryDirectory() as d:
            store=ReportStore(Path(d)/'db')
            for i in range(66): store.save('mission',{'i':i})
            self.assertEqual([r['i'] for r in store.history('mission')],list(range(2,66)))

    def test_http(self):
        with tempfile.TemporaryDirectory() as d, create_server(0,Path(d)/'db') as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            url=f'http://127.0.0.1:{server.server_port}'
            def request(path,data=None,origin=None):
                headers={} if data is None else {'Content-Type':'application/json','Origin':origin or url}
                with urlopen(Request(url+path,data=None if data is None else json.dumps(data).encode(),headers=headers),timeout=5) as response: return response.read()
            try:
                self.assertIn(b'Laboratoire',request('/'))
                self.assertIn(b'Mode compact',request('/'))
                status=json.loads(request('/api/status')); self.assertIn('telemetry',status)
                self.assertIsNone(status['telemetry']['process_cpu_percent'])
                deadline = time.perf_counter() + 2
                cpu = None
                while cpu is None and time.perf_counter() < deadline:
                    time.sleep(.02)
                    cpu = json.loads(request('/api/status'))['telemetry']['process_cpu_percent']
                self.assertIsNotNone(cpu)
                self.assertTrue(math.isfinite(cpu))
                self.assertGreaterEqual(cpu, 0)
                self.assertIn(b'Laboratoire scientifique',request('/workbench'))
                value=json.loads(request('/api/plan',PLAN)); self.assertTrue(verify_report(value))
                self.assertEqual(json.loads(request('/api/plans')),[value])
                self.assertEqual(json.loads(request('/api/calculate',{'module':'CORE','input':'1,2,3'}))['result']['moyenne'],2)
                request('/api/report',[{'module':'CORE','input':'1,2,3'}]); self.assertEqual(len(json.loads(request('/api/history'))),1)
                for path,data,origin,code in [('/api/plan',PLAN,'https://example.org',403),('/api/plan',[],None,400),('/api/calculate',{'module':'UNKNOWN','input':'x'},None,400)]:
                    with self.assertRaises(HTTPError) as ctx: request(path,data,origin)
                    self.assertEqual(ctx.exception.code,code)
            finally: server.shutdown(); thread.join(5)
