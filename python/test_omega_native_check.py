import math
import unittest
from types import SimpleNamespace
from omega_native_check import check_native, METHODS


def reference(a,b):
    return [[math.fsum(x*y for x,y in zip(row,col)) for col in zip(*b)] for row in a]


class NativeCheckTests(unittest.TestCase):
    def test_missing(self):
        r=check_native(None,1)
        self.assertFalse(r['all_native_verified'])
        self.assertEqual([c['status'] for c in r['results']],['unavailable']*3)

    def test_all_reference(self):
        r=check_native(SimpleNamespace(**dict.fromkeys(METHODS,reference)),1)
        self.assertTrue(r['all_native_verified'])
        self.assertFalse(r['simd_instruction_verified'])
        self.assertEqual(sum(len(c['cases']) for c in r['results']),12)

    def test_partial(self):
        r=check_native(SimpleNamespace(matmul=reference),1)
        self.assertEqual([c['status'] for c in r['results']],['verified','unavailable','unavailable'])
        self.assertFalse(r['all_native_verified'])

    def test_bad_outputs(self):
        for output in (None,[[True]],[[float('nan')]],[[42]]):
            r=check_native(SimpleNamespace(matmul=lambda a,b:output),1)
            self.assertEqual(r['results'][0]['status'],'failed')

    def test_mutation(self):
        def mutate(a,b):
            result=reference(a,b)
            a[0][0]=999
            return result
        r=check_native(SimpleNamespace(matmul=mutate),1)
        self.assertEqual(r['results'][0]['status'],'failed')

    def test_invalid_repeats(self):
        for n in (0,6,True,1.5):
            with self.assertRaises(ValueError): check_native(None,n)

    def test_warmup_error_in_report(self):
        calls = 0
        def perturbed(a,b):
            nonlocal calls
            calls += 1
            value = reference(a,b)
            if calls == 1:
                value[0][0] += 5e-11
            return value
        r = check_native(SimpleNamespace(matmul=perturbed),1)
        self.assertEqual(r['results'][0]['status'],'verified')
        self.assertAlmostEqual(r['results'][0]['cases'][0]['max_abs_error'],5e-11,delta=1e-15)
