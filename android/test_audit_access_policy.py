import tempfile
import unittest
from pathlib import Path
from audit_access_policy import audit

ROOT=Path(__file__).parent/'app/src/main'
class AccessTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.paths=[]
        for rel in ['AndroidManifest.xml','res/xml/network_security_config.xml','res/xml/data_extraction_rules.xml']:
            src=ROOT/rel;dst=Path(t.name)/src.name;dst.write_bytes(src.read_bytes());self.paths.append(dst)
    def mutate(self,i,old,new):
        s=self.paths[i].read_text();self.assertIn(old,s);self.paths[i].write_text(s.replace(old,new))
    def test_baseline(self):
        r=audit(*self.paths)
        self.assertEqual(r['permissions'],['android.permission.INTERNET'])
        self.assertFalse(r['runtime_verified'])
    def test_added_camera(self):
        self.mutate(0,'<application','<uses-permission android:name="android.permission.CAMERA"/><application')
        with self.assertRaises(ValueError):audit(*self.paths)
    def test_exported_service(self):
        self.mutate(0,'</application>','<service android:name=".Unexpected" android:exported="true"/></application>')
        with self.assertRaises(ValueError):audit(*self.paths)
    def test_implicit_export(self):
        self.mutate(0,'android:exported="true"','')
        with self.assertRaises(ValueError):audit(*self.paths)
    def test_external_cleartext(self):
        self.mutate(1,'127.0.0.1','example.com')
        with self.assertRaises(ValueError):audit(*self.paths)
    def test_backup_enabled(self):
        self.mutate(0,'android:allowBackup="false"','android:allowBackup="true"')
        with self.assertRaises(ValueError):audit(*self.paths)
    def test_transfer_exclusion(self):
        self.mutate(2,'<exclude domain="database" path="."/>','<include domain="database" path="."/>')
        with self.assertRaises(ValueError):audit(*self.paths)
    def test_debugging(self):
        self.mutate(0,'<application','<application android:debuggable="true"')
        with self.assertRaises(ValueError):audit(*self.paths)
