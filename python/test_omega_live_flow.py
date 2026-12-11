import unittest
from omega_events import EventJournal
from omega_workbench import run_plan, verify_report
from test_industrial_integration_0999 import scientific_plan, block, ref


class LiveFlowTests(unittest.TestCase):
    def test_actual_transfers_and_unchanged_result(self):
        journal=EventJournal()
        plan=scientific_plan()
        report=run_plan(plan,events=journal)
        self.assertEqual(report,run_plan(plan))
        self.assertTrue(verify_report(report))
        snapshot=journal.snapshot()
        self.assertEqual(len(snapshot['events']),18)
        flows=snapshot['flows']
        self.assertEqual([(f['source_module'],f['target_module'],f['shape'],f['elements'],f['status']) for f in flows],[
            ('CORE','NEWTON','scalar',1,'ok'),
            ('NEWTON','COSMOS','scalar',1,'ok'),
            ('COSMOS','TITAN','matrix',9,'ok'),
            ('COSMOS','COSMOS','vector',3,'ok')])
        self.assertTrue(all(f['source_index']<f['target_index'] for f in flows))
        self.assertTrue(all(set(f)=={'sequence','run','source_index','source_module','target_index','target_module','shape','status','elements','elapsed_ms'} for f in flows))

    def test_failed_dependency(self):
        journal=EventJournal()
        result=run_plan([block('secret-label','heat_diffusion',initial=[0,1,0],ratio=.9),
            block('dependent','heat_diffusion',initial=ref('secret-label','temperature','vector'))],events=journal)
        self.assertEqual([r['status'] for r in result['report']['results']],['error','error'])
        f=journal.snapshot()['flows'][0]
        self.assertEqual((f['status'],f['elements']),('error',0))
        self.assertNotIn('secret-label',str(journal.snapshot()))

    def test_bounded_and_copied(self):
        journal=EventJournal()
        for _ in range(40):
            run_plan(scientific_plan(),events=journal)
        snapshot=journal.snapshot()
        self.assertEqual(len(snapshot['flows']),128)
        self.assertEqual(snapshot['flow_dropped'],32)
        self.assertEqual(snapshot['flows'][0]['sequence'],33)
        snapshot['flows'][0]['status']='changed'
        self.assertEqual(journal.snapshot()['flows'][0]['status'],'ok')
