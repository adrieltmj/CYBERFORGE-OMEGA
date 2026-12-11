import secrets
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from omega_control import ReportStore,create_server
from omega_backup import verify_database,snapshot
from omega_atlas_receipts import ReceiptVerifier,sign_receipt


class ReceiptTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path=Path(temp.name)/'source.db'
        with create_server(0,self.path):
            pass
        self.store=ReportStore(self.path)
        self.key=secrets.token_bytes(32)
        self.verifier=ReceiptVerifier(self.store,'controller',{'peer':self.key})

    def receipt(self,seq=1,**overrides):
        args=dict(sender='peer',recipient='controller',kind='manifest_receipt',
                  sequence=seq,content_sha256='a'*64,key=self.key,issued_ms=100000)
        args.update(overrides)
        return sign_receipt(**args)

    @patch('omega_atlas_receipts._now',return_value=100000)
    def test_authentication_and_restart(self,_):
        r=self.verifier.accept(self.receipt())
        self.assertTrue(r['authenticated'])
        self.assertFalse(r['content_verified'])
        self.assertFalse(r['execution_performed'])
        restored=ReceiptVerifier(self.store,'controller',{'peer':self.key})
        with self.assertRaisesRegex(ValueError,'replay'):
            restored.accept(self.receipt())
        restored.accept(self.receipt(3))
        with self.assertRaisesRegex(ValueError,'replay'):
            restored.accept(self.receipt(2))

    @patch('omega_atlas_receipts._now',return_value=100000)
    def test_tamper_and_identity(self,_):
        for bad in (dict(self.receipt(),content_sha256='b'*64),
                    self.receipt(recipient='other'),self.receipt(sender='other'),
                    self.receipt(key=secrets.token_bytes(32)),
                    dict(self.receipt(),extra='unexpected')):
            with self.assertRaises(ValueError):
                self.verifier.accept(bad)
        self.verifier.accept(self.receipt())

    @patch('omega_atlas_receipts._now',return_value=100000)
    def test_expiry(self,_):
        for issued in (39999,160001):
            with self.assertRaises(ValueError):
                self.verifier.accept(self.receipt(issued_ms=issued))
        self.verifier.accept(self.receipt(issued_ms=40000))

    def test_schema_and_keys(self):
        for overrides in ({'kind':'execute'},{'sequence':True},{'sequence':0},
                          {'content_sha256':'not-a-digest'},{'key':b'x'}):
            with self.assertRaises(ValueError):
                self.receipt(**overrides)
        with self.assertRaises(ValueError):
            ReceiptVerifier(self.store,'controller',{'a':self.key,'b':self.key})

    @patch('omega_atlas_receipts._now',return_value=100000)
    def test_snapshot_and_corruption(self,_):
        self.verifier.accept(self.receipt())
        dst=self.path.with_name('snapshot.db')
        self.assertEqual(snapshot(self.path,dst)['receipt_channels'],1)
        verifier=ReceiptVerifier(ReportStore(dst),'controller',{'peer':self.key})
        with self.assertRaisesRegex(ValueError,'replay'):
            verifier.accept(self.receipt())
        with closing(ReportStore(dst).connect()) as db,db:
            db.execute('UPDATE atlas_receipt_ledger SET sequence=0')
        with self.assertRaises(ValueError):
            verify_database(dst)
        self.assertEqual(verify_database(self.path)['receipt_channels'],1)

    @patch('omega_atlas_receipts._now',return_value=100000)
    def test_capacity(self,_):
        self.verifier.accept(self.receipt())
        second=ReceiptVerifier(self.store,'another',{'peer':secrets.token_bytes(32)})
        message=self.receipt(recipient='another',key=second._keys['peer'])
        with patch('omega_atlas_receipts.MAX_CHANNELS',1):
            with self.assertRaisesRegex(ValueError,'full'):
                second.accept(message)
