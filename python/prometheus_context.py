"""Bounded trainable character-context softmax model (CPU, standard library)."""
import math
import random

MAX_TEXT = 4096
MAX_WORK = 4_000_000


class ContextModel:
    def __init__(self, vocab, context=2):
        if not isinstance(vocab, (list, tuple)) or not 2 <= len(vocab) <= 16 or any(not isinstance(c, str) or len(c) != 1 for c in vocab) or len(set(vocab)) != len(vocab):
            raise ValueError('invalid vocabulary')
        if type(context) is not int or not 1 <= context <= 4:
            raise ValueError('invalid context length')
        self.vocab = tuple(vocab)
        self.context = context
        self._ids = {c:i for i,c in enumerate(vocab)}
        n = len(vocab)
        self._weights = [0.] * (context*n*n+n)

    def _encode(self, text, minimum):
        if not isinstance(text, str) or not minimum <= len(text) <= MAX_TEXT:
            raise ValueError('invalid text length')
        try:
            return [self._ids[c] for c in text]
        except KeyError as exc:
            raise ValueError('unknown character') from exc

    def _indices(self, history):
        n = len(self.vocab)
        return [self.context*n*n] + [(i*n+a)*n for i,a in enumerate(history)]

    def _distribution(self, history):
        starts = self._indices(history)
        logits = [math.fsum(self._weights[s+j] for s in starts) for j in range(len(self.vocab))]
        top = max(logits)
        exp = [math.exp(x-top) for x in logits]
        total = math.fsum(exp)
        return [x/total for x in exp], [x-top-math.log(total) for x in logits]

    def probabilities(self, prefix):
        ids = self._encode(prefix, self.context)
        return self._distribution(ids[-self.context:])[0]

    def evaluate(self, text):
        ids = self._encode(text, self.context+1)
        losses = [-self._distribution(ids[i-self.context:i])[1][ids[i]] for i in range(self.context,len(ids))]
        loss = math.fsum(losses)/len(losses)
        return {'tokens':len(losses),'loss':loss,'perplexity':math.exp(loss)}

    def train(self, text, epochs=30, rate=.1, seed=42):
        ids = self._encode(text, self.context+1)
        if type(epochs) is not int or not 1<=epochs<=200 or type(rate) not in (int,float) or not 0<rate<=.5 or type(seed) is not int or not 0<=seed<2**32:
            raise ValueError('invalid training settings')
        n = len(self.vocab)
        if epochs*(len(ids)-self.context)*(self.context+1)*n > MAX_WORK:
            raise ValueError('work budget exceeded')
        candidate = ContextModel.from_state(self.state())
        order = list(range(self.context,len(ids)))
        rng = random.Random(seed)
        for _ in range(epochs):
            rng.shuffle(order)
            for i in order:
                history = ids[i-self.context:i]
                p,_ = candidate._distribution(history)
                for s in candidate._indices(history):
                    for j in range(n):
                        candidate._weights[s+j] -= rate*(p[j]-(j==ids[i]))
        return ContextModel.from_state(candidate.state())

    def generate(self, prefix, steps=32, seed=42):
        self._encode(prefix,self.context)
        if type(steps) is not int or not 0<=steps<=128 or len(prefix)+steps>MAX_TEXT or type(seed) is not int or not 0<=seed<2**32:
            raise ValueError('invalid generation settings')
        rng=random.Random(seed)
        result=prefix
        for _ in range(steps):
            result+=rng.choices(self.vocab,weights=self.probabilities(result[-self.context:]),k=1)[0]
        return result

    def state(self):
        return {'schema':1,'vocab':list(self.vocab),'context':self.context,'weights':self._weights[:]}

    @classmethod
    def from_state(cls,state):
        if not isinstance(state,dict) or set(state)!={'schema','vocab','context','weights'} or type(state['schema']) is not int or state['schema']!=1:
            raise ValueError('invalid state schema')
        model=cls(state['vocab'],state['context'])
        p=state['weights']
        if not isinstance(p,list) or len(p)!=len(model._weights) or any(type(x) not in (int,float) or not -10<=x<=10 for x in p):
            raise ValueError('invalid weights')
        model._weights=list(map(float,p))
        return model
