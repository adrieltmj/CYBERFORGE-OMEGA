import hashlib
import json
import tempfile
import unittest
import zipfile
from pathlib import Path
from verify_studio_archive import verify_archive
from package_studio import package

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

    def test_package_round_trip(self):
        root=self.path.parent/'source';root.mkdir()
        identity=root/'python/omega_version.py'
        required=('python/omega_version.py','python/omega_control.py','studio/index.html',
                  'studio/workbench.html','studio/atelier.html','studio/earth.b64','LICENSE',
                  'README.md','launch.py','start-omega.cmd','start-omega.sh','docs/PORTABLE_STUDIO.md')
        for name in required:
            path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'fixture')
        identity.write_text("PRODUCT_VERSION = '1.0.0-rc.1'\n",encoding='utf-8')
        (root/'Cargo.toml').write_text('[package]\nversion = "1.0.0-rc.1"\n',encoding='utf-8')
        binary=root/'binary';binary.write_bytes(b'native fixture')
        manifest=package(binary,'android-arm64','a'*40,self.path,root=root)
        self.assertEqual(manifest,verify_archive(self.path))
        self.assertEqual(manifest['version'],'1.0.0-rc.1')
        self.assertTrue(self.path.with_suffix('.zip.sha256').is_file())
        (root/'Cargo.toml').write_text('[package]\nversion = "1.0.0"\n',encoding='utf-8')
        rejected=self.path.parent/'rejected.zip'
        with self.assertRaisesRegex(ValueError,'version mismatch'):
            package(binary,'android-arm64','a'*40,rejected,root=root)
        self.assertFalse(rejected.exists())
