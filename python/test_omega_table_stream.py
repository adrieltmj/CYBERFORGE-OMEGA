import copy
import unittest
from omega_table_stream import stream_window_update, _seal
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


class StreamTests(unittest.TestCase):
    def test_window_boundaries_and_nulls(self):
        r = stream_window_update([[0,0,2],[1,999,None],[2,1000,4],[3,5000,-2]],finish=True)
        a,b,c = r['closed_windows']
        self.assertEqual([w['start_ms'] for w in (a,b,c)],[0,1000,5000])
        self.assertEqual(a['null_count'],1)
        self.assertEqual(a['mean'],2)
        self.assertEqual(b['sum'],4)
        self.assertEqual(c['sum'],-2)
        self.assertEqual(r['checkpoint']['closed_events'],4)

    def test_batch_equivalence_and_resume(self):
        events = [[0,0,1],[1,100,2],[2,1000,None],[3,1000,6],[4,2000,8]]
        whole = stream_window_update(events,finish=True)
        a = stream_window_update(events[:2])
        b = stream_window_update(events[2:4],checkpoint=a['checkpoint'])
        c = stream_window_update(events[4:],checkpoint=b['checkpoint'],finish=True)
        self.assertEqual(whole['closed_windows'],a['closed_windows']+b['closed_windows']+c['closed_windows'])
        self.assertEqual(whole['checkpoint'],c['checkpoint'])
        self.assertEqual(b['previous_checkpoint_sha256'],a['checkpoint']['sha256'])

    def test_finish_and_empty_stream(self):
        r = stream_window_update([[0,1,None]])
        a = stream_window_update([],checkpoint=r['checkpoint'],finish=True)
        self.assertIsNone(a['closed_windows'][0]['mean'])
        self.assertEqual(a['closed_windows'][0]['sum'],0)
        self.assertEqual(stream_window_update([],finish=True)['closed_windows'],[])
        with self.assertRaises(ValueError):
            stream_window_update([[1,2,3]],checkpoint=a['checkpoint'])

    def test_sequence_timestamp_and_settings(self):
        r = stream_window_update([[0,100,1]])
        state = r['checkpoint']
        for events in ([[0,101,2]],[[2,101,2]],[[1,99,2]],[[1,101,True]],[[1,101,10**9+1]]):
            with self.assertRaises(ValueError):
                stream_window_update(events,checkpoint=state)
        with self.assertRaises(ValueError):
            stream_window_update([[1,101,2]],window_ms=2000,checkpoint=state)

    def test_checkpoint_tampering_and_detachment(self):
        r = stream_window_update([[0,0,1]])
        state = r['checkpoint']
        original = copy.deepcopy(state)
        stream_window_update([[1,1,2]],checkpoint=state)
        self.assertEqual(state,original)
        broken = copy.deepcopy(state)
        broken['open_window']['sum'] = 5
        with self.assertRaises(ValueError):
            stream_window_update([[1,1,2]],checkpoint=broken)
        body = {k:v for k,v in broken.items() if k!='sha256'}
        with self.assertRaises(ValueError):
            stream_window_update([[1,1,2]],checkpoint=_seal(body))

    def test_budget(self):
        with self.assertRaises(ValueError):
            stream_window_update([[i,i,1] for i in range(129)])
        with self.assertRaises(ValueError):
            stream_window_update([[0,0,1]],window_ms=True)

    def test_catalogue(self):
        e = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                 if o['name']=='stream_window_update')
        r = run_plan([e])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
