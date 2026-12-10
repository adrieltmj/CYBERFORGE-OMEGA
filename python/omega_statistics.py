"""Bounded descriptive and probabilistic scientific statistics."""
import math
import statistics


def _number(value):
    if type(value) not in (int, float) or not -1e6 <= value <= 1e6:
        raise ValueError('invalid finite numeric value')
    return float(value)


def multivariate_stats(rows, sample=True):
    """Rows are observations; undefined correlations are returned as null."""
    if type(sample) is not bool or not isinstance(rows, list) or not 2 <= len(rows) <= 128:
        raise ValueError('invalid observations or sample flag')
    if not isinstance(rows[0], list) or not 1 <= len(rows[0]) <= 16:
        raise ValueError('invalid variable count')
    width = len(rows[0])
    if any(not isinstance(row, list) or len(row) != width for row in rows):
        raise ValueError('ragged observations')
    columns = list(zip(*[[_number(x) for x in row] for row in rows]))
    means = [statistics.mean(col) for col in columns]
    # Center relative to the first observation to avoid loss of tiny differences
    # around a large common offset, then scale for robust correlations.
    centered = []
    for col in columns:
        shifted = [x-col[0] for x in col]
        center = math.fsum(shifted)/len(rows)
        centered.append([x-center for x in shifted])
    scaled = []
    for col in centered:
        scale = max(map(abs, col))
        scaled.append([x/scale for x in col] if scale else None)
    norms = [math.sqrt(math.fsum(x*x for x in col)) if col is not None else None for col in scaled]
    covariance = [[0.0]*width for _ in range(width)]
    correlation = [[None]*width for _ in range(width)]
    denom = len(rows)-int(sample)
    for i in range(width):
        for j in range(i, width):
            cov = math.fsum(x*y for x,y in zip(centered[i], centered[j]))/denom
            covariance[i][j] = covariance[j][i] = cov
            if norms[i] and norms[j]:
                r = 1.0 if i == j else math.fsum(x*y for x,y in zip(scaled[i],scaled[j]))/(norms[i]*norms[j])
                correlation[i][j] = correlation[j][i] = max(-1.0, min(1.0, r))
    return {'count': len(rows), 'variables': width, 'sample': sample, 'means': means,
            'covariance': covariance, 'correlation': correlation}


def normal_probability(x, mean=0, sigma=1):
    """Normal PDF, lower and upper tail; compute tails independently."""
    x, mean, sigma = map(_number, (x, mean, sigma))
    if not 1e-12 <= sigma <= 1e6:
        raise ValueError('invalid standard deviation')
    z = (x-mean)/sigma
    return {'z': z, 'pdf': math.exp(-0.5*z*z)/(sigma*math.sqrt(2*math.pi)),
            'cdf': 0.5*math.erfc(-z/math.sqrt(2)), 'survival': 0.5*math.erfc(z/math.sqrt(2))}


def wilson_interval(successes, trials, confidence=0.95):
    """Approximate two-sided Wilson score interval for an IID binomial proportion."""
    if type(trials) is not int or not 1 <= trials <= 1000000 or type(successes) is not int or not 0 <= successes <= trials:
        raise ValueError('invalid binomial counts')
    confidence = _number(confidence)
    if not 0.5 <= confidence <= 0.999:
        raise ValueError('invalid confidence level')
    p = successes/trials
    z = statistics.NormalDist().inv_cdf((1+confidence)/2)
    q = z*z/trials
    center = (p+q/2)/(1+q)
    half = z*math.sqrt(p*(1-p)/trials+q/(4*trials))/(1+q)
    return {'proportion': p, 'confidence': confidence, 'lower': 0.0 if successes == 0 else max(0.0,center-half),
            'upper': 1.0 if successes == trials else min(1.0,center+half), 'method': 'wilson-score'}
