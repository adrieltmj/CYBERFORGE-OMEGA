import copy
import unittest
from omega_atlas_contract import atlas_job_manifest
from omega_catalog import catalog
from omega_workbench import run_plan,verify_report


def plan():
    return [{'id':'a','operation':'dot','parameters':{'left':[1,2],'right':[3,4]}},
            {'id':'b','operation':'polynomial','parameters':{'coefficients':[1,2],
                    'x':{'$ref':'a','field':'value'}}}]


def worker(name='node-1',**overrides):
    return dict({'id':name,'protocol_version':1,'operations':['dot','polynomial'],
                 'credit_limit':128,'plan_bytes_limit':16384},**overrides)


class AtlasContractTests(unittest.TestCase):
    def test_manifest_and_dependencies(self):
        p = plan()
        original = copy.deepcopy(p)
        r = atlas_job_manifest(p,[worker()])
        self.assertEqual(r['eligible_worker_ids'],['node-1'])
        self.assertEqual(r['manifest']['credits'],3)
        self.assertEqual(r['manifest']['stages'][1]['dependencies'],['a'])
        self.assertFalse(r['execution_performed'])
        self.assertFalse(r['worker_declarations_verified'])
        self.assertEqual(p,original)
        self.assertEqual(r,atlas_job_manifest(p,[worker()]))

    def test_eligibility_reasons(self):
        r = atlas_job_manifest(plan(),[worker('good'),worker('bad',protocol_version=2,
                      operations=['dot'],credit_limit=1,plan_bytes_limit=1)])
        self.assertEqual(r['eligible_worker_ids'],['good'])
        self.assertEqual(r['workers'][1]['reasons'],
                         ['protocol_mismatch','unsupported_operations','credit_limit','plan_byte_limit'])
        self.assertEqual(r['workers'][1]['missing_operations'],['polynomial'])

    def test_manifest_identity(self):
        p = plan()
        a = atlas_job_manifest(p,[])['manifest']
        b = atlas_job_manifest(p,[worker()])['manifest']
        self.assertEqual(a,b)
        p[0]['parameters']['left'][0] = 2
        self.assertNotEqual(a['sha256'],atlas_job_manifest(p,[])['manifest']['sha256'])

    def test_invalid_contracts(self):
        for w in ([worker(),worker()],[worker(operations=['dot','dot'])],
                  [worker(operations=['atlas_job_manifest'])],[worker(credit_limit=True)],
                  [worker(name='bad/node')],[worker(str(i)) for i in range(9)]):
            with self.assertRaises(ValueError):
                atlas_job_manifest(plan(),w)
        p = plan()
        p[1]['parameters']['x']['$ref'] = 'missing'
        with self.assertRaises(ValueError):
            atlas_job_manifest(p,[])
        p = plan()
        p[0]['parameters']['extra'] = 1
        with self.assertRaises(TypeError):
            atlas_job_manifest(p,[])
        with self.assertRaises(ValueError):
            atlas_job_manifest([{'id':'recursive','operation':'atlas_job_manifest',
                                 'parameters':{'plan':[],'workers':[]}}],[])

    def test_budget(self):
        p = [{'id':str(i),'operation':'ridge_select','parameters':{}} for i in range(5)]
        with self.assertRaises(ValueError):
            atlas_job_manifest(p,[])
        p = [{'id':'a','operation':'describe','parameters':{'values':[1]*9000}}]
        with self.assertRaises(ValueError):
            atlas_job_manifest(p,[])

    def test_catalogue(self):
        example = next(o['example'] for m in catalog()['modules'] for o in m['operations']
                       if o['name']=='atlas_job_manifest')
        r = run_plan([example])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
