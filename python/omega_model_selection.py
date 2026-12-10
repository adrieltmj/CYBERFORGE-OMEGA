"""Bounded seeded cross-validation for scientific ridge regression."""
import math
import random
from omega_ridge import ridge_evaluate, _dataset, _number


def ridge_select(train_rows, train_targets, test_rows, test_targets, alphas=None, folds=4, seed=76):
    """Select by pooled out-of-fold RMSE, then refit and evaluate once."""
    a, y = _dataset(train_rows, train_targets, 112)
    n = len(a)
    b, z = _dataset(test_rows, test_targets, 128, len(a[0]))
    if type(folds) is not int or not 2 <= folds <= min(5, n) or n < 4:
        raise ValueError('invalid cross-validation folds')
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError('invalid seed')
    if alphas is None:
        alphas = [.01, .1, 1, 10]
    if not isinstance(alphas, list) or not 1 <= len(alphas) <= 6:
        raise ValueError('invalid candidate count')
    candidates = [_number(x) for x in alphas]
    if any(not 1e-6 <= x <= 1e6 for x in candidates) or len(set(candidates)) != len(candidates):
        raise ValueError('invalid or duplicate candidate')
    order = list(range(n))
    random.Random(seed).shuffle(order)
    splits = [order[i::folds] for i in range(folds)]
    scores = []
    for alpha in sorted(candidates):
        errors = []
        fold_rmse = []
        for valid in splits:
            held = set(valid)
            fit = [i for i in range(n) if i not in held]
            r = ridge_evaluate([a[i] for i in fit], [y[i] for i in fit],
                               [a[i] for i in valid], [y[i] for i in valid], alpha)
            errors.extend((p-y[i])**2 for p,i in zip(r['predictions'],valid))
            fold_rmse.append(r['test_metrics']['rmse'])
        scores.append({'alpha':alpha,'cv_rmse':math.sqrt(math.fsum(errors)/n),
                       'fold_rmse':fold_rmse})
    best = min(scores,key=lambda s:(s['cv_rmse'],s['alpha']))
    return {'method':'seeded-kfold-ridge','seed':seed,'folds':folds,
            'fold_sizes':[len(s) for s in splits],'candidates':scores,
            'selected_alpha':best['alpha'],'selected_cv_rmse':best['cv_rmse'],
            'evaluation':ridge_evaluate(a,y,b,z,best['alpha'])}
