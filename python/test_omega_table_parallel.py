import unittest
from unittest.mock import patch
from omega_table import table_create
from omega_table_batch import table_batch_aggregate
from omega_table_parallel import table_parallel_aggregate, _cpu_limit, _PROCESS_SLOT
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


def partition(rows):
    return table_create([{'name':'group','type':'text','nullable':True},
                         {'name':'value','type':'integer','nullable':True}],rows)['table']


def inputs():
    n = 2**53-1
    return [partition([['a',n],['b',None],[None,3]]),
            partition([['a',n-1],['b',2],['c',1]])]


class ParallelAggregationTests(unittest.TestCase):
    def test_serial_reference_and_precision(self):
        tables = inputs()
        result = table_parallel_aggregate(tables,'value','group')
        expected = table_batch_aggregate(tables,'value','group')
        self.assertEqual(result['groups'],expected['groups'])
        self.assertEqual(result['manifest_sha256'],expected['manifest_sha256'])
        self.assertEqual(result['groups'][0]['population_variance'],.25)
        self.assertEqual(result['backend'],'serial')
        self.assertFalse(result['parallel_execution'])
        self.assertIsNone(result['serial_reference_ms'])

    def test_process_equivalence(self):
        if _cpu_limit()<2:
            self.skipTest('two local CPUs required')
        tables = inputs()
        result = table_parallel_aggregate(tables,'value','group',workers=2)
        self.assertEqual(result['groups'],table_batch_aggregate(tables,'value','group')['groups'])
        self.assertEqual(result['backend'],'process')
        self.assertEqual(result['worker_limit'],2)
        self.assertTrue(result['reference_match'])

    def test_unavailable_and_budget(self):
        tables = inputs()
        for kwargs in ({'workers':True},{'workers':5},{'measure':1}):
            with self.assertRaises(ValueError):
                table_parallel_aggregate(tables,'value',**kwargs)
        with patch('omega_table_parallel._cpu_limit',return_value=1):
            with self.assertRaisesRegex(ValueError,'unavailable'):
                table_parallel_aggregate(tables,'value',workers=2)
        with patch('omega_table_parallel.ProcessPoolExecutor',side_effect=AssertionError('pool touched')):
            with self.assertRaises(ValueError):
                table_parallel_aggregate(tables*5,'value',workers=2)

    def test_pool_admission(self):
        with patch('omega_table_parallel._cpu_limit',return_value=2):
            self.assertTrue(_PROCESS_SLOT.acquire(blocking=False))
            try:
                with self.assertRaisesRegex(ValueError,'busy'):
                    table_parallel_aggregate(inputs(),'value',workers=2)
            finally:
                _PROCESS_SLOT.release()

    def test_reference_gate(self):
        with patch('omega_table_parallel._partition',return_value={}):
            with self.assertRaisesRegex(ValueError,'reference mismatch'):
                table_parallel_aggregate(inputs(),'value','group')

    def test_timing(self):
        r = table_parallel_aggregate(inputs(),'value',measure=True)
        self.assertGreaterEqual(r['serial_reference_ms'],0)
        self.assertGreaterEqual(r['partition_backend_ms'],0)
        self.assertFalse(r['speedup_certified'])

    def test_catalogue(self):
        example = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                       if o['name']=='table_parallel_aggregate')
        r = run_plan([example])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
