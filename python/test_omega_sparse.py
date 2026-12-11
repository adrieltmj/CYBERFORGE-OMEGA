import unittest
from omega_sparse import sparse_matvec,sparse_cg
from omega_high_compute import _verify_projected
from omega_workbench import run_plan,verify_report


def laplace(n):
    ptr=[0]; col=[]; values=[]
    for i in range(n):
        if i:
            col.append(i-1);values.append(-1.)
        col.append(i);values.append(4.)
        if i+1<n:
            col.append(i+1);values.append(-1.)
        ptr.append(len(col))
    return ptr,col,values


class SparseTests(unittest.TestCase):
    def test_empty_rows(self):
        r=sparse_matvec([0,0,2,2],[0,2],[2,3],[1,0,4])
        self.assertEqual(r['values'],[0,14,0])
        self.assertEqual(r['nnz'],2)
        self.assertEqual(sparse_matvec([0,0],[],[],[1])['values'],[0])

    def test_large_sparse_system(self):
        n=2048
        ptr,col,values=laplace(n)
        b=[3.]+[2.]*(n-2)+[3.]
        r=sparse_cg(ptr,col,values,b,max_iterations=48)
        self.assertTrue(r['converged'])
        self.assertLess(r['relative_residual'],1e-8)
        self.assertLess(max(abs(x-1) for x in r['solution']),1e-6)
        actual=sparse_matvec(ptr,col,values,r['solution'])
        self.assertLess(max(abs(x-y) for x,y in zip(actual['values'],b)),1e-6)

    def test_invalid_csr(self):
        for ptr,col,val in [([1,2],[0,1],[1,1]),([0,2],[1,0],[1,1]),([0,2],[0,0],[1,1]),([0,3],[0],[1]),([0,1],[2],[1]),([0,1],[True],[1])]:
            with self.assertRaises(ValueError): sparse_matvec(ptr,col,val,[1,2])
        with self.assertRaises(ValueError): sparse_cg([0,2,3],[0,1,1],[4,-1,4],[1,1])
        with self.assertRaises(ValueError): sparse_cg([0,2,4],[0,1,0,1],[1,-1,-1,1],[1,1])
        ptr,col,val=laplace(2048)
        with self.assertRaises(ValueError): sparse_cg(ptr,col,val,[1]*2048,max_iterations=256)

    def test_nonconvergence_and_zero_rhs(self):
        ptr,col,val=laplace(8)
        r=sparse_cg(ptr,col,val,[1,2,3,4,5,6,7,8],max_iterations=1,tolerance=1e-12)
        self.assertFalse(r['converged'])
        self.assertEqual(r['reason'],'iteration_limit')
        zero=sparse_cg(ptr,col,val,[0]*8)
        self.assertTrue(zero['converged'])
        self.assertEqual(zero['iterations'],0)

    def test_projected_screen(self):
        a=[[1.,2.],[3.,4.]];b=[[5.,6.],[7.,8.]]
        _verify_projected(a,b,[19.,22.,43.,50.])
        with self.assertRaises(ValueError): _verify_projected(a,b,[19.,22.,43.,51.])

    def test_plan_registration(self):
        p=[dict(id='s',operation='sparse_cg',parameters=dict(row_ptr=[0,2,4],indices=[0,1,0,1],values=[4,-1,-1,4],rhs=[3,3]))]
        r=run_plan(p)
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
        self.assertTrue(r['report']['results'][0]['result']['converged'])
