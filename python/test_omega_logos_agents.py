import unittest
from unittest.mock import Mock
from omega_logos_agents import preview_team,run_team,configuration

def args():
    return dict(provider='ollama',model='local',question='Study a pendulum',
                roles=['reasoning','mathematics','critic'],total_tokens=1536)

class AgentTests(unittest.TestCase):
    def test_preview(self):
        r=preview_team(**args())
        self.assertEqual(r['maximum_calls'],4)
        self.assertEqual(r['total_requested_output_tokens'],1536)
        self.assertFalse(r['model_called'])
        self.assertFalse(configuration()['independent_evidence'])
    def test_consent_and_binding(self):
        a=args();r=preview_team(**a);caller=Mock()
        for confirm,sha in [(False,r['team_sha256']),(True,'wrong')]:
            with self.assertRaises(ValueError):run_team(**a,team_sha256=sha,confirm=confirm,caller=caller)
        caller.assert_not_called()
    def test_roles_and_synthesis(self):
        a=args();r=preview_team(**a)
        caller=Mock(side_effect=[dict(answer='analysis one'),dict(answer='analysis two'),
                                 dict(answer='analysis three'),dict(answer='summary')])
        out=run_team(**a,team_sha256=r['team_sha256'],confirm=True,caller=caller)
        self.assertEqual(out['state'],'completed')
        self.assertEqual(out['synthesis'],'summary')
        self.assertEqual(out['attempted_calls'],4)
        self.assertFalse(out['independent_models'])
        self.assertFalse(out['independently_verified'])
        self.assertEqual(sum(c.kwargs['max_tokens'] for c in caller.call_args_list),1536)
        self.assertNotIn('analysis one',caller.call_args_list[1].args[2])
        self.assertIn('analysis one',caller.call_args_list[3].args[2])
    def test_partial_without_retry(self):
        a=args();r=preview_team(**a)
        caller=Mock(side_effect=[dict(answer='first'),ValueError('provider failed')])
        out=run_team(**a,team_sha256=r['team_sha256'],confirm=True,caller=caller)
        self.assertEqual(out['state'],'partial')
        self.assertEqual(len(out['analyses']),1)
        self.assertEqual(out['stopped_at'],'mathematics')
        self.assertIsNone(out['synthesis'])
        self.assertEqual(caller.call_count,2)
    def test_bounds(self):
        for delta in (dict(roles=['critic','critic']),dict(roles=['shell','critic']),
                      dict(total_tokens=99999),dict(total_tokens=True),dict(question='x'*2049)):
            a=args();a.update(delta)
            with self.assertRaises(ValueError):preview_team(**a)
    def test_truncation_and_synthesis_failure(self):
        a=args();r=preview_team(**a)
        caller=Mock(side_effect=[dict(answer='é'*3000),dict(answer='b'),dict(answer='c'),ValueError('failed')])
        out=run_team(**a,team_sha256=r['team_sha256'],confirm=True,caller=caller)
        self.assertTrue(out['analyses'][0]['truncated'])
        self.assertLessEqual(len(out['analyses'][0]['answer'].encode()),2400)
        self.assertEqual(out['stopped_at'],'synthesis')
        self.assertEqual(out['attempted_calls'],4)
