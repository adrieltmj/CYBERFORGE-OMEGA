import unittest
from omega_table import table_create
from omega_table_io import typed_table_import, typed_table_export
from omega_catalog import catalog
from omega_workbench import run_plan, verify_report


def fixture():
    columns = [{'name':'id','type':'integer','nullable':False},
               {'name':'value','type':'float','nullable':True},
               {'name':'flag','type':'boolean','nullable':False},
               {'name':'label','type':'text','nullable':True}]
    rows = [[1,1.25,True,r'\N'],[2,None,False,None],
            [3,0,True,''],[4,-2,False,' =1+1'],[5,3,True,'α,";'],
            [6,1,True,r'\path']]
    return table_create(columns,rows)['table']


class TableIOTests(unittest.TestCase):
    def test_roundtrip(self):
        table = fixture()
        for fmt,delimiter in (('json',','),('csv',','),('csv',';')):
            exported = typed_table_export(table,fmt,delimiter)
            result = typed_table_import(exported['text'],fmt,
                                        table['columns'] if fmt=='csv' else None,delimiter)
            self.assertEqual(result['table'],table)
            self.assertEqual(result['source_sha256'],exported['sha256'])

    def test_invalid_csv(self):
        columns = [{'name':'id','type':'integer','nullable':False}]
        for text in ('wrong\n1','id\ntrue','id\n1.2','id\n\\N','id\n1,2','id\n"unterminated'):
            with self.subTest(text=text),self.assertRaises(ValueError):
                typed_table_import(text,'csv',columns)

    def test_json_tampering(self):
        text = typed_table_export(fixture())['text']
        with self.assertRaises(ValueError):
            typed_table_import(text.replace('"schema":1','"schema":1,"schema":1'),'json')
        with self.assertRaises(ValueError):
            typed_table_import(text.replace('1.25','1.26'),'json')

    def test_empty_and_formula_header(self):
        table = table_create([{'name':'id','type':'integer','nullable':False}],[])['table']
        self.assertEqual(typed_table_import(typed_table_export(table,'csv')['text'],
                                          'csv',table['columns'])['table'],table)
        table = table_create([{'name':'=formula','type':'text','nullable':False}],[])['table']
        with self.assertRaises(ValueError):
            typed_table_export(table,'csv')

    def test_source_budget(self):
        with self.assertRaises(ValueError):
            typed_table_import('x'*32769,'json')
        with self.assertRaises(ValueError):
            typed_table_import('{"schema":NaN}','json')

    def test_catalogue(self):
        names = {'typed_table_import','typed_table_export'}
        examples = [o['example'] for m in catalog()['modules'] for o in m['operations'] if o['name'] in names]
        self.assertEqual({e['operation'] for e in examples},names)
        for e in examples:
            r = run_plan([e])
            self.assertTrue(verify_report(r))
            self.assertEqual(r['report']['results'][0]['status'],'ok')
