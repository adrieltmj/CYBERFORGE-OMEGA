"""Local, non-overwriting SQLite snapshot and verification utility."""
import argparse
import hashlib
import json
import sqlite3
import time
from contextlib import closing
from pathlib import Path
from omega_knowledge import restore_model
from omega_table_registry import verify_table_registry
from omega_table_governance import verify_governance
from omega_atlas_workers import verify_worker_registry
from omega_atlas_recovery import verify_recovery_registry
from omega_atlas_receipts import verify_receipt_ledger
from omega_studio_projects import verify_projects
from omega_task_integrity import validate_task_metadata, validate_queued_plan
from omega_workbench import verify_report, canonical


def _unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:
            raise ValueError('duplicate JSON key')
        result[key]=value
    return result


def _reject_constant(value):
    raise ValueError('nonfinite JSON constant')

MAX_BYTES = 64 * 1024 * 1024


def _open_read(path):
    return sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro', uri=True, timeout=3)


def _budget(db):
    pages=db.execute('PRAGMA page_count').fetchone()[0]
    size=db.execute('PRAGMA page_size').fetchone()[0]
    if pages*size>MAX_BYTES:
        raise ValueError('database size budget exceeded')


def _payload(raw, digest):
    if not isinstance(raw,str) or len(raw.encode())>65536 or hashlib.sha256(raw.encode()).hexdigest()!=digest:
        raise ValueError('payload checksum mismatch')
    value=json.loads(raw,object_pairs_hook=_unique,parse_constant=_reject_constant)
    canonical(value)
    return value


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
                if kind=='plan' and not verify_report(value): raise ValueError('plan checksum mismatch')
            counts[kind]=len(rows)
        if db.execute('SELECT COUNT(*) FROM omega_reports').fetchone()[0]!=sum(counts.values()):
            raise ValueError('unknown report kind')
        tasks=db.execute('SELECT state,plan,digest,operations,priority,errors,report_sha FROM atlas_tasks LIMIT 41').fetchall()
        pending=0
        for state,raw,digest,operations,priority,errors,report_sha in tasks:
            validate_task_metadata(state,operations,priority,errors,report_sha)
            if state=='queued':
                pending+=1
                validate_queued_plan(raw, digest, operations)
            elif state not in ('completed','partial','failed','cancelled') or raw is not None or digest is not None:
                raise ValueError('invalid task state')
        if pending>8 or len(tasks)-pending>32: raise ValueError('task retention exceeded')
        models=db.execute('SELECT id,payload FROM omega_models LIMIT 17').fetchall()
        if len(models)>16: raise ValueError('model retention exceeded')
        for key,raw in models:
            if not isinstance(raw,str) or len(raw.encode())>65536: raise ValueError('model size exceeded')
            value=json.loads(raw); restore_model(value)
            if value['sha256']!=key: raise ValueError('model fingerprint mismatch')
        tables = verify_table_registry(db)
        histories = verify_governance(db,tables)
        experiments = verify_projects(db)
        return {'reports':counts,'queued_tasks':pending,'finished_tasks':len(tasks)-pending,'models':len(models),'tables':len(tables),'datasets':len(histories),'dataset_versions':sum(map(len,histories.values())),'workers':len(verify_worker_registry(db)),'recovery_jobs':len(verify_recovery_registry(db)),'receipt_channels':len(verify_receipt_ledger(db)),'projects':len({p for p,_ in experiments}),'experiments':len(experiments),'experiment_revisions':sum(map(len,experiments.values()))}


def snapshot(source, destination):
    """Create a verified new snapshot, never overwrite a destination."""
    dest=Path(destination)
    with closing(_open_read(source)) as src:
        _budget(src)
        # Reserve the destination exclusively; do not truncate an existing file.
        with dest.open('xb'): pass
        try:
            deadline=time.monotonic()+10
            def progress(status, remaining, total):
                if time.monotonic()>deadline: raise TimeoutError('snapshot deadline exceeded')
            with closing(sqlite3.connect(dest,timeout=3)) as dst:
                src.backup(dst,pages=128,progress=progress,sleep=.05)
            return verify_database(dest)
        except BaseException:
            dest.unlink(missing_ok=True)
            raise


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    check=sub.add_parser('verify'); check.add_argument('source')
    copy=sub.add_parser('snapshot'); copy.add_argument('source'); copy.add_argument('destination')
    args=parser.parse_args()
    try:
        result=verify_database(args.source) if args.action=='verify' else snapshot(args.source,args.destination)
        print(json.dumps(result,indent=2)); return 0
    except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,sqlite3.Error) as exc:
        parser.exit(1,f'OMEGA backup: {exc}\n')


if __name__=='__main__':
    raise SystemExit(main())
