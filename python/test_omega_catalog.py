import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from omega_catalog import catalog
from omega_workbench import OPERATIONS, run_plan, verify_report
from omega_control import create_server


class CatalogTests(unittest.TestCase):
    def test_coverage(self):
        c = catalog()
        self.assertEqual(len(c['modules']), 13)
        self.assertEqual(len({m['id'] for m in c['modules']}), 13)
        operations = {o['name']: m['id'] for m in c['modules'] for o in m['operations']}
        self.assertEqual(operations, {name: item[0] for name, item in OPERATIONS.items()})
        self.assertEqual(c['operation_count'], len(OPERATIONS))
        json.dumps(c, allow_nan=False)

    def test_examples_execute(self):
        for m in catalog()['modules']:
            for o in m['operations']:
                with self.subTest(operation=o['name']):
                    report = run_plan([o['example']])
                    self.assertTrue(verify_report(report))
                    self.assertEqual(report['report']['results'][0]['status'], 'ok')

    def test_snapshot_isolation(self):
        c = catalog(); c['modules'][0]['services'].clear(); c['modules'][0]['operations'][0]['example']['parameters']['values'].clear()
        self.assertTrue(catalog()['modules'][0]['services'])
        self.assertEqual(catalog()['modules'][0]['operations'][0]['example']['parameters']['values'], [1, 2, 3])

    def test_optional_parameters(self):
        operations = {o['name']: o for m in catalog()['modules'] for o in m['operations']}
        params = {p['name']: p['required'] for p in operations['damped_oscillator']['parameters']}
        self.assertTrue(params['steps']); self.assertFalse(params['sample_every'])

    def test_editor_hints(self):
        ops={o['name']:o for m in catalog()['modules'] for o in m['operations']}
        matrix={p['name']:p for p in ops['matrix_product']['parameters']}
        self.assertEqual(matrix['left']['editor_type'],'matrix')
        self.assertEqual(matrix['right']['editor_type'],'matrix')
        self.assertEqual(matrix['backend']['editor_type'],'text')
        self.assertFalse(matrix['backend']['required'])
        poly={p['name']:p for p in ops['polynomial']['parameters']}
        self.assertEqual(poly['coefficients']['editor_type'],'vector')
        self.assertEqual(poly['x']['editor_type'],'number')
        for operation in ops.values():
            for p in operation['parameters']:
                self.assertIn(p['editor_type'],('number','text','matrix','vector','json'))

    def test_http(self):
        with tempfile.TemporaryDirectory() as d, create_server(0, Path(d)/'db') as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            url = f'http://127.0.0.1:{server.server_port}'
            try:
                with urlopen(url+'/api/catalog', timeout=5) as response:
                    self.assertEqual(json.load(response), catalog())
                with self.assertRaises(HTTPError) as ctx:
                    urlopen(Request(url+'/api/catalog', headers={'Origin':'https://example.org'}), timeout=5)
                self.assertEqual(ctx.exception.code, 403)
            finally:
                server.shutdown(); thread.join(5)
