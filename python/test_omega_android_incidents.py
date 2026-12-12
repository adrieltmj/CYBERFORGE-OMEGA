import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_android_incidents import IncidentJournal,safe_record,LIMIT

class IncidentTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.j=IncidentJournal(self.root)
    def test_interrupted_startup(self):
        self.assertFalse(self.j.begin())
        self.assertTrue(IncidentJournal(self.root).begin())
        self.assertEqual([r['event'] for r in self.j.summary()['events']],
            ['startup_started','startup_interrupted','startup_started'])
        self.assertFalse(self.j.summary()['physical_crash_proven'])
    def test_completed_startup_not_crash(self):
        self.j.begin();self.j.record('startup_ready')
        self.j.record('renderer_terminated')
        self.assertFalse(self.j.begin())
    def test_failed_startup(self):
        self.j.begin();self.j.record('startup_failed')
        self.assertFalse(self.j.begin())
    def test_limit_and_order(self):
        for _ in range(40):self.j.record('renderer_retry')
        rows=self.j.summary()['events']
        self.assertEqual(len(rows),LIMIT);self.assertEqual(rows[0]['sequence'],9)
        self.assertEqual(rows[-1]['sequence'],40)
    def test_no_sensitive_payload(self):
        self.assertFalse(safe_record(self.root,'secret-token'))
        self.assertFalse(self.j.path.exists())
    def test_corrupt_not_overwritten(self):
        self.j.path.write_text('{"invalid":true}')
        self.assertFalse(safe_record(self.root,'startup_failed'))
        self.assertEqual(self.j.path.read_text(),'{"invalid":true}')
    def test_atomic_failure_preserves_previous(self):
        self.j.begin();before=self.j.path.read_bytes()
        with patch('omega_android_incidents.os.replace',side_effect=OSError('simulated')):
            self.assertFalse(safe_record(self.root,'startup_failed'))
        self.assertEqual(self.j.path.read_bytes(),before)
        self.assertEqual(list(self.root.glob('.incidents-*')),[])
