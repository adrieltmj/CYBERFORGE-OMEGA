import json
import tempfile
import unittest
from pathlib import Path
from omega_release_check import check_release, LIMIT


class ReleaseCheckTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.meta = {'status': 'candidate', 'versions': {'studio': '0.90.10', 'rust': '0.66.0', 'native': '0.14.0', 'report_schema': '0.47.0'}}
        self.write('docs/SCIENCE_RELEASE.json', json.dumps(self.meta))
        self.write('python/omega_control.py', 'RELEASE = "0.90.10"\nraise RuntimeError("must not execute")\n')
        self.write('python/omega_workbench.py', "VERSION = '0.47.0'\n")
        self.write('Cargo.toml', '[package]\nversion = "0.66.0"\n')
        self.write('bindings/python/Cargo.toml', '[package]\nversion = "0.14.0"\n')

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding='utf-8')

    def test_matching_without_execution(self):
        r = check_release(self.root)
        self.assertTrue(r['versions_match'])
        self.assertFalse(r['distribution_verified'])
        self.assertEqual(r['observed'], self.meta['versions'])

    def test_mismatch(self):
        self.write('Cargo.toml', '[package]\nversion = "0.65.0"\n')
        r = check_release(self.root)
        self.assertFalse(r['versions_match'])
        self.assertEqual(r['mismatches'], ['rust'])

    def test_ambiguous_or_dynamic(self):
        for text in ('RELEASE = "0.90.10"\nRELEASE = "0.90.9"', 'RELEASE = str(1)', 'X = "0.90.10"'):
            self.write('python/omega_control.py', text)
            with self.assertRaises(ValueError):
                check_release(self.root)

    def test_bad_manifest(self):
        for status in ('certified', None):
            self.meta['status'] = status
            self.write('docs/SCIENCE_RELEASE.json', json.dumps(self.meta))
            with self.assertRaises(ValueError):
                check_release(self.root)

    def test_invalid_version(self):
        self.meta['versions']['studio'] = '00.90.10'
        self.write('docs/SCIENCE_RELEASE.json', json.dumps(self.meta))
        with self.assertRaises(ValueError):
            check_release(self.root)

    def test_missing(self):
        (self.root / 'Cargo.toml').unlink()
        with self.assertRaises(FileNotFoundError):
            check_release(self.root)

    def test_size_budget(self):
        self.write('python/omega_control.py', ' ' * (LIMIT + 1))
        with self.assertRaises(ValueError):
            check_release(self.root)
