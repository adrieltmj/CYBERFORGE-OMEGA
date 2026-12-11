import unittest
from omega_prometheus_check import audit_prometheus, references, gradient_check
from omega_operations import OPERATIONS
from omega_workbench import run_plan, verify_report


class PrometheusAcceptanceTests(unittest.TestCase):
    def test_inventory(self):
        names = [name for name,_,_ in references()]
        expected = {n for n,(m,_) in OPERATIONS.items() if m=='PROMETHEUS'}
        self.assertEqual(set(names),expected)
        self.assertEqual(len(names),len(expected))

    def test_gradient(self):
        report = gradient_check()
        self.assertTrue(report['passed'],report)
        self.assertEqual(report['parameters_checked'],12)

    def test_rejects_failed_integrity(self):
        report = audit_prometheus(OPERATIONS,lambda _: {},lambda _: False)
        self.assertFalse(report['passed'])
        self.assertEqual(report['passed_cases'],0)

    def test_real_cpu_acceptance(self):
        report = audit_prometheus(OPERATIONS,run_plan,verify_report)
        self.assertTrue(report['passed'],report)
        self.assertFalse(report['gpu_verified'])
        self.assertFalse(report['industrial_certification'])
