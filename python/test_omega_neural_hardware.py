import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock
from omega_control import create_server
from omega_cpu_policy import AdmissionPaused
from omega_neural_hardware import limits,preview_adaptive,run_adaptive,adaptive_guard
from test_omega_prometheus_extreme import example

def state(profile='workstation',free=8*1024**3,cores=8):
    return dict(profile=profile,hardware=dict(available_bytes=free,effective_cpus=cores,total_bytes=16*1024**3),
                limits=dict(workers=1),energy=dict(batch_plan_limit=16),reasons=[])

def preview(s,st,**kw):
    return preview_adaptive(s,st,target_parameters=10**9,weight_bits=16,**kw)

class AdaptiveTests(unittest.TestCase):
    def test_conservative_unknown_and_pressure(self):
        self.assertEqual(limits(state(free=None))['batch_cap'],1)
        self.assertEqual(limits(state(free=100*1024**2))['work_cap'],0)
        s=state();s['energy']['pause_long_work']=True
        self.assertIsNone(preview(example(),s)['proposal'])
    def test_scale_separate_and_no_implicit_gpu_probe(self):
        probe=Mock()
        r=preview(example(),state(),gpu_probe=probe)
        probe.assert_not_called()
        self.assertEqual(r['scale_estimate']['weights_only_bytes'],2*10**9)
        self.assertEqual(r['target_route'],'remote_or_external_backend_required')
        self.assertFalse(r['executed'])
        self.assertEqual(r['proposal']['parameters'],22)
        self.assertIsNone(preview(example(),state(free=None))['scale_estimate']['available_bytes'])
    def test_gpu_is_explicit_and_not_training(self):
        probe=Mock(return_value=dict(available=True,devices=[]))
        r=preview(example(),state(),probe_gpu=True,gpu_probe=probe)
        probe.assert_called_once()
        self.assertFalse(r['gpu']['training_backend_supported'])
        self.assertEqual(r['proposal']['device'],'cpu')
    def test_adapts_epochs_and_batch_preserving_data(self):
        s=example();s.update(widths=[2,16,16,16,2],epochs=100,batch_size=16)
        p=preview(s,state('eco'))['proposal'];q=p['specification']
        self.assertLess(q['epochs'],100)
        self.assertEqual(q['batch_size'],1)
        self.assertEqual(q['widths'],s['widths'])
        self.assertEqual(q['train'],s['train'])
        self.assertLessEqual(p['work_units'],50000)
    def test_invalid_spec_and_limits(self):
        s=example();s['epochs']=True
        with self.assertRaises(ValueError):preview(s,state())
        s=example();s['validation'][0]['features']=s['train'][0]['features']
        with self.assertRaises(ValueError):preview(s,state())
    def test_recheck_never_changes_schedule(self):
        s=example();s['batch_size']=4
        p=preview(s,state())['proposal']
        with self.assertRaises(AdmissionPaused):adaptive_guard(state('eco'),p)
        self.assertEqual(p['specification']['batch_size'],4)
    def test_real_adaptive_run_and_consent(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            tuner=Mock();tuner.snapshot.return_value=state('eco')
            p=preview(example(),state('eco'))['proposal'];s=p['specification'];h=p['training_sha256']
            with self.assertRaises(ValueError):run_adaptive(server.neural,tuner,s,h,False)
            with self.assertRaises(ValueError):run_adaptive(server.neural,tuner,s,'wrong',True)
            r=run_adaptive(server.neural,tuner,s,h,True)
            self.assertTrue(r['saved'])
            self.assertFalse(r['schedule_changed_during_training'])
            self.assertEqual(r['report']['epochs_completed'],s['epochs'])
    def test_resource_downgrade_before_run(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            p=preview(example(),state())['proposal']
            tuner=Mock();tuner.snapshot.return_value=state('eco')
            with self.assertRaises(AdmissionPaused):run_adaptive(server.neural,tuner,p['specification'],p['training_sha256'],True)
            self.assertEqual(server.neural.history()['records'],[])
