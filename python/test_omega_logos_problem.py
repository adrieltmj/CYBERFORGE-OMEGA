import copy
import hashlib
import unittest
from unittest.mock import patch
from omega_logos_problem import prepare_prompt,compare_problem,review_problem
from omega_workbench import canonical,run_plan

def example():
    return dict(objective='Compare two equivalent products',alternatives=[
        dict(id='a',title='Direct product',assumptions=['Dimensionless scalars'],
             plan=[dict(id='dot',operation='dot',parameters=dict(left=[2],right=[3]))],
             criteria=[dict(operation_id='dot',field='dot',comparison='eq',threshold=6)]),
        dict(id='b',title='Reversed operands',assumptions=['Dimensionless scalars'],
             plan=[dict(id='dot',operation='dot',parameters=dict(left=[3],right=[2]))],
             criteria=[dict(operation_id='dot',field='dot',comparison='eq',threshold=6)])])

class ProblemTests(unittest.TestCase):
    def test_prompt_is_local(self):
        with patch('omega_logos.ask') as ask:
            r=prepare_prompt('Study an oscillator',['COSMOS'])
            ask.assert_not_called()
        self.assertFalse(r['sent'])
        self.assertIn('oscillator_analytic',r['prompt'])
        with self.assertRaises(ValueError):prepare_prompt('test',['AEGIS'])
    def test_comparison_no_execution(self):
        p=example()
        with patch('omega_workbench._run_validated_plan') as run:
            r=compare_problem(p)
            run.assert_not_called()
        self.assertEqual(r['total_credits'],2)
        self.assertEqual(r['alternatives'][0]['oracle_supported_operations'],1)
        self.assertIsNone(r['selected'])
        self.assertFalse(r['executed'])
    def test_invalid_criteria_and_duplicate_plan(self):
        p=example();p['alternatives'][0]['criteria'][0]['operation_id']='unknown'
        with self.assertRaises(ValueError):compare_problem(p)
        p=example();p['alternatives'][1]['plan']=p['alternatives'][0]['plan']
        with self.assertRaises(ValueError):compare_problem(p)
    def test_review_binds_report_and_does_not_rank(self):
        p=example();reports={a['id']:run_plan(a['plan']) for a in p['alternatives']}
        r=review_problem(p,reports)
        self.assertTrue(all(a['recorded_criteria_met'] and a['all_operations_independently_checked_and_pass'] for a in r['alternatives']))
        self.assertTrue(r['alternatives'][0]['criteria'][0]['field_covered_by_passing_oracle'])
        self.assertIsNone(r['selected'])
        self.assertFalse(r['scientific_validity_proven'])
        with self.assertRaises(ValueError):review_problem(p,{'a':reports['b'],'b':reports['a']})
    def test_rehashed_false_result_detected(self):
        p=example();p['alternatives'][0]['criteria'][0]['threshold']=999
        reports={a['id']:run_plan(a['plan']) for a in p['alternatives']}
        envelope=copy.deepcopy(reports['a']);envelope['report']['results'][0]['result']['dot']=999
        envelope['sha256']=hashlib.sha256(canonical(envelope['report']).encode()).hexdigest()
        reports['a']=envelope
        a=review_problem(p,reports)['alternatives'][0]
        self.assertTrue(a['recorded_criteria_met'])
        self.assertFalse(a['all_operations_independently_checked_and_pass'])
        self.assertFalse(a['criteria'][0]['field_covered_by_passing_oracle'])
