import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_input_guard import identity,capture_input,verify_input,PreparationPaused,preparation_guard
from omega_cpu_policy import AdmissionPaused
from omega_control import ReportStore
from omega_compute_cache import ComputeCache
from omega_elastic import Campaign
from omega_stream_stats import stream_statistics
from omega_workbench import run_plan

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]

class MemoryResilienceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.tuner=Mock()
        self.tuner.snapshot.return_value=dict(profile='eco',reasons=[],sensors={})
        self.tuner.execute.side_effect=lambda p,**kw:run_plan(p,budget=kw['budget'])
    def test_cache_miss_protected(self):
        cache=ComputeCache(ReportStore(self.root/'cache.db'))
        self.assertEqual(cache.execute(PLAN,self.tuner,budget=128)[1],'miss')
        self.assertTrue(self.tuner.execute.call_args.kwargs['protect_serial'])
    def test_oversized_report_not_cached(self):
        cache=ComputeCache(ReportStore(self.root/'cache.db'))
        with patch('omega_compute_cache.MAX_REPORT_BYTES',1):
            self.assertEqual(cache.execute(PLAN,self.tuner,budget=128),(run_plan(PLAN),'miss'))
            self.assertEqual(cache.status('eco')['entries'],0)
            self.assertEqual(cache.status('eco')['oversized_skips'],1)
    def test_file_identity_and_regular_file(self):
        path=self.root/'data'
        path.write_text('1\n')
        with path.open('rb') as stream:
            before=capture_input(path,stream,identity(path.stat()))
            verify_input(path,stream,before)
            path.write_text('2\n3\n')
            with self.assertRaises(ValueError): verify_input(path,stream,before)
        with self.assertRaises(ValueError): identity(self.root.stat())
    def test_distinct_windows_stat_representations(self):
        from types import SimpleNamespace
        import stat
        path=self.root/'fixture'
        path.write_bytes(b'123')
        actual=path.stat()
        different=SimpleNamespace(st_mode=stat.S_IFREG,st_dev=0,st_ino=0,st_size=3,
                                  st_mtime_ns=actual.st_mtime_ns+100,st_ctime_ns=actual.st_ctime_ns)
        with path.open('rb') as stream:
            with patch('omega_input_guard.os.name','nt'),patch('omega_input_guard.os.fstat',return_value=different):
                state=capture_input(path,stream,identity(actual))
                verify_input(path,stream,state)
                different.st_size=4
                with self.assertRaises(ValueError): verify_input(path,stream,state)
    def test_preparation_budget_and_pressure(self):
        with self.assertRaises(PreparationPaused) as ctx:
            preparation_guard(lambda:10,0,10,lambda:False)
        self.assertEqual(ctx.exception.reason,'invocation_budget')
        with self.assertRaises(PreparationPaused) as ctx:
            preparation_guard(lambda:1,0,10,lambda:True)
        self.assertEqual(ctx.exception.reason,'resource_pressure')
    def test_campaign_pause_resume(self):
        path=self.root/'plans.jsonl'
        path.write_text((json.dumps(PLAN)+'\n')*2)
        job=Campaign(self.root/'campaign.db',self.tuner)
        with patch('omega_elastic._disk_ok',return_value=True):
            self.tuner.execute.side_effect=AdmissionPaused('fixture')
            self.assertEqual(job.run(path)['reason'],'resource_pressure')
            self.assertEqual(job.status()['completed'],0)
            self.tuner.execute.side_effect=lambda p,**kw:run_plan(p,budget=kw['budget'])
            self.assertEqual(job.run(path)['completed'],2)
    def test_stream_budget_no_partial_result(self):
        path=self.root/'values'
        path.write_text('1\n2\n')
        with self.assertRaisesRegex(ValueError,'time budget'):
            stream_statistics(path,self.tuner,max_seconds=1,clock=Mock(side_effect=[0,0,0,2]))
    def test_campaign_preflight_deadline(self):
        path=self.root/'plans.jsonl'
        path.write_text(json.dumps(PLAN)+'\n')
        job=Campaign(self.root/'campaign.db',self.tuner)
        with patch('omega_elastic._disk_ok',return_value=True):
            result=job.run(path,max_seconds=1,clock=Mock(side_effect=[0,2]))
        self.assertEqual(result['reason'],'invocation_budget')
        self.assertEqual(result['processed'],0)
        self.tuner.execute.assert_not_called()
