"""Independent bounded CPU acceptance scenarios for scientific PROMETHEUS."""
import copy
import json
import math
import hashlib
from omega_prometheus_check import audit_prometheus
from prometheus_deep import DenseNetwork


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _near(a,b,tol=1e-10):
    _require(type(a) in (int,float) and math.isfinite(a)
             and abs(a-b)<=tol,'numeric reference mismatch')


def _vector(a,b,tol=1e-10):
    _require(isinstance(a,list) and len(a)==len(b),'vector shape mismatch')
    for x,y in zip(a,b):
        _near(x,y,tol)


def _state():
    body={'schema':1,'architecture':[2,2],
          'parameters':[1.,-1.,.5,-.5,.125,-.125]}
    raw=json.dumps(body,sort_keys=True,separators=(',',':'),allow_nan=False)
    return dict(body,sha256=hashlib.sha256(raw.encode()).hexdigest())


def _probability(row):
    # Independent closed-form binary logistic reference for _state.
    logit=2*(row[0]+.5*row[1]+.125)
    p=1/(1+math.exp(-logit))
    return [p,1-p]


def _inference(run):
    model=_state()
    rows=[[-2,1],[0,0],[1,-1],[2,2]]
    expected=[_probability(r) for r in rows]
    for batch in (1,3,4):
        r=run('dense_inference',{'model':model,'rows':rows,'batch_size':batch})
        _require(len(r['probabilities'])==len(rows),'batch output count')
        for actual,target in zip(r['probabilities'],expected):
            _vector(actual,target)
            _near(math.fsum(actual),1)
        _require(r['predictions']==[max(range(2),key=p.__getitem__) for p in expected],
                 'prediction mismatch')
        _require(r['batch_count']==math.ceil(len(rows)/batch),'batch accounting')


def _gradient(run):
    # No engine loss is used to calculate this two-layer analytic reference.
    model=DenseNetwork([2,2,2])
    p=[.2,-.3,.4,.1,.05,-.1,.6,-.2,.3,.4,.1,-.2]
    model.parameters=p[:]
    row=[.7,-.4]
    label=1
    def loss(weights):
        h=[math.tanh(sum(row[i]*weights[2*i+j] for i in range(2))+weights[4+j])
           for j in range(2)]
        z=[sum(h[i]*weights[6+2*i+j] for i in range(2))+weights[10+j] for j in range(2)]
        top=max(z)
        return top+math.log(sum(math.exp(v-top) for v in z))-z[label]
    actual,g=model._graph(row,label)
    _near(actual,loss(p))
    expected=[]
    for i in range(len(p)):
        a,b=p[:],p[:]
        a[i]+=1e-5
        b[i]-=1e-5
        expected.append((loss(a)-loss(b))/2e-5)
    _vector(g,expected,1e-7)
    _require(model.parameters==p,'gradient changed model parameters')


def _classification(run):
    labels=[0,1,1,0]
    probabilities=[[.8,.2],[.4,.6],[.7,.3],[.1,.9]]
    r=run('classification_report',{'labels':labels,'probabilities':probabilities,
                                   'bins':2,'confidence_threshold':.75})
    _require(r['confusion_matrix']==[[1,1],[1,1]],'confusion mismatch')
    for name,value in (('accuracy',.5),('macro_f1',.5),('balanced_accuracy',.5),
                       ('brier',.75),('ece',.25),('coverage',.5),('selected_accuracy',.5)):
        _near(r[name],value)
    _near(r['log_loss'],-math.log(.8*.6*.3*.1)/4)
    _require(r['error_indices']==[2,3] and r['abstained_count']==2,'selection mismatch')


def _explanation(run):
    model=_state()
    x,b=[1,2],[0,0]
    a=_probability(b)[0]
    u=_probability([x[0],b[1]])[0]
    v=_probability([b[0],x[1]])[0]
    w=_probability(x)[0]
    expected=[((u-a)+(w-v))/2,((v-a)+(w-u))/2]
    r=run('dense_explain',{'model':model,'row':x,'baseline':b,'target_class':0})
    _vector(r['contributions'],expected)
    _near(r['baseline_probability'],a)
    _near(r['probability'],w)
    _near(math.fsum(r['contributions']),w-a)
    _require(r['coalitions_evaluated']==4 and r['causal_explanation'] is False,
             'explanation contract')


def _attention(run):
    params={'query':[[0,0],[0,0]],'key':[[1,2],[3,4]],
            'value':[[2,4],[6,8]],'heads':2,'causal':True}
    r=run('multihead_attention',params)
    _require(r['output']==[[2.,4.],[4.,6.]],'attention output mismatch')
    for head in r['weights']:
        _require(head==[[1.,0.],[.5,.5]],'causal weights mismatch')
    params['mask']=[[True,False],[False,True]]
    r=run('multihead_attention',params)
    _require(r['output']==[[2.,4.],[6.,8.]],'masked attention mismatch')


def _training_selection(run):
    params={'widths':[1,2,2],'train_rows':[[-2],[-1],[1],[2]],'train_labels':[0,0,1,1],
            'validation_rows':[[-1.5],[1.5]],'validation_labels':[0,1],
            'test_rows':[[-3],[3]],'test_labels':[0,1],
            'epochs':6,'seed':7,'batch_size':2,'patience':6}
    a=run('dense_train_controlled',params)
    b=run('dense_train_controlled',dict(params,test_labels=[1,0]))
    _require(a['model']==b['model'] and a['validation_history']==b['validation_history'],
             'test labels changed selected model')
    best=min(a['validation_history'],key=lambda x:(x['validation_cross_entropy'],x['epoch']))
    _require(a['best_epoch']==best['epoch'],'checkpoint selection mismatch')
    _near(a['validation']['cross_entropy'],best['validation_cross_entropy'])
    predictions=run('dense_inference',{'model':a['model'],'rows':params['test_rows']})
    _require(predictions['predictions']==a['test']['predictions'],'restored model mismatch')
    _near(a['test']['accuracy']+b['test']['accuracy'],1)
    c=run('dense_train_backend',dict(params,backend='python_cpu'))
    _require(c['model']==a['model'] and c['backend']=='python_cpu','CPU wrapper mismatch')


def _compression(run):
    model=_state()
    r=run('dense_compression_evaluate',{'model':model,'validation_rows':[[-1,-1],[1,1]],
          'validation_labels':[1,0],'prune_fraction':.5,'max_probability_error':0})
    _require(r['accepted'] is False and r['model']==model
             and 'probability_error' in r['gate_failures'],'compression gate bypass')
    _require(r['registry_modified'] is False and r['pruned_nonzero_weights']==2,
             'compression contract')
    q=r['quantized_candidate']
    predicted=run('dense_inference',{'model':q,'rows':[[-1,-1],[1,1]]})
    _require(predicted['model_format']=='dense_symmetric_int8' and
             predicted['integer_inference'] is False,'quantized inference contract')
    for p in predicted['probabilities']:
        _near(sum(p),1)


def _continual(run):
    model=_state()
    r=run('dense_continual_update',{'model':model,'new_rows':[[-2,-2],[2,2]],
          'new_labels':[1,0],'replay_rows':[[-1,-1],[1,1]],'replay_labels':[1,0],
          'retention_rows':[[-1.5,-1.5],[1.5,1.5]],'retention_labels':[1,0],
          'adaptation_rows':[[-3,-3],[3,3]],'adaptation_labels':[1,0],
          'epochs':2,'min_adaptation_loss_gain':10})
    _require(r['accepted'] is False and r['model']==model
             and 'insufficient_adaptation_gain' in r['gate_failures'],'continual gate bypass')
    _require(r['registry_modified'] is False and r['optimizer_resumed'] is False,
             'continual state contract')


def _rejections(run):
    model=_state()
    corrupt=dict(model,parameters=[0.]*6)
    run('dense_inference',{'model':corrupt,'rows':[[0,0]]},reject=True)
    run('classification_report',{'labels':[0],'probabilities':[[.2,.2]]},reject=True)
    run('multihead_attention',{'query':[[0]],'key':[[0]],'value':[[1]],'mask':[[False]]},reject=True)
    run('dense_inference',{'model':model,'rows':[[0,0]],'payload_limit':1},reject=True)
    run('dense_train_controlled',{'widths':[1,2,2],'train_rows':[[-1],[1]],'train_labels':[0,1],
        'validation_rows':[[-1],[2]],'validation_labels':[0,1],
        'test_rows':[[-3],[3]],'test_labels':[0,1],'epochs':1},reject=True)


SCENARIOS=(_inference,_gradient,_classification,_explanation,_attention,
           _training_selection,_compression,_continual,_rejections)


def audit_industrial_ai(operations,run_plan,verify_report):
    base=audit_prometheus(operations,run_plan,verify_report)
    rows=[]
    calls=0
    def run(name,parameters,reject=False):
        nonlocal calls
        calls+=1
        plan=[{'id':'ai-acceptance','operation':name,'parameters':copy.deepcopy(parameters)}]
        envelope=run_plan(plan)
        _require(verify_report(envelope),'report integrity')
        _require(envelope['report']['plan']==plan,'report plan mismatch')
        records=envelope['report']['results']
        _require(len(records)==1 and records[0]['module']=='PROMETHEUS','operation routing')
        record=records[0]
        _require(record['status']==('error' if reject else 'ok'),'unexpected operation status')
        return record.get('result')
    for scenario in SCENARIOS:
        errors=[]
        try:
            scenario(run)
        except (ValueError,TypeError,ArithmeticError,KeyError,IndexError,RuntimeError,OSError) as exc:
            errors.append(type(exc).__name__+': '+str(exc)[:180])
        rows.append({'name':scenario.__name__[1:],'passed':not errors,'errors':errors})
    return {'schema':1,'scope':'industrial_prometheus_cpu_acceptance','reference_suite':base,
            'scenarios':rows,'additional_plan_calls':calls,
            'passed':base['passed'] and all(r['passed'] for r in rows),
            'generalization_certified':False,'gpu_verified':False,'industrial_certification':False}


def main():
    from omega_operations import OPERATIONS
    from omega_workbench import run_plan,verify_report
    result=audit_industrial_ai(OPERATIONS,run_plan,verify_report)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
