import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from omega_control import ReportStore, create_server
from omega_projects import ProjectStore, audit_projects
from omega_workbench import run_plan
from omega_backup import verify_database

PLAN=[dict(id='mean',operation='describe',parameters=dict(values=[1,2,3]))]


class ProjectsTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'studio.sqlite3'
        self.store=ReportStore(self.path)
        self.projects=ProjectStore(self.store)
        self.root=self.projects.create(None,'project','Research',None)

    def test_tree_persistence_and_revision(self):
        folder=self.projects.create(self.root['id'],'folder','Physics',None)
        exp=self.projects.create(folder['id'],'experiment','Mean',PLAN)
        self.assertEqual(ProjectStore(ReportStore(self.path)).read(exp['id'])['content'],PLAN)
        updated=self.projects.update(exp['id'],1,'Renamed',PLAN)
        self.assertEqual(updated['revision'],2)
        with self.assertRaises(ValueError):
            self.projects.update(exp['id'],1,'Stale',PLAN)
        with self.assertRaises(ValueError):
            self.projects.delete(folder['id'],1,True)
        with self.assertRaises(ValueError):
            self.projects.delete(exp['id'],2,False)
        self.projects.delete(exp['id'],2,True)
        self.projects.delete(folder['id'],1,True)
        self.assertEqual(len(self.projects.list()),1)

    def test_invalid_content_and_depth_rollback(self):
        root=self.root['id']
        for kind,value in [('experiment',[]),('dataset',[[1],[2,3]]),('dataset',[[float('nan')]]),('note','a'*12001),('model','0'*64)]:
            with self.assertRaises(ValueError): self.projects.create(root,kind,'Invalid',value)
        with self.assertRaises(ValueError): self.projects.create(None,'folder','Orphan',None)
        with self.assertRaises(ValueError): self.projects.create(root,'project','Nested',None)
        parent=root
        for i in range(5):
            parent=self.projects.create(parent,'folder','Level '+str(i),None)['id']
        with self.assertRaises(ValueError):
            self.projects.create(parent,'folder','Too deep',None)
        self.assertEqual(len(self.projects.list()),6)

    def test_report_reference_and_audit(self):
        report=run_plan(PLAN)
        self.store.save('plan',report)
        link=self.projects.create(self.root['id'],'report','Result',report['sha256'])
        self.assertEqual(link['content'],report['sha256'])
        with self.assertRaises(ValueError): self.projects.update(link['id'],1,'Changed','0'*64)
        with closing(self.store.connect()) as db,db:
            self.assertEqual(audit_projects(db),2)
            db.execute("UPDATE omega_project_nodes SET payload='null' WHERE id=?",(link['id'],))
        with self.assertRaises(ValueError): self.projects.list()

    def test_database_audit_legacy_and_project_schema(self):
        other=self.path.with_name('legacy.sqlite3')
        with create_server(0,other):
            self.assertEqual(verify_database(other)['models'],0)
            projects=ProjectStore(ReportStore(other))
            projects.create(None,'project','Persistent',None)
            self.assertEqual(verify_database(other)['models'],0)
            with closing(projects.store.connect()) as db,db:
                db.execute('DROP TABLE omega_project_nodes')
            self.assertEqual(verify_database(other)['models'],0)
