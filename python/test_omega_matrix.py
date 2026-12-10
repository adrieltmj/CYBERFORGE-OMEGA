import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
from omega_matrix import matrix_product
from omega_workbench import run_plan, verify_report


class MatrixTests(unittest.TestCase):
    def test_rectangular(self):
        self.assertEqual(matrix_product([[1,2,3],[4,5,6]],[[7,8],[9,10],[11,12]]),{'backend':'python','values':[[58.,64.],[139.,154.]]})

    def test_cancellation(self):
        self.assertEqual(matrix_product([[1e6,1e-10,-1e6]],[[1],[1],[1]])['values'],[[1e-10]])

    def test_invalid(self):
        for a,b in (([],[[1]]),([[1],[2,3]],[[1]]),([[True]],[[1]]),([[float('nan')]],[[1]]),([[1,2]],[[1]]),([[0]*16]*16,[[0]]*16)):
            with self.assertRaises(ValueError): matrix_product(a,b)
        with self.assertRaises(ValueError): matrix_product([[1]],[[1]],'gpu')

    def test_unavailable(self):
        with patch('omega_matrix.native_path',return_value=Path('/nonexistent/omega')):
            self.assertEqual(matrix_product([[2]],[[3]],'auto')['backend'],'python')
            with self.assertRaises(ValueError): matrix_product([[2]],[[3]],'rust')

    def test_native_routing(self):
        fake=Mock(); fake.is_file.return_value=True
        bridge=types.SimpleNamespace(matmul=Mock(return_value=[[6.]]))
        with patch('omega_matrix.native_path',return_value=fake),patch('omega_matrix.os.access',return_value=True),patch.dict(sys.modules,{'omega_bridge':bridge}):
            self.assertEqual(matrix_product([[2]],[[3]],'rust'),{'backend':'rust','values':[[6.]]})
            bridge.matmul.assert_called_once_with([[2.]],[[3.]],executable=fake)

    def test_native_mismatch(self):
        fake=Mock(); fake.is_file.return_value=True
        bridge=types.SimpleNamespace(matmul=Mock(return_value=[[7.]]))
        with patch('omega_matrix.native_path',return_value=fake),patch('omega_matrix.os.access',return_value=True),patch.dict(sys.modules,{'omega_bridge':bridge}):
            with self.assertRaisesRegex(ValueError,'verification failed'): matrix_product([[2]],[[3]],'auto')
            bridge.matmul.side_effect=OSError('failed')
            with self.assertRaisesRegex(ValueError,'computation failed'): matrix_product([[2]],[[3]],'auto')

    def test_plan(self):
        p=[{'id':'m','operation':'matrix_product','parameters':{'left':[[2]],'right':[[3]]}}]
        r=run_plan(p)
        self.assertTrue(verify_report(r)); self.assertEqual(r['report']['results'][0]['result']['values'],[[6.]])
