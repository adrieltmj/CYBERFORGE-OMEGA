"""Small stacked dense classifier, using TensorTape and Adam on CPU."""
import math
import random
from prometheus_tensor import TensorTape
from prometheus_math import Adam

MAX_WORK = 2_000_000


class DenseNetwork:
    def __init__(self, widths, seed=42):
        if not isinstance(widths,(list,tuple)) or not 2<=len(widths)<=5 or any(type(w) is not int or not 1<=w<=16 for w in widths) or widths[-1]<2:
            raise ValueError('invalid architecture')
        if type(seed) is not int or not 0<=seed<2**32:
            raise ValueError('invalid seed')
        self.widths=tuple(widths)
        rng=random.Random(seed)
        self.parameters=[]
        for n,m in zip(widths,widths[1:]):
            limit=math.sqrt(6/(n+m))
            self.parameters.extend(rng.uniform(-limit,limit) for _ in range(n*m))
            self.parameters.extend([0.]*m)

    def _row(self,row):
        if not isinstance(row,(list,tuple)) or len(row)!=self.widths[0] or any(type(x) not in (int,float) or not -10<=x<=10 for x in row):
            raise ValueError('invalid input row')
        return row

    def _graph(self,row,label=None):
        t=TensorTape(); x=t.variable((1,self.widths[0]),self._row(row))
        offset=0; nodes=[]
        for j,(n,m) in enumerate(zip(self.widths,self.widths[1:])):
            w=t.variable((n,m),self.parameters[offset:offset+n*m]); offset+=n*m
            b=t.variable((1,m),self.parameters[offset:offset+m]); offset+=m
            nodes.extend((w,b)); x=t.add(t.matmul(x,w),b)
            if j<len(self.widths)-2:
                x=t.tanh(x)
        if label is None:
            return t.value(x).values
        if type(label) is not int or not 0<=label<self.widths[-1]:
            raise ValueError('invalid class')
        target=t.variable((1,self.widths[-1]),[int(i==label) for i in range(self.widths[-1])])
        loss=t.cross_entropy(x,target); grads=t.backward(loss)
        return t.value(loss).values[0],[v for node in nodes for v in grads[node].values]

    def predict(self,row):
        logits=self._graph(row); top=max(logits)
        exps=[math.exp(v-top) for v in logits]; total=math.fsum(exps)
        return [v/total for v in exps]

    def train(self,rows,labels,epochs=100,rate=.03,batch_size=4,seed=7,*,progress=None):
        if not isinstance(rows,(list,tuple)) or not 1<=len(rows)<=128 or not isinstance(labels,(list,tuple)) or len(labels)!=len(rows):
            raise ValueError('invalid dataset')
        if type(epochs) is not int or not 1<=epochs<=300 or type(batch_size) is not int or not 1<=batch_size<=128 or type(seed) is not int or not 0<=seed<2**32:
            raise ValueError('invalid training settings')
        if epochs*len(rows)*len(self.parameters)>MAX_WORK:
            raise ValueError('work budget exceeded')
        for row,label in zip(rows,labels):
            self._row(row)
            if type(label) is not int or not 0<=label<self.widths[-1]:
                raise ValueError('invalid class')
        candidate=DenseNetwork(self.widths); candidate.parameters=self.parameters[:]
        opt=Adam(len(candidate.parameters),rate=rate); rng=random.Random(seed)
        order=list(range(len(rows)))
        for epoch in range(1,epochs+1):
            losses=[]
            rng.shuffle(order)
            for start in range(0,len(order),batch_size):
                batch=order[start:start+batch_size]; total=[0.]*len(candidate.parameters)
                for i in batch:
                    loss,g=candidate._graph(rows[i],labels[i])
                    if progress is not None: losses.append(loss)
                    total=[a+b for a,b in zip(total,g)]
                candidate.parameters=opt.step(candidate.parameters,[v/len(batch) for v in total])
            if progress is not None: progress(epoch,epochs,math.fsum(losses)/len(losses))
        return candidate
