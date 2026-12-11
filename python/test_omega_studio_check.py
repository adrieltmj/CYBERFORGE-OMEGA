import unittest
from pathlib import Path
from omega_studio_check import audit_studio,check_page
from omega_studio_preferences import PROFESSIONAL_PAGES,render_professional_page

ROOT=Path(__file__).resolve().parents[1]


class StudioAcceptanceTests(unittest.TestCase):
    def test_static_inventory(self):
        r=audit_studio(ROOT,runtime=False)
        self.assertTrue(r['passed'],r)
        self.assertEqual(len(r['templates']['pages']),8)
        self.assertFalse(r['runtime_checked'])

    def test_duplicate_id(self):
        raw=render_professional_page(ROOT/'studio','/editor')
        altered=raw.replace(b'</main>',b'<div id="operation"></div></main>')
        self.assertFalse(check_page(altered,'/editor')['passed'])

    def test_external_asset(self):
        raw=render_professional_page(ROOT/'studio','/studio')
        altered=raw.replace(b'</head>',b'<script src="https://invalid.example/a.js"></script></head>')
        self.assertFalse(check_page(altered,'/studio')['passed'])

    def test_full_local_acceptance(self):
        r=audit_studio(ROOT)
        self.assertTrue(r['passed'],r)
        self.assertEqual(len(r['scenarios']),4)
        self.assertFalse(r['browser_rendering_verified'])
