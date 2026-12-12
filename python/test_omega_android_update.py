import copy
import json
import unittest
from omega_android_update import assess,assess_json

class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.i=dict(package='com.omega.studio',version=10002,signers=['a'*64])
        self.c=dict(identity=dict(self.i,version=10003),sha256='b'*64,bytes=123,min_sdk=26,abis=['arm64-v8a'])
        self.d=dict(sdk=36,abis=['arm64-v8a','armeabi-v7a'])
    def check(self):return assess(self.i,self.c,self.d,'b'*64)
    def test_valid(self):
        r=self.check();self.assertEqual(r['state'],'eligible_for_system_installation')
        self.assertFalse(r['installation_performed']);self.assertTrue(r['platform_verification_required'])
    def test_downgrade_and_same(self):
        for v in (10001,10002):
            self.c['identity']['version']=v;self.assertFalse(self.check()['checks']['newer_version'])
    def test_wrong_package(self):
        self.c['identity']['package']='com.other';self.assertFalse(self.check()['checks']['package'])
    def test_wrong_signer(self):
        self.c['identity']['signers']=['c'*64];self.assertFalse(self.check()['checks']['same_signer'])
    def test_wrong_hash(self):
        self.c['sha256']='c'*64;self.assertFalse(self.check()['checks']['sha256'])
    def test_device(self):
        self.c.update(min_sdk=37,abis=['x86_64'])
        r=self.check();self.assertFalse(r['checks']['android_sdk']);self.assertFalse(r['checks']['architecture'])
    def test_invalid_bounds(self):
        for n in (True,0,256*1024**2+1):
            self.c['bytes']=n
            with self.assertRaises(ValueError):self.check()
    def test_json(self):
        raw=json.dumps(dict(installed=self.i,candidate=self.c,device=self.d,expected_sha256='b'*64))
        self.assertEqual(json.loads(assess_json(raw))['state'],'eligible_for_system_installation')
        with self.assertRaises(ValueError):assess_json('{"installed":1,"installed":2}')
