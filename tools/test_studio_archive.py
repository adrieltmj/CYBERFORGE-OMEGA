import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from verify_studio_archive import verify_archive

class ArchiveTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.path=Path(t.name)/'test.zip'
    def make(self,extra=None,corrupt=False):
        paths=['target/release/cyberforge-omega','launch.py','python/omega_control.py','studio/index.html','studio/workbench.html','studio/atelier.html','studio/earth.b64']
        payload={p:b'fixture' for p in paths}
        payload['python/omega_version.py']=b"PRODUCT_VERSION = '1.0.0-rc.1'\n"
        manifest=dict(schema=1,version='1.0.0-rc.1',target='linux-x86_64',commit='a'*40,files={p:dict(bytes=len(v),sha256=hashlib.sha256(v).hexdigest()) for p,v in payload.items()})
        with zipfile.ZipFile(self.path,'w') as z:
            for p,v in payload.items(): z.writestr(p,b'changed' if corrupt and p=='launch.py' else v)
            z.writestr('manifest.json',json.dumps(manifest))
            if extra:z.writestr(extra,b'x')
    def test_valid(self):
        self.make();self.assertEqual(verify_archive(self.path)['target'],'linux-x86_64')
    def test_invalid_member(self):
        for name in ('../outside','studio/INDEX.html','unlisted.txt','CON'):
            self.make(name)
            with self.assertRaises(ValueError):verify_archive(self.path)
    def test_modified_content(self):
        self.make(corrupt=True)
        with self.assertRaises(ValueError):verify_archive(self.path)
