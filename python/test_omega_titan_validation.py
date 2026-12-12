import unittest
from unittest.mock import Mock,patch
from omega_titan_validation import preview,run
from omega_cpu_policy import AdmissionPaused

SPEC=dict(repeats=1,workers=1,include_rust=False)
def state():
    return dict(profile='workstation',limits=dict(workers=4),hardware=dict(effective_cpus=8,total_bytes=16*1024**3,available_bytes=8*1024**3))
class ValidationTests(unittest.TestCase):
    def setUp(self):
        self.t=Mock();self.t.snapshot.return_value=state()
        p=patch('omega_titan_parallel.cpu_capacity',return_value=dict(effective_cpus=8));p.start();self.addCleanup(p.stop)
        p=patch('omega_titan_validation.capabilities',return_value=dict(rust_executable_present=False));p.start();self.addCleanup(p.stop)
    def prep(self,spec=SPEC):return preview(spec,self.t.snapshot())
    def test_real_serial_suite(self):
        r=run(self.t,SPEC,self.prep()['approval_sha256'],True)
        self.assertEqual(r['executed_cases'],4);self.assertTrue(r['all_executed_verified'])
        self.assertTrue(all(x['max_absolute_error']==0 and x['median_seconds']>0 for x in r['results']))
    def test_unavailable_rust(self):
        s=dict(SPEC,include_rust=True);r=run(self.t,s,self.prep(s)['approval_sha256'],True)
        self.assertFalse(r['all_requested_executed']);self.assertTrue(r['all_executed_verified'])
        self.assertEqual([x['status'] for x in r['results'] if x['route']=='rust'],['unavailable_or_not_admitted'])
    def test_exact_oracle_detects_wrong_math(self):
        def fake(t,s,d,c):
            return dict(full_reference_match=True,values=[[0]*len(s['right'][0]) for _ in s['left']])
        r=run(self.t,SPEC,self.prep()['approval_sha256'],True,parallel=fake)
        self.assertFalse(r['all_executed_verified'])
        self.assertTrue(all(x['scalar_products_per_second'] is None for x in r['results']))
    def test_rejects_truncated_output(self):
        def fake(*a):return dict(full_reference_match=True,values=[[0]])
        with self.assertRaises(ValueError):run(self.t,SPEC,self.prep()['approval_sha256'],True,parallel=fake)
    def test_changed_context_and_consent(self):
        p=self.prep()
        with self.assertRaises(ValueError):run(self.t,SPEC,p['approval_sha256'],False)
        self.t.snapshot.return_value=dict(state(),profile='eco')
        with self.assertRaises(ValueError):run(self.t,SPEC,p['approval_sha256'],True)
    def test_pressure(self):
        p=self.prep();bad=dict(state(),energy=dict(pause_long_work=True))
        self.t.snapshot.side_effect=[state(),bad]
        with self.assertRaises(AdmissionPaused):run(self.t,SPEC,p['approval_sha256'],True)
    def test_invalid_settings(self):
        for s in (dict(SPEC,repeats=True),dict(SPEC,workers=5),dict(SPEC,include_rust=1)):
            with self.assertRaises(ValueError):self.prep(s)
