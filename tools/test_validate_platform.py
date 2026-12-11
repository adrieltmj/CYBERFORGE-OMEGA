import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from validate_platform import validate, digest


class ValidationGateTests(unittest.TestCase):
    @staticmethod
    def ok(name, args, timeout, root):
        return dict(name=name,status='passed',exit_code=0,seconds=0)

    def test_missing_cargo_fails_closed(self):
        with patch('validate_platform.shutil.which',return_value=None), patch('validate_platform.run_step',side_effect=self.ok):
            r=validate()
        self.assertFalse(r['passed'])
        self.assertFalse(r['full_local_gate_passed'])
        self.assertEqual(r['steps'][2]['status'],'skipped')

    def test_python_only_never_full_gate(self):
        with patch('validate_platform.run_step',side_effect=self.ok):
            r=validate(python_only=True)
        self.assertTrue(r['passed'])
        self.assertFalse(r['full_local_gate_passed'])
        self.assertEqual(len(r['steps']),2)

    def test_failed_build_no_stale_binary(self):
        def run(name,args,timeout,root):
            r=self.ok(name,args,timeout,root)
            if name=='rust_build': r.update(status='failed',exit_code=1)
            return r
        with patch('validate_platform.shutil.which',return_value='cargo'),patch('validate_platform.run_step',side_effect=run):
            r=validate()
        self.assertIsNone(r['artifact'])
        self.assertFalse(r['passed'])
        self.assertEqual(r['steps'][2]['status'],'skipped')

    def test_artifact_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'binary'; p.write_bytes(b'abc')
            self.assertEqual(digest(p)['sha256'],'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad')

    def test_cargo_uses_offline_fixed_target(self):
        def run(name,args,timeout,root):
            r=self.ok(name,args,timeout,root)
            if name=='rust_build':
                r.update(status='failed',exit_code=1)
            return r
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp).resolve()
            (root/'Cargo.lock').touch()
            with patch('validate_platform.shutil.which',return_value='cargo'),patch('validate_platform.run_step',side_effect=run) as calls:
                report=validate(root)
            for call in calls.call_args_list[:2]:
                args=call.args[1]
                self.assertIn('--offline',args)
                self.assertIn('--locked',args)
                self.assertEqual(args[args.index('--target-dir')+1],str(root/'target'))
            self.assertFalse(report['full_local_gate_passed'])
