"""Explicit cache for reviewed deterministic local scientific plans."""
import hashlib
import json
import platform
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
from omega_workbench import canonical,validate_plan,verify_report,VERSION
from omega_resources import enforce_budget
from omega_cpu_policy import AdmissionPaused, MIB
from omega_operations import bind_parameters,OPERATIONS

ALLOWED=frozenset({'describe','dot','polynomial','linear_system','rational_polynomial',
                   'rational_interpolate','rational_linear_system','decimal_sqrt',
                   'resource_allocate'})
LIMITS={'eco':(8,128*1024),'balanced':(16,512*1024),
        'performance':(32,1024*1024),'workstation':(64,2*1024*1024)}
MAX_ROWS=64
MAX_BYTES=2*1024*1024
MAX_REPORT_BYTES=65536


def memory_cache_profile(state):
    """Reduce disk cache retention under RAM pressure; not a measured RSS limit."""
    profile=state['profile']
    if profile not in LIMITS:
        raise ValueError('invalid cache profile')
    mobile=state.get('mobile_runtime') or {}
    if ('critical_memory' in state.get('reasons',()) or
        state.get('energy',{}).get('pause_long_work',False) or
        mobile.get('pause_reasons',())):
        raise AdmissionPaused('cache operation paused under resource pressure')
    free=state.get('hardware',{}).get('available_bytes')
    if type(free) is int and 0<=free<512*MIB:
        raise AdmissionPaused('cache host memory reserve unavailable')
    if type(free) is not int or free<1536*MIB:
        return 'eco'
    if free<3*1024*MIB and profile in ('performance','workstation'):
        return 'balanced'
    return profile


def digest(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


def engine_identity():
    """Invalidate cache across changes to local Python sources or runtime."""
    h=hashlib.sha256()
    h.update(canonical([VERSION,sys.version,platform.system(),platform.machine()]).encode())
    for path in sorted(Path(__file__).resolve().parent.glob('*.py')):
        if path.name.startswith('test_'): continue
        h.update(path.name.encode()+b'\0')
        with path.open('rb') as f:
            for chunk in iter(lambda:f.read(65536),b''): h.update(chunk)
        h.update(b'\0')
    return h.hexdigest()


def eligible(plan):
    return all(b['operation'] in ALLOWED for b in plan)


def key_for(engine,plan):
    return digest(canonical([engine,digest(canonical(plan))]))


def _check(key,engine,payload,checksum,size):
    if not isinstance(engine,str) or not re.fullmatch('[0-9a-f]{64}',engine):
        raise ValueError('invalid cache engine identity')
    if not isinstance(payload,str) or type(size) is not int or size!=len(payload.encode()) or not 0<size<=MAX_REPORT_BYTES or digest(payload)!=checksum:
        raise ValueError('cache checksum mismatch')
    value=json.loads(payload)
    if not verify_report(value): raise ValueError('invalid cached report')
    r=value['report'];plan=validate_plan(r['plan'])
    if not eligible(plan) or key_for(engine,plan)!=key or len(r['results'])!=len(plan):
        raise ValueError('invalid cache binding')
    for block,result in zip(plan,r['results']):
        if not isinstance(result,dict) or result.get('id')!=block['id'] or result.get('module')!=OPERATIONS[block['operation']][0] or result.get('status')!='ok' or not isinstance(result.get('result'),dict):
            raise ValueError('invalid cached result')
    return value


def audit_cache(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_compute_cache'").fetchone():
        return dict(entries=0,bytes=0)
    count=total=0
    for row in db.execute('SELECT cache_key,engine,payload,digest,bytes FROM omega_compute_cache LIMIT 65'):
        _check(*row);count+=1;total+=row[-1]
        if count>MAX_ROWS or total>MAX_BYTES: raise ValueError('cache capacity exceeded')
    return dict(entries=count,bytes=total)


class ComputeCache:
    def __init__(self,store):
        self.store=store;self.engine=engine_identity()
        self.hits=0;self.misses=0;self.oversized_skips=0
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_compute_cache (seq INTEGER PRIMARY KEY AUTOINCREMENT, cache_key TEXT UNIQUE NOT NULL, engine TEXT NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL, bytes INTEGER NOT NULL)')
            # Old versions are never reusable.
            db.execute('DELETE FROM omega_compute_cache WHERE engine!=?',(self.engine,))

    def _trim(self,db,profile):
        rows,limit=LIMITS[profile]
        entries=db.execute('SELECT seq,bytes FROM omega_compute_cache ORDER BY seq DESC LIMIT 66').fetchall()
        if len(entries)>MAX_ROWS+1: raise ValueError('cache capacity exceeded')
        kept=0;total=0
        for seq,size in entries:
            if type(size) is not int or not 0<size<=MAX_REPORT_BYTES:
                raise ValueError('invalid cache size')
            if kept>=rows or total+size>limit: break
            kept+=1;total+=size
        if kept<len(entries):
            db.execute('DELETE FROM omega_compute_cache WHERE seq<=?',(entries[kept][0],))

    def execute(self,plan,tuner,*,budget,events=None):
        plan=validate_plan(plan);enforce_budget(plan,budget)
        if not eligible(plan):
            raise ValueError('cache mode supports reviewed deterministic operations only')
        for block in plan: bind_parameters(block['operation'],block['parameters'])
        profile=memory_cache_profile(tuner.snapshot());key=key_for(self.engine,plan)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');self._trim(db,profile)
            row=db.execute('SELECT cache_key,engine,payload,digest,bytes FROM omega_compute_cache WHERE cache_key=?',(key,)).fetchone()
            if row is not None:
                value=_check(*row)
                if value['report']['version']!=VERSION or value['report']['plan']!=plan: raise ValueError('cache plan mismatch')
                db.execute('DELETE FROM omega_compute_cache WHERE cache_key=?',(key,))
                db.execute('INSERT INTO omega_compute_cache(cache_key,engine,payload,digest,bytes) VALUES (?,?,?,?,?)',row)
                self._trim(db,memory_cache_profile(tuner.snapshot()))
                self.hits+=1
                return value,'hit'
        self.misses+=1
        # Cache misses use serial execution to keep measured adaptive trials separate.
        value=tuner.execute(plan,budget=budget,events=events,mode='serial',protect_serial=True)
        if not verify_report(value) or value['report']['plan']!=plan: raise ValueError('invalid calculated report')
        if all(r['status']=='ok' for r in value['report']['results']):
            raw=canonical(value);size=len(raw.encode())
            if size>MAX_REPORT_BYTES:
                self.oversized_skips+=1
                return value,'miss'
            row=(key,self.engine,raw,digest(raw),size)
            _check(*row)
            with closing(self.store.connect()) as db,db:
                db.execute('BEGIN IMMEDIATE')
                db.execute('INSERT OR REPLACE INTO omega_compute_cache(cache_key,engine,payload,digest,bytes) VALUES (?,?,?,?,?)',row)
                self._trim(db,memory_cache_profile(tuner.snapshot()))
        return value,'miss'

    def status(self,profile):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');self._trim(db,profile)
            count,total=db.execute('SELECT COUNT(*),COALESCE(SUM(bytes),0) FROM omega_compute_cache').fetchone()
        rows,limit=LIMITS[profile]
        return dict(entries=count,bytes=total,entry_limit=rows,byte_limit=limit,
                    hits=self.hits,misses=self.misses,oversized_skips=self.oversized_skips,report_byte_limit=MAX_REPORT_BYTES,scope='explicit_reviewed_plans',operations=sorted(ALLOWED))

    def clear(self,confirm):
        if confirm is not True: raise ValueError('confirmation required')
        with closing(self.store.connect()) as db,db:
            n=db.execute('DELETE FROM omega_compute_cache').rowcount
        return dict(removed=n)
