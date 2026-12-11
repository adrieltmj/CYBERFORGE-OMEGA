import math
import unittest
from omega_events import EventJournal
from omega_workbench import run_plan, verify_report
from prometheus_deep import DenseNetwork


PARAMS=dict(widths=[2,3,2],train_rows=[[-2,0],[-1,0],[1,0],[2,0]],
    train_labels=[0,0,1,1],test_rows=[[-1.5,0],[1.5,0]],test_labels=[0,1],
    epochs=12,seed=9)


class LiveTrainingTests(unittest.TestCase):
    def test_dense_report_identical(self):
        plan=[dict(id='private-model',operation='dense_evaluate',parameters=PARAMS)]
        journal=EventJournal()
        report=run_plan(plan,events=journal)
        self.assertTrue(verify_report(report))
        self.assertEqual(report,run_plan(plan))
        self.assertEqual(report['report']['results'][0]['status'],'ok')
        samples=journal.snapshot()['training']
        self.assertEqual([s['epoch'] for s in samples],list(range(1,13)))
        self.assertTrue(all(s['total']==12 and s['index']==1 and math.isfinite(s['loss']) and s['loss']>=0 for s in samples))
        self.assertNotIn('private-model',str(samples))

    def test_progress_does_not_change_weights(self):
        m=DenseNetwork([2,3,2],seed=9)
        samples=[]
        rows=PARAMS['train_rows']; labels=PARAMS['train_labels']
        a=m.train(rows,labels,epochs=3,seed=9)
        b=m.train(rows,labels,epochs=3,seed=9,progress=lambda *v:samples.append(v))
        self.assertEqual(a.parameters,b.parameters)
        self.assertEqual([s[:2] for s in samples],[(1,3),(2,3),(3,3)])

    def test_training_retention_and_validation(self):
        j=EventJournal()
        for i in range(1,151):
            j.training_epoch(1,1,i,150,.5)
        snap=j.snapshot()
        self.assertEqual(len(snap['training']),128)
        self.assertEqual(snap['training_dropped'],22)
        self.assertEqual(snap['events'],[])
        snap['training'][0]['loss']=9
        self.assertEqual(j.snapshot()['training'][0]['loss'],.5)
        with self.assertRaises(ValueError):
            j.training_epoch(1,1,1,2,float('nan'))
