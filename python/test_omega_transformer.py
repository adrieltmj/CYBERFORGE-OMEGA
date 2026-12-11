import copy
import math
import unittest
from omega_transformer import multihead_attention, transformer_sequence
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


class TransformerSequenceTests(unittest.TestCase):
    def test_uniform_multihead(self):
        r = multihead_attention([[0,0]],[[1,2],[3,4]],[[2,8],[4,12]],heads=2)
        self.assertEqual(r['output'],[[3,10]])
        self.assertEqual(r['weights'],[[[.5,.5]],[[.5,.5]]])

    def test_causal_and_explicit_mask(self):
        r = multihead_attention([[0],[0]],[[1],[2]],[[2],[4]],causal=True)
        self.assertEqual(r['output'],[[2],[3]])
        self.assertEqual(r['weights'],[[[1,0],[.5,.5]]])
        r = multihead_attention([[0]],[[1],[2]],[[2],[4]],mask=[[False,True]])
        self.assertEqual(r['output'],[[4]])
        self.assertEqual(r['weights'],[[[0,1]]])

    def test_stability(self):
        r = multihead_attention([[1e6]],[[1e6],[-1e6]],[[3],[4]])
        self.assertEqual(r['output'],[[3]])
        self.assertEqual(r['weights'],[[[1,0]]])

    def test_invalid(self):
        for kwargs in ({'heads':3},{'causal':1},{'mask':[[False,False]]},
                       {'mask':[[1,0]]},{'mask':[[True]]}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                multihead_attention([[0,0]],[[1,1],[2,2]],[[3,3],[4,4]],**kwargs)
        for kwargs in ({'layers':5},{'heads':3},{'seed':True},{'positions':1}):
            with self.assertRaises(ValueError):
                transformer_sequence([[1,2]],**kwargs)
        with self.assertRaises(ValueError):
            transformer_sequence([[11,0]])
        with self.assertRaises(ValueError):
            transformer_sequence([[0,0]]*33)

    def test_stack_prefix_and_determinism(self):
        rows = [[1,2,3,4],[2,3,4,5]]
        original = copy.deepcopy(rows)
        r = transformer_sequence(rows,layers=3,seed=11)
        self.assertEqual(r,transformer_sequence(rows,layers=3,seed=11))
        extended = transformer_sequence(rows+[[4,5,6,7]],layers=3,seed=11)
        self.assertEqual(r['output'],extended['output'][:2])
        self.assertEqual(r['parameter_count'],384)
        self.assertFalse(r['trained'])
        self.assertTrue(all(math.isfinite(v) for row in r['output'] for v in row))
        self.assertEqual(rows,original)

    def test_catalogue(self):
        names = {'multihead_attention','transformer_sequence'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example],budget=CREDITS[example['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')
