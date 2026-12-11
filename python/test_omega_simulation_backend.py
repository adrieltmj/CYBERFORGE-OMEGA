import copy
import unittest
from unittest.mock import patch
from omega_simulation_backend import heat_batch_backend
from omega_hpc_tensor import _torch, _cuda_available
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


def grids():
    return [[[0,0,0],[0,100,0],[0,0,0]],
            [[1,1,1],[1,1,1],[1,1,1]]]


class SimulationBackendTests(unittest.TestCase):
    def test_exact_cpu_stencil(self):
        data = grids()
        original = copy.deepcopy(data)
        r = heat_batch_backend(data,ratio=.125,steps=2)
        self.assertEqual(r['temperature_grids'][0][1][1],25)
        self.assertEqual(r['temperature_grids'][1],data[1])
        self.assertEqual(r['interior_updates_per_run'],4)
        self.assertEqual(r['max_reference_error'],0)
        self.assertTrue(r['boundary_preserved'])
        self.assertIsNone(r['median_ms'])
        self.assertEqual(data,original)

    def test_timing(self):
        r = heat_batch_backend(grids(),steps=2,measure=True,repeats=2)
        self.assertGreaterEqual(r['median_ms'],0)
        self.assertEqual(r['warmup_runs'],1)
        self.assertFalse(r['peak_memory_certified'])

    def test_invalid_and_no_fallback(self):
        for kwargs in ({'ratio':.3},{'steps':257},{'measure':1},{'repeats':4}):
            with self.assertRaises(ValueError):
                heat_batch_backend(grids(),**kwargs)
        with self.assertRaises(ValueError):
            heat_batch_backend([grids()[0],[[0]*4]*4])
        with patch('omega_simulation_backend._torch',side_effect=AssertionError('backend touched')):
            with self.assertRaisesRegex(ValueError,'payload budget'):
                heat_batch_backend(grids(),backend='cuda',payload_limit=1)
        with patch('omega_simulation_backend._torch',return_value=None):
            with self.assertRaisesRegex(ValueError,'unavailable'):
                heat_batch_backend(grids(),backend='cuda')

    def test_reference_gate(self):
        data = grids()
        original = data[0]
        with patch('omega_simulation_backend.heat_grid',
                   side_effect=[{'temperature_grid':original},{'temperature_grid':data[1]},
                                {'temperature_grid':[[0]*3]*3},{'temperature_grid':data[1]}]):
            with self.assertRaisesRegex(ValueError,'reference mismatch'):
                heat_batch_backend(data,steps=1)

    def test_optional_torch_cpu(self):
        if _torch() is None:
            self.skipTest('PyTorch unavailable')
        r = heat_batch_backend(grids(),backend='torch-cpu',steps=3)
        self.assertEqual(r['device'],'cpu')
        self.assertLessEqual(r['max_reference_error'],r['reference_tolerance'])

    def test_optional_cuda(self):
        if not _cuda_available(_torch()):
            self.skipTest('CUDA unavailable')
        r = heat_batch_backend(grids(),backend='cuda',steps=3)
        self.assertTrue(r['device'].startswith('cuda:'))
        self.assertEqual(r['dtype'],'float64')
        self.assertLessEqual(r['max_reference_error'],r['reference_tolerance'])

    def test_catalogue(self):
        example = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                       if o['name']=='heat_batch_backend')
        r = run_plan([example],budget=CREDITS[example['operation']])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
