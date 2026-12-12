"""Durable offline coordinator with per-shard authentication keys.

Only explicit scientific tasks are exported. No remote execution or network I/O.
"""
import hashlib
import hmac
import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from omega_distributed import (_key,_open,_sign,_digest,_layout,split_plan,
                               run_shard,shard_progress,assemble,PROTOCOL)
from omega_workbench import VERSION,canonical

POLICY='titan_cluster_isolated_keys_v1'

def node_key(master,run_id,shard):
    _key(master)
    if not isinstance(run_id,str) or len(run_id)!=32 or any(c not in '0123456789abcdef' for c in run_id):
        raise ValueError('invalid run identity')
    if type(shard) is not int or not 0<=shard<8:
        raise ValueError('invalid shard identity')
    return hmac.new(master,('titan/worker/v1/'+run_id+'/'+str(shard)).encode('ascii'),hashlib.sha256).digest()

def _decode(raw):
    if not isinstance(raw,str) or len(raw.encode())>65536:raise ValueError('stored envelope budget')
    value=json.loads(raw)
    if canonical(value)!=raw:raise ValueError('stored envelope not canonical')
    return value

class Cluster:
    def __init__(self,path,master):
        self.path=Path(path).resolve();self.master=_key(master)
        if not self.path.is_file():raise ValueError('cluster database missing')

    @classmethod
    def create(cls,path,master,plan,workers,confirm):
        if confirm is not True:raise ValueError('explicit cluster creation required')
        manifest,_=split_plan(plan,workers,master)
        path=Path(path)
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
        try:
            c=cls(path,master)
            with closing(c.connect()) as db,db:
                db.execute('CREATE TABLE manifest (id INTEGER PRIMARY KEY CHECK(id=1), payload TEXT NOT NULL)')
                db.execute('CREATE TABLE results (shard INTEGER PRIMARY KEY CHECK(shard BETWEEN 0 AND 7), payload TEXT NOT NULL)')
                db.execute('INSERT INTO manifest VALUES (1,?)',(canonical(manifest),))
            return c
        except BaseException:
            path.unlink(missing_ok=True);raise

    def connect(self):
        # Never silently create another database after accidental removal.
        db=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=5)
        db.execute('PRAGMA synchronous=FULL')
        db.execute('PRAGMA max_page_count=1024')
        return db

    def _manifest(self,db):
        row=db.execute('SELECT payload FROM manifest WHERE id=1').fetchone()
        if row is None:raise ValueError('missing cluster manifest')
        manifest=_decode(row[0])
        shard_progress(manifest,[],self.master)
        return manifest,_open(manifest,self.master)

    def _authenticate(self,m,response):
        if not isinstance(response,dict) or not isinstance(response.get('body'),dict):
            raise ValueError('invalid worker envelope')
        body=response['body'];i=body.get('shard')
        if type(i) is not int or not 0<=i<len(m['task_digests']):
            raise ValueError('invalid result shard')
        if body.get('run_id')!=m['run_id']:raise ValueError('foreign run')
        # Authenticate with only the assigned shard key, then internally translate
        # to the original coordinator verifier. Never expose a master-signed response.
        verified=_open(response,node_key(self.master,m['run_id'],i))
        return i,_sign(verified,self.master)

    def _responses(self,db,m):
        rows=db.execute('SELECT shard,payload FROM results ORDER BY shard LIMIT 9').fetchall()
        if len(rows)>len(m['task_digests']):raise ValueError('too many stored results')
        trusted=[]
        for i,raw in rows:
            actual,response=self._authenticate(m,_decode(raw))
            if actual!=i:raise ValueError('stored shard identity mismatch')
            trusted.append(response)
        return trusted

    def _snapshot(self,db):
        manifest,m=self._manifest(db)
        responses=self._responses(db,m)
        p=shard_progress(manifest,responses,self.master)
        return manifest,m,responses,dict(**p,policy=POLICY,persisted=True,
                                         remote_called=False,automatic_retry=False)

    def status(self):
        with closing(self.connect()) as db,db:
            db.execute('BEGIN')
            return self._snapshot(db)[3]

    def export_task(self,shard,confirm):
        if confirm is not True:raise ValueError('explicit task export required')
        with closing(self.connect()) as db,db:
            db.execute('BEGIN')
            _,m,_,_=self._snapshot(db)
            if type(shard) is not int or not 0<=shard<len(m['task_digests']):
                raise ValueError('invalid shard')
            groups=_layout(m['plan'],min(m['workers'],len(m['plan'])))
            body=dict(protocol=PROTOCOL,kind='task',run_id=m['run_id'],shard=shard,
                      plan=groups[shard],version=VERSION)
            if _digest(body)!=m['task_digests'][shard]:raise ValueError('task binding')
            key=node_key(self.master,m['run_id'],shard)
            return _sign(body,key),key

    def accept(self,response,confirm):
        if confirm is not True:raise ValueError('explicit result import required')
        raw=canonical(response)
        with closing(self.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            manifest,m,existing,p=self._snapshot(db)
            i,translated=self._authenticate(m,response)
            if i in p['verified_shards']:
                old=db.execute('SELECT payload FROM results WHERE shard=?',(i,)).fetchone()[0]
                if old!=raw:raise ValueError('conflicting result for verified shard')
                return dict(**p,duplicate=True)
            # Audit the candidate with all accepted results before committing.
            checked=shard_progress(manifest,existing+[translated],self.master)
            db.execute('INSERT INTO results VALUES (?,?)',(i,raw))
            return dict(**checked,policy=POLICY,persisted=True,duplicate=False,
                        remote_called=False,automatic_retry=False)

    def finalize(self,confirm):
        if confirm is not True:raise ValueError('explicit assembly required')
        with closing(self.connect()) as db,db:
            db.execute('BEGIN')
            manifest,_,responses,p=self._snapshot(db)
            if not p['complete']:raise ValueError('missing verified shards')
            result=assemble(manifest,responses,self.master)
            result['distribution'].update(coordinator_policy=POLICY,node_keys_isolated=True,
                                          transport='operator_managed_files')
            canonical(result)
            return result

def execute_task(task,key,tuner,confirm):
    from omega_cpu_policy import check_admission, AdmissionPaused, HOST_RESERVE
    if confirm is not True:raise ValueError('explicit worker execution required')
    def guard(n):
        state=tuner.snapshot();check_admission(state,n)
        free=state.get('hardware',{}).get('available_bytes')
        if type(free) is int and free<HOST_RESERVE:raise AdmissionPaused('host memory pressure')
    guard(1)
    result=run_shard(task,key,admission_guard=guard)
    guard(1)
    return result
