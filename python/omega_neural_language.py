"""Bounded Unicode character tokenizer and corpus-linked causal language prototype."""
import unicodedata
from collections import Counter,defaultdict
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_neural_dataset import validate_dataset
from omega_neural_transformer import prepare,train,load_artifact,_metrics
from omega_cpu_policy import AdmissionPaused

POLICY='unicode_character_language_v1'
UNK,BOS,EOS=0,1,2
MAX_GENERATED=32
MAX_BUNDLE=60000
SETTINGS={'vocab_limit','width','heads','layers','ff','context','seed','epochs','rate'}

def normalize(text):
    if not isinstance(text,str) or len(text.encode())>4096:
        raise ValueError('text byte budget')
    if any(unicodedata.category(c)=='Cc' and c not in '\n\r\t' for c in text):
        raise ValueError('unsupported control character')
    return unicodedata.normalize('NFC',text.replace('\r\n','\n').replace('\r','\n'))

def build_tokenizer(record,limit):
    validate_dataset(record)
    if record['specification']['kind']!='text' or type(limit) is not int or not 5<=limit<=32:
        raise ValueError('text corpus and vocabulary limit 5–32 required')
    counts=Counter(c for doc in record['partitions']['train'] for c in normalize(doc))
    chars=sorted(counts,key=lambda c:(-counts[c],c))[:limit-3]
    if len(chars)<2:raise ValueError('insufficient training alphabet')
    t=dict(schema=1,policy=POLICY,dataset_id=record['id'],
           train_sha256=record['partition_sha256']['train'],characters=chars,
           special_ids=dict(unk=UNK,bos=BOS,eos=EOS))
    t['sha256']=_hash(t)
    return t

def validate_tokenizer(t):
    if not isinstance(t,dict) or set(t)!={'schema','policy','dataset_id','train_sha256','characters','special_ids','sha256'}:
        raise ValueError('invalid tokenizer')
    body=dict(t);key=body.pop('sha256');_id(key);_id(t['dataset_id']);_id(t['train_sha256'])
    chars=t['characters']
    if type(t['schema']) is not int or t['schema']!=1 or t['policy']!=POLICY or t['special_ids']!=dict(unk=0,bos=1,eos=2) or not isinstance(chars,list) or not 2<=len(chars)<=29:
        raise ValueError('tokenizer schema')
    if any(not isinstance(c,str) or len(c)!=1 or normalize(c)!=c for c in chars) or len(set(chars))!=len(chars):
        raise ValueError('invalid tokenizer characters')
    if _hash(body)!=key:raise ValueError('tokenizer identity mismatch')
    return t

def encode(t,text,*,boundaries=False):
    validate_tokenizer(t)
    if type(boundaries) is not bool:raise ValueError('invalid boundary flag')
    lookup={c:i+3 for i,c in enumerate(t['characters'])}
    ids=[lookup.get(c,UNK) for c in normalize(text)]
    return dict(tokens=[BOS]+ids+[EOS] if boundaries else ids,
                unknown_count=ids.count(UNK),character_count=len(ids),lossless=UNK not in ids)

def decode(t,tokens):
    validate_tokenizer(t)
    if not isinstance(tokens,list) or len(tokens)>4098 or any(type(i) is not int or not 0<=i<len(t['characters'])+3 for i in tokens):
        raise ValueError('invalid token identifiers')
    return ''.join('\ufffd' if i==UNK else t['characters'][i-3] for i in tokens if i not in (BOS,EOS))

def _sequences(record,t,context,seed):
    seen=set();parts={};quality={}
    for key,limit in (('train',24),('validation',12),('test',12)):
        counts=defaultdict(Counter);unknown=total=0
        for doc in record['partitions'][key]:
            encoded=encode(t,doc,boundaries=True);seq=encoded['tokens']
            unknown+=encoded['unknown_count'];total+=encoded['character_count']
            for i in range(1,len(seq)):
                counts[tuple(seq[max(0,i-context):i])][seq[i]]+=1
        candidates=[];overlap=ambiguous=0
        for prefix,targets in counts.items():
            if prefix in seen:
                overlap+=1;continue
            # Reject ambiguous next-token targets rather than teaching a
            # fabricated deterministic label. This biases this tiny prototype.
            if len(targets)!=1:
                ambiguous+=1;continue
            candidates.append(dict(tokens=list(prefix),target=next(iter(targets))))
        candidates.sort(key=lambda r:(_hash([seed,key,r]),canonical(r)))
        rows=candidates[:limit]
        # Block every earlier-partition context, including unselected and
        # ambiguous ones. Later partitions cannot influence earlier selection.
        seen.update(counts)
        parts[key]=rows
        quality[key]=dict(documents=len(record['partitions'][key]),characters=total,
                          unknown_characters=unknown,distinct_contexts=len(counts),
                          overlapping_contexts_excluded=overlap,ambiguous_contexts_excluded=ambiguous,
                          selected=len(rows),unselected=max(0,len(candidates)-len(rows)))
    if len(parts['train'])<2 or len(parts['validation'])<2:
        raise ValueError('insufficient distinct unambiguous contexts; use a larger or more varied corpus')
    return parts,quality

def prepare_language(record,settings):
    if not isinstance(settings,dict) or set(settings)!=SETTINGS:
        raise ValueError('invalid language settings')
    t=build_tokenizer(record,settings['vocab_limit'])
    # Architecture and schedule bounds validated before constructing contexts.
    from omega_neural_transformer import architecture
    config={k:settings[k] for k in ('width','heads','layers','ff','context')}
    config['vocab']=len(t['characters'])+3
    architecture(config)
    seed=settings['seed']
    if type(seed) is not int or not 0<=seed<2**32:raise ValueError('invalid seed')
    parts,quality=_sequences(record,t,config['context'],seed)
    spec=dict(config=config,seed=seed,epochs=settings['epochs'],rate=settings['rate'],
              train=parts['train'],validation=parts['validation'])
    p=prepare(spec)
    body=dict(schema=1,policy=POLICY,dataset_id=record['id'],settings=dict(settings),
              tokenizer=t,training=p,test_sha256=_hash(parts['test']),quality=quality)
    return dict(**body,language_sha256=_hash(body),executed=False,
                test_included_in_training=False,vocabulary_fit_on_training_only=True,
                semantic_leakage_checked=False)

def train_language(record,settings,language_sha256,confirm,*,admit=None):
    if confirm is not True:raise ValueError('explicit language training authorization required')
    p=prepare_language(record,settings)
    if p['language_sha256']!=language_sha256:raise ValueError('language preview changed')
    r=train(p['training']['specification'],p['training']['training_sha256'],True,admit=admit)
    bundle=None
    if r['artifact'] is not None:
        bundle=dict(schema=1,policy=POLICY,dataset_id=record['id'],settings=p['settings'],
                    language_sha256=language_sha256,tokenizer=p['tokenizer'],artifact=r['artifact'])
        bundle['sha256']=_hash(bundle);load_bundle(bundle)
    return dict(language_sha256=language_sha256,report=r,bundle=bundle,
                persisted=False,tokenizer_integrated=True,remote_called=False)

def load_bundle(bundle):
    if not isinstance(bundle,dict) or set(bundle)!={'schema','policy','dataset_id','settings','language_sha256','tokenizer','artifact','sha256'} or len(canonical(bundle).encode())>MAX_BUNDLE:
        raise ValueError('invalid language bundle')
    body=dict(bundle);key=body.pop('sha256');_id(key);_id(bundle['dataset_id']);_id(bundle['language_sha256'])
    if type(bundle['schema']) is not int or bundle['schema']!=1 or bundle['policy']!=POLICY or _hash(body)!=key:
        raise ValueError('language bundle identity mismatch')
    t=validate_tokenizer(bundle['tokenizer']);m=load_artifact(bundle['artifact'])
    s=bundle['settings']
    if not isinstance(s,dict) or set(s)!=SETTINGS or t['dataset_id']!=bundle['dataset_id'] or m.config['vocab']!=len(t['characters'])+3 or any(s[k]!=m.config[k] for k in ('width','heads','layers','ff','context')):
        raise ValueError('tokenizer/model mismatch')
    return t,m

def generate(bundle,prompt,max_new_tokens,confirm,*,admit=None):
    if confirm is not True or type(max_new_tokens) is not int or not 1<=max_new_tokens<=MAX_GENERATED:
        raise ValueError('explicit bounded generation required')
    t,m=load_bundle(bundle);encoded=encode(t,prompt)
    context=m.config['context'];ids=[BOS]+encoded['tokens'];generated=[];reason='token_limit'
    for _ in range(max_new_tokens):
        if admit:
            try:admit()
            except AdmissionPaused:reason='resource_paused';break
        p=m.predict(ids[-context:])[-1]
        token=max((i for i in range(len(p)) if i!=BOS),key=p.__getitem__)
        generated.append(token)
        if token==EOS:reason='end_token';break
        ids.append(token)
    result=dict(schema=1,bundle_sha256=bundle['sha256'],generated_tokens=generated,
                continuation=decode(t,generated),prompt_unknown_count=encoded['unknown_count'],
                generated_unknown_count=generated.count(UNK),prompt_truncated=len(encoded['tokens'])+1>context,
                stop_reason=reason,training_complete=bundle['artifact']['training_complete'],
                remote_called=False,weight_updates=False,
                limitation='Greedy character continuation from a tiny context window, not conversation or factual reasoning. Unknown characters are lossy; no accuracy guarantee.')
    result['sha256']=_hash(result);return result

def test_language(record,bundle,confirm,*,admit=None):
    if confirm is not True:raise ValueError('explicit test authorization required')
    t,m=load_bundle(bundle)
    p=prepare_language(record,bundle['settings'])
    if p['language_sha256']!=bundle['language_sha256'] or p['tokenizer']!=t or p['training']['training_sha256']!=bundle['artifact']['training_sha256'] or not bundle['artifact']['training_complete']:
        raise ValueError('complete artifact bound to corpus required')
    parts,_=_sequences(record,t,m.config['context'],bundle['settings']['seed'])
    if not parts['test']:raise ValueError('no eligible test contexts')
    report=dict(schema=1,bundle_sha256=bundle['sha256'],test_sha256=p['test_sha256'],
                metrics=_metrics(m,parts['test'],admit),weight_updates=False,
                independent_validation=False,semantic_leakage_checked=False)
    report['sha256']=_hash(report);return report
