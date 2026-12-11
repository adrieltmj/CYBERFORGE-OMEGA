import unittest
from unittest.mock import Mock,patch
from omega_logos_strategy import choose_strategy

def args(**overrides):
    value=dict(objective='Study an oscillator',domain='physics',complexity='complex',
               mode='balanced',provider='openai',model='configured-model',
               allow_model=True,total_tokens=1536,memory_query='',plan=None)
    value.update(overrides);return value

def state(**overrides):
    value=dict(profile='balanced',hardware=dict(available_bytes=4*1024**3),
               limits=dict(workers=2),energy={},reasons=[])
    value.update(overrides);return value

class StrategyTests(unittest.TestCase):
    def setUp(self):
        self.memory=Mock()
        self.memory.search.return_value={'records':[]}
    def choose(self,st=None,**kw):
        return choose_strategy(self.memory,st or state(),**args(**kw))
    def test_complex_team_is_only_preview(self):
        with patch('omega_logos.ask') as call:
            r=self.choose()
            call.assert_not_called()
        self.assertEqual(r['strategy'],'multi_role_review')
        self.assertEqual(r['model_preview']['maximum_calls'],4)
        self.assertFalse(r['executed'])
        self.assertFalse(r['model_called'])
    def test_economy_and_simple(self):
        r=self.choose(mode='eco',total_tokens=8192)
        self.assertEqual(r['strategy'],'single_model')
        self.assertEqual(r['model_preview']['max_tokens'],512)
        self.assertEqual(self.choose(complexity='simple')['strategy'],'single_model')
    def test_resource_pause_and_unknown_local_ram(self):
        self.assertEqual(self.choose(state(energy={'pause_long_work':True}))['strategy'],'defer')
        self.assertEqual(self.choose(state(hardware={'available_bytes':None}),provider='ollama')['strategy'],'local_model_check')
    def test_no_model_and_unconfigured(self):
        self.assertEqual(self.choose(allow_model=False)['strategy'],'manual_local_design')
        self.assertEqual(self.choose(total_tokens=0)['strategy'],'configure_model')
        self.assertEqual(self.choose(model='')['strategy'],'configure_model')
    def test_memory_not_proof(self):
        self.memory.search.return_value={'records':[dict(id='episode',title='Oscillator',report_sha256='source')]}
        r=self.choose(memory_query='oscillator')
        self.assertEqual(r['strategy'],'recall_evidence')
        self.assertEqual(r['memory_candidates'][0]['evidence_status'],'requires_current_review')
        self.memory.recall.assert_not_called()
    def test_local_plan_and_invalid_inputs(self):
        p=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
        r=self.choose(plan=p,allow_model=False)
        self.assertEqual(r['strategy'],'local_calculation')
        self.assertEqual(r['local_plan']['potential_oracle_operations'],1)
        self.assertTrue(r['requires_user_confirmation'])
        with self.assertRaises(ValueError):self.choose(total_tokens=True)
        with self.assertRaises(ValueError):self.choose(complexity='impossible')
        with self.assertRaises(ValueError):self.choose(plan=[dict(id='x',operation='shell',parameters={})])
