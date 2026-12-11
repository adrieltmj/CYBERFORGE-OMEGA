import unittest
from omega_version import PRODUCT_VERSION,REPORT_FORMAT_VERSION
from omega_control import RELEASE
from omega_catalog import catalog
from omega_workbench import VERSION,run_plan,verify_report

class ProductVersionTests(unittest.TestCase):
    def test_release_identity(self):
        self.assertEqual(RELEASE,PRODUCT_VERSION)
        self.assertEqual(catalog()['workbench_version'],PRODUCT_VERSION)
        self.assertEqual(catalog()['report_format_version'],REPORT_FORMAT_VERSION)
        self.assertEqual(VERSION,'0.47.0')
        report=run_plan([dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))])
        self.assertEqual(report['report']['version'],REPORT_FORMAT_VERSION)
        self.assertTrue(verify_report(report))
