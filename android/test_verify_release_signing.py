import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from verify_release_signing import config,preflight,verify_apk

class SigningTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.repo=self.root/'repo';self.repo.mkdir()
        self.key=self.root/'private.jks';self.key.write_bytes(b'fixture');self.key.chmod(0o600)
        self.cert=b'fixture certificate'
        self.env=dict(OMEGA_KEYSTORE=str(self.key),OMEGA_STORE_PASSWORD='store-secret',
                      OMEGA_KEY_ALIAS='omega',OMEGA_KEY_PASSWORD='key-secret',
                      OMEGA_SIGNER_SHA256=hashlib.sha256(self.cert).hexdigest())
    def runner(self,args,env):
        self.assertNotIn(env['OMEGA_STORE_PASSWORD'],args)
        self.assertNotIn(env['OMEGA_KEY_PASSWORD'],args)
        if '-exportcert' in args:return self.cert
        if '-certreq' in args:Path(args[args.index('-file')+1]).write_bytes(b'proof');return b''
        raise AssertionError(args)
    def test_preflight(self):
        self.assertEqual(preflight(self.env,runner=self.runner,root=self.repo),self.env['OMEGA_SIGNER_SHA256'])
    def test_missing_credentials(self):
        del self.env['OMEGA_KEY_PASSWORD']
        with self.assertRaises(ValueError):config(self.env,self.repo)
    def test_in_repository(self):
        path=self.repo/'key.jks';path.write_bytes(b'x');path.chmod(0o600)
        self.env['OMEGA_KEYSTORE']=str(path)
        with self.assertRaises(ValueError):config(self.env,self.repo)
    def test_wrong_fingerprint(self):
        self.env['OMEGA_SIGNER_SHA256']='0'*64
        with self.assertRaises(ValueError):preflight(self.env,runner=self.runner,root=self.repo)
    def test_private_key_proof_required(self):
        with self.assertRaises(ValueError):preflight(self.env,runner=lambda a,e:self.cert,root=self.repo)
    def test_apk_identity_and_scheme(self):
        sdk=self.root/'sdk';signer=sdk/'build-tools/35.0.0'/('apksigner.bat' if os.name=='nt' else 'apksigner')
        signer.parent.mkdir(parents=True);signer.write_text('fixture')
        self.env['ANDROID_HOME']=str(sdk)
        apk=self.root/'x.apk';apk.write_bytes(b'fixture')
        good='Verified using v2 scheme (APK Signature Scheme v2): true\nSigner #1 certificate SHA-256 digest: '+self.env['OMEGA_SIGNER_SHA256']+'\n'
        self.assertEqual(verify_apk(apk,self.env,runner=lambda a,e:good.encode()),self.env['OMEGA_SIGNER_SHA256'])
        for bad in [good.replace('true','false'),good.replace(self.env['OMEGA_SIGNER_SHA256'],'0'*64),good+good]:
            with self.assertRaises(ValueError):verify_apk(apk,self.env,runner=lambda a,e:bad.encode())
    @unittest.skipIf(os.name=='nt','POSIX permission bits')
    def test_public_keystore_permissions(self):
        self.key.chmod(0o644)
        with self.assertRaises(ValueError):config(self.env,self.repo)
