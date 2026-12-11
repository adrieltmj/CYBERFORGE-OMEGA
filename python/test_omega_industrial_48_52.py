import hashlib
import io
import tempfile
import unittest
from email.message import Message
from pathlib import Path
from unittest.mock import Mock
from contextlib import closing
from omega_aegis import allowed_headers,read_payload
from omega_backup import snapshot,verify_database,validate_report_structure
from omega_control import create_server
from omega_diagnostics import diagnostics
from omega_workbench import run_plan,canonical

PLAN=[dict(id='a',operation='dot',parameters=dict(left=[2],right=[3]))]

class ReliabilityTests(unittest.TestCase):
    def headers(self,raw):
        h=Message();h['Host']='127.0.0.1:8765';h['Origin']='http://127.0.0.1:8765'
        h['Content-Length']=str(len(raw));h['Content-Type']='application/json'
        return h
    def test_duplicate_origin_and_host(self):
        h=self.headers(b'{}');self.assertTrue(allowed_headers(h,8765,True))
        h['Host']='127.0.0.1:8765'
        self.assertFalse(allowed_headers(h,8765,True))
        h=self.headers(b'{}');h['Origin']='https://example.org'
        self.assertFalse(allowed_headers(h,8765,True))
    def test_payload_framing_and_numeric_overflow(self):
        sock=Mock();sock.gettimeout.return_value=5
        for raw in (b'{"a":1e999}',b'{"a":1,"a":2}',b'\xff'):
            with self.assertRaises(ValueError): read_payload(self.headers(raw),io.BytesIO(raw),sock,65536,clock=lambda:0)
        self.assertEqual(read_payload(self.headers(b'{}'),io.BytesIO(b'{}'),sock,65536,clock=lambda:0),{})
        h=self.headers(b'{}');h['Transfer-Encoding']='chunked'
        with self.assertRaises(ValueError): read_payload(h,io.BytesIO(b'{}'),sock,65536)
    def test_body_deadline_restores_socket_timeout(self):
        sock=Mock();sock.gettimeout.return_value=5
        with self.assertRaises(TimeoutError):
            read_payload(self.headers(b'{}'),io.BytesIO(b'{}'),sock,65536,clock=Mock(side_effect=[0,6]))
        sock.settimeout.assert_called_with(5)
    def test_rehashed_invalid_report_structure(self):
        r=run_plan(PLAN);self.assertTrue(validate_report_structure(r))
        r['report']['results'][0]['module']='COSMOS'
        r['sha256']=hashlib.sha256(canonical(r['report']).encode()).hexdigest()
        with self.assertRaises(ValueError): validate_report_structure(r)
    def test_backup_and_corrupt_task_metadata(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            server.tasks.enqueue(PLAN);server.tasks.run_next(server.store)
            target=Path(tmp)/'copy'
            self.assertEqual(snapshot(server.store.path,target),verify_database(target))
            with closing(server.store.connect()) as db,db:
                db.execute("UPDATE atlas_tasks SET errors=1 WHERE state='completed'")
            with self.assertRaises(ValueError): verify_database(server.store.path)
    def test_diagnostics_not_a_release_pass(self):
        with tempfile.TemporaryDirectory() as tmp,create_server(0,Path(tmp)/'db') as server:
            result=diagnostics(server.store,Path(tmp),dict(limits=dict(workers=1),reasons=[],energy={}))
            states={c['name']:c['status'] for c in result['checks']}
            self.assertEqual(states['storage_integrity'],'pass')
            self.assertEqual(states['studio_assets'],'fail')
            self.assertEqual(states['native_and_browser_validation'],'not_run')
            self.assertFalse(result['release_validated'])
