import copy
import unittest
from omega_table import table_create, restore_table
from omega_table_pipeline import table_pipeline, table_join
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


def fixture(rows, label='value'):
    return table_create([{'name':'id','type':'integer','nullable':True},
                         {'name':label,'type':'text','nullable':True}],rows)['table']


class TablePipelineTests(unittest.TestCase):
    def test_pipeline_and_trace(self):
        a = fixture([[2,None],[1,'a'],[1,'b'],[None,'c']])
        original = copy.deepcopy(a)
        steps = [{'op':'filter','column':'id','comparison':'ne','value':None},
                 {'op':'fill_null','column':'value','value':'missing'},
                 {'op':'deduplicate','columns':['id']},
                 {'op':'sort','column':'id','descending':False},
                 {'op':'rename','column':'value','name':'label'},
                 {'op':'select','columns':['label','id']}]
        r = table_pipeline(a,steps)
        self.assertEqual(restore_table(r['table'])['rows'],[['a',1],['missing',2]])
        self.assertEqual(r['trace'][0]['input_sha256'],a['sha256'])
        for x,y in zip(r['trace'],r['trace'][1:]):
            self.assertEqual(x['output_sha256'],y['input_sha256'])
        self.assertEqual(r['trace'][-1]['output_sha256'],r['table']['sha256'])
        self.assertEqual(a,original)
        self.assertEqual(r,table_pipeline(a,steps))

    def test_null_filter_and_sort(self):
        a = fixture([[None,'a'],[1,'b'],[2,'c'],[2,'d']])
        r = table_pipeline(a,[{'op':'sort','column':'id','descending':True}])
        self.assertEqual(r['table']['rows'],[[2,'c'],[2,'d'],[1,'b'],[None,'a']])
        r = table_pipeline(a,[{'op':'filter','column':'id','comparison':'ne','value':1}])
        self.assertEqual(r['table']['rows'],[[2,'c'],[2,'d']])

    def test_join_many_and_null(self):
        a = fixture([[1,'a'],[2,'b'],[None,'c']])
        b = fixture([[1,'x'],[1,'y'],[None,'z']])
        inner = table_join(a,b,['id'],['id'])
        self.assertEqual(inner['table']['rows'],[[1,'a','x'],[1,'a','y']])
        outer = table_join(a,b,['id'],['id'],how='left')
        self.assertEqual(outer['table']['rows'],[[1,'a','x'],[1,'a','y'],[2,'b',None],[None,'c',None]])
        self.assertEqual(outer['matched_pairs'],2)
        self.assertEqual(outer['unmatched_right_rows'],1)
        self.assertTrue(outer['table']['columns'][2]['nullable'])

    def test_join_output_budget_and_collision(self):
        a = fixture([[1,'a']]*12)
        with self.assertRaisesRegex(ValueError,'row budget'):
            table_join(a,a,['id'],['id'])
        a = fixture([[1,'a']],label='right_value')
        with self.assertRaises(ValueError):
            table_join(a,fixture([[1,'b']]),['id'],['id'])

    def test_reject_invalid_steps(self):
        a = fixture([[1,'a']])
        for step in ({'op':'python','code':'x'}, {'op':'select','columns':['id','id']},
                     {'op':'rename','column':'id','name':'value'},
                     {'op':'filter','column':'id','comparison':'eq','value':True},
                     {'op':'fill_null','column':'id','value':None}):
            with self.assertRaises(ValueError):
                table_pipeline(a,[step])
        with self.assertRaises(ValueError):
            table_join(a,a,['id'],['value'])
        broken = copy.deepcopy(a)
        broken['rows'][0][0]=2
        with self.assertRaises(ValueError):
            table_pipeline(broken,[{'op':'select','columns':['id']}])

    def test_catalogue(self):
        names = {'table_pipeline','table_join'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations'] if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for example in examples:
            r = run_plan([example])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')
