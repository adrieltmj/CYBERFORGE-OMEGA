"""Bounded byte-pair tokenizer and independently trainable embeddings."""
from collections import Counter
import random

MAX_BYTES = 8192
MAX_MERGES = 64


def _bytes(text):
    if not isinstance(text, str) or len(text) > MAX_BYTES:
        raise ValueError('invalid text')
    data = text.encode('utf-8')
    if len(data) > MAX_BYTES:
        raise ValueError('text byte budget exceeded')
    return list(data)


def _merge(ids, pair, token):
    out = []
    i = 0
    while i < len(ids):
        if i+1 < len(ids) and (ids[i], ids[i+1]) == pair:
            out.append(token)
            i += 2
        else:
            out.append(ids[i])
            i += 1
    return out


class BytePairTokenizer:
    def __init__(self, merges=()):
        if not isinstance(merges, (list, tuple)) or len(merges) > MAX_MERGES:
            raise ValueError('invalid merges')
        self._pieces = [bytes([i]) for i in range(256)]
        checked = []
        for pair in merges:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2 or any(type(i) is not int or not 0 <= i < len(self._pieces) for i in pair):
                raise ValueError('invalid merge reference')
            pair = tuple(pair)
            if pair in checked:
                raise ValueError('duplicate merge')
            piece = self._pieces[pair[0]] + self._pieces[pair[1]]
            if len(piece) > MAX_BYTES:
                raise ValueError('token byte budget exceeded')
            checked.append(pair)
            self._pieces.append(piece)
        self.merges = tuple(checked)

    @classmethod
    def fit(cls, text, merges=32):
        if type(merges) is not int or not 0 <= merges <= MAX_MERGES:
            raise ValueError('invalid merge budget')
        ids = _bytes(text)
        pairs = []
        for _ in range(merges):
            counts = Counter(zip(ids, ids[1:]))
            if not counts:
                break
            pair = min(counts, key=lambda p: (-counts[p], p))
            if counts[pair] < 2:
                break
            ids = _merge(ids, pair, 256+len(pairs))
            pairs.append(pair)
        return cls(pairs)

    @property
    def vocab_size(self):
        return len(self._pieces)

    def encode(self, text):
        ids = _bytes(text)
        for i, pair in enumerate(self.merges, 256):
            ids = _merge(ids, pair, i)
        return ids

    def decode(self, ids):
        if not isinstance(ids, (list, tuple)) or len(ids) > MAX_BYTES or any(type(i) is not int or not 0 <= i < self.vocab_size for i in ids):
            raise ValueError('invalid token IDs')
        if sum(len(self._pieces[i]) for i in ids) > MAX_BYTES:
            raise ValueError('decoded byte budget exceeded')
        return b''.join(self._pieces[i] for i in ids).decode('utf-8')

    def state(self):
        return {'schema': 1, 'merges': [list(p) for p in self.merges]}

    @classmethod
    def from_state(cls, state):
        if not isinstance(state, dict) or set(state) != {'schema','merges'} or type(state['schema']) is not int or state['schema'] != 1:
            raise ValueError('invalid tokenizer schema')
        return cls(state['merges'])


class Embeddings:
    """Lookup table with explicit sparse SGD updates; no language training loop."""
    def __init__(self, size, width, seed=42):
        if type(size) is not int or not 1 <= size <= 320 or type(width) is not int or not 1 <= width <= 32 or type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError('invalid embedding configuration')
        self.size, self.width = size, width
        rng = random.Random(seed)
        self._rows = [[rng.uniform(-.1,.1) for _ in range(width)] for _ in range(size)]

    def _ids(self, ids):
        if not isinstance(ids, (list, tuple)) or not 1 <= len(ids) <= 256 or any(type(i) is not int or not 0 <= i < self.size for i in ids):
            raise ValueError('invalid embedding IDs')
        return ids

    def lookup(self, ids):
        return [self._rows[i][:] for i in self._ids(ids)]

    def step(self, ids, gradients, rate=.01):
        ids = self._ids(ids)
        if type(rate) not in (int,float) or not 0 < rate <= 1 or not isinstance(gradients,(list,tuple)) or len(gradients) != len(ids):
            raise ValueError('invalid update')
        total = {}
        for i,g in zip(ids, gradients):
            if not isinstance(g,(list,tuple)) or len(g) != self.width or any(type(x) not in (int,float) or not -1e6 <= x <= 1e6 for x in g):
                raise ValueError('invalid gradient')
            row = total.setdefault(i,[0.]*self.width)
            for j,x in enumerate(g):
                row[j] += x
        pending = {i:[a-rate*b for a,b in zip(self._rows[i],g)] for i,g in total.items()}
        if any(not -1e6 <= x <= 1e6 for row in pending.values() for x in row):
            raise ValueError('embedding budget exceeded')
        for i,row in pending.items():
            self._rows[i] = row

    def state(self):
        return {'schema':1,'size':self.size,'width':self.width,'rows':[r[:] for r in self._rows]}

    @classmethod
    def from_state(cls,state):
        if not isinstance(state,dict) or set(state) != {'schema','size','width','rows'} or type(state['schema']) is not int or state['schema'] != 1:
            raise ValueError('invalid embedding schema')
        model = cls(state['size'],state['width'])
        rows = state['rows']
        if not isinstance(rows,list) or len(rows) != model.size or any(not isinstance(r,list) or len(r) != model.width or any(type(x) not in (int,float) or not -1e6 <= x <= 1e6 for x in r) for r in rows):
            raise ValueError('invalid embedding rows')
        model._rows = [list(map(float,r)) for r in rows]
        return model
