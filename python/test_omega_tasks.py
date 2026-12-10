import errno
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from omega_tasks import TaskQueue
from omega_control import ReportStore, create_server, open_server, RELEASE

PLAN=[{'id':'stats','operation':'describe','parameters':{'values':[1,2,3]}}]


class TaskTests(unittest.TestCase):
    def test_fifo_and_snapshot(self):
        q=TaskQueue(); p=json.loads(json.dumps(PLAN)); a=q.enqueue(p); b=q.enqueue(PLAN)
        p[0]['parameters']['values'][0]=999; a['state']='bad'
        with tempfile.TemporaryDirectory() as d:
            store=ReportStore(Path(d)/'db'); r=q.run_next(store)
            self.assertEqual(r['id'],1); self.assertEqual(r['state'],'completed')
            self.assertEqual(store.history('plan')[0]['report']['results'][0]['result']['mean'],2)
            self.assertEqual(q.run_next(store)['id'],b['id'])

    def test_capacity_cancel(self):
        q=TaskQueue()
        for _ in range(8): q.enqueue(PLAN)
        with self.assertRaises(ValueError): q.enqueue(PLAN)
        self.assertEqual(q.cancel(1)['state'],'cancelled')
        with self.assertRaises(ValueError): q.cancel(1)
        self.assertEqual(q.enqueue(PLAN)['id'],9)

    def test_invalid(self):
        q=TaskQueue()
        with self.assertRaises(ValueError): q.enqueue([])
        with self.assertRaises(ValueError): q.run_next(None)
        self.assertEqual(q.snapshot(),{'pending':[],'history':[]})

    def test_partial(self):
        q=TaskQueue(); q.enqueue([{'id':'bad','operation':'describe','parameters':{'values':[]}}])
        with tempfile.TemporaryDirectory() as d:
            r=q.run_next(ReportStore(Path(d)/'db'))
            self.assertEqual((r['state'],r['errors']),('partial',1))

    def test_history_bound(self):
        q=TaskQueue()
        for _ in range(35): q.cancel(q.enqueue(PLAN)['id'])
        self.assertEqual(len(q.snapshot()['history']),32)

    def test_port_conflict(self):
        with tempfile.TemporaryDirectory() as d, create_server(0,Path(d)/'db') as server:
            port=server.server_port
            with self.assertRaises(OSError) as ctx: open_server(port,Path(d)/'db')
            self.assertEqual(ctx.exception.errno,errno.EADDRINUSE)
            if port<65535:
                with open_server(port,Path(d)/'db',True) as alternate:
                    self.assertGreater(alternate.server_port,port)

    def test_http_queue_and_shutdown(self):
        with tempfile.TemporaryDirectory() as d, create_server(0,Path(d)/'db') as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
            url=f'http://127.0.0.1:{server.server_port}'
            def req(path,data=None,origin=None):
                headers={} if data is None else {'Origin':origin or url,'Content-Type':'application/json'}
                with urlopen(Request(url+path,data=None if data is None else json.dumps(data).encode(),headers=headers),timeout=5) as response: return json.loads(response.read())
            try:
                self.assertEqual(req('/api/status')['version'],RELEASE)
                self.assertEqual(req('/api/jobs',PLAN)['id'],1)
                self.assertEqual(req('/api/jobs')['pending'][0]['state'],'queued')
                self.assertEqual(req('/api/jobs/run',{})['state'],'completed')
                self.assertEqual(len(req('/api/plans')),1)
                for body,origin,code in [({},url,400),({'confirm':True},'https://example.org',403)]:
                    with self.assertRaises(HTTPError) as ctx: req('/api/shutdown',body,origin)
                    self.assertEqual(ctx.exception.code,code)
                self.assertEqual(req('/api/shutdown',{'confirm':True})['status'],'stopping')
                thread.join(5); self.assertFalse(thread.is_alive())
            finally:
                if thread.is_alive(): server.shutdown(); thread.join(5)
