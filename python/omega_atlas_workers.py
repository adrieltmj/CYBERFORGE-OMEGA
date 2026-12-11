"""Operator-managed local scientific worker declarations, not remote agents."""
import hashlib
import json
import re
import time
from contextlib import closing
from omega_atlas_contract import _worker, _integer, MAX_WORKERS, SCIENTIFIC_MODULES

PRESENCE_TTL_MS = 60_000
MAX_RECORD_BYTES = 8192
MAX_REVISION = 1_000_000


def _now():
    return time.time_ns()//1_000_000


def _canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def _declaration(value):
    from omega_operations import OPERATIONS, MAX_CREDITS
    allowed = {n for n,(m,_) in OPERATIONS.items() if m in SCIENTIFIC_MODULES}
    parsed = _worker(value,allowed,MAX_CREDITS)
    return dict(parsed,operations=sorted(parsed['operations']))


def _id(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,47}',value):
        raise ValueError('invalid worker ID')
    return value


def _digest(value):
    if not isinstance(value,str) or not re.fullmatch(r'[0-9a-f]{64}',value):
        raise ValueError('invalid worker revision fingerprint')
    return value


def _state(value):
    if value not in ('ready','paused'):
        raise ValueError('invalid declared worker state')
    return value


def _encode(record):
    raw = _canonical(record)
    if len(raw.encode())>MAX_RECORD_BYTES:
        raise ValueError('worker record byte budget exceeded')
    return raw,hashlib.sha256(raw.encode()).hexdigest()


def verify_worker_registry(db):
    """Read and validate bounded registry in caller's transaction."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='atlas_workers'").fetchone():
        return []
    rows = db.execute('SELECT id,payload,digest FROM atlas_workers ORDER BY id LIMIT ?',
                      (MAX_WORKERS+1,)).fetchall()
    if len(rows)>MAX_WORKERS:
        raise ValueError('worker registry capacity exceeded')
    result = []
    for key,raw,digest in rows:
        _id(key)
        _digest(digest)
        if (not isinstance(raw,str) or len(raw.encode())>MAX_RECORD_BYTES
                or hashlib.sha256(raw.encode()).hexdigest()!=digest):
            raise ValueError('worker registry checksum mismatch')
        record = json.loads(raw)
        if (not isinstance(record,dict) or set(record)!={'schema','declaration','state','revision',
                'updated_ms'} or type(record['schema']) is not int or record['schema']!=1
                or _canonical(record)!=raw):
            raise ValueError('invalid worker record')
        if _declaration(record['declaration'])!=record['declaration'] or record['declaration']['id']!=key:
            raise ValueError('worker declaration mismatch')
        _state(record['state'])
        _integer(record['revision'],1,MAX_REVISION)
        _integer(record['updated_ms'],0,2**53-1)
        result.append(dict(record,sha256=digest))
    return result


def _view(record,now):
    age = now-record['updated_ms']
    fresh = 0<=age<=PRESENCE_TTL_MS
    return dict(record,presence_fresh=fresh,
                availability='paused' if record['state']=='paused' else 'ready' if fresh else 'stale',
                hardware_verified=False,identity_authenticated=False,remote_presence_verified=False)


class WorkerRegistry:
    def __init__(self,store):
        self.store = store
        with closing(store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS atlas_workers (id TEXT PRIMARY KEY,payload TEXT NOT NULL,digest TEXT NOT NULL)')
            verify_worker_registry(db)

    def register(self,declaration):
        declaration = _declaration(declaration)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            records = verify_worker_registry(db)
            if any(r['declaration']['id']==declaration['id'] for r in records):
                raise ValueError('worker already registered')
            if len(records)>=MAX_WORKERS:
                raise ValueError('worker registry full')
            now = _integer(_now(),0,2**53-1)
            record = {'schema':1,'declaration':declaration,'state':'paused',
                      'revision':1,'updated_ms':now}
            raw,digest = _encode(record)
            db.execute('INSERT INTO atlas_workers VALUES (?,?,?)',(declaration['id'],raw,digest))
        return _view(dict(record,sha256=digest),now)

    def refresh(self,id,expected_sha256,state):
        _id(id)
        _digest(expected_sha256)
        _state(state)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            old = next((r for r in verify_worker_registry(db) if r['declaration']['id']==id),None)
            if old is None or old['sha256']!=expected_sha256:
                raise ValueError('worker revision conflict')
            now = _integer(_now(),0,2**53-1)
            record = {k:v for k,v in old.items() if k!='sha256'}
            record.update(state=state,revision=_integer(old['revision']+1,1,MAX_REVISION),updated_ms=now)
            raw,digest = _encode(record)
            db.execute('UPDATE atlas_workers SET payload=?,digest=? WHERE id=?',(raw,digest,id))
        return _view(dict(record,sha256=digest),now)

    def list(self):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            records = verify_worker_registry(db)
            now = _now()
            return [_view(r,now) for r in records]

    def remove(self,id,expected_sha256):
        _id(id)
        _digest(expected_sha256)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            old = next((r for r in verify_worker_registry(db) if r['declaration']['id']==id),None)
            if old is None or old['sha256']!=expected_sha256:
                raise ValueError('worker revision conflict')
            if old['state']!='paused':
                raise ValueError('pause worker before removal')
            db.execute('DELETE FROM atlas_workers WHERE id=?',(id,))
        return {'removed':id}
