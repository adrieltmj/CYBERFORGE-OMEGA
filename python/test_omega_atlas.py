import json
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from omega_atlas import analyze_plan
from omega_control import ReportStore, create_server
from omega_persistent_tasks import PersistentTasks

PLAN=[dict(id='a',operation='describe',parameters={'values':[1,2,3]}),dict(id='b',operation='dot',parameters={'left':[1],'right':[2]}),dict(id='c',operation='polynomial',parameters={'coefficients':[1,2],'x':{'$ref':'a','field':'mean'}})]


class AtlasTests(unittest.TestCase):
    def test_analysis(self):
        r=analyze_plan(PLAN)
        self.assertEqual(r['stages'],[['a','b'],['c']]); self.assertEqual(r['nodes'][2]['depends_on'],['a'])
        self.assertEqual(r['dependency_depth'],2); self.assertEqual(r['execution'],'sequential')

    def test_invalid(self):
        with self.assertRaises(ValueError): analyze_plan(PLAN[::-1])
        with self.assertRaises(TypeError): analyze_plan([dict(id='a',operation='describe',parameters={})])

    def test_migration(self):
        with tempfile.TemporaryDirectory() as d:
            store=ReportStore(Path(d)/'db')
            with closing(store.connect()) as db,db:
                db.execute('CREATE TABLE atlas_tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, state TEXT NOT NULL, operations INTEGER NOT NULL, plan TEXT, digest TEXT, errors INTEGER, report_sha TEXT)')
                db.execute("INSERT INTO atlas_tasks(state,operations) VALUES ('queued',1)")
            q=PersistentTasks(store); self.assertEqual(q.snapshot()['pending'][0]['priority'],0)
            self.assertEqual(PersistentTasks(store).snapshot()['pending'][0]['id'],1)

    def test_priority(self):
        with tempfile.TemporaryDirectory() as d:
            store=ReportStore(Path(d)/'db'); q=PersistentTasks(store)
            for _ in range(3): q.enqueue(PLAN)
            q.prioritize(3,2); q.prioritize(2,2)
            q=PersistentTasks(store)
            self.assertEqual([r['id'] for r in q.snapshot()['pending']],[2,3,1])
            self.assertEqual(q.run_next(store)['id'],2)
            for i,p in [(2,1),(1,3),(1,True)]:
                with self.assertRaises(ValueError): q.prioritize(i,p)

    def test_http(self):
        with tempfile.TemporaryDirectory() as d, create_server(0,Path(d)/'db') as server:
            t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
            base=f'http://127.0.0.1:{server.server_port}'
            def req(path,data,origin=base):
                with urlopen(Request(base+path,data=json.dumps(data).encode(),headers={'Origin':origin,'Content-Type':'application/json'}),timeout=5) as r: return json.load(r)
            try:
                self.assertEqual(req('/api/plan/analyze',PLAN)['operation_count'],3)
                key=req('/api/jobs',PLAN)['id']
                self.assertEqual(req('/api/jobs/priority',{'id':key,'priority':2})['priority'],2)
                with self.assertRaises(HTTPError) as ctx: req('/api/jobs/priority',{'id':key,'priority':2},'https://example.org')
                self.assertEqual(ctx.exception.code,403)
            finally: server.shutdown(); t.join(5)
