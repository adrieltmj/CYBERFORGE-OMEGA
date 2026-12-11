"""Offline coordinator/worker CLI; transfer files only by an authorized channel."""
import argparse
import json
import os
import secrets
from pathlib import Path
from omega_distributed import split_plan,run_shard,assemble,shard_progress
from omega_autotune import AutoTuner
from omega_cpu_policy import check_admission
from omega_workbench import canonical

MAX_FILE=65536


def read_json(path):
    with Path(path).open('rb') as f:
        raw=f.read(MAX_FILE+1)
    if len(raw)>MAX_FILE: raise ValueError('input file too large')
    return json.loads(raw)


def read_key(path):
    with Path(path).open('rb') as f:
        key=f.read(33)
    if len(key)!=32: raise ValueError('invalid key file')
    return key


def write_new(path,data,private=False):
    path=Path(path)
    flags=os.O_WRONLY|os.O_CREAT|os.O_EXCL
    fd=os.open(path,flags,0o600)
    try:
        with os.fdopen(fd,'wb') as f:
            f.write(data)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def write_json(path,value):
    write_new(path,canonical(value).encode())


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    gen=sub.add_parser('keygen');gen.add_argument('key')
    split=sub.add_parser('split');split.add_argument('plan');split.add_argument('directory')
    split.add_argument('--key',required=True);split.add_argument('--workers',type=int,default=2)
    worker=sub.add_parser('worker');worker.add_argument('task');worker.add_argument('output');worker.add_argument('--key',required=True);worker.add_argument('--protected',action='store_true')
    merge=sub.add_parser('merge');merge.add_argument('manifest');merge.add_argument('output');merge.add_argument('responses',nargs='+');merge.add_argument('--key',required=True)
    progress=sub.add_parser('progress');progress.add_argument('manifest');progress.add_argument('responses',nargs='*');progress.add_argument('--key',required=True)
    args=p.parse_args(argv)
    try:
        if args.action=='keygen':
            write_new(args.key,secrets.token_bytes(32),private=True)
        elif args.action=='split':
            manifest,tasks=split_plan(read_json(args.plan),args.workers,read_key(args.key))
            root=Path(args.directory);root.mkdir(mode=0o700,exist_ok=False)
            created=[]
            try:
                for i,task in enumerate(tasks):
                    path=root/f'task-{i}.json';write_json(path,task);created.append(path)
                path=root/'manifest.json';write_json(path,manifest);created.append(path)
            except BaseException:
                for path in created: path.unlink(missing_ok=True)
                root.rmdir()
                raise
            print(json.dumps(dict(shards=len(tasks),directory=str(root))))
        elif args.action=='worker':
            tuner=AutoTuner() if args.protected else None
            guard=(lambda n:check_admission(tuner.snapshot(),n)) if tuner is not None else None
            write_json(args.output,run_shard(read_json(args.task),read_key(args.key),admission_guard=guard))
        elif args.action=='progress':
            if len(args.responses)>8: raise ValueError('too many responses')
            print(json.dumps(shard_progress(read_json(args.manifest),[read_json(x) for x in args.responses],read_key(args.key)),sort_keys=True))
        else:
            if len(args.responses)>8: raise ValueError('too many responses')
            value=assemble(read_json(args.manifest),[read_json(x) for x in args.responses],read_key(args.key))
            # Keep original report schema available inside the distribution envelope.
            write_json(args.output,value)
        return 0
    except (ValueError,TypeError,ArithmeticError,RecursionError,OSError) as exc:
        p.exit(1,f'OMEGA distributed: {exc}\n')


if __name__=='__main__':
    raise SystemExit(main())
