"""Private Android loopback session; embedded Python, no shell or Termux."""
import hmac
import secrets
import threading
from pathlib import Path
from http.cookies import SimpleCookie, CookieError

_lock=threading.RLock()
_server=None
_thread=None
_token=None

def start(studio_dir,data_dir,native_dir):
    global _server,_thread,_token
    with _lock:
        if _server is not None:
            return ('http://127.0.0.1:'+str(_server.server_port),_token)
        import omega_bridge
        binary=Path(native_dir)/'libomega_cli.so'
        omega_bridge.native_path=lambda:binary
        import omega_control
        omega_control.STUDIO=Path(studio_dir)
        for name in ('index.html','workbench.html','atelier.html','earth.b64'):
            if not (omega_control.STUDIO/name).is_file():raise ValueError('missing Studio asset')
        server=omega_control.create_server(0,Path(data_dir)/'omega.sqlite3')
        token=secrets.token_hex(32)
        original=omega_control.Handler.allowed
        # Install once, and use per-server token so restarting does not stack wrappers.
        if not getattr(original,'_omega_android',False):
            def allowed(self,post=False):
                if not original(self,post):return False
                secret=getattr(self.server,'android_token',None)
                if secret is None:return False
                try:
                    cookie=SimpleCookie();cookie.load(self.headers.get('Cookie',''))
                    v=cookie.get('omega_session')
                    return v is not None and hmac.compare_digest(v.value,secret)
                except (CookieError,TypeError,ValueError):return False
            allowed._omega_android=True
            omega_control.Handler.allowed=allowed
        server.android_token=token
        # CPython embedded mode has no general multiprocessing worker executable.
        snapshot=server.autotune.snapshot
        def mobile_snapshot():
            s=snapshot();s['limits']['workers']=min(1,s['limits']['workers'])
            if isinstance(s.get('cpu_resources'),dict) and 'workers' in s['cpu_resources']:
                s['cpu_resources']['workers']=s['limits']['workers']
            return s
        server.autotune.snapshot=mobile_snapshot
        thread=threading.Thread(target=server.serve_forever,daemon=True,name='omega-android-http')
        _server,_thread,_token=server,thread,token
        thread.start()
        return ('http://127.0.0.1:'+str(server.server_port),token)

def stop():
    global _server,_thread,_token
    with _lock:
        if _server is not None:
            _server.shutdown();_server.server_close()
            _thread.join(timeout=5)
            _server=_thread=_token=None
