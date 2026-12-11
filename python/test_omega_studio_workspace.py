"""Loopback contract for the new scientific workspace (no browser automation)."""
import tempfile
import unittest
from pathlib import Path
from test_omega_release import running


class StudioWorkspaceTests(unittest.TestCase):
    def test_workspace_navigation(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            page=req('/studio')
            self.assertIn(b'Espace scientifique',page)
            self.assertIn(b'href="/workbench"',page)
            self.assertIn(b'href="/studio"',req('/workbench'))
            self.assertIn(b'/studio',req('/'))

    def test_read_only_services(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            page=req('/studio')
            before=req('/api/audit')
            for route in ('/api/status','/api/catalog','/api/audit','/api/tables',
                          '/api/datasets','/api/registry','/api/jobs','/api/workers','/api/recovery'):
                self.assertIn(route.encode(),page)
                self.assertIsNotNone(req(route))
            self.assertEqual(req('/api/audit'),before)
            self.assertIn(b'textContent',page)
            self.assertNotIn(b'innerHTML',page)
            self.assertNotIn(b"method:'POST'",page)

    def test_catalogue_service(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            c=req('/api/catalog')
            studio=next(m for m in c['modules'] if m['id']=='STUDIO')
            self.assertIn('GET /studio',studio['services'])
            self.assertEqual(c['operation_count'],sum(len(m['operations']) for m in c['modules']))
