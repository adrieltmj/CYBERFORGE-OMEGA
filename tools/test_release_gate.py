import hashlib
import tempfile
import unittest
from pathlib import Path
from release_gate import verify, REQUIRED


class ReleaseGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.binary = Path(self.tmp.name)/'cyberforge-omega'
        self.binary.write_bytes(b'fixture')
        self.commit = 'a'*40
        self.report = dict(schema=1, scope='local_native_and_python', passed=True,
            full_local_gate_passed=True, system='Linux', machine='x86_64', python='3.12',
            source_before=dict(commit=self.commit, tracked_dirty=False),
            source_after=dict(commit=self.commit, tracked_dirty=False),
            steps=[dict(name=n,status='passed',exit_code=0) for n in sorted(REQUIRED)],
            artifact=dict(name=self.binary.name,bytes=7,sha256=hashlib.sha256(b'fixture').hexdigest()))

    def check_rejected(self):
        with self.assertRaises(ValueError):
            verify(self.report,self.binary,self.commit)

    def test_valid_evidence(self):
        self.assertTrue(verify(self.report,self.binary,self.commit)['passed'])

    def test_wrong_commit(self):
        self.report['source_after']['commit']='b'*40
        self.check_rejected()

    def test_dirty_source(self):
        self.report['source_before']['tracked_dirty']=True
        self.check_rejected()

    def test_partial_scope(self):
        self.report['scope']='python_only'
        self.check_rejected()

    def test_missing_step(self):
        self.report['steps'].pop()
        self.check_rejected()

    def test_duplicate_step(self):
        self.report['steps'].append(self.report['steps'][0])
        self.check_rejected()

    def test_failed_step(self):
        self.report['steps'][0]['exit_code']=1
        self.check_rejected()

    def test_modified_artifact(self):
        self.binary.write_bytes(b'changed')
        self.check_rejected()

    def test_absent_artifact(self):
        self.binary.unlink()
        self.check_rejected()
