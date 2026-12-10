import json
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen
from omega_control import ReportStore, create_server
from omega_registry import ModelRegistry
from omega_knowledge import export_model
from prometheus_deep import DenseNetwork
from omega_workbench import canonical
import hashlib


def report(seed):
    model=export_model(DenseNetwork([2,3],seed))
    body=dict(version='test',plan=[dict(id='m',operation='dense_evaluate',parameters={})],results=[dict(id='m',module='PROMETHEUS',status='ok',result=dict(model=model))])
    return dict(report=body,sha256=hashlib.sha256(canonical(body).encode()).hexdigest())


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/'db'; self.store=ReportStore(self.path); self.registry=ModelRegistry(self.store)

    def pin(self,seed):
        r=report(seed); self.store.save('plan',r); return self.registry.pin(r['sha256'],'m')['id']

    def test_retention_and_reopen(self):
        key=self.pin(42)
        for i in range(65): self.store.save('plan',report(i))
        r=ModelRegistry(ReportStore(self.path)); self.assertEqual(r.list()[0]['id'],key)
        self.assertEqual(r.load(key).predict([1,2]),DenseNetwork([2,3],42).predict([1,2]))

    def test_dedup_capacity_remove(self):
        key=self.pin(0); self.assertEqual(self.pin(0),key)
        for i in range(1,16): self.pin(i)
        with self.assertRaises(ValueError): self.pin(16)
        self.registry.remove(key); self.pin(16); self.assertEqual(len(self.registry.list()),16)

    def test_compare(self):
        keys=[self.pin(1),self.pin(2)]; r=self.registry.compare(keys,[[1,2],[0,0]],[1,0])
        self.assertEqual(r['count'],2); self.assertEqual(len(r['results']),2)
        with self.assertRaises(ValueError): self.registry.compare(keys,[[1,2]],[3])

    def test_corrupt(self):
        key=self.pin(1)
        with closing(self.store.connect()) as db,db: db.execute("UPDATE omega_models SET payload='{}'")
        with self.assertRaises(ValueError): self.registry.load(key)

    def test_http(self):
        with create_server(0,self.path) as server:
            r=report(2); server.store.save('plan',r)
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            base=f'http://127.0.0.1:{server.server_port}'
            def req(path,p=None):
                headers={} if p is None else {'Origin':base,'Content-Type':'application/json'}
                with urlopen(Request(base+path,data=None if p is None else json.dumps(p).encode(),headers=headers),timeout=5) as response: return json.load(response)
            try:
                key=req('/api/registry/pin',{'report_sha256':r['sha256'],'operation_id':'m'})['id']
                self.assertEqual(req('/api/registry')[0]['id'],key)
                self.assertEqual(len(req('/api/registry/predict',{'id':key,'rows':[[1,2]]})['probabilities'][0]),3)
                self.assertEqual(req('/api/registry/remove',{'id':key,'confirm':True})['removed'],key)
                self.assertEqual(req('/api/registry'),[])
            finally: server.shutdown(); thread.join(5)
