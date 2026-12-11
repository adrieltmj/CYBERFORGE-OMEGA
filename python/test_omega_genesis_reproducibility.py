import copy
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock
from omega_control import create_server
from omega_backup import verify_database
from omega_cpu_policy import AdmissionPaused
from omega_genesis import _hash
from omega_genesis_experiment import prepare_design
from omega_genesis_simulation import simulate,validate_simulation,_summarize
from omega_genesis_reproducibility import reproduce,validate_dossier
from omega_workbench import canonical
from test_omega_genesis_simulation import example

def source():
    return simulate(prepare_design(example()),True)

class ReproducibilityTests(unittest.TestCase):
    def test_exact_replay(self):
        r=reproduce(source(),True)
        self.assertEqual(r['comparison']['conclusion'],'reproduced_exactly')
        self.assertEqual(r['comparison']['counts']['exact_match'],8)
        self.assertFalse(r['independent_implementation'])
        self.assertFalse(r['empirical_validation'])
        validate_dossier(r)
    def test_rehashed_wrong_output_detected(self):
        original=source()
        for row in original['rows']:
            if row['condition_id']=='c3':row['outputs']['F']='999'
        original['summary']=_summarize(prepare_design(original['protocol']['design']),original['rows'])
        original.pop('sha256');original['sha256']=_hash(original)
        validate_simulation(original)
        r=reproduce(original,True)
        self.assertEqual(r['comparison']['conclusion'],'divergence_detected')
        self.assertEqual(r['comparison']['counts']['mismatch'],2)
    def test_pause_and_partial_source(self):
        r=reproduce(source(),True,admit=Mock(side_effect=[None,AdmissionPaused('pressure')]))
        self.assertEqual(r['comparison']['conclusion'],'inconclusive')
        self.assertEqual(r['comparison']['counts']['replay_not_attempted'],7)
        s=simulate(prepare_design(example()),True,admit=Mock(side_effect=AdmissionPaused('pressure')))
        r=reproduce(s,True)
        self.assertEqual(r['comparison']['counts']['source_not_attempted'],8)
        self.assertFalse(r['comparison']['all_outputs_reproduced'])
        validate_dossier(r)
    def test_repeated_failure_not_success(self):
        d=example()
        d['model']['equations'][0]['expr']=['div',['var','m'],['sub',['var','a'],['var','a']]]
        d['model']['equations'][0]['unit']='kg*s^2/m'
        r=reproduce(simulate(prepare_design(d),True),True)
        self.assertEqual(r['comparison']['counts']['same_failure'],8)
        self.assertEqual(r['comparison']['conclusion'],'inconclusive')
    def test_consent_and_corruption(self):
        s=source();gate=Mock()
        with self.assertRaises(ValueError):reproduce(s,False,admit=gate)
        s['rows'][0]['outputs']['F']='999'
        with self.assertRaises(ValueError):reproduce(s,True,admit=gate)
        gate.assert_not_called()
    def test_tampered_dossier_summary(self):
        r=reproduce(source(),True);r['comparison']['conclusion']='divergence_detected'
        r.pop('sha256');r['sha256']=_hash(r)
        with self.assertRaises(ValueError):validate_dossier(r)
    def test_archive_survives_source_removal(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            tuner=Mock();tuner.snapshot.return_value={'limits':{'workers':1}}
            d=example();p=prepare_design(d);server.genesis_experiments.register(d,p['id'],True)
            src=server.genesis_simulations.run(server.genesis_experiments,tuner,p['id'],True)['record']
            store=server.genesis_replays
            r=store.run(server.genesis_simulations,tuner,src['sha256'],True)
            self.assertTrue(r['saved']);key=r['report']['id']
            self.assertTrue(store.run(server.genesis_simulations,tuner,src['sha256'],True)['duplicate'])
            server.genesis_simulations.remove(src['sha256'],True)
            server.genesis_experiments.remove(p['id'],True)
            self.assertEqual(store.get(key)['source'],src)
            self.assertEqual(len(store.history()['records']),1)
            verify_database(Path(tmp)/'db')
            with closing(server.store.connect()) as db,db:
                db.execute('UPDATE omega_genesis_replay SET payload=? WHERE id=?',('{}',key))
            with self.assertRaises(ValueError):verify_database(Path(tmp)/'db')
            store.remove(key,True);self.assertEqual(store.history()['records'],[])
