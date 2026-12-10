"""Bounded validation-driven training and a local model registry."""
import hashlib
import json
import sqlite3
from contextlib import closing
from prometheus import Classifier, MAX_WORK, _integer, _number


def fit(model, train_rows, train_labels, validation_rows, validation_labels,
        epochs=200, patience=15, rate=.1, seed=7, min_delta=1e-6):
    """Train a copy, restore best validation checkpoint; never mutate the input model."""
    if not isinstance(model, Classifier):
        raise TypeError('expected Classifier')
    train, labels = model._dataset(train_rows, train_labels)
    valid, targets = model._dataset(validation_rows, validation_labels)
    if set(map(tuple, train)) & set(map(tuple, valid)):
        raise ValueError('training and validation inputs overlap')
    _integer(epochs, 1, 3000)
    _integer(patience, 1, epochs)
    _integer(seed, 0, 2**32-1)
    rate = _number(rate, 1.)
    min_delta = _number(min_delta, 1.)
    if rate <= 0 or min_delta < 0 or epochs*(2*len(train)+len(valid))*model.inputs*model.hidden > MAX_WORK:
        raise ValueError('invalid settings or work budget exceeded')
    candidate = Classifier.from_state(model.state())
    initial = candidate.evaluate(valid, targets)
    best, best_state, best_epoch = initial, candidate.state(), 0
    stale = 0
    for epoch in range(1, epochs+1):
        candidate.train(train, labels, epochs=1, rate=rate, seed=(seed+epoch) % 2**32)
        metrics = candidate.evaluate(valid, targets)
        if metrics['loss'] < best['loss']-min_delta:
            best, best_state, best_epoch = metrics, candidate.state(), epoch
            stale = 0
        else:
            stale += 1
        if stale >= patience:
            break
    result = Classifier.from_state(best_state)
    return result, {'initial_validation': initial, 'best_validation': best,
                    'best_epoch': best_epoch, 'epochs_run': epoch,
                    'early_stopped': epoch < epochs}


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def _hash(value):
    return hashlib.sha256(value.encode('utf-8')).hexdigest()


class ModelRegistry:
    """Immutable-by-API model snapshots; explicit evaluation and selection by ID."""
    def __init__(self, path):
        self.path = path
        with closing(self._connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS models (id TEXT PRIMARY KEY, state TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')

    def _connect(self):
        return sqlite3.connect(self.path, timeout=5)

    def save(self, model):
        payload = _encode(Classifier.from_state(model.state()).state())
        key = _hash(payload)
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT state FROM models WHERE id=?', (key,)).fetchone()
            if row is not None:
                if row[0] != payload:
                    raise ValueError('model integrity mismatch')
                return key
            if db.execute('SELECT COUNT(*) FROM models').fetchone()[0] >= 64:
                raise ValueError('registry capacity reached')
            db.execute('INSERT INTO models(id,state) VALUES (?,?)', (key,payload))
        return key

    def load(self, key):
        if not isinstance(key, str) or len(key) != 64:
            raise ValueError('invalid model ID')
        with closing(self._connect()) as db:
            row = db.execute('SELECT state FROM models WHERE id=?', (key,)).fetchone()
        if row is None:
            raise KeyError(key)
        if _hash(row[0]) != key:
            raise ValueError('model integrity mismatch')
        return Classifier.from_state(json.loads(row[0]))

    def compare(self, first, second, rows, labels):
        a, b = self.load(first), self.load(second)
        return {'first': a.evaluate(rows, labels), 'second': b.evaluate(rows, labels)}
