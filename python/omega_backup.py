"""Local, non-overwriting SQLite snapshot and verification utility."""
import argparse
import hashlib
import json
import sqlite3
import time
import os
import re
from omega_operations import OPERATIONS
from contextlib import closing
from pathlib import Path
from omega_knowledge import restore_model
from omega_workbench import validate_plan, verify_report
from omega_projects import audit_projects
from omega_evidence import audit_evidence
from omega_compute_cache import audit_cache
from omega_logos_memory import audit_logos_memory
from omega_logos_benchmark import audit_benchmark
from omega_genesis import audit_genesis
from omega_genesis_experiment import audit_experiments
from omega_genesis_simulation import audit_simulations
from omega_genesis_reproducibility import audit_reproducibility
from omega_prometheus_extreme import audit_neural
from omega_neural_dataset import audit_datasets
from omega_neural_checkpoint import audit_checkpoints
from omega_neural_continual import audit_continual
from omega_titan_scalable import audit_scalable
from omega_titan_adaptive import audit_adaptive
from omega_athena_learning import audit_learning
from omega_athena_acquisition import audit_acquisition
from omega_athena_sources import audit_sources
from omega_athena_memory import audit_memory
from omega_athena_errors import audit_errors
from omega_athena_evaluation import audit_evaluations
from omega_athena_improvement import audit_improvement

MAX_BYTES = 64 * 1024 * 1024


def _open_read(path):
    db=sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True, timeout=3)
    try:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA trusted_schema=OFF')
        return db
    except BaseException:
        db.close();raise


def _budget(db):
    pages=db.execute('PRAGMA page_count').fetchone()[0]
    size=db.execute('PRAGMA page_size').fetchone()[0]
    if pages*size>MAX_BYTES:
        raise ValueError('database size budget exceeded')


def _payload(raw, digest):
    if not isinstance(raw,str) or len(raw.encode())>65536 or hashlib.sha256(raw.encode()).hexdigest()!=digest:
        raise ValueError('payload checksum mismatch')
    return json.loads(raw)


def validate_report_structure(envelope):
    if not verify_report(envelope): raise ValueError('plan checksum mismatch')
    body=envelope['report']
    if not isinstance(body,dict) or set(body)!={'version','plan','results'} or not isinstance(body['version'],str) or not 1<=len(body['version'])<=64:
        raise ValueError('invalid report structure')
    plan=validate_plan(body['plan']);results=body['results']
    if not isinstance(results,list) or len(results)!=len(plan):
        raise ValueError('report operation count mismatch')
    for block,record in zip(plan,results):
        if not isinstance(record,dict) or record.get('id')!=block['id'] or record.get('module')!=OPERATIONS[block['operation']][0]:
            raise ValueError('report operation binding mismatch')
        state=record.get('status')
        if state=='ok':
            if not isinstance(record.get('result'),dict) or 'error' in record:
                raise ValueError('invalid successful result')
        elif state=='error':
            if not isinstance(record.get('error'),str) or 'result' in record:
                raise ValueError('invalid error result')
        else: raise ValueError('invalid report status')
    return True


def verify_database(path):
    """Read-only structural and payload checks; not cryptographic authentication."""
    with closing(_open_read(path)) as db:
        db.execute('BEGIN')
        _budget(db)
        if db.execute('PRAGMA quick_check(1)').fetchall()!=[('ok',)]:
            raise ValueError('SQLite integrity check failed')
        counts={}
        for kind in ('mission','plan','benchmark'):
            rows=db.execute('SELECT payload,digest FROM omega_reports WHERE kind=? LIMIT 65',(kind,)).fetchall()
            if len(rows)>64: raise ValueError('report retention exceeded')
            for raw,digest in rows:
                value=_payload(raw,digest)
                if kind=='plan': validate_report_structure(value)
            counts[kind]=len(rows)
        if db.execute('SELECT COUNT(*) FROM omega_reports').fetchone()[0]!=sum(counts.values()):
            raise ValueError('unknown report kind')
        tasks=db.execute('SELECT state,plan,digest,operations,priority,errors,report_sha FROM atlas_tasks LIMIT 41').fetchall()
        pending=0
        for state,raw,digest,operations,priority,errors,report_sha in tasks:
            if type(operations) is not int or not 1<=operations<=16: raise ValueError('invalid task operation count')
            if state in ('completed','partial'):
                if type(errors) is not int or not 0<=errors<=operations or (state=='completed')!=(errors==0) or not isinstance(report_sha,str) or not re.fullmatch('[0-9a-f]{64}',report_sha):
                    raise ValueError('invalid completed task metadata')
            elif errors is not None or report_sha is not None: raise ValueError('unexpected task result metadata')
            if type(priority) is not int or not 0<=priority<=2: raise ValueError('invalid priority')
            if state=='queued':
                pending+=1
                if len(validate_plan(_payload(raw,digest)))!=operations: raise ValueError('task count mismatch')
            elif state not in ('completed','partial','failed','cancelled') or raw is not None or digest is not None:
                raise ValueError('invalid task state')
        if pending>8 or len(tasks)-pending>32: raise ValueError('task retention exceeded')
        models=db.execute('SELECT id,payload FROM omega_models LIMIT 17').fetchall()
        if len(models)>16: raise ValueError('model retention exceeded')
        for key,raw in models:
            if not isinstance(raw,str) or len(raw.encode())>65536: raise ValueError('model size exceeded')
            value=json.loads(raw); restore_model(value)
            if value['sha256']!=key: raise ValueError('model fingerprint mismatch')
        audit_projects(db)
        audit_evidence(db)
        audit_cache(db)
        audit_logos_memory(db)
        audit_benchmark(db)
        audit_genesis(db)
        audit_experiments(db)
        audit_simulations(db)
        audit_reproducibility(db)
        audit_neural(db)
        audit_datasets(db)
        audit_checkpoints(db)
        audit_continual(db)
        audit_scalable(db)
        audit_adaptive(db)
        audit_learning(db)
        audit_acquisition(db)
        audit_sources(db)
        audit_memory(db)
        audit_errors(db)
        audit_evaluations(db)
        audit_improvement(db)
        return {'reports':counts,'queued_tasks':pending,'finished_tasks':len(tasks)-pending,'models':len(models)}


def snapshot(source, destination):
    """Create a verified new snapshot, never overwrite a destination."""
    dest=Path(destination)
    with closing(_open_read(source)) as src:
        _budget(src)
        # Reserve the destination exclusively; do not truncate an existing file.
        fd=os.open(dest,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
        os.close(fd)
        try:
            deadline=time.monotonic()+10
            def progress(status, remaining, total):
                if time.monotonic()>deadline: raise TimeoutError('snapshot deadline exceeded')
            with closing(sqlite3.connect(dest,timeout=3)) as dst:
                src.backup(dst,pages=128,progress=progress,sleep=.05)
            result=verify_database(dest)
            with dest.open('r+b') as stream: os.fsync(stream.fileno())
            return result
        except BaseException:
            dest.unlink(missing_ok=True)
            raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    check=sub.add_parser('verify'); check.add_argument('source')
    copy=sub.add_parser('snapshot'); copy.add_argument('source'); copy.add_argument('destination')
    recover=sub.add_parser('recover',help='Copy a verified snapshot into a new database');recover.add_argument('source');recover.add_argument('destination')
    args=parser.parse_args()
    try:
        result=verify_database(args.source) if args.action=='verify' else snapshot(args.source,args.destination)
        print(json.dumps(result,indent=2)); return 0
    except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,sqlite3.Error) as exc:
        parser.exit(1,f'OMEGA backup: {exc}\n')


if __name__=='__main__':
    raise SystemExit(main())
