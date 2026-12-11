"""Release smoke tests using only disposable databases and loopback HTTP."""
import json
import tempfile
import threading
import unittest
from contextlib import contextmanager
from pathlib import Path
from urllib.request import Request, urlopen
from omega_control import create_server, RELEASE, RETENTION
from omega_backup import snapshot
from omega_workbench import verify_report


@contextmanager
def running(path):
    with create_server(0, path) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f'http://127.0.0.1:{server.server_port}'

        def request(route, payload=None):
            data = None if payload is None else json.dumps(payload).encode()
            headers = {} if data is None else {'Origin': base, 'Content-Type': 'application/json'}
            with urlopen(Request(base+route, data=data, headers=headers), timeout=10) as response:
                raw = response.read()
                return raw if response.headers.get_content_type() == 'text/html' else json.loads(raw)

        try:
            yield request
        finally:
            server.shutdown()
            thread.join(5)


class ReleaseTests(unittest.TestCase):
    def test_catalogue_over_http(self):
        with tempfile.TemporaryDirectory() as d, running(Path(d)/'db') as req:
            self.assertEqual(req('/api/status')['version'], RELEASE)
            self.assertIn(b'<html', req('/'))
            self.assertIn(b'<html', req('/workbench'))
            catalogue = req('/api/catalog')
            self.assertEqual(len(catalogue['modules']), 13)
            examples = [o['example'] for m in catalogue['modules'] for o in m['operations']]
            self.assertEqual(len(examples), catalogue['operation_count'])
            for example in examples:
                with self.subTest(operation=example['operation']):
                    result = req('/api/plan', [example])
                    self.assertTrue(verify_report(result))
                    self.assertEqual(result['report']['results'][0]['status'], 'ok')
            self.assertEqual(req('/api/audit')['report_counts']['plan'], min(RETENTION,len(examples)))

    def test_science_to_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            source = Path(d)/'live.db'; restored = Path(d)/'restored.db'
            with running(source) as req:
                catalogue = req('/api/catalog')
                model = next(o['example'] for m in catalogue['modules'] for o in m['operations'] if o['name']=='dense_evaluate')
                plan = [model]
                self.assertEqual(req('/api/plan/analyze', plan)['operation_count'], 1)
                task = req('/api/jobs', plan)
                req('/api/jobs/priority', {'id': task['id'], 'priority': 2})
                done = req('/api/jobs/run', {})
                self.assertEqual(done['state'], 'completed')
                report = req('/api/plans')[-1]
                self.assertEqual(done['sha256'], report['sha256'])
                found = req('/api/knowledge/search', {'query':'dense_evaluate'})
                self.assertTrue(found[0]['has_model'])
                key = req('/api/registry/pin', {'report_sha256': report['sha256'], 'operation_id': model['id']})['id']
                payload = {'id': key, 'rows': model['parameters']['test_rows']}
                prediction = req('/api/registry/predict', payload)
                self.assertEqual(prediction['predictions'], model['parameters']['test_labels'])
                self.assertTrue(req('/api/benchmark', {'repeats':1})['passed'])
                audit = req('/api/audit')
                self.assertEqual(audit['models'], 1)
            snapshot(source, restored)
            with running(restored) as req:
                self.assertEqual(req('/api/audit'), audit)
                self.assertEqual(req('/api/registry/predict', payload), prediction)
                self.assertEqual(req('/api/jobs')['history'][-1]['sha256'], report['sha256'])
                self.assertEqual(req('/api/benchmarks')[0]['passed'], True)
