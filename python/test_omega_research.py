import hashlib
import json
import random
import statistics
import unittest
from omega_research import research_compare


class ResearchTests(unittest.TestCase):
    def test_lower(self):
        r = research_compare([10,20,30], [8,20,32])
        self.assertEqual(r['improvements'], [2,0,-2])
        self.assertEqual((r['wins'],r['ties'],r['losses']), (1,1,1))
        self.assertEqual(r['mean_improvement'],0)
        self.assertEqual(r['improvement_sample_sd'],2)

    def test_higher(self):
        r = research_compare([1,2,3],[3,4,5],False)
        self.assertEqual(r['mean_improvement'],2)
        self.assertEqual(r['wins'],3)

    def test_ties(self):
        r = research_compare([5,5,5,5],[4,6,3,7],True,1)
        self.assertEqual((r['wins'],r['ties'],r['losses']),(1,2,1))

    def test_fingerprint(self):
        a,b = [1,2],[3,4]
        r = research_compare(a,b)
        expected = {'schema':1,'baseline':[1.,2.],'candidate':[3.,4.], 'lower_is_better':True,'tie_tolerance':0.}
        raw = json.dumps(expected,sort_keys=True,separators=(',',':'),allow_nan=False)
        self.assertEqual(r['input_sha256'],hashlib.sha256(raw.encode()).hexdigest())
        self.assertEqual(r,research_compare([1.,2.],[3.,4.]))
        self.assertNotEqual(r['input_sha256'],research_compare(a,b,False)['input_sha256'])
        self.assertNotEqual(r['input_sha256'],research_compare(a,[4,3])['input_sha256'])
        self.assertEqual((a,b),([1,2],[3,4]))

    def test_seeded_reference(self):
        rng = random.Random(78)
        for _ in range(60):
            a,b = [[rng.randint(-100,100) for _ in range(16)] for _ in range(2)]
            r = research_compare(a,b)
            d = [x-y for x,y in zip(a,b)]
            self.assertEqual(r['mean_improvement'],statistics.mean(d))
            self.assertEqual(r['median_improvement'],statistics.median(d))
            self.assertEqual(r['improvement_sample_sd'],statistics.stdev(d))
            self.assertEqual(r['wins']+r['ties']+r['losses'],16)

    def test_limit(self):
        self.assertEqual(research_compare([0]*128,[0]*128)['ties'],128)
        with self.assertRaises(ValueError): research_compare([0]*129,[0]*129)

    def test_invalid(self):
        for args in (([],[]),([1],[1]),([1,2],[1,2,3]),([True,2],[1,2]),([float('nan'),2],[1,2]),([1,2],[1,2],1),([1,2],[1,2],True,-1),([1,2],[1,2],True,float('inf'))):
            with self.assertRaises(ValueError): research_compare(*args)
