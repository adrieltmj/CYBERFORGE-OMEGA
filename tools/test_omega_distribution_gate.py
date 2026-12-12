import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from omega_distribution_gate import CHECKS,PLATFORMS,verify,load

class DistributionTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.commit='a'*40
        self.m={'schema':1,'commit':self.commit,'artifacts':{},'checks':{}}
        for p in PLATFORMS:
            self.m['artifacts'][p]=self.write(p+('.apk' if p=='android' else '.zip'),p.encode())
        self.digests={k:v['sha256'] for k,v in self.m['artifacts'].items()}
        for check in CHECKS:self.evidence(check)
    def write(self,name,raw):
        (self.root/name).write_bytes(raw)
        return {'file':name,'sha256':hashlib.sha256(raw).hexdigest()}
    def evidence(self,check,**changes):
        report=dict(check=check,commit=self.commit,passed=True,artifact_sha256=self.digests)
        report.update(changes)
        self.m['checks'][check]=self.write(check+'.json',json.dumps(report).encode())
    def check(self):return verify(self.m,self.root,self.commit)
    def test_complete_fixture_not_certification(self):
        result=self.check();self.assertTrue(result['evidence_bundle_consistent'])
        self.assertFalse(result['publication_performed']);self.assertFalse(result['independent_attestation_verified'])
    def test_missing_physical(self):
        del self.m['checks']['android_physical_install']
        with self.assertRaises(ValueError):self.check()
    def test_unsigned_or_failed(self):
        self.evidence('production_signing',passed=False)
        with self.assertRaises(ValueError):self.check()
    def test_stale_evidence(self):
        self.evidence('host_tests',commit='b'*40)
        with self.assertRaises(ValueError):self.check()
    def test_wrong_artifact_binding(self):
        self.evidence('android_update',artifact_sha256={})
        with self.assertRaises(ValueError):self.check()
    def test_artifact_tampering(self):
        (self.root/'android.apk').write_bytes(b'changed')
        with self.assertRaises(ValueError):self.check()
    def test_path_escape(self):
        self.m['artifacts']['android']['file']='../android.apk'
        with self.assertRaises(ValueError):self.check()
    def test_duplicate_json_keys(self):
        p=self.root/'bad.json';p.write_text('{"schema":1,"schema":2}')
        with self.assertRaises(ValueError):load(p)
