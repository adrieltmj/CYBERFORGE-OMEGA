"""Private Android loopback session with startup verification."""
import secrets
import threading
import json
from pathlib import Path
from omega_android_diagnostics import core_checks,check_session,validate_assets
from omega_android_incidents import IncidentJournal,safe_record

_lock=threading.RLock()
_server=None
_thread=None
_token=None
_report=None

def record_incident(data_dir,event):
    return safe_record(data_dir,event)

def start(studio_dir,data_dir,native_dir,device=None):
    with _lock:
        if _server is not None and _thread.is_alive():
            return ('http://127.0.0.1:'+str(_server.server_port),_token,json.dumps(_report))
        journal=IncidentJournal(data_dir)
        interrupted=False
        try:interrupted=journal.begin()
        except (ValueError,OSError,UnicodeError):pass
        try:
            return _start(studio_dir,data_dir,native_dir,interrupted,device)
        except BaseException:
            safe_record(data_dir,'startup_failed')
            raise

def _start(studio_dir,data_dir,native_dir,interrupted,device=None):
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
            provider=(lambda: str(device.sample())) if device is not None else None
            server.autotune.configure_mobile(provider)
            report=core_checks(database,studio,binary)
            report['mobile_runtime']=server.autotune.snapshot()['mobile_runtime']
            from omega_aegis_recovery import inventory
            recovery=inventory(server.tasks)
            report['recovery']={'storage':recovery['storage'],'pending_count':len(recovery['pending']),
                                'automatic_execution':False}
            thread=threading.Thread(target=server.serve_forever,daemon=True,name='omega-android-http')
            thread.start()
            report['checks']['local_session']=check_session(server.server_port,token)
            safe_record(data_dir,'startup_ready' if report['state']=='ready' else 'startup_degraded')
            try:
                report['incidents']=IncidentJournal(data_dir).summary()
                report['incidents']['previous_startup_interrupted']=interrupted
            except (ValueError,OSError,UnicodeError):
                report['incidents']={'available':False,'previous_startup_interrupted':interrupted}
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
