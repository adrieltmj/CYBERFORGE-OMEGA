import math
import tempfile
import unittest
from pathlib import Path
from omega_hypercore_bench import benchmark

class BenchTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.binary=Path(t.name)/'fixture';self.binary.write_bytes(b'fixture')
    def runner(self,a,b,executable):
        self.assertEqual(executable,self.binary)
        return [[math.fsum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]
    def test_report(self):
        ticks=iter([0,.01,1,1.02,2,2.03])
        r=benchmark(self.binary,3,3,runner=self.runner,clock=lambda:next(ticks))
        self.assertTrue(r['all_results_verified'])
        self.assertAlmostEqual(r['median_wall_ms'],20)
        self.assertFalse(r['speedup_claimed'])
    def test_budget(self):
        for size,repeats in ((12,3),(0,3),(4,2),(4,16),(True,3)):
            with self.assertRaises(ValueError):benchmark(self.binary,size,repeats,runner=self.runner)
    def test_bad_numerical_result(self):
        with self.assertRaises(ValueError):benchmark(self.binary,1,3,runner=lambda *a,**k:[[999.]])
    def test_bad_shape(self):
        with self.assertRaises(ValueError):benchmark(self.binary,3,3,runner=lambda *a,**k:[])
