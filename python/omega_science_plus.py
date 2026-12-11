"""Bounded CPU science extensions; no external data or executable inputs."""
import math
import random
import statistics
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from prometheus_resume import linear_fit, _data


def _values(values, minimum=1):
    if not isinstance(values,list) or not minimum<=len(values)<=128 or any(type(x) not in (int,float) or not -1e6<=x<=1e6 for x in values):
        raise ValueError('invalid values')
    return list(map(float,values))


def exact_polynomial(coefficients, numerator, denominator=1):
    if not isinstance(coefficients,list) or not 1<=len(coefficients)<=32 or any(type(x) is not int or abs(x)>1000000 for x in coefficients+[numerator,denominator]) or denominator==0:
        raise ValueError('invalid rational polynomial')
    x=Fraction(numerator,denominator); y=Fraction(0); d=Fraction(0)
    for c in reversed(coefficients):
        d=d*x+y; y=y*x+c
    return {'value':str(y),'derivative':str(d)}


def heat_diffusion(initial, ratio=.25, steps=100):
    return _heat_diffusion(initial,ratio,steps)


def _heat_diffusion(initial, ratio=.25, steps=100, *, progress=None):
    """Explicit 1D diffusion with fixed endpoint temperatures; ratio = alpha*dt/dx^2."""
    u=_values(initial,3)
    if type(ratio) not in (int,float) or not 0<ratio<=.5 or type(steps) is not int or not 1<=steps<=512:
        raise ValueError('invalid diffusion budget')
    if progress is not None: progress(0,steps,u)
    for step in range(1,steps+1):
        u=[u[0]]+[(1-2*ratio)*u[i]+ratio*(u[i-1]+u[i+1]) for i in range(1,len(u)-1)]+[u[-1]]
        if progress is not None and (step%((steps+15)//16)==0 or step==steps): progress(step,steps,u)
    return {'temperature':u,'minimum':min(u),'maximum':max(u),'steps':steps}


def bootstrap_mean(values, repetitions=256, seed=0):
    """Seeded percentile interval for a sample mean; not a coverage guarantee."""
    x=_values(values,2)
    if type(repetitions) is not int or not 32<=repetitions<=1024 or type(seed) is not int or not 0<=seed<2**32:
        raise ValueError('invalid bootstrap budget')
    rng=random.Random(seed); n=len(x)
    means=sorted(math.fsum(rng.choices(x,k=n))/n for _ in range(repetitions))
    return {'mean':statistics.mean(x),'lower':means[int(.025*(repetitions-1))], 'upper':means[int(.975*(repetitions-1))],'repetitions':repetitions,'seed':seed}


def evaluate_linear(train_rows, train_targets, test_rows, test_targets, epochs=200):
    """Fit on training rows only, evaluate on disjoint feature rows."""
    x,y=_data(train_rows,train_targets); tx,ty=_data(test_rows,test_targets)
    if len(x[0])!=len(tx[0]) or set(map(tuple,x)) & set(map(tuple,tx)):
        raise ValueError('overlapping rows or different feature widths')
    model=linear_fit(x,y,epochs=epochs)
    predictions=[math.fsum(a*b for a,b in zip(r,model['weights']))+model['bias'] for r in tx]
    return {'training_mse':model['training_mse_after'],'test_mse':math.fsum((a-b)**2 for a,b in zip(predictions,ty))/len(ty),'predictions':predictions,'test_count':len(ty)}


def batch_statistics(samples, workers=2):
    """Ordered independent CPU tasks; threading is not a speedup guarantee."""
    if not isinstance(samples,list) or not 1<=len(samples)<=8 or type(workers) is not int or not 1<=workers<=4:
        raise ValueError('invalid batch budget')
    rows=[_values(x) for x in samples]
    def stats(x): return {'mean':statistics.mean(x),'variance':statistics.pvariance(x)}
    if workers == 1 or len(rows) == 1:
        return {'results':[stats(x) for x in rows],'workers':workers}
    with ThreadPoolExecutor(max_workers=workers) as pool:
        return {'results':list(pool.map(stats,rows)),'workers':workers}
