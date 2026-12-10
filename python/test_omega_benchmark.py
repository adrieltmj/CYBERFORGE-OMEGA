import json
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from omega_benchmark import benchmark
from omega_control import create_server


class BenchmarkTests(unittest.TestCase):
    def test_reference_suite(self):
        report=benchmark(2)
        self.assertTrue(report['passed'])
        self.assertEqual(len(report['results']),6)
        self.assertEqual(len({r['case'] for r in report['results']}),6)
        for r in report['results']:
            self.assertLessEqual(r['max_error'],r['tolerance'])
            self.assertLessEqual(0,r['min_ms'])
            self.assertLessEqual(r['min_ms'],r['median_ms'])
            self.assertLessEqual(r['median_ms'],r['max_ms'])
            self.assertEqual(r['backend'],'python')
        json.dumps(report,allow_nan=False)

    def test_repeats(self):
        for n in (True,0,10,1.5,'3'):
            with self.assertRaises(ValueError): benchmark(n)

    def test_failure_reported(self):
        with patch('omega_benchmark.cases',return_value=[('CORE','failure',lambda: 3,lambda x: x,1)]):
            self.assertFalse(benchmark(1)['passed'])

    def test_nonfinite(self):
        with patch('omega_benchmark.cases',return_value=[('CORE','invalid',lambda: 0,lambda x: float('nan'),1)]):
            with self.assertRaises(ValueError): benchmark(1)

    def test_http(self):
        with tempfile.TemporaryDirectory() as d, create_server(0,Path(d)/'db') as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            url=f'http://127.0.0.1:{server.server_port}'
            def request(data,origin=url):
                req=Request(url+'/api/benchmark',data=json.dumps(data).encode(),headers={'Content-Type':'application/json','Origin':origin})
                with urlopen(req,timeout=5) as response: return json.loads(response.read())
            try:
                self.assertTrue(request({'repeats':1})['passed'])
                for data,origin,status in [({'repeats':10},url,400),({'repeats':1},'https://example.org',403)]:
                    with self.assertRaises(HTTPError) as ctx: request(data,origin)
                    self.assertEqual(ctx.exception.code,status)
            finally:
                server.shutdown(); thread.join(5)
