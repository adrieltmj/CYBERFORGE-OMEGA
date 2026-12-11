"""Compute exact sufficient statistics from a local newline-delimited decimal file.

Fixed-point inputs: at most six decimal places, magnitude <= 1e6.
Memory does not scale with the number of rows except integer accumulator bits.
"""
import argparse
import hashlib
import json
import re
import time
from fractions import Fraction
from pathlib import Path
from omega_autotune import AutoTuner
from omega_input_guard import identity,capture_input,verify_input

SCALE=10**6
MAX_LINE=64
BATCH={'eco':256,'balanced':1024,'performance':4096,'workstation':16384}
PATTERN=re.compile(rb'[+-]?[0-9]{1,7}(?:\.[0-9]{1,6})?')


def parse(raw):
    raw=raw.strip()
    if not PATTERN.fullmatch(raw): raise ValueError('invalid fixed-point sample')
    sign=-1 if raw.startswith(b'-') else 1
    whole,_,fraction=raw.lstrip(b'+-').partition(b'.')
    n=sign*(int(whole)*SCALE+int(fraction.ljust(6,b'0') or b'0'))
    if abs(n)>10**12: raise ValueError('sample magnitude exceeded')
    return n


def ratio(n,d):
    q=Fraction(n,d)
    return str(q)


def stream_statistics(path,tuner=None,*,max_seconds=3600,clock=time.monotonic):
    if type(max_seconds) not in (int,float) or not 0<max_seconds<=86400:
        raise ValueError('invalid time budget')
    tuner=tuner or AutoTuner()
    path=Path(path).resolve();initial=identity(path.stat())
    count=total=squares=0;low=high=None
    digest=hashlib.sha256();started=clock()
    with path.open('rb') as stream:
        opened=capture_input(path,stream,initial)
        while True:
            tune=tuner.snapshot()
            sensors=tune.get('sensors',{})
            temp=sensors.get('cpu_soc_temperature_c')
            battery=sensors.get('battery_percent')
            if (tune.get('energy',{}).get('pause_long_work',False) or 'critical_memory' in tune['reasons'] or
                (type(temp) in (int,float) and temp>=82) or
                (type(battery) in (int,float) and battery<=10 and sensors.get('power_source')!='external')):
                raise ValueError('resource pressure; no partial statistic returned')
            if clock()-started>=max_seconds: raise ValueError('time budget exceeded')
            done=False
            for i in range(BATCH[tune['profile']]):
                if i%256==0 and clock()-started>=max_seconds:
                    raise ValueError('time budget exceeded')
                raw=stream.readline(MAX_LINE+1)
                if not raw: done=True;break
                if len(raw)>MAX_LINE: raise ValueError('sample line too large')
                n=parse(raw);digest.update(raw)
                count+=1;total+=n;squares+=n*n
                low=n if low is None else min(low,n)
                high=n if high is None else max(high,n)
            if done: break
        verify_input(path,stream,opened)
        if clock()-started>=max_seconds: raise ValueError('time budget exceeded')
    if not count: raise ValueError('empty dataset')
    return dict(count=count,source_sha256=digest.hexdigest(),mean=ratio(total,count*SCALE),
                variance=ratio(count*squares-total*total,count*count*SCALE*SCALE),
                minimum=ratio(low,SCALE),maximum=ratio(high,SCALE),
                sum=ratio(total,SCALE),method='exact_fixed_point_streaming_population_statistics',
                output_format='rational_strings',complete=True)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('input');p.add_argument('--seconds',type=float,default=3600)
    args=p.parse_args(argv)
    try:
        print(json.dumps(stream_statistics(args.input,max_seconds=args.seconds),sort_keys=True))
        return 0
    except KeyboardInterrupt: return 130
    except (ValueError,OSError,TypeError,ArithmeticError) as exc:
        p.exit(1,'OMEGA stream: '+str(exc)+'\n')


if __name__=='__main__': raise SystemExit(main())
