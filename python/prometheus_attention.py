"""Small CPU-only Transformer inference primitives for numerical sequences."""
import math
import random

MAX_TOKENS = 64
MAX_WIDTH = 32


def matrix(rows):
    if not isinstance(rows, (list, tuple)) or not 1 <= len(rows) <= MAX_TOKENS:
        raise ValueError('invalid sequence length')
    if not isinstance(rows[0], (list, tuple)) or not 1 <= len(rows[0]) <= 64:
        raise ValueError('invalid width')
    width = len(rows[0])
    if any(not isinstance(r, (list, tuple)) or len(r) != width for r in rows):
        raise ValueError('ragged matrix')
    if any(type(x) not in (int, float) or not -1e6 <= x <= 1e6 for r in rows for x in r):
        raise ValueError('invalid numeric value')
    return [[float(x) for x in r] for r in rows]


def softmax(row):
    top = max(row)
    values = [math.exp(x-top) for x in row]
    total = math.fsum(values)
    return [x/total for x in values]


def attention(query, key, value, causal=False):
    q,k,v = map(matrix, (query,key,value))
    if type(causal) is not bool or len(k)!=len(v) or len(q[0])!=len(k[0]) or (causal and len(q)!=len(k)):
        raise ValueError('incompatible attention shapes or mask')
    scale = math.sqrt(len(q[0]))
    result=[]
    for i,row in enumerate(q):
        count=i+1 if causal else len(k)
        weights=softmax([math.fsum(a*b for a,b in zip(row,other))/scale for other in k[:count]])
        result.append([math.fsum(w*v[j][d] for j,w in enumerate(weights)) for d in range(len(v[0]))])
    return result


def positional(length, width):
    if type(length) is not int or type(width) is not int or not 1<=length<=MAX_TOKENS or not 1<=width<=MAX_WIDTH:
        raise ValueError('invalid position dimensions')
    return [[(math.sin if d%2==0 else math.cos)(p/10000**(2*(d//2)/width)) for d in range(width)] for p in range(length)]


def layer_norm(row, epsilon=1e-5):
    x=matrix([row])[0]
    if type(epsilon) not in (int,float) or not 1e-12<=epsilon<=1:
        raise ValueError('invalid epsilon')
    mean=math.fsum(x)/len(x)
    scale=math.sqrt(math.fsum((v-mean)**2 for v in x)/len(x)+epsilon)
    return [(v-mean)/scale for v in x]


def gelu(x):
    return .5*x*(1+math.erf(x/math.sqrt(2)))


def project(rows, weights):
    return [[math.fsum(a*b for a,b in zip(row,col)) for col in zip(*weights)] for row in rows]


class TransformerBlock:
    """Seeded, untrained post-normalization block; no learned positional embeddings."""
    def __init__(self, width=8, heads=2, seed=42):
        if type(width) is not int or type(heads) is not int or not 1<=width<=MAX_WIDTH or not 1<=heads<=width or width%heads:
            raise ValueError('invalid head dimensions')
        if type(seed) is not int or not 0<=seed<2**32:
            raise ValueError('invalid seed')
        self.width,self.heads=width,heads
        rng=random.Random(seed)
        def weights(n,m):
            limit=math.sqrt(6/(n+m))
            return tuple(tuple(rng.uniform(-limit,limit) for _ in range(m)) for _ in range(n))
        self._q,self._k,self._v,self._o=(weights(width,width) for _ in range(4))
        self._up,self._down=weights(width,2*width),weights(2*width,width)

    def forward(self, rows, causal=True, positions=True):
        x=matrix(rows)
        if len(x[0])!=self.width or type(causal) is not bool or type(positions) is not bool:
            raise ValueError('invalid block inputs')
        if positions:
            x=[[a+b for a,b in zip(r,p)] for r,p in zip(x,positional(len(x),self.width))]
        q,k,v=(project(x,w) for w in (self._q,self._k,self._v))
        depth=self.width//self.heads
        joined=[[] for _ in x]
        for start in range(0,self.width,depth):
            parts=[ [r[start:start+depth] for r in a] for a in (q,k,v)]
            for row,out in zip(joined,attention(*parts,causal=causal)):
                row.extend(out)
        h=[layer_norm([a+b for a,b in zip(r,s)]) for r,s in zip(x,project(joined,self._o))]
        ff=project([[gelu(z) for z in r] for r in project(h,self._up)],self._down)
        return [layer_norm([a+b for a,b in zip(r,s)]) for r,s in zip(h,ff)]
