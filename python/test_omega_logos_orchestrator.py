import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock
from omega_control import create_server
from omega_logos_orchestrator import Missions,run_mission
from omega_workbench import run_plan

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
def request(**changes):
    r=dict(objective='Calculate a product',domain='mathematics',complexity='simple',mode='balanced',
           provider='openai',model='test-model',allow_model=True,total_tokens=512,memory_query='',plan=None)
    r.update(changes);return r
def state():
    return dict(profile='balanced',hardware=dict(available_bytes=4*1024**3),
                limits=dict(workers=2),energy={},reasons=[])

class MissionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=create_server(0,Path(self.tmp.name)/'db')
        self.server.autotune=Mock()
        self.server.autotune.snapshot.return_value=state()
        self.server.autotune.execute.side_effect=lambda plan,**kw:run_plan(plan,budget=kw['budget'])
        self.missions=Missions()
    def tearDown(self):
        self.server.server_close();self.tmp.cleanup()
    def prepare(self,**kw):
        s=self.server
        return self.missions.prepare(s.logos_memory,s.logos_bench,s.autotune.snapshot(),s.plan_budget,request(**kw))
    def execute(self,p,confirm=True,**kw):
        return run_mission(self.missions,self.server,p['ticket'],p['mission_sha256'],confirm,**kw)
    def test_local_end_to_end_and_replay(self):
        p=self.prepare(plan=PLAN,allow_model=False)
        self.assertFalse(p['executed'])
        self.server.autotune.execute.assert_not_called()
        with self.assertRaises(ValueError):self.execute(p,False)
        r=self.execute(p)
        self.assertTrue(r['tools_executed'])
        self.assertTrue(r['calculation']['evidence']['all_operations_checked_and_pass'])
        self.assertFalse(r['model_called'])
        self.assertEqual(len(self.server.store.history('plan')),1)
        with self.assertRaises(ValueError):self.execute(p)
    def test_single_model_exact_budget(self):
        p=self.prepare()
        caller=Mock(return_value=dict(answer='example'))
        r=self.execute(p,caller=caller)
        self.assertTrue(r['model_called'])
        self.assertFalse(r['tools_executed'])
        self.assertEqual(caller.call_args.kwargs['max_tokens'],512)
        self.assertFalse(r['scientific_validity_proven'])
    def test_multi_role_dispatch(self):
        p=self.prepare(complexity='complex',total_tokens=1536)
        team=Mock(return_value=dict(state='partial',attempted_calls=2))
        r=self.execute(p,team_runner=team)
        self.assertEqual(r['state'],'partial')
        self.assertTrue(r['model_called'])
        self.assertEqual(team.call_count,1)
    def test_resource_refusal_and_changed_route(self):
        p=self.prepare()
        s=state();s['energy']={'pause_long_work':True}
        self.server.autotune.snapshot.return_value=s
        caller=Mock()
        with self.assertRaises(ValueError):self.execute(p,caller=caller)
        caller.assert_not_called()
        self.assertIsNone(self.prepare()['ticket'])
        self.server.autotune.snapshot.return_value=state()
        p=self.prepare(provider='ollama')
        s=state();s['profile']='eco'
        self.server.autotune.snapshot.return_value=s
        with self.assertRaises(ValueError):self.execute(p,caller=caller)
        caller.assert_not_called()
    def test_memory_context_does_not_send(self):
        envelope=run_plan(PLAN)
        claims=[dict(id='c1',operation_id='a',field='dot',value=6,abs_tolerance=0)]
        self.server.logos_memory.archive('Product',['math'],envelope,claims,True)
        p=self.prepare(memory_query='product')
        r=self.execute(p)
        self.assertEqual(r['state'],'context_prepared')
        self.assertFalse(r['context']['sent'])
        self.assertFalse(r['model_called'])
        self.assertTrue(r['next_confirmation_required'])
    def test_expiration_and_identity(self):
        clock=Mock(return_value=0);self.missions=Missions(clock)
        p=self.prepare()
        with self.assertRaises(ValueError):self.missions.action(p['ticket'],'wrong',True)
        clock.return_value=300
        with self.assertRaises(ValueError):self.execute(p)
