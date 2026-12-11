import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from omega_control import create_server
from omega_evidence import EvidenceStore,assess,audit_evidence
from omega_backup import verify_database
from omega_workbench import run_plan


def fixture(values):
    return run_plan([dict(id='stats',operation='describe',parameters=dict(values=values))])


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/'db'
        server=create_server(0,self.path)
        self.store=server.store
        server.server_close()
        self.archive=EvidenceStore(self.store)
        self.report=fixture([1,2,3]);self.store.save('plan',self.report)
        self.criteria=[dict(operation_id='stats',field='mean',comparison='ge',threshold=2)]

    def pin(self,title='Study',criteria=None):
        return self.archive.archive(self.report['sha256'],title,['Physics','physics'],self.criteria if criteria is None else criteria)

    def test_assessment(self):
        a=assess(self.report,self.criteria)
        self.assertTrue(a['accepted'])
        self.assertEqual(a['checks'][0]['observed'],2)
        for field,threshold,status in [('mean',3,'fail'),('unknown',0,'unavailable')]:
            c=[dict(operation_id='stats',field=field,comparison='ge',threshold=threshold)]
            r=assess(self.report,c)
            self.assertFalse(r['accepted'])
            self.assertEqual(r['checks'][0]['status'],status)
        bad=run_plan([dict(id='stats',operation='describe',parameters=dict(values=[]))])
        self.assertFalse(assess(bad,self.criteria)['accepted'])

    def test_persistence_and_retention(self):
        key=self.pin()['id']
        self.assertEqual(self.pin()['id'],key)
        for i in range(65): self.store.save('plan',fixture([i,i+1]))
        self.assertNotIn(self.report['sha256'],[r['sha256'] for r in self.store.history('plan')])
        reopened=EvidenceStore(self.store)
        r=reopened.get(key)
        self.assertEqual(r['source'],self.report)
        self.assertEqual(r['tags'],['physics'])
        self.assertEqual(len(reopened.search('physics',True)),1)
        self.assertEqual(len(reopened.search('describe')),1)
        self.assertEqual(reopened.search('unrelated'),[])

    def test_compare_and_reject_mismatched_criteria(self):
        a=self.pin('A')['id'];b=self.pin('B')['id']
        self.assertEqual(self.archive.compare([a,b])['policy'],'identical_plan_and_criteria')
        c=self.pin('C',[dict(operation_id='stats',field='mean',comparison='le',threshold=1)])['id']
        with self.assertRaises(ValueError): self.archive.compare([a,c])
        self.assertEqual(len(self.archive.search('',True)),2)
        with self.assertRaises(ValueError): self.archive.remove(a,False)
        self.archive.remove(a,True)
        with self.assertRaises(ValueError): self.archive.get(a)

    def test_invalid_criteria(self):
        for criterion in [dict(operation_id='stats',field='mean',comparison='eq',threshold=True),
                          dict(operation_id='stats',field='mean[0]',comparison='eq',threshold=2),
                          dict(operation_id='unknown',field='mean',comparison='eq',threshold=2)]:
            with self.assertRaises(ValueError): assess(self.report,[criterion])
        with self.assertRaises(ValueError): assess(self.report,self.criteria*2)

    def test_audit_and_corruption(self):
        key=self.pin()['id']
        verify_database(self.path)
        with closing(self.store.connect()) as db,db:
            self.assertEqual(audit_evidence(db),1)
            db.execute("UPDATE omega_evidence SET payload='{}' WHERE id=?",(key,))
        with self.assertRaises(ValueError): self.archive.get(key)
        with self.assertRaises(ValueError): verify_database(self.path)
        with closing(self.store.connect()) as db,db:
            db.execute('DROP TABLE omega_evidence')
            self.assertEqual(audit_evidence(db),0)
        verify_database(self.path)
