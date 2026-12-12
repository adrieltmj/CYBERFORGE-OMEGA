"""Explicit bounded matrix CLI benchmark, with independent numerical verification.

Measures end-to-end subprocess wall time, including launch and JSON overhead.
No compilation, CPU frequency changes, GPU access or automatic execution.
"""
import argparse
import hashlib
import json
import math
import platform
import random
import statistics
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'python'))
from omega_bridge import matmul

def benchmark(binary,size=8,repeats=5,*,runner=matmul,clock=time.perf_counter):
    if type(size) is not int or not 1<=size<=11:raise ValueError('size outside CLI input budget')
    if type(repeats) is not int or not 3<=repeats<=15:raise ValueError('invalid repeat count')
    binary=Path(binary)
    if not binary.is_file() or binary.is_symlink():raise ValueError('native executable required')
    h=hashlib.sha256()
    with binary.open('rb') as f:
        for chunk in iter(lambda:f.read(65536),b''):h.update(chunk)
    rng=random.Random(1206)
    a=[[rng.uniform(-1,1) for _ in range(size)] for _ in range(size)]
    b=[[rng.uniform(-1,1) for _ in range(size)] for _ in range(size)]
    cols=list(zip(*b))
    expected=[[math.fsum(x*y for x,y in zip(row,col)) for col in cols] for row in a]
    def checked(result):
        if not isinstance(result,list) or len(result)!=size:raise ValueError('matrix shape mismatch')
        for row,want in zip(result,expected):
            if not isinstance(row,list) or len(row)!=size:raise ValueError('matrix shape mismatch')
            for actual,ref in zip(row,want):
                if type(actual) not in (int,float) or not math.isfinite(actual) or abs(actual-ref)>1e-12*max(1,abs(ref)):
                    raise ValueError('numerical benchmark verification failed')
    checked(runner(a,b,executable=binary)) # warmup, not timed
    times=[]
    for _ in range(repeats):
        start=clock()
        result=runner(a,b,executable=binary)
        elapsed=clock()-start
        if not math.isfinite(elapsed) or elapsed<0:raise ValueError('invalid benchmark clock')
        checked(result);times.append(elapsed)
    return {'schema':1,'architecture':platform.machine(),'system':platform.system(),
            'binary_sha256':h.hexdigest(),'size':size,'repeats':repeats,
            'median_wall_ms':statistics.median(times)*1000,'min_wall_ms':min(times)*1000,
            'max_wall_ms':max(times)*1000,'all_results_verified':True,
            'scope':'CLI end-to-end wall time including process startup','speedup_claimed':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('binary',type=Path);p.add_argument('--size',type=int,default=8)
    p.add_argument('--repeats',type=int,default=5)
    a=p.parse_args()
    print(json.dumps(benchmark(a.binary,a.size,a.repeats),indent=2,allow_nan=False))

if __name__=='__main__':main()
