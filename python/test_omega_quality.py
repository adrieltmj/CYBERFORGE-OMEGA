import json
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from omega_control import create_server, unique_object, reject_constant
from test_omega_registry import report


class QualityTests(unittest.TestCase):
    def test_duplicate_keys(self):
        with self.assertRaises(ValueError): json.loads('{"outer":{"x":1,"x":2}}',object_pairs_hook=unique_object)

    def test_nonfinite(self):
        for raw in ('NaN','Infinity','-Infinity'):
            with self.assertRaises(ValueError): json.loads(raw,parse_constant=reject_constant)

    def test_http_and_storage_audit(self):
        with tempfile.TemporaryDirectory() as d, create_server(0,Path(d)/'db') as server:
            r=report(42); server.store.save('plan',r); server.registry.pin(r['sha256'],'m')
            server.tasks.enqueue([dict(id='a',operation='describe',parameters={'values':[1]})])
            t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
            base=f'http://127.0.0.1:{server.server_port}'
            def req(path,raw=None):
                with urlopen(Request(base+path,data=raw,headers={} if raw is None else {'Origin':base,'Content-Type':'application/json'}),timeout=5) as response:
                    return json.load(response)
            try:
                a=req('/api/audit'); self.assertEqual(a['models'],1); self.assertEqual(a['queued_tasks'],1)
                for raw in (b'{"query":"a","query":"b"}',b'{"query":NaN}'):
                    with self.assertRaises(HTTPError) as ctx: req('/api/knowledge/search',raw)
                    self.assertEqual(ctx.exception.code,400)
                self.assertEqual(req('/api/knowledge/search',b'{"query":"m"}')[0]['id'],'m')
                with closing(server.store.connect()) as db,db: db.execute("UPDATE omega_models SET payload='{}'")
                with self.assertRaises(HTTPError) as ctx: req('/api/audit')
                self.assertEqual(ctx.exception.code,500)
            finally: server.shutdown(); t.join(5)
