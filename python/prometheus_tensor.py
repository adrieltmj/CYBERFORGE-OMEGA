"""Bounded dense tensor reverse-mode differentiation (standard library)."""
import math
from dataclasses import dataclass

MAX_ELEMENTS = 4096
MAX_TOTAL = 65536
MAX_NODES = 256


def _number(x):
    if type(x) not in (float, int) or not -1e100 <= x <= 1e100:
        raise ValueError('invalid numeric value')
    return float(x)


def _shape(shape):
    if not isinstance(shape, (list, tuple)) or not 1 <= len(shape) <= 4 or any(type(n) is not int or not 1 <= n <= 64 for n in shape):
        raise ValueError('invalid tensor shape')
    if math.prod(shape) > MAX_ELEMENTS:
        raise ValueError('tensor capacity exceeded')
    return tuple(shape)


@dataclass(frozen=True)
class Tensor:
    shape: tuple
    values: tuple


class TensorTape:
    def __init__(self):
        self._nodes = []
        self._total = 0

    def value(self, index):
        if type(index) is not int or not 0 <= index < len(self._nodes):
            raise ValueError('invalid node index')
        return self._nodes[index][0]

    def _append(self, shape, values, parents=(), op='leaf'):
        shape = _shape(shape)
        size = math.prod(shape)
        if len(self._nodes) >= MAX_NODES or self._total + size > MAX_TOTAL:
            raise ValueError('graph capacity exceeded')
        values = tuple(_number(x) for x in values)
        if len(values) != size:
            raise ValueError('invalid element count')
        self._nodes.append((Tensor(shape, values), parents, op))
        self._total += size
        return len(self._nodes)-1

    def variable(self, shape, values):
        shape = _shape(shape)
        if not isinstance(values, (list, tuple)) or len(values) != math.prod(shape):
            raise ValueError('invalid element count')
        return self._append(shape, values)

    def _pair(self, a, b):
        x, y = self.value(a), self.value(b)
        if x.shape != y.shape:
            raise ValueError('shape mismatch; broadcasting unsupported')
        return x, y

    def add(self, a, b):
        x,y = self._pair(a,b)
        return self._append(x.shape, (i+j for i,j in zip(x.values,y.values)), (a,b), 'add')

    def multiply(self, a, b):
        x,y = self._pair(a,b)
        return self._append(x.shape, (i*j for i,j in zip(x.values,y.values)), (a,b), 'mul')

    def tanh(self, a):
        x = self.value(a)
        return self._append(x.shape, map(math.tanh,x.values), (a,), 'tanh')

    def relu(self, a):
        x = self.value(a)
        return self._append(x.shape, (max(0.,i) for i in x.values), (a,), 'relu')

    def reshape(self, a, shape):
        x = self.value(a)
        return self._append(shape, x.values, (a,), 'reshape')

    def sum(self, a):
        x = self.value(a)
        return self._append((1,), [math.fsum(x.values)], (a,), 'sum')

    def matmul(self, a, b):
        x,y = self.value(a),self.value(b)
        if len(x.shape)!=2 or len(y.shape)!=2 or x.shape[1]!=y.shape[0]:
            raise ValueError('incompatible rank-two matrices')
        r,k = x.shape
        c = y.shape[1]
        values = (math.fsum(x.values[i*k+t]*y.values[t*c+j] for t in range(k))
                  for i in range(r) for j in range(c))
        return self._append((r,c), values, (a,b), 'matmul')

    def cross_entropy(self, logits, target):
        """Stable categorical cross entropy for one row of one-hot targets."""
        x,y = self._pair(logits,target)
        if len(x.shape)!=2 or x.shape[0]!=1 or x.shape[1]<2 or any(v not in (0.,1.) for v in y.values) or sum(y.values)!=1.:
            raise ValueError('expected one row of logits and one-hot targets')
        maximum = max(x.values)
        shifted = [v-maximum for v in x.values]
        logsum = math.log(math.fsum(math.exp(v) for v in shifted))
        loss = logsum-shifted[y.values.index(1.)]
        return self._append((1,),[loss],(logits,target),'cross_entropy')

    def backward(self, output):
        if math.prod(self.value(output).shape) != 1:
            raise ValueError('backward requires a scalar output; reduce with sum')
        grads = [[0.]*len(t.values) for t,_,_ in self._nodes]
        grads[output][0] = 1.
        def accumulate(index, values):
            grads[index] = [_number(a+b) for a,b in zip(grads[index],values)]
        for i in range(output,-1,-1):
            t,p,op = self._nodes[i]
            g = grads[i]
            if op=='leaf' or not any(g):
                continue
            x = self.value(p[0])
            if op=='add':
                accumulate(p[0],g); accumulate(p[1],g)
            elif op=='mul':
                y=self.value(p[1])
                accumulate(p[0],(a*b for a,b in zip(g,y.values)))
                accumulate(p[1],(a*b for a,b in zip(g,x.values)))
            elif op=='tanh':
                accumulate(p[0],(a*(1-b*b) for a,b in zip(g,t.values)))
            elif op=='relu':
                accumulate(p[0],(a if b>0 else 0. for a,b in zip(g,x.values)))
            elif op=='reshape':
                accumulate(p[0],g)
            elif op=='sum':
                accumulate(p[0],[g[0]]*len(x.values))
            elif op=='cross_entropy':
                y=self.value(p[1]); maximum=max(x.values)
                shifted=[v-maximum for v in x.values]
                exps=[math.exp(v) for v in shifted]; total=math.fsum(exps)
                accumulate(p[0],(g[0]*(v/total-label) for v,label in zip(exps,y.values)))
                logsum=math.log(total)
                accumulate(p[1],(g[0]*(logsum-v) for v in shifted))
            elif op=='matmul':
                y=self.value(p[1]); r,k=x.shape; c=y.shape[1]
                accumulate(p[0],(math.fsum(g[i*c+j]*y.values[q*c+j] for j in range(c)) for i in range(r) for q in range(k)))
                accumulate(p[1],(math.fsum(x.values[i*k+q]*g[i*c+j] for i in range(r)) for q in range(k) for j in range(c)))
        return [Tensor(t.shape,tuple(g)) for (t,_,_),g in zip(self._nodes,grads)]
