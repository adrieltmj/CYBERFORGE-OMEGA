"""TITAN local disk-backed statistics; explicit files and cooperative budgets."""
import argparse
import json
import sqlite3
from omega_autotune import AutoTuner
from omega_titan_memory import DiskStatistics

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    for action in ('create','status','run','result'):
        x=sub.add_parser(action);x.add_argument('database')
        if action!='status':x.add_argument('--confirm',action='store_true',required=True)
        if action=='create':x.add_argument('source')
        if action in ('run','result'):x.add_argument('--seconds',type=float,default=10)
        if action=='run':
            x.add_argument('--expected-sha256',required=True);x.add_argument('--chunks',type=int,default=16)
    a=p.parse_args(argv)
    try:
        if a.action=='create':r=DiskStatistics.create(a.database,a.source,a.confirm).status()
        else:
            engine=DiskStatistics(a.database)
            if a.action=='status':r=engine.status()
            elif a.action=='run':r=engine.run(AutoTuner(),a.expected_sha256,a.chunks,a.seconds,a.confirm)
            else:r=engine.result(AutoTuner(),a.seconds,a.confirm)
        print(json.dumps(r,sort_keys=True));return 0
    except KeyboardInterrupt:return 130
    except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,sqlite3.Error) as exc:
        p.exit(1,'TITAN memory: '+str(exc)+'\n')

if __name__=='__main__':raise SystemExit(main())
