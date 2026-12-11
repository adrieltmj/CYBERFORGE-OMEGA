"""Real loopback tests for the bounded concurrent telemetry endpoint."""
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch
from omega_control import create_server, calculate


class LiveStudioTests(unittest.TestCase):
    def test_live_while_calculating(self):
        entered, release = threading.Event(), threading.Event()
        errors=[]
        results=[]
        def slow(module, data):
            entered.set()
            if not release.wait(8):
                raise RuntimeError('test calculation timed out')
            return calculate(module,data)
        with tempfile.TemporaryDirectory() as tmp, create_server(0,Path(tmp)/'db') as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            base=f'http://127.0.0.1:{server.server_port}'
            def request(path, data=None, origin=None):
                headers={} if data is None else {'Content-Type':'application/json','Origin':origin or base}
                if origin and data is None: headers['Origin']=origin
                with urlopen(Request(base+path,data=None if data is None else json.dumps(data).encode(),headers=headers),timeout=5) as r:
                    return json.loads(r.read())
            def work():
                try: results.append(request('/api/calculate',{'module':'CORE','input':'1,2,3'}))
                except Exception as exc: errors.append(exc)
            worker=threading.Thread(target=work,daemon=True)
            try:
                self.assertEqual(request('/api/live')['journal']['events'],[])
                with self.assertRaises(HTTPError) as bad:
                    request('/api/live',origin='https://example.org')
                self.assertEqual(bad.exception.code,403)
                with patch('omega_control.calculate',side_effect=slow):
                    worker.start()
                    self.assertTrue(entered.wait(5))
                    live=request('/api/live')
                    self.assertEqual(live['schema'],1)
                    self.assertIsNone(live['telemetry']['gpu_percent'])
                    self.assertEqual([e['kind'] for e in live['journal']['events']],['plan_started','operation_started'])
                    self.assertEqual(live['journal']['events'][-1]['module'],'CORE')
                    with self.assertRaises(HTTPError) as busy:
                        request('/api/calculate',{'module':'TITAN','input':'1;2'})
                    self.assertEqual(busy.exception.code,503)
                    release.set()
                    worker.join(5)
                    self.assertFalse(worker.is_alive())
                    self.assertFalse(errors)
                    self.assertEqual(results[0]['result']['moyenne'],2.)
                    events=request('/api/live')['journal']['events']
                    self.assertEqual(events[-2]['kind'],'operation_finished')
                    self.assertEqual(events[-1]['kind'],'plan_computed')
                    self.assertEqual(events[-1]['errors'],0)
            finally:
                release.set()
                if worker.ident is not None: worker.join(5)
                server.shutdown();thread.join(5)

    def test_failed_calculation_recorded(self):
        with tempfile.TemporaryDirectory() as tmp, create_server(0,Path(tmp)/'db') as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True)
            thread.start()
            base=f'http://127.0.0.1:{server.server_port}'
            try:
                req=Request(base+'/api/calculate',data=b'{"module":"CORE","input":""}',
                            headers={'Content-Type':'application/json','Origin':base})
                with self.assertRaises(HTTPError) as err: urlopen(req,timeout=5)
                self.assertEqual(err.exception.code,400)
                with urlopen(base+'/api/live',timeout=5) as r: events=json.load(r)['journal']['events']
                self.assertEqual(events[-2]['status'],'error')
                self.assertEqual(events[-1]['kind'],'plan_failed')
            finally:
                server.shutdown();thread.join(5)
