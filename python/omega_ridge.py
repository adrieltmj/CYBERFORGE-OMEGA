"""Bounded ridge regression with an independent evaluation set."""
import math
from omega_qr import least_squares


def _number(x):
    if type(x) not in (int, float) or not -1e6 <= x <= 1e6:
        raise ValueError('invalid numeric value')
    return float(x)


def _dataset(rows, targets, limit, width=None):
    if not isinstance(rows, list) or not 1 <= len(rows) <= limit:
        raise ValueError('invalid row count')
    if not isinstance(rows[0], list) or not 1 <= len(rows[0]) <= 8:
        raise ValueError('invalid feature count')
    n = len(rows[0])
    if width is not None and n != width:
        raise ValueError('incompatible feature count')
    if any(not isinstance(row, list) or len(row) != n for row in rows):
        raise ValueError('ragged dataset')
    if not isinstance(targets, list) or len(targets) != len(rows):
        raise ValueError('invalid targets')
    return [[_number(x) for x in row] for row in rows], [_number(y) for y in targets]


def _metrics(actual, predicted):
    residuals = [p-y for p,y in zip(predicted, actual)]
    sse = math.fsum(e*e for e in residuals)
    mean = math.fsum(actual)/len(actual)
    total = math.fsum((y-mean)**2 for y in actual)
    return {'mae': math.fsum(map(abs,residuals))/len(actual),
            'rmse': math.sqrt(sse/len(actual)),
            'r2': 1-sse/total if total > 0 else None}


def ridge_evaluate(train_rows, train_targets, test_rows, test_targets, alpha=1):
    """Fit sum of squared errors + alpha*||weights||^2, intercept unpenalized."""
    alpha = _number(alpha)
    if not 1e-6 <= alpha <= 1e6:
        raise ValueError('invalid regularization')
    a, y = _dataset(train_rows, train_targets, 112)
    if len(a) < 2:
        raise ValueError('at least two training observations required')
    n = len(a[0])
    b, z = _dataset(test_rows, test_targets, 128, n)
    design = [[1.0]+row for row in a]
    scale = math.sqrt(alpha)
    design += [[0.0]+[scale if i==j else 0.0 for j in range(n)] for i in range(n)]
    fit = least_squares(design, y+[0.0]*n)['solution']
    bias, weights = fit[0], fit[1:]
    def predict(rows):
        return [math.fsum([bias, *(w*x for w,x in zip(weights,row))]) for row in rows]
    prediction = predict(b)
    baseline = math.fsum(y)/len(y)
    return {'method':'ridge-householder-qr', 'alpha':alpha, 'intercept':bias,
            'weights':weights, 'predictions':prediction, 'train_metrics':_metrics(y,predict(a)),
            'test_metrics':_metrics(z,prediction), 'baseline_test_metrics':_metrics(z,[baseline]*len(z)),
            'train_count':len(a), 'test_count':len(b)}
