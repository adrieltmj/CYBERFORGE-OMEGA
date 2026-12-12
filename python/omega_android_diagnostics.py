"""Bounded, local-only Android startup evidence; no credentials in reports."""
import hmac
import json
import os
import sqlite3
from contextlib import closing
from http.cookies import SimpleCookie,CookieError
from pathlib import Path
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
from urllib.error import HTTPError
from omega_version import PRODUCT_VERSION

PAGES=('index.html','workbench.html','atelier.html','earth.b64')
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def session_matches(headers,token):
    try:
        values=headers.get_all('Cookie',[])
        if len(values)!=1 or len(values[0])>8192:return False
        cookie=SimpleCookie();cookie.load(values[0])
        value=cookie.get('omega_session')
        return value is not None and hmac.compare_digest(value.value,token)
    except (CookieError,ValueError,TypeError):return False

def validate_assets(directory):
    root=Path(directory).resolve()
    for name in PAGES:
        p=root/name
        if not p.is_file() or p.is_symlink() or not 0<p.stat().st_size<=8*1024*1024:
            raise ValueError('invalid Studio asset: '+name)

def native_check(binary):
    from omega_bridge import summarize,matmul
    try:
        if not Path(binary).is_file():return 'missing'
        r=summarize([1,2,3],executable=binary)
        if r['count']!=3 or r['mean']!=2 or matmul([[2]],[[3]],executable=binary)!=[[6.0]]:
            return 'incorrect_result'
        return 'passed'
    except Exception:return 'execution_failed'

def core_checks(database,studio,binary,*,native_probe=native_check):
    validate_assets(studio)
    from omega_workbench import run_plan
    r=run_plan([dict(id='diagnostic',operation='dot',parameters=dict(left=[1,2],right=[3,4]))])
    result=r['report']['results'][0]
    if result['status']!='ok' or result['result']['dot']!=11:raise ValueError('python numerical check failed')
    with closing(sqlite3.connect(str(database),timeout=2)) as db:
        if db.execute('PRAGMA quick_check(1)').fetchone()!=('ok',):raise ValueError('database check failed')
    native=native_probe(binary)
    if native not in ('passed','missing','incorrect_result','execution_failed'):raise ValueError('invalid native probe')
    return dict(schema=1,engine_version=PRODUCT_VERSION,state='ready' if native=='passed' else 'degraded',
                checks=dict(studio_assets='passed',python_calculation='passed',sqlite='passed',rust_native=native,local_session='pending'),
                workers_limit=1,physical_device_certified=False)

def check_session(port,token):
    url='http://127.0.0.1:'+str(port)
    opener=build_opener(ProxyHandler({}),NoRedirect())
    try:
        with opener.open(url+'/api/status',timeout=3):pass
    except HTTPError as e:
        code=e.code;e.close()
        if code!=403:raise ValueError('unexpected anonymous status')
    else:raise ValueError('anonymous request accepted')
    with opener.open(Request(url+'/api/status',headers={'Cookie':'omega_session='+token}),timeout=3) as r:
        raw=r.read(16385)
        if len(raw)>16384 or json.loads(raw)['version']!=PRODUCT_VERSION:raise ValueError('unexpected local server')
    return 'passed'
