import copy
import hashlib
import unittest
from unittest.mock import patch
from omega_logos_critique import review_claims,parse_claims,correction_prompt
from omega_workbench import canonical,run_plan

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
def claim(value=6,field='dot',key='a',tol=0):
    return dict(id='c1',operation_id=key,field=field,value=value,abs_tolerance=tol)

class CritiqueTests(unittest.TestCase):
    def test_match_and_contradiction(self):
        report=run_plan(PLAN)
        good=review_claims(report,[claim()])
        self.assertTrue(good['all_match_record'])
        self.assertTrue(good['all_fields_covered'])
        bad=review_claims(report,[claim(7)])
        self.assertEqual(bad['rows'][0]['status'],'contradicts_record')
        self.assertEqual(bad['rows'][0]['suggested_recorded_value'],6)
        self.assertFalse(bad['scientific_validity_proven'])
    def test_missing_and_unavailable(self):
        report=run_plan(PLAN)
        self.assertEqual(review_claims(report,[claim(field='unknown')])['rows'][0]['status'],'missing_evidence')
        with patch('omega_logos_critique.audit_report',side_effect=ValueError('missing')):
            row=review_claims(report,[claim(7)])['rows'][0]
            self.assertEqual(row['status'],'contradicts_record')
            self.assertIsNone(row['suggested_recorded_value'])
    def test_rehashed_false_report(self):
        report=copy.deepcopy(run_plan(PLAN))
        report['report']['results'][0]['result']['dot']=7
        report['sha256']=hashlib.sha256(canonical(report['report']).encode()).hexdigest()
        row=review_claims(report,[claim(7)])['rows'][0]
        self.assertEqual(row['status'],'source_failed_check')
        self.assertIsNone(row['suggested_recorded_value'])
    def test_exact_rational_and_tolerance(self):
        report=run_plan(PLAN)
        self.assertTrue(review_claims(report,[claim('12/2')])['all_match_record'])
        self.assertTrue(review_claims(report,[claim(6.25,tol=.25)])['all_match_record'])
        self.assertFalse(review_claims(report,[claim(6.25,tol=.125)])['all_match_record'])
    def test_strict_input(self):
        for text in ('[NaN]','[1e999]','{"a":1,"a":2}'):
            with self.assertRaises(ValueError):parse_claims(text)
        for item in (claim(True),claim(tol=-1),claim('1/0')):
            with self.assertRaises(ValueError):review_claims(run_plan(PLAN),[item])
        with self.assertRaises(ValueError):review_claims(run_plan(PLAN),[claim(),claim()])
    def test_correction_is_local_and_bound(self):
        report=run_plan(PLAN)
        with patch('omega_logos.ask') as ask:
            r=correction_prompt(report,[claim(7)])
            ask.assert_not_called()
        self.assertFalse(r['sent'])
        self.assertEqual(r['review_sha256'],review_claims(report,[claim(7)])['sha256'])
