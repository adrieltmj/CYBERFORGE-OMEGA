import unittest
from omega_atlas_resources import atlas_resource_plan
from omega_catalog import catalog
from omega_workbench import run_plan,verify_report
from test_omega_atlas_scheduler import worker


def cpu():
    return {'id':'a','operation':'dot','parameters':{'left':[1,2],'right':[3,4]}}


def gpu(backend='cuda'):
    return {'id':'b','operation':'heat_batch_backend','parameters':{
        'initial_grids':[[[0,0,0],[0,1,0],[0,0,0]]],
        'backend':backend,'payload_limit':1024}}


def hardware(key='w',**overrides):
    return dict({'id':key,'free_cpu_threads':4,'free_host_bytes':8192,
                 'backends':['python_cpu','cuda'],'gpus':[
                     {'index':0,'free_bytes':4096,'float64':True},
                     {'index':1,'free_bytes':2048,'float64':True}]},**overrides)


def requirements():
    return {'a':{'cpu_threads':2,'host_bytes':4096,'device_bytes':0},
            'b':{'cpu_threads':1,'host_bytes':2048,'device_bytes':1024}}


class ResourcePlanTests(unittest.TestCase):
    def test_mixed_cpu_gpu(self):
        r=atlas_resource_plan([cpu(),gpu()],[worker('w',['dot','heat_batch_backend'])],
                              [hardware()],requirements())
        self.assertEqual(r['eligible_worker_ids'],['w'])
        self.assertEqual(r['minimum_cpu_threads'],2)
        self.assertEqual(r['minimum_host_bytes'],4096)
        self.assertEqual(r['minimum_device_bytes'],1024)
        self.assertEqual(r['workers'][0]['recommended_gpu_index'],1)
        self.assertFalse(r['device_selection_applied'])

    def test_rejection_reasons(self):
        r=atlas_resource_plan([cpu(),gpu()],[worker('w',['dot'])],
                  [hardware(free_cpu_threads=0,free_host_bytes=1,backends=['python_cpu'],
                   gpus=[{'index':0,'free_bytes':9999,'float64':False}])],requirements())
        self.assertEqual(r['eligible_worker_ids'],[])
        self.assertEqual(r['workers'][0]['reasons'],['unsupported_operations',
                    'backend_unavailable','insufficient_cpu_threads','insufficient_host_memory',
                    'no_compatible_fp64_gpu'])

    def test_no_combined_gpu_memory(self):
        hw=hardware(gpus=[{'index':0,'free_bytes':700,'float64':True},
                          {'index':1,'free_bytes':700,'float64':True}])
        r=atlas_resource_plan([cpu(),gpu()],[worker('w',['dot','heat_batch_backend'])],
                             [hw],requirements())
        self.assertEqual(r['workers'][0]['reasons'],['no_compatible_fp64_gpu'])

    def test_invalid_requirements_and_scope(self):
        w=[worker('w',['dot','heat_batch_backend'])]
        req=requirements()
        req['b']['device_bytes']=512
        with self.assertRaises(ValueError):
            atlas_resource_plan([cpu(),gpu()],w,[hardware()],req)
        with self.assertRaises(ValueError):
            atlas_resource_plan([cpu(),gpu('python_cpu')],w,[hardware()],requirements())
        with self.assertRaises(ValueError):
            atlas_resource_plan([cpu(),gpu('unknown')],w,[hardware()],requirements())
        with self.assertRaises(ValueError):
            atlas_resource_plan([cpu()],w,[hardware()],{})
        with self.assertRaises(ValueError):
            atlas_resource_plan([{'id':'a','operation':'table_create','parameters':{'columns':[],'rows':[]}}],
                                 [],[],{'a':requirements()['a']})

    def test_deterministic_and_empty_workers(self):
        p=[cpu()]
        req={'a':requirements()['a']}
        w=[worker('w',['dot']),worker('z',['dot'])]
        hw=[hardware(),hardware('z')]
        a=atlas_resource_plan(p,w,hw,req)
        self.assertEqual(a,atlas_resource_plan(p,w[::-1],hw[::-1],req))
        self.assertEqual(atlas_resource_plan(p,[],[],req)['eligible_worker_ids'],[])
        self.assertIsNone(a['workers'][0]['recommended_gpu_index'])

    def test_catalogue(self):
        e=next(o['example'] for m in catalog()['modules'] for o in m['operations']
               if o['name']=='atlas_resource_plan')
        r=run_plan([e])
        self.assertTrue(verify_report(r))
        self.assertEqual(r['report']['results'][0]['status'],'ok')
