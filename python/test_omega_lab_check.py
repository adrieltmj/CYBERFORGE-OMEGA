import unittest
from omega_lab_check import check_examples


def catalogue(names=('a','b'), count=2):
    return {'operation_count':count, 'modules':[{'id':'CORE','operations':[
        {'name':name,'example':{'id':'example','operation':name,'parameters':{}}} for name in names]}]}


def good(plan):
    return {'report':{'results':[{'status':'ok'}]},'sha256':'a'*64}


class LabCheckTests(unittest.TestCase):
    def test_success(self):
        r = check_examples(catalogue(),good,lambda r:True)
        self.assertEqual((r['executed'],r['verified'],r['failed']),(2,2,0))
        self.assertTrue(r['passed'])

    def test_failed_hash(self):
        self.assertFalse(check_examples(catalogue(),good,lambda r:False)['passed'])

    def test_failed_operation_continues(self):
        def run(plan):
            if plan[0]['operation'] == 'a':
                raise ValueError('failure')
            return good(plan)
        r = check_examples(catalogue(),run,lambda r:True)
        self.assertEqual([c['status'] for c in r['cases']],['failed','verified'])
        self.assertFalse(r['passed'])

    def test_coverage(self):
        for c in (catalogue(('a','a')),catalogue(('a',)),catalogue((),0)):
            self.assertFalse(check_examples(c,good,lambda r:True)['passed'])

    def test_error_report(self):
        def bad(plan):
            return {'report':{'results':[{'status':'error'}]},'sha256':'a'*64}
        self.assertEqual(check_examples(catalogue(),bad,lambda r:True)['failed'],2)
