import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from omega_foundation_check import check_interfaces, REQUIRED, MAX_SOURCE_BYTES


class FoundationInterfaceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'python').mkdir()
        contract = {'sample.py': {'ModelRegistry': 'class', 'build_registry': 'function',
                                  'OPERATIONS': 'assignment', 'CREDITS': 'import'}}
        p = patch('omega_foundation_check.REQUIRED', contract)
        p.start()
        self.addCleanup(p.stop)
        self.path = self.root / 'python' / 'sample.py'

    def write(self, value):
        self.path.write_text(value, encoding='utf-8')

    def test_static_no_execution(self):
        self.write('class ModelRegistry: pass\ndef build_registry(): pass\n'
                   'OPERATIONS, SIGNATURES = None, None\nfrom nonexistent import CREDITS\n'
                   'raise RuntimeError("not executed")\n')
        result = check_interfaces(self.root)
        self.assertTrue(result['passed'])
        self.assertEqual(result['symbols_checked'], 4)
        self.assertFalse(result['runtime_verified'])

    def test_overwritten_registry_detected(self):
        self.write('def build_registry(): pass\nOPERATIONS = {}\nfrom sample2 import CREDITS\n')
        report = check_interfaces(self.root)
        self.assertFalse(report['passed'])
        self.assertEqual(report['errors'][0]['symbol'], 'ModelRegistry')

    def test_shadowed_and_wrong_type(self):
        self.write('class ModelRegistry: pass\nModelRegistry = None\n'
                   'async def build_registry(): pass\nOPERATIONS = {}\nCREDITS = 3\n')
        report = check_interfaces(self.root)
        self.assertEqual(len(report['errors']), 3)

    def test_missing_syntax_and_size(self):
        self.assertFalse(check_interfaces(self.root)['passed'])
        for content in ('class Broken:', ' ' * (MAX_SOURCE_BYTES + 1)):
            self.write(content)
            self.assertFalse(check_interfaces(self.root)['passed'])

    def test_actual_source_contract(self):
        with patch('omega_foundation_check.REQUIRED', REQUIRED):
            report = check_interfaces(Path(__file__).resolve().parents[1])
        self.assertTrue(report['passed'], report['errors'])
