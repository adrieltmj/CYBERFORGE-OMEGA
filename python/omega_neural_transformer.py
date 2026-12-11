"""Small trainable causal decoder Transformer on the existing bounded tensor tape."""
import math
import random
from prometheus_tensor import TensorTape,Tensor,_number
from prometheus_trainable_attention import AttentionTape
from prometheus_math import Adam,finite,MAX_PARAMETERS
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_cpu_policy import AdmissionPaused

POLICY='causal_transformer_cpu_v1'
MAX_WORK=300000
EPS=1e-5

class DecoderTape(AttentionTape):
    def normalize_rows(self,a):
        x=self.value(a);r,c=x.shape;out=[]
        for i in range(r):
            row=x.values[i*c:(i+1)*c];mean=math.fsum(row)/c
            centered=[v-mean for v in row]
            inv=1/math.sqrt(math.fsum(v*v for v in centered)/c+EPS)
            out.extend(v*inv for v in centered)
        return self._append(x.shape,out,(a,),'row_norm')

    def backward(self,output):
        if math.prod(self.value(output).shape)!=1:raise ValueError('scalar loss required')
        grads=[[0.]*len(t.values) for t,_,_ in self._nodes]
        grads[output][0]=1.
        def add(index,values):
            grads[index]=[_number(a+b) for a,b in zip(grads[index],values)]
        for i in range(output,-1,-1):
            t,parents,op=self._nodes[i];g=grads[i]
            if not parents or not any(g):continue
            if op=='transpose':
                r,c=self.value(parents[0]).shape
                add(parents[0],(g[j*r+k] for k in range(r) for j in range(c)))
            elif op=='row_softmax':
                r,c=t.shape;out=[]
                for j in range(r):
                    p=t.values[j*c:(j+1)*c];d=g[j*c:(j+1)*c]
                    dot=math.fsum(a*b for a,b in zip(p,d))
                    out.extend(a*(b-dot) for a,b in zip(p,d))
                add(parents[0],out)
            elif op=='row_norm':
                x=self.value(parents[0]);r,c=x.shape;out=[]
                for j in range(r):
                    row=x.values[j*c:(j+1)*c];y=t.values[j*c:(j+1)*c];d=g[j*c:(j+1)*c]
                    mean=math.fsum(row)/c
                    inv=1/math.sqrt(math.fsum((a-mean)**2 for a in row)/c+EPS)
                    dm=math.fsum(d)/c;dot=math.fsum(a*b for a,b in zip(y,d))/c
                    out.extend(inv*(b-dm-a*dot) for a,b in zip(y,d))
                add(parents[0],out)
            else:
                local=TensorTape()
                ids=[local.variable(self.value(p).shape,self.value(p).values) for p in parents]
                result=local.reshape(ids[0],t.shape) if op=='reshape' else getattr(local,{'mul':'multiply'}.get(op,op))(*ids)
                loss=local.sum(local.multiply(result,local.variable(t.shape,g)))
                partial=local.backward(loss)
                for p,j in zip(parents,ids):add(p,partial[j].values)
        return [Tensor(t.shape,tuple(g)) for (t,_,_),g in zip(self._nodes,grads)]

def architecture(config):
    if not isinstance(config,dict) or set(config)!={'vocab','width','heads','layers','ff','context'}:
        raise ValueError('invalid transformer architecture')
    v,d,h,l,f,c=(config[k] for k in ('vocab','width','heads','layers','ff','context'))
    if any(type(x) is not int for x in (v,d,h,l,f,c)) or not (2<=v<=32 and 2<=d<=8 and 1<=h<=4 and d%h==0 and 1<=l<=2 and 2<=f<=16 and 2<=c<=16):
        raise ValueError('transformer architecture budget')
    # Per-head output projections summed: equivalent to concat then projection.
    n=2*v*d+l*(4*d*d+2*d*f)
    if n>MAX_PARAMETERS:raise ValueError('optimizer parameter budget')
    return dict(config),n

def _tokens(tokens,c):
    if not isinstance(tokens,list) or not 1<=len(tokens)<=c['context'] or any(type(x) is not int or not 0<=x<c['vocab'] for x in tokens):
        raise ValueError('invalid token sequence')
    return tokens[:]

class Transformer:
    def __init__(self,config,seed=42):
        self.config,n=architecture(config)
        if type(seed) is not int or not 0<=seed<2**32:raise ValueError('invalid seed')
        rng=random.Random(seed);d=config['width']
        self.weights=[rng.uniform(-1/math.sqrt(d),1/math.sqrt(d)) for _ in range(n)]

    def graph(self,tokens,target=None):
        c=self.config;tokens=_tokens(tokens,c);r=len(tokens);d=c['width'];v=c['vocab'];head=d//c['heads'];f=c['ff']
        t=DecoderTape();offset=0;nodes=[]
        def weight(a,b):
            nonlocal offset
            w=t.variable((a,b),self.weights[offset:offset+a*b]);offset+=a*b;nodes.append(w);return w
        one=t.variable((r,v),[int(x==i) for x in tokens for i in range(v)])
        x=t.matmul(one,weight(v,d))
        pos=t.variable((r,d),[(math.sin if j%2==0 else math.cos)(i/(10000**(2*(j//2)/d))) for i in range(r) for j in range(d)])
        x=t.add(x,pos)
        for _ in range(c['layers']):
            norm=t.normalize_rows(x);out=None
            for _ in range(c['heads']):
                q,k,val=(t.matmul(norm,weight(d,head)) for _ in range(3))
                a=t.matmul(t.attention(q,k,val,causal=True),weight(head,d))
                out=a if out is None else t.add(out,a)
            x=t.add(x,out)
            norm=t.normalize_rows(x)
            x=t.add(x,t.matmul(t.tanh(t.matmul(norm,weight(d,f))),weight(f,d)))
        logits=t.matmul(t.normalize_rows(x),weight(d,v))
        if offset!=len(self.weights):raise ValueError('weight shape mismatch')
        if target is None:return t.value(logits).values
        if type(target) is not int or not 0<=target<v:raise ValueError('invalid target token')
        last=t.matmul(t.variable((1,r),[0.]*(r-1)+[1.]),logits)
        loss=t.cross_entropy(last,t.variable((1,v),[int(i==target) for i in range(v)]))
        grad=t.backward(loss)
        return t.value(loss).values[0],[x for node in nodes for x in grad[node].values]

    def predict(self,tokens):
        v=self.config['vocab'];logits=self.graph(tokens);rows=[]
        for i in range(0,len(logits),v):
            row=logits[i:i+v];top=max(row);e=[math.exp(x-top) for x in row];s=math.fsum(e)
            rows.append([x/s for x in e])
        return rows

def prepare(spec):
    if not isinstance(spec,dict) or set(spec)!={'config','seed','epochs','rate','train','validation'} or len(canonical(spec).encode())>32000:
        raise ValueError('invalid transformer training specification')
    c,n=architecture(spec['config']);seed=spec['seed'];epochs=spec['epochs'];rate=finite(spec['rate'])
    if type(seed) is not int or not 0<=seed<2**32 or type(epochs) is not int or not 1<=epochs<=30 or not .0001<=rate<=.1:
        raise ValueError('invalid training settings')
    seen=set();parts={}
    for key,limit in (('train',24),('validation',12)):
        rows=spec[key]
        if not isinstance(rows,list) or not 2<=len(rows)<=limit:raise ValueError('invalid sequence dataset count')
        clean=[]
        for row in rows:
            if not isinstance(row,dict) or set(row)!={'tokens','target'}:raise ValueError('invalid sequence row')
            tokens=_tokens(row['tokens'],c);target=row['target']
            if type(target) is not int or not 0<=target<c['vocab'] or tuple(tokens) in seen:
                raise ValueError('invalid target or duplicate/overlapping context')
            seen.add(tuple(tokens));clean.append(dict(tokens=tokens,target=target))
        parts[key]=clean
    work=n*((epochs+2)*sum(len(r['tokens']) for r in parts['train'])+2*sum(len(r['tokens']) for r in parts['validation']))
    if work>MAX_WORK:raise ValueError('transformer work proxy exceeded')
    s=dict(config=c,seed=seed,epochs=epochs,rate=rate,**parts)
    body=dict(schema=1,policy=POLICY,specification=s)
    return dict(**body,training_sha256=_hash(body),parameters=n,work_units=work,
                executed=False,device='cpu',tokenizer_integrated=False)

def _metrics(model,rows,admit):
    loss=[];correct=0
    for r in rows:
        if admit:admit()
        p=model.predict(r['tokens'])[-1]
        # Stable loss from logits, even when a probability underflows.
        v=model.config['vocab'];logits=model.graph(r['tokens'])[-v:];top=max(logits)
        loss.append(math.log(math.fsum(math.exp(x-top) for x in logits))-(logits[r['target']]-top))
        correct+=max(range(v),key=p.__getitem__)==r['target']
    return dict(cross_entropy=math.fsum(loss)/len(rows),accuracy=correct/len(rows),rows=len(rows))

def train(spec,training_sha256,confirm,*,admit=None):
    if confirm is not True:raise ValueError('explicit transformer authorization required')
    p=prepare(spec)
    if p['training_sha256']!=training_sha256:raise ValueError('training changed')
    s=p['specification'];m=Transformer(s['config'],s['seed']);initial=m.weights[:]
    opt=Adam(p['parameters'],rate=s['rate']);rng=random.Random(s['seed']);order=list(range(len(s['train'])))
    before=after=None;history=[];paused=False
    try:
        before={k:_metrics(m,s[k],admit) for k in ('train','validation')}
        for epoch in range(1,s['epochs']+1):
            rng.shuffle(order);losses=[]
            for i in order:
                if admit:admit()
                r=s['train'][i];loss,g=m.graph(r['tokens'],r['target'])
                m.weights=opt.step(m.weights,g);losses.append(loss)
            history.append(dict(epoch=epoch,mean_pre_update_loss=math.fsum(losses)/len(losses)))
        after={k:_metrics(m,s[k],admit) for k in ('train','validation')}
    except AdmissionPaused:paused=True
    artifact=None
    if opt.steps:
        artifact=dict(schema=1,policy=POLICY,config=s['config'],weights=m.weights,
                      training_sha256=training_sha256,optimizer_steps=opt.steps,
                      epochs_completed=len(history),training_complete=not paused)
        artifact['sha256']=_hash(artifact)
    report=dict(schema=1,policy=POLICY,training_sha256=training_sha256,parameters=p['parameters'],
                before=before,after=after,history=history,optimizer_steps=opt.steps,
                resource_paused=paused,weights_changed=m.weights!=initial,artifact=artifact,
                validation_used_for_gradient=False,tokenizer_integrated=False,persisted=False,
                limitation='Small token-ID decoder, not a trained general-purpose language model. No corpus provenance check or optimizer checkpoint.')
    report['sha256']=_hash(report)
    return report

def load_artifact(artifact):
    if not isinstance(artifact,dict) or set(artifact)!={'schema','policy','config','weights','training_sha256','optimizer_steps','epochs_completed','training_complete','sha256'}:
        raise ValueError('invalid transformer artifact')
    a=dict(artifact);key=a.pop('sha256');_id(key);_id(a['training_sha256'])
    if len(canonical(artifact).encode())>65536 or _hash(a)!=key or type(a['schema']) is not int or a['schema']!=1 or a['policy']!=POLICY:
        raise ValueError('artifact identity mismatch')
    c,n=architecture(a['config'])
    if not isinstance(a['weights'],list) or len(a['weights'])!=n or type(a['optimizer_steps']) is not int or not 1<=a['optimizer_steps']<=720 or type(a['epochs_completed']) is not int or not 0<=a['epochs_completed']<=30 or type(a['training_complete']) is not bool:
        raise ValueError('artifact shape or counters')
    m=Transformer(c);m.weights=[finite(x) for x in a['weights']]
    return m

def predict(artifact,tokens):
    m=load_artifact(artifact);p=m.predict(tokens)
    return dict(artifact_sha256=artifact['sha256'],probabilities=p,next_token=max(range(m.config['vocab']),key=p[-1].__getitem__),
                calibrated=False,training_complete=artifact['training_complete'])
