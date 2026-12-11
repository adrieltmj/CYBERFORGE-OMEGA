import unittest
from unittest.mock import patch,Mock
from omega_gpu import gpu_matmul,gpu_capabilities,gpu_benchmark,_admit
from omega_workbench import run_plan,verify_report


class GpuTests(unittest.TestCase):
    def test_cpu_independent_of_optional_runtime(self):
        with patch('omega_gpu._runtime') as runtime:
            result=gpu_matmul([[1,2],[3,4]],[[2,0],[0,2]])
            runtime.assert_not_called()
        self.assertEqual(result['values'],[[2,4],[6,8]])
        self.assertEqual(result['backend'],'python_cpu')

    def test_missing_runtime(self):
        with patch('omega_gpu._runtime',return_value=(None,'runtime_unavailable')):
            self.assertFalse(gpu_capabilities()['available'])
            result=gpu_matmul([[2]],[[3]],backend='auto')
            self.assertEqual(result['values'],[[6]])
            self.assertEqual(result['fallback'],'runtime_unavailable')
            with self.assertRaises(ValueError):
                gpu_matmul([[2]],[[3]],backend='gpu')
            with self.assertRaises(ValueError): gpu_benchmark()

    def test_budgets(self):
        with self.assertRaises(ValueError): gpu_matmul([[1]],[[1]],device=8)
        with self.assertRaises(ValueError): gpu_matmul([[1]],[[1]],memory_mib=257)
        with self.assertRaises(ValueError): gpu_matmul([[1,2]],[[1]])
        with self.assertRaises(ValueError): gpu_benchmark(size=1025)
        fake=Mock();fake.cuda.device_count.return_value=1
        fake.cuda.mem_get_info.return_value=(64*1024*1024,128*1024*1024)
        with self.assertRaises(ValueError): _admit(fake,1,64,8)
        with self.assertRaises(ValueError): _admit(fake,0,1,2*1024*1024)
        with self.assertRaises(ValueError): _admit(fake,0,64,40*1024*1024)

    def test_plan(self):
        p=[dict(id='gpu',operation='gpu_matmul',parameters=dict(left=[[2]],right=[[3]],backend='cpu'))]
        r=run_plan(p)
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['result']['values'],[[6]])

    def test_physical_gpu_if_available(self):
        caps=gpu_capabilities()
        if not caps['available']: self.skipTest('optional GPU runtime/device unavailable')
        device=caps['devices'][0]['index']
        result=gpu_matmul([[1,2],[3,4]],[[2,0],[0,2]],backend='gpu',device=device)
        self.assertEqual(result['backend'],'torch_gpu')
        self.assertEqual(result['values'],[[2,4],[6,8]])
        bench=gpu_benchmark(32,2,device=device)
        self.assertEqual(bench['verification'],'all_cells_closed_form')
        self.assertGreater(bench['nominal_gflops'],0)
        self.assertEqual(len(bench['seconds']),2)
