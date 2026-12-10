"""Bounded mini-batch Adam training and feature diagnostics."""
import math
import random
import statistics
from prometheus import Classifier, MAX_WORK, _integer, _number, _sigmoid
from prometheus_math import Adam, binary_metrics


def _features(rows):
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= 512:
        raise ValueError('invalid feature count')
    if not isinstance(rows[0], (list, tuple)) or not 1 <= len(rows[0]) <= 32:
        raise ValueError('invalid feature width')
    width = len(rows[0])
    if any(not isinstance(r, (list, tuple)) or len(r) != width for r in rows):
        raise ValueError('ragged features')
    return [[_number(x, 1e6) for x in r] for r in rows]


class Standardizer:
    """Fit only on training features; constant columns use unit scale."""
    def __init__(self, rows):
        columns = list(zip(*_features(rows)))
        self.mean = tuple(statistics.mean(c) for c in columns)
        self.scale = tuple(statistics.pstdev(c) or 1. for c in columns)

    def transform(self, rows):
        rows = _features(rows)
        if len(rows[0]) != len(self.mean):
            raise ValueError('feature width changed')
        return [[_number((x-m)/s, 10.) for x,m,s in zip(r,self.mean,self.scale)] for r in rows]


def mean_shift(reference, observed, threshold=1.):
    """Descriptive standardized mean shift; not a statistical significance test."""
    ref, obs = _features(reference), _features(observed)
    threshold = _number(threshold, 100.)
    if threshold <= 0 or len(ref[0]) != len(obs[0]):
        raise ValueError('invalid shift settings')
    result = []
    for a,b in zip(zip(*ref),zip(*obs)):
        delta = abs(statistics.mean(b)-statistics.mean(a))
        sd = statistics.pstdev(a)
        shift = delta/sd if sd else (0. if delta == 0 else None)
        result.append({'shift':shift,'flag':shift is None or shift >= threshold})
    return result


def _pack(model):
    return [x for row in model.w for x in row]+model.b+model.v+[model.c]


def _unpack(model, p):
    n,h = model.inputs,model.hidden
    model.w = [p[j*n:(j+1)*n] for j in range(h)]
    model.b = p[n*h:n*h+h]
    model.v = p[n*h+h:n*h+2*h]
    model.c = p[-1]


def _gradient(model, row, label):
    h,z = model._forward(row)
    d = _sigmoid(z)-label
    dh = [d*v*(1-a*a) for v,a in zip(model.v,h)]
    return [g*x for g in dh for x in row]+dh+[d*a for a in h]+[d]


def train_adam(model, rows, labels, epochs=200, rate=.03, batch_size=4, seed=7, l2=0.):
    """Return a trained copy and metrics. The input model is never updated."""
    if not isinstance(model, Classifier):
        raise TypeError('expected Classifier')
    rows, labels = model._dataset(rows,labels)
    _integer(epochs,1,3000)
    _integer(batch_size,1,512)
    _integer(seed,0,2**32-1)
    l2 = _number(l2,1.)
    if l2 < 0 or epochs*len(rows)*(model.inputs*model.hidden+2*model.hidden+1) > MAX_WORK:
        raise ValueError('invalid regularization or work budget exceeded')
    candidate = Classifier.from_state(model.state())
    p = _pack(candidate)
    opt = Adam(len(p),rate=rate)
    rng = random.Random(seed)
    order = list(range(len(rows)))
    before = candidate.evaluate(rows,labels)
    n,h = candidate.inputs,candidate.hidden
    for _ in range(epochs):
        rng.shuffle(order)
        for start in range(0,len(order),batch_size):
            batch = order[start:start+batch_size]
            g = [0.]*len(p)
            for i in batch:
                for j,v in enumerate(_gradient(candidate,rows[i],labels[i])):
                    g[j] += v
            g = [v/len(batch)+ (l2*p[j] if j<n*h or n*h+h<=j<n*h+2*h else 0.) for j,v in enumerate(g)]
            p = opt.step(p,g)
            _unpack(candidate,p)
    candidate = Classifier.from_state(candidate.state())
    return candidate, {'before':before,'after':candidate.evaluate(rows,labels),
                       'metrics':binary_metrics(labels,[candidate.predict(x) for x in rows]),
                       'epochs':epochs,'optimizer_steps':opt.steps}
