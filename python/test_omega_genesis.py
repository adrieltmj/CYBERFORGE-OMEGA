import copy
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from omega_control import create_server
from omega_backup import verify_database
from omega_genesis import preview,parse_hypothesis,draft_prompt,HypothesisStore
from omega_workbench import canonical

def sample():
    return dict(title='Product',hypothesis='Dot product equals six',assumptions=['Dimensionless inputs'],
                scope='Numerical demonstration',plan=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))],
                predictions=[dict(operation_id='a',field='dot',lower=6,upper=6,unit='1',condition='Fixed inputs')])

class GenesisTests(unittest.TestCase):
    def test_preview_is_not_execution(self):
        r=preview(sample())
        self.assertFalse(r['executed'])
        self.assertFalse(r['scientific_validity_proven'])
        self.assertTrue(r['prediction_checks'][0]['potential_independent_check'])
        self.assertEqual(r['id'],preview(sample())['id'])
    def test_invalid_prediction_and_unknown_operation(self):
        for change in (dict(lower=7),dict(lower=True),dict(field='bad field'),dict(operation_id='unknown')):
            h=sample();h['predictions'][0].update(change)
            with self.assertRaises(ValueError):preview(h)
        h=sample();h['plan'][0]['operation']='shell'
        with self.assertRaises(ValueError):preview(h)
    def test_strict_parser(self):
        h=sample();self.assertEqual(parse_hypothesis(canonical(h)),h)
        for text in ('[NaN]','[1e999]','{"a":1,"a":2}'):
            with self.assertRaises(ValueError):parse_hypothesis(text)
    def test_draft_is_local(self):
        with patch('omega_logos.ask') as ask:
            r=draft_prompt('Study motion',['COSMOS'])
            ask.assert_not_called()
        self.assertFalse(r['sent'])
        self.assertIn('oscillator_analytic',r['prompt'])
    def test_persistent_immutable_registration(self):
        with tempfile.TemporaryDirectory() as d,create_server(0,Path(d)/'db') as server:
            h=sample();p=preview(h);s=server.genesis
            with self.assertRaises(ValueError):s.register(h,p['id'],False,128)
            changed=copy.deepcopy(h);changed['predictions'][0]['upper']=7
            with self.assertRaises(ValueError):s.register(changed,p['id'],True,128)
            r=s.register(h,p['id'],True,128)
            self.assertEqual(r['state'],'untested')
            self.assertTrue(s.register(h,p['id'],True,128)['duplicate'])
            self.assertEqual(HypothesisStore(server.store).search('product')['records'][0]['id'],p['id'])
            self.assertEqual(s.get(p['id'])['hypothesis'],h)
            self.assertEqual(server.store.history('plan'),[])
            verify_database(Path(d)/'db')
            with closing(server.store.connect()) as db,db:
                db.execute('UPDATE omega_genesis SET payload=? WHERE id=?',(canonical(changed),p['id']))
            with self.assertRaises(ValueError):verify_database(Path(d)/'db')
    def test_capacity_and_removal(self):
        with tempfile.TemporaryDirectory() as d,create_server(0,Path(d)/'db') as server:
            h=sample();p=preview(h);s=server.genesis
            with patch('omega_genesis.LIMIT',1):
                s.register(h,p['id'],True,128)
                h['title']='Second';q=preview(h)
                with self.assertRaises(ValueError):s.register(h,q['id'],True,128)
                with self.assertRaises(ValueError):s.remove(p['id'],False)
                s.remove(p['id'],True)
                s.register(h,q['id'],True,128)
                self.assertEqual(len(s.search()['records']),1)
