import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_control import create_server
from omega_genesis_research import ResearchCampaigns,run_campaign
from omega_genesis_experiment import prepare_design
from omega_cpu_policy import AdmissionPaused
from test_omega_genesis_simulation import example
from test_omega_genesis_comparison import competing

class ResearchTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.server=create_server(0,Path(self.tmp.name)/'db')
        self.server.autotune=Mock()
        self.server.autotune.snapshot.return_value={'limits':{'workers':1}}
        self.design=example()
        self.protocol=self.register(self.design)
    def tearDown(self):
        self.server.server_close();self.tmp.cleanup()
    def register(self,d):
        p=prepare_design(d)
        self.server.genesis_experiments.register(d,p['id'],True)
        return p
    def request(self,**kw):
        v=dict(protocol_id=self.protocol['id'],peers=[],search=None,optimization=None)
        v.update(kw);return v
    def prepare(self,**kw):
        return self.server.genesis_campaigns.prepare(self.server,self.request(**kw))
    def run_prepared(self,p,confirm=True):
        return run_campaign(self.server,p['ticket'],p['campaign_sha256'],confirm)
    def test_simulation_replay_and_one_use(self):
        p=self.prepare()
        self.assertFalse(p['executed'])
        self.assertEqual(p['maximum_model_point_evaluations'],16)
        self.assertEqual(self.server.genesis_simulations.history()['records'],[])
        with self.assertRaises(ValueError):self.run_prepared(p,False)
        r=self.run_prepared(p)
        self.assertEqual(r['state'],'completed')
        self.assertEqual(r['results']['reproduction']['report']['comparison']['conclusion'],'reproduced_exactly')
        self.assertFalse(r['scientific_validity_proven'])
        with self.assertRaises(ValueError):self.run_prepared(p)
    def test_search_same_model_and_peer(self):
        _,other=competing()
        p2=self.register(other)
        peer=self.server.genesis_simulations.run(self.server.genesis_experiments,self.server.autotune,p2['id'],True)['record']
        search=dict(model=self.design['model'],hypothesis_id=None,axes=[dict(name='a',samples=3)],
                    fixed=dict(m=1),property=dict(output='F',lower=0,upper=1,require_defined=True))
        p=self.prepare(peers=[peer['sha256']],search=search)
        r=self.run_prepared(p)
        self.assertEqual(r['state'],'completed')
        self.assertEqual(r['results']['comparison']['pairs'][0]['criteria'][0]['delta_second_minus_first'],'5')
        self.assertEqual(r['results']['search']['conclusion'],'counterexample_found')
        self.assertFalse(r['automatic_model_replacement'])
        search['model']=copy.deepcopy(other['model'])
        with self.assertRaises(ValueError):self.prepare(search=search)
    def test_optimization_dispatch_and_no_replacement(self):
        d=example()
        d['model']['parameters']=[dict(name='scale',value=1,unit='1')]
        d['model']['equations'][0]['expr']=['mul',['var','scale'],d['model']['equations'][0]['expr']]
        self.protocol=self.register(d)
        o=dict(model=d['model'],hypothesis_id=None,output='F',parameters=[dict(name='scale',levels=[1,2])],
               fit=[dict(inputs=dict(a=1,m=1),target=2),dict(inputs=dict(a=2,m=1),target=4)],
               validation=[dict(inputs=dict(a=3,m=1),target=6),dict(inputs=dict(a=4,m=1),target=8)])
        r=self.run_prepared(self.prepare(optimization=o))
        self.assertEqual(r['results']['optimization']['selected_model']['parameters'][0]['value'],'2')
        self.assertEqual(self.server.genesis_experiments.get(self.protocol['id'])['design']['model']['parameters'][0]['value'],'1')
    def test_resource_stop(self):
        p=self.prepare()
        with patch('omega_genesis_research.check_admission',side_effect=AdmissionPaused('pressure')):
            r=self.run_prepared(p)
        self.assertEqual(r['state'],'partial')
        self.assertEqual(r['steps'][1]['state'],'not_attempted')
        self.assertEqual(r['results'],{})
    def test_replay_divergence_stops(self):
        p=self.prepare()
        with patch.object(self.server.genesis_replays,'run',return_value=dict(saved=True,report=dict(comparison=dict(conclusion='divergence_detected')))):
            r=self.run_prepared(p)
        self.assertEqual(r['stopped_reason'],'reproduction_not_exact')
        self.assertTrue(r['results']['simulation']['saved'])
    def test_expiry_and_removed_protocol(self):
        clock=Mock(return_value=0);self.server.genesis_campaigns=ResearchCampaigns(clock)
        p=self.prepare();clock.return_value=300
        with self.assertRaises(ValueError):self.run_prepared(p)
        p=self.prepare();self.server.genesis_experiments.remove(self.protocol['id'],True)
        with self.assertRaises(ValueError):self.run_prepared(p)
