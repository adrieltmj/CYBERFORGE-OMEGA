import unittest
from unittest.mock import patch
from omega_test_support import require_rust_cli


class CLISupportTests(unittest.TestCase):
    def test_missing_local_skips(self):
        with patch('omega_test_support.Path.is_file', return_value=False), patch.dict('os.environ', {}, clear=True):
            with self.assertRaises(unittest.SkipTest): require_rust_cli(self)

    def test_missing_ci_fails(self):
        for env in ({'GITHUB_ACTIONS':'true'}, {'OMEGA_REQUIRE_RUST':'1'}):
            with patch('omega_test_support.Path.is_file', return_value=False), patch.dict('os.environ', env, clear=True):
                with self.assertRaises(AssertionError): require_rust_cli(self)

    def test_present_runs(self):
        with patch('omega_test_support.Path.is_file', return_value=True):
            require_rust_cli(self)
