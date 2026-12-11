"""Explicit loopback Ollama inventory and bounded external model inference."""
import json
import re
from decimal import Decimal
from urllib.request import Request,build_opener,ProxyHandler
from urllib.error import HTTPError,URLError
from omega_logos import NoRedirect,SYSTEM,_model,_question
from omega_genesis import _hash
from omega_cpu_policy import check_admission,AdmissionPaused
from omega_scale import estimate_scale

POLICY='external_ollama_local_v1'
BASE='http://127.0.0.1:11434'
LIMIT=262144
MIB=1024**2

def _request(path,body=None,*,opener=None):
    if path not in ('/api/tags','/api/chat'):raise ValueError('unsupported local endpoint')
    request=Request(BASE+path,data=None if body is None else json.dumps(body,ensure_ascii=False).encode(),
                    headers={'Accept':'application/json','Content-Type':'application/json'},
                    method='GET' if body is None else 'POST')
    client=opener if opener is not None else build_opener(ProxyHandler({}),NoRedirect())
    try:
        with client.open(request,timeout=10 if body is None else 60) as response:raw=response.read(LIMIT+1)
    except (HTTPError,URLError,OSError) as exc:
        raise ValueError('local Ollama unavailable or rejected request') from None
    if len(raw)>LIMIT:raise ValueError('external response byte budget')
    try:r=json.loads(raw.decode('utf-8'))
    except (ValueError,UnicodeError):raise ValueError('invalid external response') from None
    if not isinstance(r,dict):raise ValueError('invalid external response')
    return r

def _parameters(label):
    if not isinstance(label,str):return None
    m=re.fullmatch(r'([0-9]{1,6}(?:\.[0-9]{1,4})?)([KMBT])',label)
    if m is None:return None
    n=int(Decimal(m[1])*{'K':1000,'M':10**6,'B':10**9,'T':10**12}[m[2]])
    return n if 1<=n<=10**12 else None

def _metadata(item):
    if not isinstance(item,dict):raise ValueError('invalid installed model metadata')
    name=_model(item.get('name'));digest=item.get('digest');size=item.get('size')
    if not isinstance(digest,str) or not re.fullmatch(r'[0-9a-f]{64}',digest) or type(size) is not int or not 1<=size<=10**15:
        raise ValueError('invalid model digest or size')
    details=item.get('details')
    if not isinstance(details,dict):raise ValueError('missing model details')
    result=dict(name=name,digest=digest,stored_bytes=size)
    for k in ('format','family','parameter_size','quantization_level'):
        v=details.get(k,'')
        if not isinstance(v,str) or len(v)>128 or any(ord(c)<32 for c in v):raise ValueError('invalid model details')
        result[k]=v
    result['approximate_parameters']=_parameters(result['parameter_size'])
    # Quantization names describe formats; never infer actual bits/parameter
    # or tensor memory from a Q4/Q5 label.
    result['cloud_name_detected']=name.endswith('-cloud') or ':cloud' in name.lower()
    return result

def inventory(confirm,*,opener=None):
    if confirm is not True:raise ValueError('explicit local runtime inspection required')
    r=_request('/api/tags',opener=opener);models=r.get('models')
    if not isinstance(models,list) or len(models)>128:raise ValueError('invalid model inventory count')
    models=[_metadata(x) for x in models]
    if len({x['name'] for x in models})!=len(models):raise ValueError('ambiguous model names')
    return dict(schema=1,policy=POLICY,models=sorted(models,key=lambda x:x['name']),
                runtime_replied=True,weights_loaded=False,download_started=False,
                metadata_verified_independently=False)

def _admission(model,state):
    free=state.get('hardware',{}).get('available_bytes')
    known=type(free) is int and free>=0
    # Conservative policy proxy, deliberately not a runtime RAM prediction.
    required=model['stored_bytes']+(model['stored_bytes']+1)//2+1024*MIB
    paused=False
    try:check_admission(state)
    except AdmissionPaused:paused=True
    return dict(available_bytes=free if known else None,heuristic_required_bytes=required,
                admitted=known and free>=required and not paused and model['format']=='gguf'
                         and not model['cloud_name_detected'],
                resource_paused=paused,peak_memory_measured=False,
                inference_runtime_certified=False)

def preview(state,name,prompt,max_tokens,context,confirm,*,opener=None):
    _model(name);_question(prompt)
    if len(prompt.encode())>2048 or type(context) is not int or context not in (512,1024,2048) or type(max_tokens) is not int or not 16<=max_tokens<=256 or max_tokens>=context:
        raise ValueError('external inference budget exceeded')
    catalog=inventory(confirm,opener=opener)
    matches=[x for x in catalog['models'] if x['name']==name]
    if len(matches)!=1:raise ValueError('model not installed under exact name')
    model=matches[0];admission=_admission(model,state)
    body=dict(schema=1,policy=POLICY,model=model,prompt_sha256=_hash(prompt),
              max_tokens=max_tokens,context=context)
    return dict(**body,execution_sha256=_hash(body),admission=admission,
                executed=False,download_started=False,training_performed=False,
                external_runtime='ollama_loopback',
                limitation='Reported metadata and conservative disk-size heuristic only. Model digest is runtime-reported, not verified against files. No actual loading, speed or memory certification. Loopback is not proof that runtime cannot use its own network.')

def run(tuner,name,prompt,max_tokens,context,execution_sha256,confirm,*,opener=None):
    if confirm is not True:raise ValueError('explicit inference authorization required')
    p=preview(tuner.snapshot(),name,prompt,max_tokens,context,True,opener=opener)
    if p['execution_sha256']!=execution_sha256:raise ValueError('model or inference request changed; prepare again')
    if not p['admission']['admitted'] or not _admission(p['model'],tuner.snapshot())['admitted']:
        raise AdmissionPaused('external model not admitted by memory policy')
    body=dict(model=name,messages=[dict(role='system',content=SYSTEM),dict(role='user',content=prompt)],
              stream=False,keep_alive=0,options=dict(num_predict=max_tokens,num_ctx=context))
    r=_request('/api/chat',body,opener=opener)
    msg=r.get('message')
    if r.get('done') is not True or r.get('model')!=name or not isinstance(msg,dict) or msg.get('role')!='assistant' or msg.get('tool_calls'):
        raise ValueError('unexpected local inference response')
    answer=msg.get('content')
    if not isinstance(answer,str) or not answer.strip() or len(answer.encode())>65536:
        raise ValueError('empty or oversized model answer')
    # Recheck identity after execution; this detects some concurrent changes
    # but cannot prove the runtime actually used the reported bytes.
    after=[x for x in inventory(True,opener=opener)['models'] if x['name']==name]
    if after!=[p['model']]:raise ValueError('model metadata changed during inference')
    count=r.get('eval_count')
    if count is not None and (type(count) is not int or not 0<=count<=max_tokens):
        raise ValueError('unexpected generated token count')
    out=dict(schema=1,policy=POLICY,execution_sha256=execution_sha256,model=p['model'],
             answer=answer,generated_tokens=count,truncated=r.get('done_reason')=='length',
             weights_loading_delegated=True,unload_requested=True,unload_verified=False,
             training_performed=False,download_requested=False,tools_executed=False,
             independently_verified=False,local_weights_verified=False,
             runtime_network_isolation_verified=False,stored_locally=False)
    out['sha256']=_hash(out);return out
