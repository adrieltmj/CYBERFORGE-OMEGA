import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from omega_knowledge import restore_model, search_reports, predict_saved, export_model
from omega_workbench import run_plan
from omega_control import ReportStore, create_server
from prometheus_deep import DenseNetwork

PLAN=[dict(id='neural',operation='dense_evaluate',parameters=dict(widths=[2,4,4,3],train_rows=[[-2,0],[-1,0],[0,1],[0,2],[1,0],[2,0]],train_labels=[0,0,1,1,2,2],test_rows=[[-1.5,0],[0,1.5],[1.5,0]],test_labels=[0,1,2]))]


class KnowledgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report=run_plan(PLAN)
        cls.state=cls.report['report']['results'][0]['result']['model']

    def test_restore(self):
        m=DenseNetwork([2,3]); restored=restore_model(json.loads(json.dumps(export_model(m))))
        self.assertEqual(m.predict([1,2]),restored.predict([1,2]))

    def test_corruption(self):
        state=json.loads(json.dumps(self.state)); state['parameters'][0]+=1
        with self.assertRaises(ValueError): restore_model(state)
        state['parameters'][0]=float('nan')
        with self.assertRaises(ValueError): restore_model(state)

    def test_persistence_search_predict(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'db'; ReportStore(path).save('plan',self.report); store=ReportStore(path)
            rows=search_reports(store,'PROMETHEUS'); self.assertEqual(len(rows),1); self.assertTrue(rows[0]['has_model'])
            self.assertEqual(search_reports(store,'absent'),[])
            result=predict_saved(store,self.report['sha256'],'neural',PLAN[0]['parameters']['test_rows'])
            self.assertEqual(result['predictions'],[0,1,2])
            for p in result['probabilities']: self.assertAlmostEqual(sum(p),1)
            with self.assertRaises(ValueError): predict_saved(store,'0'*64,'neural',[[0,1]])
            with self.assertRaises(ValueError): search_reports(store,'x'*129)

    def test_http(self):
        with tempfile.TemporaryDirectory() as d, create_server(0,Path(d)/'db') as server:
            server.store.save('plan',self.report)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            url=f'http://127.0.0.1:{server.server_port}'
            def req(path,data,origin=url):
                with urlopen(Request(url+path,data=json.dumps(data).encode(),headers={'Origin':origin,'Content-Type':'application/json'}),timeout=5) as r: return json.load(r)
            try:
                self.assertTrue(req('/api/knowledge/search',{'query':'neural'})[0]['has_model'])
                self.assertEqual(req('/api/models/predict',{'report_sha256':self.report['sha256'],'operation_id':'neural','rows':[[0,1.5]]})['predictions'],[1])
                with self.assertRaises(HTTPError) as ctx: req('/api/knowledge/search',{'query':''},'https://example.org')
                self.assertEqual(ctx.exception.code,403)
            finally: server.shutdown(); thread.join(5)
