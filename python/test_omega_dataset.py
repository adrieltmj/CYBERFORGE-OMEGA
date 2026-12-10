import hashlib
import json
import random
import statistics
import unittest
from omega_dataset import dataset_import


class DatasetTests(unittest.TestCase):
    def test_basic_and_duplicates(self):
        r = dataset_import('temperature,pression\n1,10\n3,30\n1,10\n')
        self.assertEqual(r['rows'],[[1,10],[3,30],[1,10]])
        self.assertEqual((r['row_count'],r['column_count'],r['duplicate_rows']),(3,2,1))
        self.assertAlmostEqual(r['summaries'][0]['mean'],5/3)
        self.assertAlmostEqual(r['summaries'][1]['population_sd'],statistics.pstdev([10,30,10]))

    def test_semicolon_and_quotes(self):
        r = dataset_import('"Température";"mesure; B"\r\n-2.5;1e2\r\n', ';')
        self.assertEqual(r['columns'],['Température','mesure; B'])
        self.assertEqual(r['rows'],[[-2.5,100]])
        self.assertEqual(r['summaries'][0]['population_sd'],0)

    def test_provenance(self):
        a,b = 'x,y\n1,2\n', 'x;y\r\n1.0;2.00\r\n'
        r,s = dataset_import(a),dataset_import(b,';')
        self.assertEqual(r['source_sha256'],hashlib.sha256(a.encode()).hexdigest())
        self.assertNotEqual(r['source_sha256'],s['source_sha256'])
        self.assertEqual(r['dataset_sha256'],s['dataset_sha256'])
        canonical = json.dumps({'columns':['x','y'],'rows':[[1.0,2.0]]},sort_keys=True,separators=(',',':'),ensure_ascii=False)
        self.assertEqual(r['dataset_sha256'],hashlib.sha256(canonical.encode()).hexdigest())

    def test_invalid(self):
        for text in ('','x\n','x,X\n1,2','x,\n1,2','x,y\n1','x\n\n1','x\nNaN','x\ninf','x\n1000001','x\n=2+2','x\n1_000','x\n"1','x\n\x00','x\n\ud800'):
            with self.subTest(text=repr(text)), self.assertRaises(ValueError):
                dataset_import(text)
        with self.assertRaises(ValueError): dataset_import('x\n1','|')

    def test_limits(self):
        text = ','.join('x'+str(i) for i in range(8))+'\n'+('1,2,3,4,5,6,7,8\n'*128)
        self.assertEqual(dataset_import(text)['row_count'],128)
        with self.assertRaises(ValueError): dataset_import(text+'1,2,3,4,5,6,7,8\n')
        with self.assertRaises(ValueError): dataset_import('a'*12289)
        with self.assertRaises(ValueError): dataset_import('a,b,c,d,e,f,g,h,i\n1,2,3,4,5,6,7,8,9')

    def test_seeded_reference(self):
        rng = random.Random(86)
        for _ in range(40):
            rows = [[rng.randint(-100,100) for _ in range(3)] for _ in range(16)]
            text = 'x,y,z\n'+'\n'.join(','.join(map(str,r)) for r in rows)
            result = dataset_import(text)
            for s,c in zip(result['summaries'],zip(*rows)):
                self.assertEqual(s['mean'],statistics.mean(c))
                self.assertEqual(s['population_sd'],statistics.pstdev(c))

    def test_zero_normalization(self):
        self.assertEqual(dataset_import('x\n-0.0')['dataset_sha256'],dataset_import('x\n0')['dataset_sha256'])
