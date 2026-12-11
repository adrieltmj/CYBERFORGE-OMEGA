import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from omega_studio_preferences import PROFESSIONAL_PAGES,render_professional_page
from test_omega_release import running


class ProfessionalPreferenceTests(unittest.TestCase):
    def test_all_professional_pages(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            before=req('/api/audit')
            for route in PROFESSIONAL_PAGES:
                with self.subTest(route=route):
                    page=req(route)
                    self.assertEqual(page.count(b'id="omega-preference-style"'),1)
                    self.assertEqual(page.count(b'id="omega-preference-script"'),1)
                    self.assertIn(b'omega.professional.preferences.v1',page)
                    self.assertIn(b'localStorage.setItem',page)
                    self.assertIn(b'Alt+Shift+P',page)
                    self.assertNotIn(b'innerHTML',page)
            self.assertEqual(req('/api/audit'),before)

    def test_legacy_pages_unchanged(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            for route in ('/','/workbench'):
                self.assertNotIn(b'id="omega-preference-script"',req(route))

    def test_fixed_route_and_template(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with self.assertRaises(ValueError):
                render_professional_page(p,'/../index.html')
            (p/'editor.html').write_text('<html><head></head><body>no landmark</body></html>',encoding='utf-8')
            with self.assertRaises(ValueError):
                render_professional_page(p,'/editor')
            (p/'editor.html').write_text('<html><head></head><body><main>draft</main></body></html>',encoding='utf-8')
            page=render_professional_page(p,'/editor')
            self.assertIn(b'href="#omega-main-content"',page)
            self.assertIn(b'id="omega-main-content"',page)

    def test_no_preference_api(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            with self.assertRaises(HTTPError):
                req('/api/preferences',{'theme':'light'})
