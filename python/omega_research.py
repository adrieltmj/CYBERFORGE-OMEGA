"""Bounded paired scientific measurements and reproducible input fingerprints."""
import hashlib
import json
import math
import statistics


def _series(values):
    if not isinstance(values, list) or not 2 <= len(values) <= 128:
        raise ValueError('expected 2 to 128 paired measurements')
    if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 for x in values):
        raise ValueError('invalid measurement')
    return [float(x) for x in values]


def research_compare(baseline, candidate, lower_is_better=True, tie_tolerance=0):
    """Compare aligned measurements descriptively, without causal or significance claims."""
    a, b = _series(baseline), _series(candidate)
    if len(a) != len(b) or type(lower_is_better) is not bool:
        raise ValueError('invalid pairing or direction')
    if type(tie_tolerance) not in (int, float) or not 0 <= tie_tolerance <= 1e6:
        raise ValueError('invalid tie tolerance')
    tolerance = float(tie_tolerance)
    config = {'schema': 1, 'baseline': a, 'candidate': b,
              'lower_is_better': lower_is_better, 'tie_tolerance': tolerance}
    raw = json.dumps(config, sort_keys=True, separators=(',', ':'), allow_nan=False)
    delta = [x-y if lower_is_better else y-x for x,y in zip(a,b)]
    wins = sum(d > tolerance for d in delta)
    losses = sum(d < -tolerance for d in delta)
    return {'method': 'paired-descriptive-v1', 'count': len(a),
            'baseline_mean': statistics.mean(a), 'candidate_mean': statistics.mean(b),
            'mean_improvement': statistics.mean(delta), 'median_improvement': statistics.median(delta),
            'improvement_sample_sd': statistics.stdev(delta), 'wins': wins, 'losses': losses,
            'ties': len(a)-wins-losses, 'improvements': delta,
            'input_sha256': hashlib.sha256(raw.encode('utf-8')).hexdigest()}
