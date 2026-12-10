"""Differentiable causal attention on the bounded TensorTape."""
import math
import random
from prometheus_tensor import TensorTape, _number
from prometheus_math import Adam


class AttentionTape(TensorTape):
    def transpose(self, a):
        x = self.value(a)
        if len(x.shape) != 2:
            raise ValueError('expected matrix')
        r, c = x.shape
        return self._append((c, r), (x.values[i*c+j] for j in range(c) for i in range(r)), (a,), 'transpose')

    def scale(self, a, factor):
        x = self.value(a)
        constant = self.variable(x.shape, [_number(factor)]*len(x.values))
        return self.multiply(a, constant)

    def attention(self, q, k, v, causal=True):
        a,b,c = map(self.value, (q,k,v))
        if type(causal) is not bool or any(len(t.shape)!=2 for t in (a,b,c)) or a.shape[1]!=b.shape[1] or b.shape[0]!=c.shape[0] or (causal and a.shape[0]!=b.shape[0]):
            raise ValueError('incompatible attention dimensions')
        scores = self.scale(self.matmul(q,self.transpose(k)),1/math.sqrt(a.shape[1]))
        return self.matmul(self.row_softmax(scores,causal),v)

    def row_softmax(self, a, causal=False):
        x=self.value(a)
        if len(x.shape)!=2 or type(causal) is not bool or (causal and x.shape[0]!=x.shape[1]):
            raise ValueError('invalid softmax shape or mask')
        r,c=x.shape; out=[]
        for i in range(r):
            n=i+1 if causal else c
            row=x.values[i*c:i*c+n]; top=max(row)
            exps=[math.exp(v-top) for v in row]; total=math.fsum(exps)
            out.extend([v/total for v in exps]+[0.]*(c-n))
        return self._append(x.shape,out,(a,),'row_softmax')

    def backward(self, output):
        # Reuse the original tape's differentiation for each ordinary node,
        # with explicit vector-Jacobian products for the two new operations.
        if math.prod(self.value(output).shape)!=1:
            raise ValueError('backward requires scalar output')
        from prometheus_tensor import Tensor
        grads=[[0.]*len(t.values) for t,_,_ in self._nodes]
        grads[output][0]=1.
        def add(index, values):
            grads[index]=[_number(a+b) for a,b in zip(grads[index],values)]
        for i in range(output,-1,-1):
            t,parents,op=self._nodes[i]; g=grads[i]
            if not parents or not any(g):
                continue
            if op=='transpose':
                r,c=self.value(parents[0]).shape
                add(parents[0],(g[j*r+k] for k in range(r) for j in range(c)))
            elif op=='row_softmax':
                r,c=t.shape
                for j in range(r):
                    p=t.values[j*c:(j+1)*c]; d=g[j*c:(j+1)*c]
                    dot=math.fsum(a*b for a,b in zip(p,d))
                    for k in range(c):
                        idx=j*c+k
                        grads[parents[0]][idx]=_number(grads[parents[0]][idx]+p[k]*(d[k]-dot))
            else:
                # Small isolated tape for the local derivative; duplicate parent
                # occurrences are retained and accumulated independently.
                local=TensorTape()
                ids=[local.variable(self.value(p).shape,self.value(p).values) for p in parents]
                if op=='reshape':
                    result=local.reshape(ids[0],t.shape)
                else:
                    result=getattr(local, {'mul':'multiply'}.get(op,op))(*ids)
                seed=local.variable(t.shape,g)
                loss=local.sum(local.multiply(result,seed))
                partial=local.backward(loss)
                for p,j in zip(parents,ids):
                    add(p,partial[j].values)
        return [Tensor(t.shape,tuple(g)) for (t,_,_),g in zip(self._nodes,grads)]


class AttentionLayer:
    """One trainable head with Q/K/V projections and numerical MSE training."""
    def __init__(self,width,seed=42):
        if type(width) is not int or not 1<=width<=8 or type(seed) is not int or not 0<=seed<2**32:
            raise ValueError('invalid layer configuration')
        self.width=width
        rng=random.Random(seed)
        limit=math.sqrt(3/width)
        self.parameters=[rng.uniform(-limit,limit) for _ in range(3*width*width)]

    def _data(self,rows):
        if not isinstance(rows,(list,tuple)) or not 1<=len(rows)<=16 or any(not isinstance(r,(list,tuple)) or len(r)!=self.width for r in rows) or any(type(x) not in (int,float) or not -10<=x<=10 for r in rows for x in r):
            raise ValueError('invalid sequence')
        return [float(x) for r in rows for x in r]

    def _graph(self,rows):
        t=AttentionTape(); x=t.variable((len(rows),self.width),self._data(rows))
        n=self.width**2
        nodes=[t.variable((self.width,self.width),self.parameters[i*n:(i+1)*n]) for i in range(3)]
        out=t.attention(*(t.matmul(x,w) for w in nodes))
        return t,out,nodes

    def predict(self,rows):
        t,out,_=self._graph(rows); a=t.value(out).values; w=self.width
        return [list(a[i:i+w]) for i in range(0,len(a),w)]

    def loss_gradient(self,rows,targets):
        t,out,nodes=self._graph(rows)
        if len(targets)!=len(rows):
            raise ValueError('target length mismatch')
        y=t.variable(t.value(out).shape,[-x for x in self._data(targets)])
        error=t.add(out,y)
        loss=t.scale(t.sum(t.multiply(error,error)),1/(len(rows)*self.width))
        grads=t.backward(loss)
        return t.value(loss).values[0],[v for j in nodes for v in grads[j].values]

    def train(self,rows,targets,epochs=50,rate=.03):
        if type(epochs) is not int or not 1<=epochs<=200:
            raise ValueError('invalid epoch count')
        self._data(rows); self._data(targets)
        if epochs*len(rows)*(self.width**2+len(rows)*self.width)>200000:
            raise ValueError('training budget exceeded')
        candidate=AttentionLayer(self.width); candidate.parameters=self.parameters[:]
        opt=Adam(len(candidate.parameters),rate=rate)
        for _ in range(epochs):
            _,g=candidate.loss_gradient(rows,targets)
            candidate.parameters=opt.step(candidate.parameters,g)
        return candidate
