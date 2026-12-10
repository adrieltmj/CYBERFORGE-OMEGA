"""Bounded scalar reverse-mode differentiation, Adam and binary metrics."""
import math

MAX_NODES = 4096
MAX_PARAMETERS = 2048


def finite(x):
    if type(x) not in (int, float) or not -1e100 <= x <= 1e100:
        raise ValueError('numeric budget exceeded')
    return float(x)


class Tape:
    def __init__(self):
        self._nodes = []

    def _get(self, index):
        if type(index) is not int or not 0 <= index < len(self._nodes):
            raise ValueError('invalid node index')
        return self._nodes[index][0]

    def _append(self, value, parents=()):
        if len(self._nodes) >= MAX_NODES:
            raise ValueError('graph capacity exceeded')
        self._nodes.append((finite(value), tuple((i, finite(d)) for i, d in parents)))
        return len(self._nodes)-1

    def variable(self, value):
        return self._append(value)

    def value(self, index):
        return self._get(index)

    def add(self, a, b):
        return self._append(self._get(a)+self._get(b), ((a,1.),(b,1.)))

    def multiply(self, a, b):
        x,y = self._get(a),self._get(b)
        return self._append(x*y, ((a,y),(b,x)))

    def tanh(self, a):
        y = math.tanh(self._get(a))
        return self._append(y, ((a,1-y*y),))

    def backward(self, output):
        self._get(output)
        gradients = [0.] * len(self._nodes)
        gradients[output] = 1.
        for i in range(output,-1,-1):
            for parent, derivative in self._nodes[i][1]:
                gradients[parent] = finite(gradients[parent]+gradients[i]*derivative)
        return gradients


class Adam:
    def __init__(self, size, rate=.01, beta1=.9, beta2=.999, epsilon=1e-8):
        if type(size) is not int or not 1 <= size <= MAX_PARAMETERS:
            raise ValueError('invalid parameter count')
        self.rate,self.beta1,self.beta2,self.epsilon = map(finite,(rate,beta1,beta2,epsilon))
        if not (0 < self.rate <= 1 and 0 <= self.beta1 < 1 and 0 <= self.beta2 < 1 and 0 < self.epsilon <= 1):
            raise ValueError('invalid optimizer settings')
        self._m,self._v = [0.]*size,[0.]*size
        self.steps = 0

    def step(self, parameters, gradients):
        if not isinstance(parameters,(list,tuple)) or not isinstance(gradients,(list,tuple)) or len(parameters) != len(self._m) or len(gradients) != len(self._m):
            raise ValueError('invalid parameter or gradient shape')
        p,g = list(map(finite,parameters)),list(map(finite,gradients))
        t = self.steps+1
        m = [finite(self.beta1*a+(1-self.beta1)*b) for a,b in zip(self._m,g)]
        v = [finite(self.beta2*a+(1-self.beta2)*b*b) for a,b in zip(self._v,g)]
        out = [finite(a-self.rate*(b/(1-self.beta1**t))/(math.sqrt(c/(1-self.beta2**t))+self.epsilon)) for a,b,c in zip(p,m,v)]
        self._m,self._v,self.steps = m,v,t
        return out


def binary_metrics(labels, probabilities, threshold=.5):
    if not isinstance(labels,(list,tuple)) or not isinstance(probabilities,(list,tuple)) or not 1 <= len(labels) <= 10000 or len(labels) != len(probabilities):
        raise ValueError('invalid evaluation size')
    threshold = finite(threshold)
    p = list(map(finite,probabilities))
    if not 0 <= threshold <= 1 or any(not 0 <= x <= 1 for x in p) or any(type(y) is not int or y not in (0,1) for y in labels):
        raise ValueError('invalid evaluation values')
    tp=tn=fp=fn=0
    for y,x in zip(labels,p):
        predicted = x >= threshold
        if y and predicted: tp+=1
        elif not y and not predicted: tn+=1
        elif predicted: fp+=1
        else: fn+=1
    def ratio(a,b):
        return a/b if b else None
    return {'tp':tp,'tn':tn,'fp':fp,'fn':fn,'accuracy':(tp+tn)/len(p),
            'precision':ratio(tp,tp+fp),'recall':ratio(tp,tp+fn),'f1':ratio(2*tp,2*tp+fp+fn),
            'brier':sum((x-y)**2 for x,y in zip(p,labels))/len(p)}
