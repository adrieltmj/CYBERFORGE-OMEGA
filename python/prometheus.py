"""Small deterministic neural classifier for bounded numerical datasets."""
import math
import random

MAX_ROWS = 512
MAX_WIDTH = 32
MAX_EPOCHS = 3000
MAX_WORK = 10_000_000


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('integer outside supported range')
    return value


def _number(value, limit=100.0):
    if type(value) not in (int, float) or not -limit <= value <= limit:
        raise ValueError('invalid numeric value')
    return float(value)


def _sigmoid(x):
    if x >= 0:
        return 1 / (1 + math.exp(-x))
    e = math.exp(x)
    return e / (1 + e)


class Classifier:
    """One tanh hidden layer, sigmoid output, binary cross-entropy and SGD."""
    def __init__(self, inputs, hidden=4, seed=42):
        self.inputs = _integer(inputs, 1, MAX_WIDTH)
        self.hidden = _integer(hidden, 1, MAX_WIDTH)
        _integer(seed, 0, 2**32 - 1)
        rng = random.Random(seed)
        self.w = [[rng.uniform(-1, 1) for _ in range(inputs)] for _ in range(hidden)]
        self.b = [0.] * hidden
        self.v = [rng.uniform(-1, 1) for _ in range(hidden)]
        self.c = 0.

    def _row(self, row):
        if not isinstance(row, (list, tuple)) or len(row) != self.inputs:
            raise ValueError('wrong input width')
        return [_number(x, 10.) for x in row]

    def _dataset(self, rows, labels):
        if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= MAX_ROWS:
            raise ValueError('invalid dataset size')
        if not isinstance(labels, (list, tuple)) or len(labels) != len(rows):
            raise ValueError('wrong label count')
        if any(type(y) is not int or y not in (0, 1) for y in labels):
            raise ValueError('labels must be binary integers')
        return [self._row(row) for row in rows], list(labels)

    def _forward(self, row):
        h = [math.tanh(sum(w*x for w,x in zip(weights,row))+b)
             for weights,b in zip(self.w,self.b)]
        z = sum(v*x for v,x in zip(self.v,h))+self.c
        return h, z

    def predict(self, row):
        return _sigmoid(self._forward(self._row(row))[1])

    def evaluate(self, rows, labels):
        rows, labels = self._dataset(rows, labels)
        loss = correct = 0.
        for row,y in zip(rows,labels):
            _,z = self._forward(row)
            loss += max(z,0.) - y*z + math.log1p(math.exp(-abs(z)))
            correct += (z >= 0) == bool(y)
        return {'loss': loss/len(rows), 'accuracy': correct/len(rows)}

    def train(self, rows, labels, epochs=500, rate=0.1, seed=7):
        rows, labels = self._dataset(rows,labels)
        _integer(epochs,1,MAX_EPOCHS)
        _integer(seed,0,2**32-1)
        rate = _number(rate,1.)
        if rate <= 0 or epochs*len(rows)*self.inputs*self.hidden > MAX_WORK:
            raise ValueError('invalid learning rate or work budget exceeded')
        rng = random.Random(seed)
        order = list(range(len(rows)))
        before = self.evaluate(rows,labels)
        for _ in range(epochs):
            rng.shuffle(order)
            for i in order:
                row,y = rows[i],labels[i]
                h,z = self._forward(row)
                delta = _sigmoid(z)-y
                hidden_delta = [delta*v*(1-a*a) for v,a in zip(self.v,h)]
                for j,d in enumerate(hidden_delta):
                    self.w[j] = [w-rate*d*x for w,x in zip(self.w[j],row)]
                    self.b[j] -= rate*d
                    self.v[j] -= rate*delta*h[j]
                self.c -= rate*delta
        return {'before':before,'after':self.evaluate(rows,labels),'epochs':epochs}

    def state(self):
        return {'schema':1,'inputs':self.inputs,'hidden':self.hidden,
                'w':[r[:] for r in self.w],'b':self.b[:],'v':self.v[:],'c':self.c}

    @classmethod
    def from_state(cls, state):
        if not isinstance(state,dict) or set(state) != {'schema','inputs','hidden','w','b','v','c'} or type(state['schema']) is not int or state['schema'] != 1:
            raise ValueError('invalid model schema')
        model = cls(state['inputs'],state['hidden'])
        def vector(values,n):
            if not isinstance(values,list) or len(values) != n:
                raise ValueError('invalid parameter shape')
            return [_number(x,1e9) for x in values]
        if not isinstance(state['w'],list) or len(state['w']) != model.hidden:
            raise ValueError('invalid weight shape')
        model.w = [vector(r,model.inputs) for r in state['w']]
        model.b = vector(state['b'],model.hidden)
        model.v = vector(state['v'],model.hidden)
        model.c = _number(state['c'],1e9)
        return model
