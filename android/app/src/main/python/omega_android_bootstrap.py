"""Private Android loopback session with startup verification."""
import secrets
import threading
import json
from pathlib import Path
from omega_android_diagnostics import core_checks,check_session,validate_assets

_lock=threading.RLock()
_server=None
_thread=None
_token=None
_report=None

def start(studio_dir,data_dir,native_dir):
    global _server,_thread,_token,_report
    with _lock:
        if _server is not None and _thread.is_alive():
            return ('http://127.0.0.1:'+str(_server.server_port),_token,json.dumps(_report))
        if _server is not None:stop()
        import omega_bridge
        import omega_control
        binary=Path(native_dir)/'libomega_cli.so'
        studio=Path(studio_dir)
        validate_assets(studio)
        omega_bridge.native_path=lambda:binary
        database=Path(data_dir)/'omega.sqlite3'
        server=omega_control.create_server(0,database)
        token=secrets.token_hex(32)
        thread=None
        try:
            server.android_token=token
            server.android_studio=studio
            snapshot=server.autotune.snapshot
            def mobile_snapshot():
                s=snapshot();s['limits']['workers']=min(1,s['limits']['workers'])
                if isinstance(s.get('cpu_resources'),dict) and 'workers' in s['cpu_resources']:
                    s['cpu_resources']['workers']=s['limits']['workers']
                return s
            server.autotune.snapshot=mobile_snapshot
            report=core_checks(database,studio,binary)
            thread=threading.Thread(target=server.serve_forever,daemon=True,name='omega-android-http')
            thread.start()
            report['checks']['local_session']=check_session(server.server_port,token)
            server.android_diagnostics=report
            _server,_thread,_token,_report=server,thread,token,report
            return ('http://127.0.0.1:'+str(server.server_port),token,json.dumps(report))
        except BaseException:
            if thread is not None and thread.is_alive():
                server.shutdown()
                thread.join(timeout=5)
            server.server_close()
            raise

def stop():
    global _server,_thread,_token,_report
    with _lock:
        if _server is not None:
            if _thread.is_alive():_server.shutdown()
            _server.server_close()
            _thread.join(timeout=5)
            _server=_thread=_token=_report=None
