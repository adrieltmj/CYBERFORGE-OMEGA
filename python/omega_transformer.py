"""Bounded numeric attention diagnostics and untrained transformer stacks."""
import math
import random
from prometheus_attention import matrix, softmax, TransformerBlock


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('invalid transformer budget')
    return value


def _matrix(rows, max_tokens):
    data = matrix(rows)
    if len(data) > max_tokens or len(data[0]) > 16:
        raise ValueError('sequence budget exceeded')
    return data


def multihead_attention(query, key, value, heads=1, causal=False, mask=None):
    """Scaled dot-product attention on already projected numeric Q/K/V.

    Mask True allows a pair; False excludes it. Causal mode combines the
    explicit mask with prefix visibility. All-masked rows are rejected.
    Returns concatenated head outputs and weights; no learned projections.
    """
    q,k,v = (_matrix(x,16) for x in (query,key,value))
    nq,nk = len(q),len(k)
    width = len(q[0])
    heads = _integer(heads,1,min(4,width))
    if (len(v) != nk or len(k[0]) != width or len(v[0]) != width
            or width % heads or type(causal) is not bool
            or (causal and nq != nk)):
        raise ValueError('incompatible attention dimensions')
    if mask is not None:
        if (not isinstance(mask,list) or len(mask) != nq
                or any(not isinstance(row,list) or len(row) != nk
                       or any(type(x) is not bool for x in row) for row in mask)):
            raise ValueError('invalid boolean attention mask')
    allowed = [[j for j in range(nk) if (not causal or j <= i)
                and (mask is None or mask[i][j])] for i in range(nq)]
    if any(not row for row in allowed):
        raise ValueError('attention query has no visible keys')
    depth = width//heads
    scale = math.sqrt(depth)
    output = [[] for _ in q]
    weights_by_head = []
    for h in range(heads):
        start,end = h*depth,(h+1)*depth
        weights = []
        for i,indices in enumerate(allowed):
            scores = [math.fsum(q[i][d]*k[j][d] for d in range(start,end))/scale
                      for j in indices]
            probs = softmax(scores)
            dense = [0.0]*nk
            for j,p in zip(indices,probs):
                dense[j] = p
            weights.append(dense)
            output[i].extend(math.fsum(p*v[j][d] for j,p in zip(indices,probs))
                             for d in range(start,end))
        weights_by_head.append(weights)
    return {'method':'scaled_dot_product_multihead','output':output,
            'weights':weights_by_head,'heads':heads,'head_width':depth,
            'query_count':nq,'key_count':nk,'causal':causal,
            'explicit_mask':mask is not None,'trained':False}


def transformer_sequence(rows, heads=2, layers=2, seed=42,
                         causal=True, positions=True):
    """Stack independently seeded existing TransformerBlock instances.

    Positional encodings are applied only at the first layer. This is a
    numerical feature transformation with random weights, not a trained model.
    """
    x = _matrix(rows,32)
    width = len(x[0])
    heads = _integer(heads,1,min(4,width))
    layers = _integer(layers,1,4)
    seed = _integer(seed,0,2**32-1)
    if width % heads or type(causal) is not bool or type(positions) is not bool:
        raise ValueError('invalid transformer settings')
    if any(abs(v)>10 for row in x for v in row):
        raise ValueError('transformer input magnitude exceeds 10')
    rng = random.Random(seed)
    layer_seeds = [rng.randrange(2**32) for _ in range(layers)]
    for i,layer_seed in enumerate(layer_seeds):
        block = TransformerBlock(width,heads,seed=layer_seed)
        x = block.forward(x,causal=causal,positions=positions and i==0)
    if any(not math.isfinite(v) for row in x for v in row):
        raise ValueError('nonfinite transformer result')
    return {'method':'seeded_postnorm_transformer_stack','output':x,
            'sequence_length':len(x),'width':width,'heads':heads,'layers':layers,
            'parameter_count':layers*8*width*width,'seed':seed,'layer_seeds':layer_seeds,
            'causal':causal,'positions':positions,'backend':'python_cpu',
            'trained':False,'learned_parameters':False}
