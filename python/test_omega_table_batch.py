import copy
import unittest
from omega_table import table_create
from omega_table_batch import table_batch_aggregate
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


def part(rows):
    return table_create([{'name':'category','type':'text','nullable':True},
                         {'name':'value','type':'integer','nullable':True}],rows)['table']


class BatchTests(unittest.TestCase):
    def test_grouped_partition_merge(self):
        a = part([['a',1],['b',2],['a',None]])
        b = part([['a',3],[None,4],['b',6]])
        r = table_batch_aggregate([a,b],'value','category')
        self.assertEqual(r['total_rows'],6)
        self.assertEqual([g['group'] for g in r['groups']],['a','b',None])
        x,y,z = r['groups']
        self.assertEqual(x['null_count'],1)
        self.assertEqual(x['mean'],2)
        self.assertEqual(x['population_variance'],1)
        self.assertEqual(y['mean'],4)
        self.assertEqual(y['population_variance'],4)
        self.assertEqual(z['sum'],4)

    def test_integer_precision(self):
        n = 2**53-1
        r = table_batch_aggregate([part([['x',n]]),part([['x',n-1]])],'value')
        g = r['groups'][0]
        self.assertEqual(g['integer_sum_decimal'],str(2*n-1))
        self.assertEqual(g['population_variance'],.25)

    def test_empty_null_and_repeated_partition(self):
        r = table_batch_aggregate([part([])],'value')
        self.assertIsNone(r['groups'][0]['mean'])
        self.assertIsNone(r['groups'][0]['population_variance'])
        a = part([['x',None]])
        r = table_batch_aggregate([a,a],'value','category')
        self.assertEqual(r['repeated_partition_count'],1)
        self.assertEqual(r['groups'][0]['null_count'],2)
        self.assertEqual(r['groups'][0]['sum'],0)

    def test_many_rows_and_manifest(self):
        a = part([['a',1]]*128)
        b = part([['a',2]]*128)
        r = table_batch_aggregate([a,b],'value')
        self.assertEqual(r['total_rows'],256)
        self.assertEqual(r['groups'][0]['mean'],1.5)
        self.assertNotEqual(r['manifest_sha256'],table_batch_aggregate([b,a],'value')['manifest_sha256'])
        self.assertEqual(r,table_batch_aggregate([a,b],'value'))

    def test_invalid_and_budget(self):
        a = part([['x',1]])
        b = table_create([{'name':'value','type':'integer','nullable':True}],[[1]])['table']
        for tables,value,group in (([a,b],'value',None),([a],'category',None),
                                   ([a],'missing',None),([a]*9,'value',None),
                                   ([part([[str(i),i] for i in range(33)])],'value','category')):
            with self.assertRaises(ValueError):
                table_batch_aggregate(tables,value,group)
        big = part([['x'*200,1]]*100)
        with self.assertRaisesRegex(ValueError,'byte budget'):
            table_batch_aggregate([big,big],'value')
        broken = copy.deepcopy(a)
        broken['rows'][0][1] = 2
        with self.assertRaises(ValueError):
            table_batch_aggregate([broken],'value')

    def test_catalogue(self):
        e = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                 if o['name']=='table_batch_aggregate')
        r = run_plan([e])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
