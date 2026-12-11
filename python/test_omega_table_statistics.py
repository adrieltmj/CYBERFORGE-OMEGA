import unittest
from omega_table import table_create
from omega_table_statistics import table_robust_statistics, table_correlations
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


def table(rows):
    return table_create([{'name':'x','type':'integer','nullable':True},
                         {'name':'y','type':'integer','nullable':True}],rows)['table']


class TableStatisticsTests(unittest.TestCase):
    def test_robust_quantiles_and_flags(self):
        r = table_robust_statistics(table([[1,0],[2,0],[3,0],[4,0],[100,0],[None,0]]),['x'])
        s = r['columns'][0]
        self.assertEqual((s['q1'],s['median'],s['q3'],s['mad']),(2,3,4,1))
        self.assertEqual(s['outlier_indices'],[4])
        self.assertEqual(s['null_count'],1)
        self.assertEqual(s['upper_fence'],7)

    def test_missing_and_constant(self):
        r = table_robust_statistics(table([[None,1],[None,1]]),['x','y'])
        self.assertIsNone(r['columns'][0]['median'])
        self.assertTrue(r['columns'][1]['zero_iqr'])
        self.assertEqual(r['columns'][1]['outlier_indices'],[])

    def test_perfect_correlations(self):
        r = table_correlations(table([[1,6],[2,4],[3,2]]),['x','y'])
        self.assertEqual(r['pearson'],[[1,-1],[-1,1]])
        self.assertEqual(r['spearman'],[[1,-1],[-1,1]])
        self.assertEqual(r['covariance'],[[1,-2],[-2,4]])

    def test_ties_missing_and_constant(self):
        a = table([[1,2],[1,3],[3,4],[None,5]])
        r = table_correlations(a,['x','y'])
        self.assertEqual(r['pair_counts'],[[3,3],[3,4]])
        self.assertAlmostEqual(r['spearman'][0][1],3**.5/2)
        b = table_correlations(a,['x','y'],missing='complete_case')
        self.assertEqual(b['pair_counts'],[[3,3],[3,3]])
        c = table_correlations(table([[1,2],[1,3]]),['x','y'])
        self.assertIsNone(c['pearson'][0][1])
        self.assertEqual(c['covariance'][0][1],0)

    def test_large_integer_offsets(self):
        n = 2**53-1
        r = table_correlations(table([[n-2,1],[n-1,2],[n,3]]),['x','y'])
        self.assertEqual(r['covariance'][0][0],1)
        self.assertEqual(r['pearson'][0][1],1)

    def test_reject_invalid(self):
        a = table([[1,2]])
        for columns in ([],['x','x'],['missing']):
            with self.assertRaises(ValueError):
                table_correlations(a,columns)
        with self.assertRaises(ValueError):
            table_correlations(a,['x'],missing='impute')
        with self.assertRaises(ValueError):
            table_robust_statistics(a,['x'],fence_multiplier=True)
        a['rows'][0][0] = 2
        with self.assertRaises(ValueError):
            table_robust_statistics(a,['x'])

    def test_catalogue(self):
        names = {'table_robust_statistics','table_correlations'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations'] if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')
