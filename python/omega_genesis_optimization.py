"""Bounded exact parameter fitting with separately evaluated validation data."""
import itertools
from fractions import Fraction
from omega_genesis import _hash
from omega_genesis_model import preview_model,number,bounded
from omega_genesis_dimensions import check_dimensions
from omega_genesis_counterexample import _point
from omega_cpu_policy import AdmissionPaused
from omega_workbench import canonical

MAX_CANDIDATES=64
MAX_EVALUATIONS=1024
POLICY='exact_parameter_grid_v1'

def prepare_optimization(spec):
    if not isinstance(spec,dict) or set(spec)!={'model','hypothesis_id','output','parameters','fit','validation'}:
        raise ValueError('invalid optimization specification')
    if len(canonical(spec).encode())>32000:raise ValueError('optimization input budget')
    p=preview_model(spec['model'],spec['hypothesis_id']);m=p['model']
    dims=check_dimensions(m,spec['hypothesis_id'])
    if not dims['all_consistent']:raise ValueError('coherent SI model required')
    out=spec['output']
    if not isinstance(out,str) or out not in m['outputs']:raise ValueError('unknown output')
    variables={v['name']:v for v in m['variables']}
    params={v['name']:v for v in m['parameters']}
    axes=spec['parameters']
    if not isinstance(axes,list) or not 1<=len(axes)<=2:raise ValueError('one or two tunable parameters required')
    seen=set();normalized=[]
    for a in axes:
        if not isinstance(a,dict) or set(a)!={'name','levels'}:raise ValueError('parameter axis schema')
        k=a['name']
        if not isinstance(k,str) or k not in params or k in seen:raise ValueError('invalid parameter axis')
        seen.add(k)
        if not isinstance(a['levels'],list) or not 2<=len(a['levels'])<=8:raise ValueError('parameter level count')
        levels=sorted({number(v) for v in a['levels']})
        if len(levels)!=len(a['levels']):raise ValueError('duplicate parameter level')
        normalized.append(dict(name=k,levels=[str(v) for v in levels]))
    # Disjoint inputs, including duplicates inside each set, are rejected.
    # This guards exact overlap, not provenance or statistical independence.
    input_ids=set();datasets={}
    for key in ('fit','validation'):
        data=spec[key]
        if not isinstance(data,list) or not 2<=len(data)<=16:raise ValueError('dataset size')
        rows=[]
        for r in data:
            if not isinstance(r,dict) or set(r)!={'inputs','target'} or not isinstance(r['inputs'],dict) or set(r['inputs'])!=variables.keys():
                raise ValueError('invalid data row')
            inputs={}
            for k,v in r['inputs'].items():
                q=number(v);b=variables[k]
                if not number(b['lower'])<=q<=number(b['upper']):raise ValueError('input outside model domain')
                inputs[k]=str(q)
            identity=canonical(inputs)
            if identity in input_ids:raise ValueError('duplicate or overlapping input')
            input_ids.add(identity)
            rows.append(dict(inputs=inputs,target=str(number(r['target']))))
        datasets[key]=rows
    candidates=[dict(zip([a['name'] for a in normalized],values))
                for values in itertools.product(*(a['levels'] for a in normalized))]
    baseline={k:params[k]['value'] for k in sorted(seen)}
    # Evaluate the original parameters for comparison but never select an
    # off-grid baseline. Validation is reserved for baseline and selected model.
    cost=(len(candidates)+1)*len(datasets['fit'])+2*len(datasets['validation'])
    if len(candidates)>MAX_CANDIDATES or cost>MAX_EVALUATIONS:
        raise ValueError('optimization evaluation budget')
    spec=dict(model=m,hypothesis_id=spec['hypothesis_id'],output=out,parameters=normalized,**datasets)
    body=dict(schema=1,policy=POLICY,spec=spec,model_sha256=p['model_sha256'],
              dimensions_sha256=dims['sha256'],candidates=candidates,baseline=baseline)
    return dict(**body,optimization_sha256=_hash(body),candidate_count=len(candidates),
                maximum_evaluations=cost,executed=False,validation_used_for_selection=False,
                data_provenance_verified=False)

def _score(model,output,values,rows,admit):
    candidate={**model,'parameters':[dict(p,value=values.get(p['name'],p['value'])) for p in model['parameters']]}
    loss=Fraction(0);evaluated=0
    for row in rows:
        if admit is not None:
            try:admit()
            except AdmissionPaused:return dict(status='resource_paused',mse=None,evaluated=evaluated)
        status,y,_=_point(candidate,row['inputs'],output)
        evaluated+=1
        if status!='defined':return dict(status=status,mse=None,evaluated=evaluated)
        try:
            error=bounded(y-number(row['target']))
            loss=bounded(loss+bounded(error*error))
        except ValueError:return dict(status='loss_budget_exceeded',mse=None,evaluated=evaluated)
    return dict(status='ok',mse=str(bounded(loss/len(rows))),evaluated=evaluated)

def run_optimization(spec,optimization_sha256,confirm,*,admit=None):
    if confirm is not True:raise ValueError('explicit optimization authorization required')
    p=prepare_optimization(spec)
    if p['optimization_sha256']!=optimization_sha256:raise ValueError('optimization changed after preview')
    s=p['spec'];m=s['model'];out=s['output'];rows=[];paused=False
    def score(values,data):
        nonlocal paused
        if paused:return dict(status='not_attempted',mse=None,evaluated=0)
        r=_score(m,out,values,data,admit)
        if r['status']=='resource_paused':paused=True
        return r
    baseline_fit=score(p['baseline'],s['fit'])
    for i,values in enumerate(p['candidates']):
        rows.append(dict(index=i,parameters=values,**score(values,s['fit'])))
    valid=[r for r in rows if r['status']=='ok']
    # No recommendation from a resource-truncated grid.
    best=min(valid,key=lambda r:(Fraction(r['mse']),r['index'])) if valid and not paused else None
    baseline_validation=None;selected_validation=None;sensitivity=[]
    if best is not None:
        baseline_validation=score(p['baseline'],s['validation'])
        selected_validation=score(best['parameters'],s['validation'])
        for a in s['parameters']:
            key=a['name']
            matched=[r for r in rows if all(r['parameters'][k]==v for k,v in best['parameters'].items() if k!=key)]
            sensitivity.append(dict(parameter=key,other_parameters_fixed=True,
                                    levels=[dict(value=r['parameters'][key],fit_mse=r['mse'],status=r['status']) for r in matched]))
    selected_model=None
    if best is not None:
        selected_model={**m,'parameters':[dict(x,value=best['parameters'].get(x['name'],x['value'])) for x in m['parameters']]}
        selected_model=preview_model(selected_model,s['hypothesis_id'])['model']
    validation_complete=(selected_validation is not None and selected_validation['status']=='ok' and
                         baseline_validation is not None and baseline_validation['status']=='ok')
    comparison=None
    if validation_complete:
        a,b=Fraction(baseline_validation['mse']),Fraction(selected_validation['mse'])
        comparison='lower' if b<a else 'higher' if b>a else 'equal'
    result=dict(schema=1,policy=POLICY,optimization_sha256=optimization_sha256,specification=s,
                model_sha256=p['model_sha256'],dimensions_sha256=p['dimensions_sha256'],
                candidate_scores=rows,baseline_parameters=p['baseline'],baseline_fit=baseline_fit,
                selected_index=None if best is None else best['index'],
                selected_model=selected_model,baseline_validation=baseline_validation,
                selected_validation=selected_validation,validation_comparison=comparison,
                sensitivity=sensitivity,resource_paused=paused,
                grid_completed=all(r['status'] not in ('resource_paused','not_attempted') for r in rows),
                evaluations=baseline_fit['evaluated']+sum(r['evaluated'] for r in rows)+sum(r['evaluated'] for r in (baseline_validation,selected_validation) if r is not None),
                executed=True,validation_used_for_selection=False,data_provenance_verified=False,
                global_optimum_proven=False,scientific_validity_proven=False,persisted=False,
                limitation='Minimum fit MSE among successfully evaluated grid candidates only. Validation is held apart by exact input identity, not proven independent or experimentally measured. Sensitivity is a conditional grid profile, not a derivative or uncertainty estimate.')
    result['sha256']=_hash(result)
    if len(canonical(result).encode())>524288:raise ValueError('optimization result budget')
    return result
