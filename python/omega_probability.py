"""Bounded probability distributions and known-variance mean inference."""
import math
import statistics

MAX_TRIALS = 256
MAX_POISSON_COUNT = 512
POISSON_SUM_LIMIT = 1024


def _number(value, low, high):
    if type(value) not in (int, float) or not low <= value <= high:
        raise ValueError('invalid finite probability input')
    return float(value)


def _count(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('invalid count')
    return value


def _sum_probabilities(values):
    return min(1.0, max(0.0, math.fsum(values)))


def binomial_probability(trials, successes, probability):
    """PMF, P(X <= k), P(X > k); sum both tails independently."""
    n = _count(trials, 0, MAX_TRIALS)
    k = _count(successes, 0, n)
    p = _number(probability, 0, 1)
    if p == 0 or p == 1:
        outcome = n if p == 1 else 0
        pmf = float(k == outcome)
        cdf = float(outcome <= k)
        survival = float(outcome > k)
    else:
        lp, lq = math.log(p), math.log1p(-p)
        masses = [math.exp(math.log(math.comb(n, i)) + i*lp + (n-i)*lq)
                  for i in range(n+1)]
        pmf = min(1.0, masses[k])
        cdf = _sum_probabilities(masses[:k+1])
        survival = _sum_probabilities(masses[k+1:])
    return {'pmf': pmf, 'cdf': cdf, 'survival': survival,
            'mean': n*p, 'variance': n*p*(1-p), 'trials': n}


def poisson_probability(rate, count):
    """Poisson PMF and independent tails, with bounded upper-tail summation.

    For rates <=100, omitted mass above 1024 is below binary64 precision.
    Results may underflow for extremely rare events.
    """
    rate = _number(rate, 0, 100)
    k = _count(count, 0, MAX_POISSON_COUNT)
    if rate == 0:
        pmf, cdf, survival = float(k == 0), 1.0, 0.0
    else:
        log_rate = math.log(rate)
        def mass(i):
            return math.exp(-rate+i*log_rate-math.lgamma(i+1))
        pmf = min(1.0, mass(k))
        cdf = _sum_probabilities(mass(i) for i in range(k+1))
        survival = _sum_probabilities(mass(i) for i in range(k+1, POISSON_SUM_LIMIT+1))
    return {'pmf': pmf, 'cdf': cdf, 'survival': survival,
            'mean': rate, 'variance': rate, 'count': k,
            'tail_sum_limit': POISSON_SUM_LIMIT}


def normal_mean_interval(values, known_sigma, confidence=0.95):
    """Two-sided z interval for an IID normal population with known sigma.

    Sigma must be supplied independently, not estimated from these values.
    This is not an interval for a future observation.
    """
    if not isinstance(values, list) or not 1 <= len(values) <= 128:
        raise ValueError('invalid sample size')
    sample = [_number(v, -1e6, 1e6) for v in values]
    sigma = _number(known_sigma, 1e-12, 1e6)
    confidence = _number(confidence, 0.5, 0.999)
    mean = statistics.mean(sample)
    se = sigma/math.sqrt(len(sample))
    z = statistics.NormalDist().inv_cdf((1+confidence)/2)
    margin = z*se
    return {'count': len(sample), 'mean': mean, 'known_sigma': sigma,
            'standard_error': se, 'confidence': confidence,
            'lower': mean-margin, 'upper': mean+margin,
            'method': 'normal_known_sigma', 'assumption': 'iid_normal_known_sigma'}
