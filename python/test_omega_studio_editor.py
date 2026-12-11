import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from omega_studio_editor import compile_experiment
from omega_control import create_server
from test_omega_release import running


def nodes():
    return [{'id':'b','operation':'polynomial','parameters':{'coefficients':[1,2],
                'x':{'$ref':'a','field':'dot'}}},
            {'id':'a','operation':'dot','parameters':{'left':[1,1],'right':[1,1]}}]


class ScientificEditorTests(unittest.TestCase):
    def test_compilation(self):
        r=compile_experiment(nodes())
        self.assertEqual(r['graph']['topological_order'],['a','b'])
        self.assertEqual(r['graph']['waves'],[['a'],['b']])
        self.assertEqual(r['graph']['total_credits'],3)
        self.assertTrue(r['report_capacity']['report_admissible'])
        self.assertFalse(r['execution_performed'])
        self.assertFalse(r['persisted'])

    def test_budget_and_dependencies(self):
        with self.assertRaises(ValueError):
            compile_experiment(nodes(),budget=2)
        p=nodes()
        p[0]['parameters']['x']['$ref']='b'
        with self.assertRaises(ValueError):
            compile_experiment(p)
        p=nodes()
        p[0]['parameters']['x']['$ref']='missing'
        with self.assertRaises(ValueError):
            compile_experiment(p)

    def test_http_read_only(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            before=req('/api/audit')
            r=req('/api/editor/compile',{'nodes':nodes()})
            self.assertEqual(r['graph']['topological_order'],['a','b'])
            self.assertEqual(req('/api/audit'),before)
            with self.assertRaises(HTTPError):
                req('/api/editor/compile',{'nodes':nodes(),'extra':True})
            with self.assertRaises(HTTPError):
                req('/api/editor/compile',{'nodes':[]})
            self.assertEqual(req('/api/audit'),before)

    def test_page_and_catalogue(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            page=req('/editor')
            self.assertIn(b'/api/editor/compile',page)
            self.assertNotIn(b'innerHTML',page)
            self.assertIn(b'href="/editor"',req('/studio'))
            m=next(m for m in req('/api/catalog')['modules'] if m['id']=='STUDIO')
            self.assertIn('GET /editor',m['services'])
            self.assertIn('POST /api/editor/compile',m['services'])

    def test_out_of_scope(self):
        with self.assertRaises(ValueError):
            compile_experiment([{'id':'x','operation':'atlas_job_manifest',
                                 'parameters':{'plan':[],'workers':[]}}])
