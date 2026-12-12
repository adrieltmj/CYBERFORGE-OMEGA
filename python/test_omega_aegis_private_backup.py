import tempfile
import unittest
import shutil
from pathlib import Path
from unittest.mock import patch
from omega_control import create_server
from omega_aegis_private_backup import prepare,verify_staged,cleanup

class BackupStagingTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.cache=self.root/'cache';self.cache.mkdir()
        self.server=create_server(0,self.root/'omega.sqlite3')
        self.addCleanup(self.server.server_close)
    def test_snapshot_and_verify(self):
        self.server.tasks.enqueue([{'id':'s','operation':'describe','parameters':{'values':[1,2,3]}}])
        snap=Path(prepare(self.root,self.cache))
        dest=snap.parent/'verify.sqlite3';shutil.copyfile(snap,dest)
        self.assertEqual(verify_staged(self.cache)['queued_tasks'],1)
        cleanup(self.cache)
        self.assertFalse(snap.exists());self.assertFalse(dest.exists())
        self.assertEqual(len(self.server.tasks.snapshot()['pending']),1)
    def test_size_limit_cleans_stage(self):
        with patch('omega_aegis_private_backup.MAX_PLAINTEXT',1):
            with self.assertRaises(ValueError):prepare(self.root,self.cache)
        self.assertFalse((self.cache/'omega-private-backup/snapshot.sqlite3').exists())
    def test_corrupt_verification(self):
        p=Path(cleanup(self.cache))/'verify.sqlite3';p.write_bytes(b'bad')
        import sqlite3
        with self.assertRaises((ValueError,sqlite3.Error)):verify_staged(self.cache)
    def test_only_owned_names_removed(self):
        p=Path(cleanup(self.cache));other=p/'other';other.write_text('preserve')
        (p/'snapshot.sqlite3').write_text('stale')
        cleanup(self.cache)
        self.assertTrue(other.exists())
    def test_missing_source(self):
        with self.assertRaises(ValueError):prepare(self.cache,self.cache)
    def test_symlink_refused(self):
        p=Path(cleanup(self.cache));outside=self.root/'untouched';outside.write_text('safe')
        try:(p/'snapshot.sqlite3').symlink_to(outside)
        except (OSError,NotImplementedError):self.skipTest('symlinks unavailable')
        with self.assertRaises(ValueError):cleanup(self.cache)
        self.assertEqual(outside.read_text(),'safe')
