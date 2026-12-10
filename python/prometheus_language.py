"""Bounded character bigram baseline for reproducible language experiments."""
import math
import random
from dataclasses import dataclass

MAX_TEXT = 32768
MAX_VOCAB = 64


def _text(text, minimum=1):
    if not isinstance(text, str) or not minimum <= len(text) <= MAX_TEXT:
        raise ValueError('invalid text length')
    return text


@dataclass(frozen=True)
class BigramModel:
    vocab: tuple
    counts: tuple

    def __post_init__(self):
        if not isinstance(self.vocab, tuple) or not 1 <= len(self.vocab) <= MAX_VOCAB or any(not isinstance(c, str) or len(c) != 1 for c in self.vocab) or len(set(self.vocab)) != len(self.vocab):
            raise ValueError('invalid vocabulary')
        n = len(self.vocab)
        if not isinstance(self.counts, tuple) or len(self.counts) != n or any(not isinstance(r, tuple) or len(r) != n or any(type(x) is not int or not 0 <= x < MAX_TEXT for x in r) for r in self.counts):
            raise ValueError('invalid count matrix')
        if not 1 <= sum(map(sum, self.counts)) < MAX_TEXT:
            raise ValueError('invalid training count')

    @classmethod
    def fit(cls, text):
        text = _text(text, 2)
        vocab = tuple(sorted(set(text)))
        if len(vocab) > MAX_VOCAB:
            raise ValueError('vocabulary budget exceeded')
        ids = {c: i for i, c in enumerate(vocab)}
        counts = [[0]*len(vocab) for _ in vocab]
        for a, b in zip(text, text[1:]):
            counts[ids[a]][ids[b]] += 1
        return cls(vocab, tuple(map(tuple, counts)))

    def encode(self, text):
        text = _text(text)
        ids = {c: i for i, c in enumerate(self.vocab)}
        try:
            return [ids[c] for c in text]
        except KeyError as exc:
            raise ValueError('character outside vocabulary') from exc

    def decode(self, ids):
        if not isinstance(ids, (list, tuple)) or not 1 <= len(ids) <= MAX_TEXT or any(type(i) is not int or not 0 <= i < len(self.vocab) for i in ids):
            raise ValueError('invalid token sequence')
        return ''.join(self.vocab[i] for i in ids)

    def probabilities(self, character):
        if not isinstance(character, str) or len(character) != 1:
            raise ValueError('expected one character')
        row = self.counts[self.encode(character)[0]]
        total = sum(row)+len(row)
        return tuple((x+1)/total for x in row)

    def evaluate(self, text):
        ids = self.encode(_text(text, 2))
        loss = math.fsum(-math.log((self.counts[a][b]+1)/(sum(self.counts[a])+len(self.vocab))) for a,b in zip(ids, ids[1:]))/(len(ids)-1)
        return {'tokens': len(ids)-1, 'loss': loss, 'perplexity': math.exp(loss), 'uniform_perplexity': len(self.vocab)}

    def generate(self, prefix, steps=32, seed=42):
        self.encode(prefix)
        if type(steps) is not int or not 0 <= steps <= 256 or len(prefix)+steps > MAX_TEXT or type(seed) is not int or not 0 <= seed < 2**32:
            raise ValueError('invalid generation budget')
        rng = random.Random(seed)
        result = list(prefix)
        for _ in range(steps):
            result.append(rng.choices(self.vocab, weights=self.probabilities(result[-1]), k=1)[0])
        return ''.join(result)

    def state(self):
        return {'schema': 1, 'vocab': list(self.vocab), 'counts': [list(r) for r in self.counts]}

    @classmethod
    def from_state(cls, state):
        if not isinstance(state, dict) or set(state) != {'schema','vocab','counts'} or type(state['schema']) is not int or state['schema'] != 1:
            raise ValueError('invalid model schema')
        v, c = state['vocab'], state['counts']
        if not isinstance(v, list) or not 1 <= len(v) <= MAX_VOCAB or not isinstance(c, list) or len(c) != len(v) or any(not isinstance(r, list) or len(r) != len(v) for r in c):
            raise ValueError('invalid model shape')
        return cls(tuple(v), tuple(map(tuple, c)))
