import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from omega_control import ReportStore
from omega_projects import ProjectStore
from omega_extensions import create_recipe,preview_recipe
from omega_project_bundle import export_project,preview_project,import_project
from omega_data_exchange import preview_csv
from omega_integration import integration_contract

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]

class InteroperabilityTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.projects=ProjectStore(ReportStore(Path(tmp.name)/'db'))
    def test_recipe_preview_no_execution(self):
        recipe=create_recipe('dot-example','1.0.0',PLAN)
        with patch('omega_workbench._run_validated_plan') as run:
            result=preview_recipe(recipe)
            run.assert_not_called()
        self.assertEqual(result['plan'],PLAN)
        self.assertFalse(result['executed'])
        bad=copy.deepcopy(recipe);bad['body']['plan'][0]['parameters']['left']=[4]
        with self.assertRaises(ValueError): preview_recipe(bad)
        with self.assertRaises(ValueError): create_recipe('bad','1.0.0',[dict(id='a',operation='unknown',parameters={})])
    def test_project_roundtrip_and_confirmation(self):
        root=self.projects.create(None,'project','Research',None)
        folder=self.projects.create(root['id'],'folder','Physics',None)
        self.projects.create(folder['id'],'experiment','Dot',PLAN)
        bundle=export_project(self.projects,root['id'])
        self.assertEqual(preview_project(bundle)['node_count'],3)
        with self.assertRaises(ValueError): import_project(self.projects,bundle,False)
        result=import_project(self.projects,bundle,True)
        self.assertNotEqual(result['root_id'],root['id'])
        self.assertEqual(export_project(self.projects,result['root_id']),bundle)
        self.assertEqual(len(self.projects.list()),6)
    def test_bundle_tamper_no_write(self):
        root=self.projects.create(None,'project','Research',None)
        bundle=export_project(self.projects,root['id'])
        bundle['body']['nodes'][0]['name']='Changed'
        with self.assertRaises(ValueError): import_project(self.projects,bundle,True)
        self.assertEqual(len(self.projects.list()),1)
    def test_csv_explicit_modes(self):
        r=preview_csv('x;y\n1;2\n3;4',';',True,'numeric')
        self.assertEqual(r['rows'],[[1.,2.],[3.,4.]])
        self.assertEqual(r['columns'],['x','y'])
        self.assertFalse(r['imported'])
        self.assertEqual(preview_csv('001,=1+2')['rows'],[['001','=1+2']])
        for text in ('1,2\n3','NaN','inf',''):
            with self.assertRaises(ValueError): preview_csv(text,mode='numeric')
    def test_contract_is_not_certification(self):
        r=integration_contract(dict(profile='eco',hardware=dict(effective_cpus=2),limits=dict(workers=1)),128)
        self.assertEqual(r['worker_limit'],1)
        self.assertIn('/atelier',r['pages'])
        self.assertFalse(r['native_runtime_verified'])
