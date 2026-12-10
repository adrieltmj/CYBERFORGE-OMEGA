"""Bounded lookup of verified local experiment reports and dense model inference."""
import hashlib
import json
import re
from prometheus_deep import DenseNetwork


def _digest(body):
    return hashlib.sha256(json.dumps(body,sort_keys=True,separators=(',', ':'),allow_nan=False).encode()).hexdigest()


def export_model(model):
    body={'schema':1,'architecture':list(model.widths),'parameters':model.parameters[:]}
    return dict(body,sha256=_digest(body))


def restore_model(state):
    if not isinstance(state,dict) or set(state)!={'schema','architecture','parameters','sha256'} or type(state['schema']) is not int or state['schema']!=1:
        raise ValueError('invalid model schema')
    model=DenseNetwork(state['architecture'])
    p=state['parameters']
    if not isinstance(p,list) or len(p)!=len(model.parameters) or any(type(v) not in (int,float) or not -1e6<=v<=1e6 for v in p):
        raise ValueError('invalid model parameters')
    if _digest({k:v for k,v in state.items() if k!='sha256'})!=state['sha256']:
        raise ValueError('model checksum mismatch')
    model.parameters=list(map(float,p))
    return model


def search_reports(store, query='', limit=20):
    """Literal case-insensitive lookup of operation IDs, names and module labels."""
    if not isinstance(query,str) or len(query)>128 or type(limit) is not int or not 1<=limit<=20:
        raise ValueError('invalid search')
    q=query.strip().casefold(); matches=[]
    for envelope in reversed(store.history('plan')):
        report=envelope['report']
        for plan,result in zip(report['plan'],report['results']):
            if q and not any(q in v.casefold() for v in (plan['id'],plan['operation'],result['module'])):
                continue
            model=result.get('result',{}).get('model') if result['status']=='ok' else None
            matches.append({'report_sha256':envelope['sha256'],'id':plan['id'],'operation':plan['operation'],'module':result['module'],'status':result['status'],'has_model':isinstance(model,dict)})
            if len(matches)>=limit: return matches
    return matches


def predict_saved(store, report_sha256, operation_id, rows):
    if not isinstance(report_sha256,str) or not re.fullmatch('[0-9a-f]{64}',report_sha256) or not isinstance(operation_id,str) or not 1<=len(operation_id)<=64 or not isinstance(rows,list) or not 1<=len(rows)<=64:
        raise ValueError('invalid prediction request')
    for envelope in reversed(store.history('plan')):
        if envelope['sha256']!=report_sha256: continue
        for result in envelope['report']['results']:
            if result['id']!=operation_id or result['status']!='ok': continue
            model=restore_model(result['result'].get('model'))
            probabilities=[model.predict(row) for row in rows]
            return {'report_sha256':report_sha256,'operation_id':operation_id,'probabilities':probabilities,'predictions':[max(range(len(p)),key=p.__getitem__) for p in probabilities]}
    raise ValueError('saved model not found')
