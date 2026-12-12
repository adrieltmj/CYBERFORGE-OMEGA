"""Resumable disk-backed exact statistics and quantiles for local decimal files."""
import hashlib
import json
import os
import shutil
import sqlite3
import time
from collections import Counter
from contextlib import closing
from pathlib import Path
from omega_cpu_policy import AdmissionPaused, MIB
from omega_input_guard import identity,capture_input,verify_input
from omega_stream_stats import parse,ratio,SCALE,MAX_LINE
from omega_titan_scalable import chunk_size
from omega_genesis import _hash
from omega_workbench import canonical

POLICY='titan_disk_statistics_v1'
MAX_SOURCE=64*1024**3
MAX_PAGES=65536
MAX_CHUNKS=64
DISK_RESERVE=64*MIB

def _seal(c):
    c=dict(c);c.pop('sha256',None)
    return dict(**c,sha256=_hash(c))

def _validate(c):
    if not isinstance(c,dict) or set(c)!={'policy','source','identity','offset','count','sum','squares','low','high','chain','sha256'}:
        raise ValueError('invalid memory checkpoint schema')
    if c['policy']!=POLICY or _seal(c)['sha256']!=c['sha256']:raise ValueError('memory checkpoint checksum')
    if not isinstance(c['source'],str) or len(c['source'].encode())>4096:raise ValueError('invalid source path')
    ids=c['identity']
    if not isinstance(ids,list) or len(ids)!=2 or any(not isinstance(x,list) or len(x)!=5 or any(type(i) is not int for i in x) for x in ids):
        raise ValueError('invalid source identity')
    size=ids[0][2]
    if not 1<=size<=MAX_SOURCE or ids[1][2]!=size:raise ValueError('invalid source size')
    n=c['count'];offset=c['offset'];s=c['sum'];ss=c['squares']
    if any(type(x) is not int for x in (n,offset,s,ss)) or not 0<=n<=offset<=size or abs(s)>n*10**12 or not 0<=ss<=n*10**24 or n*ss<s*s:
        raise ValueError('invalid statistical checkpoint')
    if n==0:
        if offset or s or ss or c['low'] is not None or c['high'] is not None:raise ValueError('invalid empty checkpoint')
    elif any(type(c[k]) is not int for k in ('low','high')) or not -10**12<=c['low']<=c['high']<=10**12 or not n*c['low']<=s<=n*c['high']:
        raise ValueError('invalid extrema')
    chain=c['chain']
    if not isinstance(chain,str) or len(chain)!=64 or any(x not in '0123456789abcdef' for x in chain):
        raise ValueError('invalid line digest')
    return c

def _summary(c):
    return dict(policy=POLICY,sha256=c['sha256'],bytes_processed=c['offset'],source_bytes=c['identity'][0][2],
                count=c['count'],complete=c['offset']==c['identity'][0][2],line_chain_sha256=c['chain'],
                digest_scope='ordered_line_hash_chain_not_file_sha256',durable=True,peak_memory_measured=False)

def _guard(tuner,path):
    n=chunk_size(tuner.snapshot())
    if shutil.disk_usage(path.parent).free<DISK_RESERVE:raise AdmissionPaused('disk reserve')
    return n

def _budget(max_seconds):
    if type(max_seconds) not in (int,float) or not 0<max_seconds<=60:
        raise ValueError('invalid time budget')

class DiskStatistics:
    def __init__(self,path):
        self.path=Path(path).resolve()
        if not self.path.is_file():raise ValueError('checkpoint database missing')

    @classmethod
    def create(cls,path,source,confirm):
        if confirm is not True:raise ValueError('explicit creation required')
        source=Path(source).resolve()
        if len(str(source).encode())>4096:raise ValueError('source path budget')
        original=identity(source.stat())
        if not 1<=original[2]<=MAX_SOURCE:raise ValueError('source byte budget')
        with source.open('rb') as stream:
            ids=capture_input(source,stream,original)
        path=Path(path)
        if shutil.disk_usage(path.resolve().parent).free<DISK_RESERVE:raise ValueError('insufficient disk reserve')
        fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600);os.close(fd)
        try:
            obj=cls(path)
            c=_seal(dict(policy=POLICY,source=str(source),identity=[list(x) for x in ids],offset=0,
                         count=0,sum=0,squares=0,low=None,high=None,chain='0'*64))
            with closing(obj.connect()) as db,db:
                db.execute('CREATE TABLE checkpoint (id INTEGER PRIMARY KEY CHECK(id=1),payload TEXT NOT NULL)')
                db.execute('CREATE TABLE frequencies (value INTEGER PRIMARY KEY,count INTEGER NOT NULL CHECK(count>0))')
                db.execute('INSERT INTO checkpoint VALUES (1,?)',(canonical(c),))
            return obj
        except BaseException:
            path.unlink(missing_ok=True);raise

    def connect(self):
        db=sqlite3.connect(self.path.as_uri()+'?mode=rw',uri=True,timeout=5)
        db.execute('PRAGMA synchronous=FULL')
        db.execute('PRAGMA cache_size=-1024')
        db.execute('PRAGMA mmap_size=0')
        db.execute('PRAGMA max_page_count='+str(MAX_PAGES))
        if db.execute('PRAGMA page_size').fetchone()[0]!=4096 or db.execute('PRAGMA page_count').fetchone()[0]>MAX_PAGES:
            db.close();raise ValueError('database size policy')
        return db

    def _read(self,db):
        row=db.execute('SELECT payload FROM checkpoint WHERE id=1').fetchone()
        if row is None or not isinstance(row[0],str) or len(row[0].encode())>16384:raise ValueError('missing or oversized checkpoint')
        c=_validate(json.loads(row[0]))
        if canonical(c)!=row[0]:raise ValueError('noncanonical checkpoint')
        return c

    def status(self):
        with closing(self.connect()) as db:
            c=self._read(db)
        return _summary(c)

    def run(self,tuner,expected_sha256,max_chunks,max_seconds,confirm,*,clock=time.monotonic):
        if confirm is not True or type(max_chunks) is not int or not 1<=max_chunks<=MAX_CHUNKS:raise ValueError('explicit bounded scan required')
        _budget(max_seconds)
        begin=clock();chunks=0;reason='chunk_budget'
        with closing(self.connect()) as db:
            c=self._read(db);start=c['count']
            if c['sha256']!=expected_sha256:raise ValueError('stale checkpoint')
            source=Path(c['source']);ids=tuple(tuple(x) for x in c['identity'])
            with source.open('rb') as stream:
                verify_input(source,stream,ids)
                stream.seek(c['offset'])
                for _ in range(max_chunks):
                    if c['offset']==ids[0][2]:reason='complete';break
                    if clock()-begin>=max_seconds:reason='time_budget';break
                    try:batch=_guard(tuner,self.path)
                    except AdmissionPaused:reason='resource_pressure';break
                    freq=Counter();n=c['count'];s=c['sum'];ss=c['squares'];lo=c['low'];hi=c['high'];chain=bytes.fromhex(c['chain'])
                    for _ in range(batch):
                        raw=stream.readline(MAX_LINE+1)
                        if not raw:break
                        if len(raw)>MAX_LINE:raise ValueError('sample line too large')
                        v=parse(raw);freq[v]+=1;n+=1;s+=v;ss+=v*v
                        lo=v if lo is None else min(lo,v);hi=v if hi is None else max(hi,v)
                        chain=hashlib.sha256(chain+hashlib.sha256(raw).digest()).digest()
                    verify_input(source,stream,ids)
                    if not freq:raise ValueError('unexpected input end')
                    try:_guard(tuner,self.path)
                    except AdmissionPaused:reason='resource_pressure';break
                    if clock()-begin>=max_seconds:reason='time_budget';break
                    nxt=_seal(dict(c,offset=stream.tell(),count=n,sum=s,squares=ss,low=lo,high=hi,chain=chain.hex()))
                    _validate(nxt)
                    with db:
                        db.execute('BEGIN IMMEDIATE')
                        if self._read(db)['sha256']!=c['sha256']:raise ValueError('checkpoint changed concurrently')
                        db.executemany('INSERT INTO frequencies VALUES (?,?) ON CONFLICT(value) DO UPDATE SET count=count+excluded.count',freq.items())
                        verify_input(source,stream,ids)
                        db.execute('UPDATE checkpoint SET payload=? WHERE id=1',(canonical(nxt),))
                    c=nxt;chunks+=1
                if c['offset']==ids[0][2]:reason='complete'
        return dict(report=_summary(c),chunks_committed=chunks,rows_committed=c['count']-start,reason=reason)

    def result(self,tuner,max_seconds,confirm,*,clock=time.monotonic):
        if confirm is not True:raise ValueError('explicit result audit required')
        _budget(max_seconds);begin=clock()
        with closing(self.connect()) as db,db:
            db.execute('BEGIN');c=self._read(db)
            if c['offset']!=c['identity'][0][2] or not c['count']:raise ValueError('scan incomplete')
            source=Path(c['source']);ids=tuple(tuple(x) for x in c['identity'])
            if identity(source.stat())!=ids[0]:raise ValueError('source changed')
            n=c['count'];ranks=[(n-1)//2,n//2];median=[None,None]
            seen=total=squares=distinct=0;lo=hi=None
            _guard(tuner,self.path)
            for v,count in db.execute('SELECT value,count FROM frequencies ORDER BY value'):
                if distinct%256==0:
                    _guard(tuner,self.path)
                    if clock()-begin>=max_seconds:raise ValueError('result audit time budget')
                if type(v) is not int or type(count) is not int or not -10**12<=v<=10**12 or not 1<=count<=n-seen:
                    raise ValueError('invalid frequency record')
                for i,r in enumerate(ranks):
                    if seen<=r<seen+count:median[i]=v
                seen+=count;total+=v*count;squares+=v*v*count;distinct+=1
                lo=v if lo is None else lo;hi=v
            if (seen,total,squares,lo,hi)!=(n,c['sum'],c['squares'],c['low'],c['high']) or None in median:
                raise ValueError('frequency totals mismatch')
            _guard(tuner,self.path)
            if identity(source.stat())!=ids[0] or clock()-begin>=max_seconds:raise ValueError('result audit interrupted')
            return dict(**_summary(c),distinct=distinct,mean=ratio(total,n*SCALE),sum=ratio(total,SCALE),
                        variance=ratio(n*squares-total*total,n*n*SCALE*SCALE),median=ratio(sum(median),2*SCALE),
                        minimum=ratio(lo,SCALE),maximum=ratio(hi,SCALE),frequency_totals_verified=True,
                        numeric_format='exact_rational_strings',database_limit_bytes=MAX_PAGES*4096,
                        sqlite_cache_target_bytes=MIB,full_source_rehashed=False)
