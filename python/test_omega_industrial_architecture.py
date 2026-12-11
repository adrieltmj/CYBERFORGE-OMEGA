import ast
import unittest
from pathlib import Path
from omega_industrial_architecture import audit_source,dependency_inventory,route_inventory


class IndustrialArchitectureTests(unittest.TestCase):
    def test_dependency_cycles(self):
        r=dependency_inventory({'omega_a':ast.parse('import omega_b'),
            'omega_b':ast.parse('from omega_a import f'),
            'omega_c':ast.parse('def f():\n import omega_a')})
        self.assertEqual(r['direct_cycles'],[['omega_a','omega_b']])
        self.assertEqual(r['direct_edges'],2)
        self.assertEqual(r['deferred_edges'],1)

    def test_missing_local_module(self):
        r=dependency_inventory({'omega_a':ast.parse('import omega_missing\nimport omega_native')})
        self.assertEqual(r['missing_local_imports'],[{'module':'omega_a','dependency':'omega_missing'}])

    def test_routes(self):
        control=ast.parse("class Handler:\n def do_GET(self):\n  if self.path in PROFESSIONAL_PAGES: pass\n def do_POST(self):\n  if self.path=='/api/test': pass")
        catalog=ast.parse("SERVICES={'STUDIO':['GET /studio','POST /api/test','GET /missing']}")
        prefs=ast.parse("PROFESSIONAL_PAGES={'/studio':'professional.html'}")
        r=route_inventory(control,catalog,prefs)
        self.assertEqual(r['missing_documented_routes'],['GET /missing'])
        self.assertEqual(r['undocumented_routes'],[])

    def test_repository_inventory(self):
        r=audit_source(Path(__file__).resolve().parents[1])
        self.assertEqual(r['registry']['operations'],104,r)
        self.assertEqual(len(r['routes']['professional_pages']),8,r)
        self.assertFalse(r['solvers_executed'])
        self.assertFalse(r['industrial_certification'])
        self.assertFalse(r['build_verified'])
