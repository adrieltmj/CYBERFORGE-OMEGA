"""Operator-managed TITAN cluster; no network connection or automatic scheduling."""
import argparse
import json
import sqlite3
from pathlib import Path
from omega_distributed_cli import read_json,read_key,write_json,write_new
from omega_autotune import AutoTuner
from omega_titan_cluster import Cluster,execute_task

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    for action in ('create','status','export','accept','finalize'):
        x=sub.add_parser(action)
        x.add_argument('database');x.add_argument('--master',required=True)
        if action!='status':x.add_argument('--confirm',action='store_true',required=True)
        if action=='create':
            x.add_argument('plan');x.add_argument('--workers',type=int,default=2)
        if action=='export':
            x.add_argument('shard',type=int);x.add_argument('task');x.add_argument('node_key')
        if action=='accept':x.add_argument('result')
        if action=='finalize':x.add_argument('output')
    w=sub.add_parser('worker');w.add_argument('task');w.add_argument('output')
    w.add_argument('--node-key',required=True);w.add_argument('--confirm',action='store_true',required=True)
    a=p.parse_args(argv)
    try:
        if a.action=='worker':
            write_json(a.output,execute_task(read_json(a.task),read_key(a.node_key),AutoTuner(),a.confirm))
            result=dict(executed=True,remote_called=False)
        else:
            master=read_key(a.master)
            if a.action=='create':
                c=Cluster.create(a.database,master,read_json(a.plan),a.workers,a.confirm)
            else:c=Cluster(a.database,master)
            if a.action in ('create','status'):result=c.status()
            elif a.action=='export':
                task,key=c.export_task(a.shard,a.confirm)
                write_json(a.task,task)
                try:write_new(a.node_key,key,private=True)
                except BaseException:
                    Path(a.task).unlink(missing_ok=True);raise
                result=dict(shard=a.shard,exported=True,automatic_transfer=False)
            elif a.action=='accept':result=c.accept(read_json(a.result),a.confirm)
            else:
                write_json(a.output,c.finalize(a.confirm));result=dict(assembled=True)
        print(json.dumps(result,sort_keys=True));return 0
    except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,sqlite3.Error) as exc:
        p.exit(1,'TITAN cluster: '+str(exc)+'\n')

if __name__=='__main__':raise SystemExit(main())
