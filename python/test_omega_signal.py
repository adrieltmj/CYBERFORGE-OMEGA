import unittest
import math
import os
from omega_bridge import native_path
from omega_signal import signal_spectrum,signal_generate,signal_convolve,fir_lowpass
from omega_workbench import run_plan,verify_report


class SignalTests(unittest.TestCase):
    def test_synthesis_spectrum(self):
        s=signal_generate([4,8],[2,.5],64,64)
        r=signal_spectrum(s['samples'],64)
        self.assertEqual(r['peak_frequency_hz'],4)
        self.assertAlmostEqual(r['amplitude'][4],2,places=12)
        self.assertAlmostEqual(r['amplitude'][8],.5,places=12)

    def test_convolution(self):
        r=signal_convolve([1,2,3],[1,1])
        for x,y in zip(r['values'],[1,3,5,3]): self.assertAlmostEqual(x,y,places=12)
        self.assertEqual(r['count'],4)

    def test_filter_design(self):
        h=fir_lowpass(10,100,31)
        self.assertAlmostEqual(h['dc_gain'],1.,places=12)
        self.assertEqual(h['group_delay_samples'],15)
        for x,y in zip(h['coefficients'],reversed(h['coefficients'])): self.assertAlmostEqual(x,y,places=12)
        self.assertLess(abs(sum(v*(-1)**i for i,v in enumerate(h['coefficients']))),.01)

    def test_limits(self):
        for fn,args in [(signal_spectrum,([1,2,3],8)),(signal_generate,([32],[1],64)),(fir_lowpass,(10,100,32)),(signal_convolve,([0]*1024,[1,1]))]:
            with self.assertRaises(ValueError): fn(*args)

    def test_creation_workflow(self):
        p=[dict(id='create',operation='signal_generate',parameters=dict(frequencies=[4],amplitudes=[1],sample_rate=64,count=64)),
           dict(id='analyze',operation='signal_spectrum',parameters=dict(samples={'$ref':'create','field':'samples','kind':'vector'},sample_rate=64))]
        r=run_plan(p)
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][1]['result']['peak_frequency_hz'],4.)

    @unittest.skipUnless(native_path().is_file() and os.access(native_path(),os.X_OK),'native executable not built')
    def test_native(self):
        samples=signal_generate([4],[1],64,64)['samples']
        r=signal_spectrum(samples,64,backend='rust')
        self.assertEqual(r['backend'],'rust')
        self.assertAlmostEqual(r['peak_amplitude'],1,places=12)
