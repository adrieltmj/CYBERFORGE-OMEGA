import copy
import unittest
from omega_architecture_check import audit_contracts
from omega_catalog import catalog, MODULES
from omega_operations import OPERATIONS, SIGNATURES
from omega_resources import CREDITS, MAX_CREDITS


class ArchitectureCheckTests(unittest.TestCase):
    def audit(self, c=None, credits=None, signatures=None):
        return audit_contracts(catalog() if c is None else c, OPERATIONS,
                               SIGNATURES if signatures is None else signatures,
                               CREDITS if credits is None else credits,
                               MODULES, MAX_CREDITS)

    def test_current_contract(self):
        report = self.audit()
        self.assertTrue(report['passed'], report['errors'])
        self.assertEqual(sum(report['operations_by_module'].values()), len(OPERATIONS))
        self.assertFalse(report['solvers_executed'])
        self.assertFalse(report['industrial_certification'])

    def test_duplicate_operation(self):
        c = catalog()
        c['modules'][0]['operations'].append(copy.deepcopy(c['modules'][0]['operations'][0]))
        self.assertIn('catalogue operation coverage mismatch', self.audit(c)['errors'])

    def test_wrong_owner(self):
        c = catalog()
        c['modules'][1]['operations'].append(c['modules'][0]['operations'].pop())
        self.assertTrue(any(e.startswith('operation ownership mismatch') for e in self.audit(c)['errors']))

    def test_parameter_metadata(self):
        c = catalog()
        c['modules'][0]['operations'][0]['parameters'] = []
        self.assertTrue(any(e.startswith('parameter metadata mismatch') for e in self.audit(c)['errors']))

    def test_example_signature(self):
        c = catalog()
        c['modules'][0]['operations'][0]['example']['parameters']['unexpected'] = 1
        self.assertTrue(any(e.startswith('example signature mismatch') for e in self.audit(c)['errors']))

    def test_credit_contract(self):
        credits = dict(CREDITS)
        credits['describe'] = True
        self.assertIn('invalid operation credit', self.audit(credits=credits)['errors'])
        del credits['describe']
        self.assertIn('credit registry differs from operations', self.audit(credits=credits)['errors'])

    def test_signature_coverage(self):
        signatures = dict(SIGNATURES)
        del signatures['describe']
        self.assertIn('signature registry differs from operations', self.audit(signatures=signatures)['errors'])

    def test_duplicate_module(self):
        c = catalog()
        c['modules'].append(copy.deepcopy(c['modules'][0]))
        self.assertIn('module inventory mismatch', self.audit(c)['errors'])
