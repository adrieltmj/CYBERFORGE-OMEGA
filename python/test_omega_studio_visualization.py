import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from test_omega_release import running


def plan(values):
    return [{'id':'wave','operation':'wave_line','parameters':{'initial':values,'steps':1}}]


def select(report,field='displacement',id='wave'):
    return {'report_sha256':report['sha256'],'operation_id':id,'field':field}


class VisualizationTests(unittest.TestCase):
    def test_series_comparison(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            a=req('/api/plan',plan([0,1,0]))
            b=req('/api/plan',plan([0,2,0]))
            before=req('/api/audit')
            items=req('/api/visualization')
            self.assertEqual(len(items),2)
            r=req('/api/visualization/data',{'primary':select(a),'secondary':select(b)})
            self.assertEqual(r['primary']['shape'],[3])
            self.assertEqual(r['difference'],[y-x for x,y in zip(r['primary']['values'],r['secondary']['values'])])
            self.assertFalse(r['execution_performed'])
            self.assertFalse(r['scientific_comparability_verified'])
            self.assertEqual(req('/api/audit'),before)

    def test_matrix(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            a=req('/api/plan',[{'id':'heat','operation':'heat_grid','parameters':{'initial':[[0,0,0],[0,1,0],[0,0,0]],'steps':1}}])
            r=req('/api/visualization/data',{'primary':select(a,'temperature_grid','heat')})
            self.assertEqual(r['primary']['shape'],[3,3])
            self.assertEqual(r['primary']['kind'],'matrix')
            self.assertIsNone(r['difference'])

    def test_invalid_selection(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            a=req('/api/plan',plan([0,1,0]))
            b=req('/api/plan',plan([0,1,1,0]))
            for params in ({'primary':select(a,'missing')},
                           {'primary':select(a),'secondary':select(b)},
                           {'primary':dict(select(a),report_sha256='0'*64)}):
                with self.assertRaises(HTTPError):
                    req('/api/visualization/data',params)

    def test_page(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            self.assertEqual(req('/api/visualization'),[])
            self.assertIn(b'/api/visualization/data',req('/visualization'))
            self.assertIn(b'href="/visualization"',req('/studio'))
            self.assertNotIn(b'innerHTML',req('/visualization'))
