import tempfile
import unittest
from pathlib import Path
from urllib.error import HTTPError
from omega_studio_simulation import prepare_simulation_plan,trajectory_view
from omega_workbench import run_plan,verify_report
from test_omega_release import running


def pendulum():
    return {'length':1,'mass':1,'angle':.5,'steps':10,'sample_every':5}


class SimulationStudioTests(unittest.TestCase):
    def test_admission(self):
        p=prepare_simulation_plan('nonlinear_pendulum',pendulum())
        self.assertEqual(p[0]['operation'],'nonlinear_pendulum')
        with self.assertRaises(ValueError):
            prepare_simulation_plan('nonlinear_pendulum',pendulum(),budget=1)
        with self.assertRaises(ValueError):
            prepare_simulation_plan('dot',{'left':[1],'right':[1]})

    def test_pendulum_projection(self):
        report=run_plan(prepare_simulation_plan('nonlinear_pendulum',pendulum()))
        v=trajectory_view(report)
        self.assertEqual(v['time'],[0,.05,.1])
        self.assertEqual(v['time_unit'],'s')
        self.assertEqual([s['unit'] for s in v['series']],['rad','rad/s','J'])
        self.assertEqual(v['series'][0]['values'][0],.5)
        self.assertFalse(v['accuracy_certified'])
        with self.assertRaises(ValueError):
            trajectory_view(dict(report,sha256='0'*64))

    def test_gravity_projection(self):
        p={'masses':[1,1],'positions':[[-.5,0,0],[.5,0,0]],
           'velocities':[[0,-.7071067811865476,0],[0,.7071067811865476,0]],
           'steps':10,'sample_every':5}
        report=run_plan(prepare_simulation_plan('gravity_nbody',p))
        self.assertEqual(report['report']['results'][0]['status'],'ok')
        v=trajectory_view(report)
        self.assertEqual(len(v['series']),7)
        self.assertEqual(v['time_unit'],'normalized_gravity_G_one')
        self.assertEqual(v['series'][0]['values'][0],-.5)

    def test_http_and_planner(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            caps=req('/api/simulation-studio/capabilities')
            self.assertEqual(caps['operation_count'],24)
            r=req('/api/simulation-studio/run',{'operation':'nonlinear_pendulum','parameters':pendulum()})
            self.assertTrue(verify_report(r['envelope']))
            self.assertEqual(len(r['trajectory']['series']),3)
            p=req('/api/simulation-studio/run',{'operation':'simulation_grid_plan',
                  'parameters':{'solver':'heat_grid','duration':1,'requested_dt':.2,
                                'spacing':1,'coefficient':1,'shape':[5,5]}})
            self.assertEqual(p['envelope']['report']['results'][0]['status'],'ok')
            self.assertFalse(p['envelope']['report']['results'][0]['result']['simulation_performed'])
            self.assertEqual(p['trajectory']['series'],[])
            self.assertEqual(req('/api/audit')['report_counts']['plan'],2)
            with self.assertRaises(HTTPError):
                req('/api/simulation-studio/run',{'operation':'dot','parameters':{'left':[1],'right':[1]}})
            self.assertEqual(req('/api/audit')['report_counts']['plan'],2)

    def test_page(self):
        with tempfile.TemporaryDirectory() as d,running(Path(d)/'db') as req:
            page=req('/simulation-studio')
            self.assertIn(b'/api/simulation-studio/run',page)
            self.assertNotIn(b'innerHTML',page)
            self.assertIn(b'href="/simulation-studio"',req('/studio'))
