import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from urllib.request import Request,urlopen
from urllib.error import HTTPError
from unittest.mock import patch
import omega_control
from omega_android_diagnostics import core_checks,validate_assets,check_session,session_matches
from email.message import Message
import threading

class AndroidDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup)
        self.root=Path(t.name);self.studio=self.root/'studio';self.studio.mkdir()
        for n in ('index.html','workbench.html','atelier.html','earth.b64'):(self.studio/n).write_text('OMEGA')
        self.db=self.root/'db.sqlite3'
        with closing(sqlite3.connect(self.db)) as db:db.execute('CREATE TABLE sample(x)');db.commit()
    def test_core_and_degraded(self):
        for native,state in [('passed','ready'),('missing','degraded'),('execution_failed','degraded'),('incorrect_result','degraded')]:
            r=core_checks(self.db,self.studio,self.root/'binary',native_probe=lambda p:native)
            self.assertEqual(r['state'],state);self.assertEqual(r['checks']['python_calculation'],'passed')
            self.assertFalse(r['physical_device_certified'])
            self.assertNotIn(str(self.root),json.dumps(r))
    def test_missing_asset(self):
        (self.studio/'atelier.html').unlink()
        with self.assertRaises(ValueError):validate_assets(self.studio)
    def test_cookie(self):
        m=Message();self.assertFalse(session_matches(m,'secret'))
        m['Cookie']='omega_session=wrong';self.assertFalse(session_matches(m,'secret'))
        m.replace_header('Cookie','omega_session=secret');self.assertTrue(session_matches(m,'secret'))
        m['Cookie']='omega_session=secret';self.assertFalse(session_matches(m,'secret'))
    def test_real_session_and_desktop_unchanged(self):
        server=omega_control.create_server(0,self.root/'server.db')
        server.android_token='a'*64;server.android_studio=self.studio
        server.android_diagnostics={'state':'ready'}
        t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
        try:
            self.assertEqual(check_session(server.server_port,server.android_token),'passed')
            url='http://127.0.0.1:'+str(server.server_port)
            with urlopen(Request(url+'/api/android/diagnostics',headers={'Cookie':'omega_session='+server.android_token}),timeout=5) as r:
                self.assertEqual(json.load(r),{'state':'ready'})
            with self.assertRaises(HTTPError) as cm:urlopen(url+'/',timeout=5)
            self.assertEqual(cm.exception.code,403);cm.exception.close()
            with urlopen(Request(url+'/',headers={'Cookie':'omega_session='+server.android_token}),timeout=5) as r:self.assertEqual(r.read(),b'OMEGA')
            del server.android_token;del server.android_diagnostics
            with urlopen(url+'/api/status',timeout=5) as r:self.assertEqual(r.status,200)
            with self.assertRaises(HTTPError) as cm:urlopen(url+'/api/android/diagnostics',timeout=5)
            self.assertEqual(cm.exception.code,404);cm.exception.close()
        finally:server.shutdown();server.server_close();t.join(5)
    def test_bootstrap_restart(self):
        import sys
        path=Path(__file__).resolve().parents[1]/'android/app/src/main/python'
        sys.path.insert(0,str(path))
        self.addCleanup(sys.path.remove,str(path))
        import omega_android_bootstrap as boot
        import omega_bridge
        original=omega_bridge.native_path
        self.addCleanup(setattr,omega_bridge,'native_path',original)
        try:
            a=boot.start(str(self.studio),str(self.root),str(self.root))
            self.assertEqual(json.loads(a[2])['state'],'degraded')
            self.assertEqual(boot.start(str(self.studio),str(self.root),str(self.root)),a)
            boot.stop()
            b=boot.start(str(self.studio),str(self.root),str(self.root))
            self.assertNotEqual(a[1],b[1])
        finally:boot.stop()
