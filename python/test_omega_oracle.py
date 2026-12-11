import copy
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_control import create_server
from omega_oracle import audit_report,audit_saved,SUPPORTED
from omega_workbench import run_plan,canonical,verify_report
from omega_catalog import EXAMPLES


def block(id,op,**params):
    return dict(id=id,operation=op,parameters=params)


def rehash(report):
    report['sha256']=hashlib.sha256(canonical(report['report']).encode()).hexdigest()
    return report


class OracleTests(unittest.TestCase):
    def test_supported_examples(self):
        for op in sorted(SUPPORTED):
            with self.subTest(operation=op):
                r=run_plan([block('check',op,**copy.deepcopy(EXAMPLES[op]))])
                self.assertEqual(r['report']['results'][0]['status'],'ok')
                with patch('omega_workbench._run_validated_plan') as solver:
                    audit=audit_report(r)
                    solver.assert_not_called()
                self.assertTrue(audit['all_operations_checked_and_pass'])
                self.assertEqual(audit['summary']['pass'],1)

    def test_false_result_with_valid_checksum(self):
        # Both the correct and falsified values are inside the polynomial domain.
        r=run_plan([block('a','dot',left=[1,2],right=[3,2]),
                    block('b','polynomial',coefficients=[1,2],x={'$ref':'a','field':'dot'})])
        self.assertEqual([v['status'] for v in r['report']['results']],['ok','ok'])
        self.assertEqual(r['report']['results'][0]['result']['dot'],7)
        self.assertEqual(r['report']['results'][1]['result']['value'],15)
        self.assertTrue(audit_report(r)['all_operations_checked_and_pass'])
        r['report']['results'][0]['result']['dot']=8
        rehash(r)
        self.assertTrue(verify_report(r))
        a=audit_report(r)
        self.assertEqual([v['status'] for v in a['records']],['fail','blocked'])
        self.assertFalse(a['all_operations_checked_and_pass'])

    def test_polynomial_domain_boundary(self):
        for value,status in [(10,'ok'),(11,'error'),(-10,'ok'),(-11,'error')]:
            with self.subTest(value=value):
                report=run_plan([block('p','polynomial',coefficients=[1,2],x=value)])
                self.assertEqual(report['report']['results'][0]['status'],status)

    def test_unchecked_result_field(self):
        r=run_plan([block('a','linear_system',matrix=[[2]],rhs=[2]),
                    block('b','polynomial',coefficients=[1,2],x={'$ref':'a','field':'residual_inf'})])
        a=audit_report(r)
        self.assertEqual([v['status'] for v in a['records']],['pass','blocked'])

    def test_unsupported_and_failed_operations(self):
        r=run_plan([block('a','signal_generate',frequencies=[1],amplitudes=[1],sample_rate=8,count=8),
                    block('b','dot',left=[],right=[]),
                    block('c','signal_convolve',samples={'$ref':'a','field':'samples','kind':'vector'},kernel=[1])])
        self.assertEqual([x['status'] for x in audit_report(r)['records']],['unsupported','execution_error','blocked'])

    def test_integrity_and_shape(self):
        r=run_plan([block('a','matrix_product',left=[[1,2]],right=[[3],[4]])])
        r['report']['results'][0]['result']['values']=[[0,1]]
        with self.assertRaises(ValueError): audit_report(r)
        self.assertEqual(audit_report(rehash(r))['records'][0]['status'],'unavailable')
        r['report']['results'][0]['module']='COSMOS'
        with self.assertRaises(ValueError): audit_report(rehash(r))

    def test_archived_source(self):
        with tempfile.TemporaryDirectory() as d,create_server(0,Path(d)/'db') as server:
            r=run_plan([block('a','describe',values=[1,2,3])])
            server.store.save('plan',r)
            expected=audit_saved(server.store,r['sha256'])
            saved=server.evidence.archive(r['sha256'],'sample',['test'],[dict(operation_id='a',field='mean',comparison='eq',threshold=2)])
            self.assertEqual(audit_report(server.evidence.get(saved['id'])['source']),expected)
            self.assertEqual(len(server.store.history('plan')),1)
