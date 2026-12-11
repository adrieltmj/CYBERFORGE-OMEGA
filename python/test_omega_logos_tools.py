import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch
from omega_logos_tools import ToolApprovals,parse_plan,execute_approved,synthesis_prompt,evidence_packet
from omega_workbench import run_plan
from omega_control import ReportStore

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]
TEXT=json.dumps(PLAN)

class ToolApprovalTests(unittest.TestCase):
    def test_strict_json_and_fence(self):
        self.assertEqual(parse_plan(TEXT),PLAN)
        self.assertEqual(parse_plan(chr(96)*3+'json\n'+TEXT+'\n'+chr(96)*3),PLAN)
        for text in ('{"a":1,"a":2}','[NaN]','[1e999]','explanation '+TEXT):
            with self.assertRaises(ValueError):parse_plan(text)
    def test_approval_is_bound_and_single_use(self):
        approvals=ToolApprovals()
        r=approvals.prepare(TEXT,128)
        r['plan'][0]['parameters']['left']=[99]
        with self.assertRaises(ValueError):approvals.consume(r['ticket'],r['plan_sha256'],False,128)
        with self.assertRaises(ValueError):approvals.consume(r['ticket'],'wrong',True,128)
        self.assertEqual(approvals.consume(r['ticket'],r['plan_sha256'],True,128),PLAN)
        with self.assertRaises(ValueError):approvals.consume(r['ticket'],r['plan_sha256'],True,128)
    def test_expiry_and_capacity(self):
        clock=Mock(return_value=0);approvals=ToolApprovals(clock)
        first=approvals.prepare(TEXT,128)
        for _ in range(8):last=approvals.prepare(TEXT,128)
        with self.assertRaises(ValueError):approvals.consume(first['ticket'],first['plan_sha256'],True,128)
        clock.return_value=300
        with self.assertRaises(ValueError):approvals.consume(last['ticket'],last['plan_sha256'],True,128)
    def test_registered_operations_only(self):
        with self.assertRaises(ValueError):
            ToolApprovals().prepare('[{"id":"x","operation":"shell","parameters":{}}]',128)
    def test_real_calculation_and_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            store=ReportStore(Path(tmp)/'db');tuner=Mock()
            tuner.snapshot.return_value=dict(limits=dict(workers=1),reasons=[],energy={})
            tuner.execute.side_effect=lambda plan,**kwargs:run_plan(plan,budget=kwargs['budget'])
            approvals=ToolApprovals();r=approvals.prepare(TEXT,128)
            with self.assertRaises(ValueError):
                execute_approved(approvals,store,tuner,r['ticket'],r['plan_sha256'],False,128)
            tuner.execute.assert_not_called()
            result=execute_approved(approvals,store,tuner,r['ticket'],r['plan_sha256'],True,128)
            self.assertTrue(result['saved'])
            self.assertTrue(result['evidence']['all_operations_checked_and_pass'])
            self.assertEqual(result['evidence']['operations'][0]['recorded_scalars']['dot'],6)
            self.assertEqual(len(store.history('plan')),1)
            self.assertEqual(tuner.execute.call_args.kwargs['mode'],'auto')
            self.assertFalse(synthesis_prompt(store.history('plan')[0])['sent'])
            with self.assertRaises(ValueError):
                execute_approved(approvals,store,tuner,r['ticket'],r['plan_sha256'],True,128)
            self.assertEqual(tuner.execute.call_count,1)
    def test_audit_unavailable_not_false_success(self):
        with patch('omega_logos_tools.audit_report',side_effect=ValueError('unavailable')):
            packet=evidence_packet(run_plan(PLAN))
        self.assertEqual(packet['oracle_status'],'unavailable')
        self.assertFalse(packet['all_operations_checked_and_pass'])
        self.assertEqual(packet['operations'][0]['recorded_scalars']['dot'],6)
