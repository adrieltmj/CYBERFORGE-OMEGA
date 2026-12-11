import copy
import unittest
from omega_table import table_create, table_profile, restore_table
from omega_catalog import catalog
from omega_operations import CREDITS
from omega_workbench import run_plan, verify_report


def schema():
    return [{'name':'id','type':'integer','nullable':False},
            {'name':'temperature','type':'float','nullable':True},
            {'name':'active','type':'boolean','nullable':False},
            {'name':'label','type':'text','nullable':True}]


class TableContractTests(unittest.TestCase):
    def test_create_and_profile(self):
        rows = [[1,10,True,'α'],[2,None,False,None],[1,10,True,'α']]
        r = table_create(schema(),rows)
        p = table_profile(r['table'])
        self.assertEqual(p['duplicate_rows'],1)
        self.assertEqual(p['columns'][1]['null_count'],1)
        self.assertEqual(p['columns'][1]['mean'],10)
        self.assertEqual(p['columns'][2]['true_count'],2)
        self.assertTrue(p['integrity_verified'])
        self.assertFalse(p['authenticity_verified'])
        self.assertEqual(rows[0][1],10)

    def test_normalization_and_order(self):
        a = table_create(schema(),[[1,-0.0,True,'']])['table']
        b = table_create(schema(),[[1,0,True,'']])['table']
        self.assertEqual(a,b)
        self.assertEqual(a['rows'][0][1],0.0)
        c = table_create(schema(),[[1,1,True,''],[2,2,False,None]])['table']
        d = table_create(schema(),list(reversed(c['rows'])))['table']
        self.assertNotEqual(c['sha256'],d['sha256'])

    def test_empty_table(self):
        p = table_profile(table_create(schema(),[])['table'])
        self.assertEqual(p['row_count'],0)
        self.assertIsNone(p['columns'][0]['mean'])

    def test_invalid_and_budget(self):
        for row in ([True,1,True,'x'],[1,float('nan'),True,'x'],
                    [1,1,1,'x'],[1,1,True,'x'*257],
                    [None,1,True,'x'],[1,1,True,'a\x00b']):
            with self.assertRaises(ValueError):
                table_create(schema(),[row])
        duplicate = schema()
        duplicate[1]['name'] = 'ID'
        with self.assertRaises(ValueError):
            table_create(duplicate,[])
        with self.assertRaises(ValueError):
            table_create(schema(),[[1,1,True,'x'*256]]*128)

    def test_tampering_and_detachment(self):
        r = table_create(schema(),[[1,1,True,'x']])['table']
        b = restore_table(r)
        b['rows'][0][0] = 2
        self.assertEqual(r['rows'][0][0],1)
        tampered = copy.deepcopy(r)
        tampered['rows'][0][0] = 2
        with self.assertRaises(ValueError):
            table_profile(tampered)
        tampered = copy.deepcopy(r)
        tampered['rows'][0][1] = 1
        with self.assertRaises(ValueError):
            restore_table(tampered)

    def test_catalogue_and_reports(self):
        names = {'table_create','table_profile'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations']
                    if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for e in examples:
            r = run_plan([e],budget=CREDITS[e['operation']])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')
