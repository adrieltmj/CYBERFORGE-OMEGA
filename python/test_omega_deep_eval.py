import unittest
from omega_deep_eval import dense_evaluate
from omega_workbench import run_plan, verify_report

X=[[-2,0],[-1,0],[0,1],[0,2],[1,0],[2,0]]
Y=[0,0,1,1,2,2]
TX=[[-1.5,0],[0,1.5],[1.5,0]]
TY=[0,1,2]


class DeepEvalTests(unittest.TestCase):
    def test_training(self):
        r=dense_evaluate([2,4,4,3],X,Y,TX,TY)
        self.assertEqual(r['parameter_count'],47)
        self.assertEqual(r['test']['predictions'],TY)
        self.assertEqual(r['test']['accuracy'],1)
        self.assertLess(r['training_after']['cross_entropy'],r['training_before']['cross_entropy'])

    def test_deterministic(self):
        args=([2,3,3],X,Y,TX,TY)
        self.assertEqual(dense_evaluate(*args,epochs=5),dense_evaluate(*args,epochs=5))

    def test_overlap(self):
        with self.assertRaises(ValueError): dense_evaluate([2,4,3],X,Y,[X[0]],[0])

    def test_invalid(self):
        for widths,labels in (([2,3],TY),([2,4,3],[0,1,3])):
            with self.assertRaises(ValueError): dense_evaluate(widths,X,Y,TX,labels)
        with self.assertRaises(ValueError): dense_evaluate([2,16,16,16,3],X,Y,TX,TY,epochs=150)

    def test_plan(self):
        p=[dict(id='dense',operation='dense_evaluate',parameters=dict(widths=[2,4,4,3],train_rows=X,train_labels=Y,test_rows=TX,test_labels=TY,epochs=10))]
        r=run_plan(p); self.assertTrue(verify_report(r)); self.assertEqual(r['report']['results'][0]['status'],'ok')
