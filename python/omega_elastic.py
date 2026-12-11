"""Run large explicit scientific campaigns without loading the whole dataset in RAM.

Each JSONL record is an existing bounded plan. Results are committed one at a
time. The caller controls the input and time horizon; nothing runs unattended.
"""
import argparse
import hashlib
import json
import math
import shutil
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from omega_autotune import AutoTuner,MIB
from omega_cpu_policy import AdmissionPaused
from omega_input_guard import identity,capture_input,verify_input,PreparationPaused,preparation_guard
from omega_operations import bind_parameters
from omega_resources import MAX_CREDITS,enforce_budget
from omega_workbench import canonical,validate_plan,verify_report

MAX_LINE=65536
MIN_DISK=64*MIB
SLICE={'eco':1,'balanced':4,'performance':8,'workstation':16}
SCHEMA=1


def _hash(raw):
    return hashlib.sha256(raw).hexdigest()


def _pairs(pairs):
    obj={}
    for k,v in pairs:
        if k in obj: raise ValueError('duplicate JSON key')
        obj[k]=v
    return obj


def _reject(value):
    raise ValueError('nonfinite JSON input')


def _decode(raw):
    return json.loads(raw,object_pairs_hook=_pairs,parse_constant=_reject)


def _readline(stream):
    raw=stream.readline(MAX_LINE+1)
    if len(raw)>MAX_LINE: raise ValueError('campaign line exceeds 64 KiB')
    return raw


def _plan(raw):
    plan=validate_plan(_decode(raw))
    enforce_budget(plan,MAX_CREDITS)
    for block in plan: bind_parameters(block['operation'],block['parameters'])
    return plan


def inspect_source(stream,guard=None):
    """Validate each independent plan and hash the source, using bounded memory."""
    stream.seek(0);digest=hashlib.sha256();count=0
    while True:
        if guard is not None and count%64==0: guard()
        raw=_readline(stream)
        if not raw: break
        _plan(raw);digest.update(raw);count+=1
    if guard is not None: guard()
    if not count: raise ValueError('empty campaign')
    return dict(sha256=digest.hexdigest(),plans=count,bytes=stream.tell())


def _pressure(tune):
    s=tune.get('sensors',{})
    temp=s.get('cpu_soc_temperature_c');battery=s.get('battery_percent')
    return (tune.get('energy',{}).get('pause_long_work',False) or 'critical_memory' in tune['reasons'] or (type(temp) in (int,float) and temp>=82)
            or (type(battery) in (int,float) and battery<=10 and s.get('power_source')!='external'))


def _disk_ok(path):
    return shutil.disk_usage(path.parent).free>=MIN_DISK


class Campaign:
    def __init__(self,path,tuner=None):
        self.path=Path(path).resolve()
        self.tuner=tuner or AutoTuner()
        if not self.path.parent.is_dir(): raise ValueError('campaign directory missing')
        with closing(self.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS campaign_meta (id INTEGER PRIMARY KEY CHECK(id=1), schema INTEGER, source_sha TEXT, source_bytes INTEGER, total INTEGER, offset INTEGER, completed INTEGER)')
            db.execute('CREATE TABLE IF NOT EXISTS campaign_results (seq INTEGER PRIMARY KEY, input_sha TEXT NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL)')

    def connect(self):
        db=sqlite3.connect(self.path,timeout=5)
        db.execute('PRAGMA synchronous=FULL')
        return db

    def _state(self,db):
        row=db.execute('SELECT schema,source_sha,source_bytes,total,offset,completed FROM campaign_meta WHERE id=1').fetchone()
        if row is None: return None
        schema,sha,size,total,offset,completed=row
        if schema!=SCHEMA or not isinstance(sha,str) or len(sha)!=64 or not 0<=offset<=size or not 0<=completed<=total:
            raise ValueError('invalid campaign checkpoint')
        return dict(source_sha256=sha,source_bytes=size,total=total,offset=offset,completed=completed)

    def _prepare(self,db,info):
        state=self._state(db)
        if state is None:
            db.execute('INSERT INTO campaign_meta VALUES (1,?,?,?,?,0,0)',(SCHEMA,info['sha256'],info['bytes'],info['plans']))
        elif (state['source_sha256'],state['source_bytes'],state['total'])!=(info['sha256'],info['bytes'],info['plans']):
            raise ValueError('source changed; use a new campaign database')
        return self._state(db)

    def _check_record(self,seq,input_sha,payload,digest):
        if _hash(payload.encode())!=digest: raise ValueError('campaign result checksum mismatch')
        envelope=_decode(payload)
        if not verify_report(envelope): raise ValueError('invalid campaign report')
        return dict(sequence=seq,input_sha256=input_sha,report=envelope)

    def _verify_prefix(self,db,stream,state,guard=None):
        stream.seek(0)
        count=0
        for seq,sha,payload,digest in db.execute('SELECT seq,input_sha,payload,digest FROM campaign_results ORDER BY seq'):
            if guard is not None and count%64==0: guard()
            raw=_readline(stream)
            count+=1
            if seq!=count or not raw or _hash(raw)!=sha: raise ValueError('campaign prefix mismatch')
            value=self._check_record(seq,sha,payload,digest)
            if value['report']['report']['plan']!=_plan(raw): raise ValueError('campaign plan mismatch')
        if guard is not None: guard()
        if count!=state['completed'] or stream.tell()!=state['offset']:
            raise ValueError('campaign checkpoint mismatch')

    def run(self,source,*,max_plans=256,max_seconds=300,clock=time.monotonic):
        if type(max_plans) is not int or max_plans<1 or type(max_seconds) not in (int,float) or not 0<max_seconds<=86400:
            raise ValueError('invalid invocation budget')
        source=Path(source).resolve()
        original=identity(source.stat())
        if source==self.path or source.samefile(self.path):
            raise ValueError('source and checkpoint must differ')
        started=clock();done=0;reason='invocation_budget'
        def guard():
            preparation_guard(clock,started,max_seconds,lambda:_pressure(self.tuner.snapshot()) or not _disk_ok(self.path))
        with source.open('rb') as stream,closing(self.connect()) as db:
            # Validate the open descriptor and current pathname, including ctime.
            opened=capture_input(source,stream,original)
            def unchanged():
                verify_input(source,stream,opened)
            unchanged()
            try:
                info=inspect_source(stream,guard);unchanged()
                with db:
                    db.execute('BEGIN IMMEDIATE')
                    state=self._prepare(db,info);self._verify_prefix(db,stream,state,guard)
                    unchanged()
            except PreparationPaused as exc:
                return dict(**self.status(),processed=0,reason=exc.reason)
            while done<max_plans and clock()-started<max_seconds:
                tune=self.tuner.snapshot()
                if _pressure(tune) or not _disk_ok(self.path):
                    reason='resource_pressure';break
                size=min(SLICE[tune['profile']],tune.get('energy',{}).get('batch_plan_limit',16))
                for _ in range(min(size,max_plans-done)):
                    if clock()-started>=max_seconds: break
                    unchanged()
                    if not _disk_ok(self.path):
                        return dict(**self.status(),processed=done,reason='resource_pressure')
                    tune=self.tuner.snapshot()
                    if _pressure(tune):
                        return dict(**self.status(),processed=done,reason='resource_pressure')
                    with db:
                        db.execute('BEGIN IMMEDIATE')
                        state=self._state(db)
                        if state['completed']==state['total']:
                            reason='complete';break
                        stream.seek(state['offset'])
                        raw=_readline(stream)
                        if not raw: raise ValueError('unexpected source end')
                        plan=_plan(raw)
                        try:
                            report=self.tuner.execute(plan,budget=MAX_CREDITS)
                        except AdmissionPaused:
                            # No result or progress is written for a paused plan.
                            db.rollback()
                            return dict(**self.status(),processed=done,reason='resource_pressure')
                        if not verify_report(report) or report['report']['plan']!=plan:
                            raise ValueError('invalid computed report')
                        unchanged()
                        payload=canonical(report)
                        seq=state['completed']+1
                        db.execute('INSERT INTO campaign_results VALUES (?,?,?,?)',(seq,_hash(raw),payload,_hash(payload.encode())))
                        db.execute('UPDATE campaign_meta SET offset=?,completed=? WHERE id=1',(stream.tell(),seq))
                    done+=1
                if reason=='complete': break
        state=self.status()
        if state['completed']==state['total']: reason='complete'
        return dict(**state,processed=done,reason=reason)

    def status(self):
        with closing(self.connect()) as db:
            state=self._state(db)
            return state or dict(completed=0,total=0,offset=0)

    def export(self,output):
        output=Path(output).resolve()
        if output==self.path: raise ValueError('output and checkpoint must differ')
        with closing(self.connect()) as db:
            db.execute('BEGIN')
            state=self._state(db)
            if state is None: raise ValueError('campaign not initialized')
            # Never overwrite an existing file. Remove incomplete export on failure.
            stream=output.open('xb')
            try:
                with stream:
                    count=0
                    for seq,sha,payload,digest in db.execute('SELECT seq,input_sha,payload,digest FROM campaign_results ORDER BY seq'):
                        count+=1
                        if seq!=count: raise ValueError('campaign sequence mismatch')
                        value=self._check_record(seq,sha,payload,digest)
                        stream.write(json.dumps(value,separators=(',',':'),allow_nan=False).encode()+b'\n')
                    if count!=state['completed']: raise ValueError('campaign result count mismatch')
            except BaseException:
                output.unlink(missing_ok=True)
                raise
        return count


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    run=sub.add_parser('run');run.add_argument('source');run.add_argument('checkpoint')
    run.add_argument('--plans',type=int,default=256);run.add_argument('--seconds',type=float,default=300)
    status=sub.add_parser('status');status.add_argument('checkpoint')
    export=sub.add_parser('export');export.add_argument('checkpoint');export.add_argument('output')
    args=p.parse_args(argv)
    try:
        campaign=Campaign(args.checkpoint)
        if args.action=='run': result=campaign.run(args.source,max_plans=args.plans,max_seconds=args.seconds)
        elif args.action=='status': result=campaign.status()
        else: result=dict(exported=campaign.export(args.output))
        print(json.dumps(result,sort_keys=True))
        return 0
    except KeyboardInterrupt: return 130
    except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,sqlite3.Error) as exc:
        p.exit(1,'OMEGA elastic: '+str(exc)+'\n')


if __name__=='__main__':
    raise SystemExit(main())
