import json
import unittest
from prometheus_resume import linear_fit, _digest
from omega_workbench import run_plan, verify_report

X=[[-2],[-1],[0],[1],[2]]
Y=[-3,-1,1,3,5]


class ResumeTests(unittest.TestCase):
    def test_fit(self):
        r=linear_fit(X,Y,epochs=200)
        self.assertLess(r['training_mse_after'],1e-6)
        self.assertAlmostEqual(r['weights'][0],2,places=3)
        self.assertAlmostEqual(r['bias'],1,places=3)

    def test_resume_exact(self):
        a=linear_fit(X,Y,epochs=100)
        cp=json.loads(json.dumps(a['checkpoint']))
        b=linear_fit(X,Y,epochs=100,checkpoint=cp)
        c=linear_fit(X,Y,epochs=200)
        self.assertEqual(b['checkpoint'],c['checkpoint'])
        self.assertEqual(b['training_mse_after'],c['training_mse_after'])
        self.assertEqual(cp,a['checkpoint'])

    def test_tamper(self):
        cp=linear_fit(X,Y,epochs=1)['checkpoint']; cp['parameters'][0]+=1
        with self.assertRaises(ValueError): linear_fit(X,Y,checkpoint=cp)

    def test_config(self):
        cp=linear_fit(X,Y,epochs=1)['checkpoint']
        with self.assertRaises(ValueError): linear_fit(X,Y,rate=.1,checkpoint=cp)
        with self.assertRaises(ValueError): linear_fit(X,[0]*5,checkpoint=cp)

    def test_negative_moment(self):
        cp=linear_fit(X,Y,epochs=1)['checkpoint']; cp['v'][0]=-1
        cp['sha256']=_digest({k:v for k,v in cp.items() if k!='sha256'})
        with self.assertRaises(ValueError): linear_fit(X,Y,checkpoint=cp)

    def test_invalid(self):
        for rows,targets in (([],[]),([[1],[2,3]],[0,1]),([[float('nan')]],[1]),([[True]],[1]),([[11]],[1])):
            with self.assertRaises(ValueError): linear_fit(rows,targets)
        with self.assertRaises(ValueError): linear_fit(X,Y,epochs=201)

    def test_workbench(self):
        r=run_plan([{'id':'learn','operation':'linear_fit','parameters':{'rows':X,'targets':Y,'epochs':10}}])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['result']['checkpoint']['steps'],10)
