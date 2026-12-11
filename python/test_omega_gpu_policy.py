import unittest
from unittest.mock import patch
from omega_gpu_policy import (matmul_estimate,memory_admission,choose_device,device_slot,MIB)
from omega_gpu import gpu_matmul_preview,gpu_matmul
from omega_high_compute import matrix_product_parallel

class GPUPolicyTests(unittest.TestCase):
    def test_estimate(self):
        self.assertEqual(matmul_estimate(2,3,4),8*(6+12+8))
        for dims in ((0,1,1),(True,2,2),(128,128,128)):
            with self.assertRaises(ValueError): matmul_estimate(*dims)
    def test_memory_boundaries(self):
        self.assertTrue(memory_admission(MIB,33*MIB,1)['admissible'])
        self.assertEqual(memory_admission(MIB,33*MIB-1,1)['reason'],'device_reserve')
        self.assertEqual(memory_admission(MIB+1,128*MIB,1)['reason'],'user_tensor_budget')
    def test_device_selection_and_tie_break(self):
        devices=[dict(index=2,free_bytes=64*MIB),dict(index=1,free_bytes=64*MIB),dict(index=0,free_bytes=8*MIB)]
        plan=choose_device(devices,1024,64)
        self.assertEqual(plan['recommended_device'],1)
        self.assertFalse(plan['reservation'])
        self.assertIsNone(choose_device(devices[:0],1024,64)['recommended_device'])
        with self.assertRaises(ValueError): choose_device([devices[0],devices[0]],1024,64)
    def test_device_slot_release(self):
        with device_slot(0):
            with self.assertRaises(ValueError):
                with device_slot(0): pass
            with device_slot(1): pass
        with self.assertRaises(RuntimeError):
            with device_slot(0): raise RuntimeError('fixture')
        with device_slot(0): pass
    def test_preview_no_solver(self):
        with patch('omega_gpu.gpu_capabilities',return_value=dict(available=True,devices=[dict(index=0,free_bytes=128*MIB)])),patch('omega_gpu._reference_product') as solver,patch('omega_gpu._admit') as admit:
            result=gpu_matmul_preview(2,2,2,64)
            self.assertEqual(result['recommended_device'],0)
            self.assertFalse(result['automatic_execution'])
            solver.assert_not_called();admit.assert_not_called()
    def test_native_worker_cap_and_cpu_independence(self):
        from pathlib import Path
        from unittest.mock import Mock
        import json
        with patch('omega_high_compute.native_path',return_value=Path('/fixture/native')),patch('pathlib.Path.is_file',return_value=True),patch('omega_high_compute.os.access',return_value=True),patch('omega_high_compute.cpu_capacity',return_value={'effective_cpus':1}),patch('omega_high_compute.subprocess.run',return_value=Mock(stdout=json.dumps(dict(rows=1,cols=1,values=[6])))) as native:
            self.assertEqual(matrix_product_parallel([[2]],[[3]],workers=8,backend='rust')['values'],[[6]])
            self.assertEqual(native.call_args.args[0][-1],'1')
        with patch('omega_gpu._runtime') as runtime:
            self.assertEqual(gpu_matmul([[2]],[[3]],backend='cpu')['values'],[[6]])
            runtime.assert_not_called()
