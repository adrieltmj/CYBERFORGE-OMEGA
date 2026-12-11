import unittest
from omega_events import EventJournal
from omega_workbench import run_plan,verify_report


class LivePhysicsTests(unittest.TestCase):
    def test_five_solvers_preserve_reports(self):
        cases=[
            ('heat_grid',dict(initial=[[0,0,0],[0,8,0],[0,0,0]],ratio=.125,steps=31),'temperature_grid'),
            ('heat_diffusion',dict(initial=[0,8,0],steps=32),'temperature'),
            ('wave_line',dict(initial=[0,4,0],steps=33),'displacement'),
            ('oscillator',dict(mass=1,stiffness=1,position=1,velocity=0,dt=.01,steps=100),None),
            ('damped_oscillator',dict(mass=1,stiffness=1,damping=.2,position=1,velocity=0,dt=.01,steps=100,sample_every=10),None),
        ]
        for operation,params,field in cases:
            with self.subTest(operation=operation):
                plan=[dict(id='private-label',operation=operation,parameters=params)]
                journal=EventJournal()
                report=run_plan(plan,events=journal)
                self.assertEqual(report,run_plan(plan))
                self.assertTrue(verify_report(report))
                record=report['report']['results'][0]
                self.assertEqual(record['status'],'ok')
                frames=journal.snapshot()['physics']
                self.assertLessEqual(len(frames),17)
                self.assertEqual(frames[0]['step'],0)
                self.assertEqual(frames[-1]['step'],params['steps'])
                self.assertEqual([f['step'] for f in frames],sorted(set(f['step'] for f in frames)))
                result=record['result']
                expected=tuple(tuple(r) for r in result[field]) if field=='temperature_grid' else tuple(result[field]) if field else (result['position_m'],result['velocity_m_s'])
                self.assertEqual(frames[-1]['values'],expected)
                self.assertNotIn('private-label',str(frames))

    def test_grid_initial_state_not_mutated_by_reused_buffers(self):
        plan=[dict(id='heat',operation='heat_grid',parameters=dict(initial=[[0,0,0],[0,8,0],[0,0,0]],ratio=.125,steps=3))]
        j=EventJournal()
        run_plan(plan,events=j)
        self.assertEqual([f['values'][1][1] for f in j.snapshot()['physics']],[8,4,2,1])

    def test_wave_one_step_and_invalid_input(self):
        j=EventJournal()
        run_plan([dict(id='wave',operation='wave_line',parameters=dict(initial=[0,4,0],steps=1))],events=j)
        self.assertEqual([f['values'] for f in j.snapshot()['physics']],[(0.,4.,0.),(0.,3.,0.)])
        j=EventJournal()
        result=run_plan([dict(id='invalid',operation='heat_diffusion',parameters=dict(initial=[0,1,0],ratio=.9))],events=j)
        self.assertEqual(result['report']['results'][0]['status'],'error')
        self.assertEqual(j.snapshot()['physics'],[])

    def test_retention_and_copy(self):
        j=EventJournal(); values=[0.,1.,0.]
        for i in range(80):
            j.physics_frame(1,1,'wave_line',i,80,values)
        values[1]=8.
        snap=j.snapshot()
        self.assertEqual(len(snap['physics']),64)
        self.assertEqual(snap['physics_dropped'],16)
        self.assertEqual(snap['physics'][0]['values'],(0.,1.,0.))
        snap['physics'][0]['step']=999
        self.assertEqual(j.snapshot()['physics'][0]['step'],16)
        with self.assertRaises(ValueError):
            j.physics_frame(1,1,'wave_line',1,2,[0.,float('nan'),0.])
