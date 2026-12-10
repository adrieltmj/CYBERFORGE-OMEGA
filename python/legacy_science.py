"""Bounded numerical experiments with explicit reproducibility."""
import math
import random
import statistics


def numbers(values, minimum=1, maximum=10000):
    if not isinstance(values, (list, tuple)) or not minimum <= len(values) <= maximum:
        raise ValueError('Invalid sample size')
    if any(type(v) not in (int, float) or abs(v)>1e100 or not math.isfinite(v) for v in values):
        raise ValueError('Expected finite, bounded numbers')
    return [float(v) for v in values]


def describe(values):
    a = numbers(values)
    return dict(n=len(a), mean=statistics.mean(a), median=statistics.median(a),
                stdev=statistics.pstdev(a), minimum=min(a), maximum=max(a))


def regression(x, y):
    x, y = numbers(x, 2), numbers(y, 2)
    if len(x) != len(y) or min(x) == max(x):
        raise ValueError('Unmatched samples or constant predictor')
    fit = statistics.linear_regression(x, y)
    residual = sum((b-(fit.slope*a+fit.intercept))**2 for a,b in zip(x,y))
    mean_y = statistics.mean(y)
    total = sum((b-mean_y)**2 for b in y)
    return dict(slope=fit.slope, intercept=fit.intercept, r2=None if total==0 else 1-residual/total)


def monte_carlo_pi(samples=10000, seed=42):
    if type(samples) is not int or not 100 <= samples <= 200000 or type(seed) is not int:
        raise ValueError('Invalid experiment parameters')
    rng=random.Random(seed)
    count=sum(rng.random()**2+rng.random()**2 <= 1 for _ in range(samples))
    p=count/samples
    return dict(estimate=4*p, standard_error=4*math.sqrt(p*(1-p)/samples), samples=samples, seed=seed)


def integrate_polynomial(coefficients, start, end, steps=1000):
    c=numbers(coefficients, maximum=20); a,b=numbers([start,end])
    if max(abs(a),abs(b))>1000 or max(map(abs,c))>1e12 or type(steps) is not int or not 1<=steps<=20000:
        raise ValueError('Integration parameters outside supported bounds')
    def f(x):
        result=0.
        for k in reversed(c): result=result*x+k
        return result
    h=(b-a)/steps
    return h*(0.5*(f(a)+f(b))+sum(f(a+i*h) for i in range(1,steps)))


def solve_linear(a,b):
    b=numbers(b, maximum=32); n=len(b)
    if not isinstance(a,(list,tuple)) or len(a)!=n: raise ValueError('Expected square matrix')
    rows=[numbers(row, n, n)+[v] for row,v in zip(a,b)]
    scale=max(abs(x) for row in rows for x in row[:-1])
    for j in range(n):
        p=max(range(j,n),key=lambda i:abs(rows[i][j]))
        if abs(rows[p][j])<=scale*1e-12: raise ValueError('Singular or ill-conditioned matrix')
        rows[j],rows[p]=rows[p],rows[j]
        pivot=rows[j][j]; rows[j]=[x/pivot for x in rows[j]]
        for i in range(n):
            if i!=j:
                k=rows[i][j]; rows[i]=[x-k*y for x,y in zip(rows[i],rows[j])]
    return [row[-1] for row in rows]


def bootstrap_mean(values, samples=1000, seed=42):
    """Percentile bootstrap interval; approximate, assumes independent observations."""
    a=numbers(values,2,2000)
    if type(samples) is not int or not 100<=samples<=10000 or samples*len(a)>2_000_000 or type(seed) is not int:
        raise ValueError('Bootstrap work budget exceeded or invalid parameters')
    rng=random.Random(seed)
    means=sorted(sum(rng.choices(a,k=len(a)))/len(a) for _ in range(samples))
    return {'mean':statistics.mean(a),'interval_95':[means[math.floor(.025*(samples-1))],means[math.ceil(.975*(samples-1))]],'samples':samples,'seed':seed,'method':'percentile bootstrap; independent observations assumed'}


def spectrum(values):
    """Single-sided DFT magnitude for evenly sampled, real-valued data."""
    a=numbers(values,2,1024); n=len(a); bins=[]
    for k in range(n//2+1):
        re=sum(v*math.cos(2*math.pi*k*j/n) for j,v in enumerate(a))
        im=-sum(v*math.sin(2*math.pi*k*j/n) for j,v in enumerate(a))
        amplitude=math.hypot(re,im)/n
        if k!=0 and not (n%2==0 and k==n//2): amplitude*=2
        bins.append({'frequency_cycles_per_sample':k/n,'amplitude':amplitude})
    return {'samples':n,'bins':bins}
