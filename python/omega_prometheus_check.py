"""Explicit CPU acceptance gate for the fixed scientific PROMETHEUS inventory."""
import copy
import hashlib
import json
import math
from omega_newton_check import reference_errors
from omega_knowledge import restore_model
from omega_model_compress import restore_quantized_model
from prometheus_deep import DenseNetwork
from omega_dense_control import _evaluate


def _zero_state():
    body = {'schema':1,'architecture':[1,2],'parameters':[0,0,0,0]}
    return dict(body,sha256=hashlib.sha256(json.dumps(
        body,sort_keys=True,separators=(',', ':')).encode()).hexdigest())


def references():
    """Independent small analytic/invariant fixtures; no catalogue dependency."""
    zero = (0,1e-10)
    half = (.5,1e-12)
    binary = {'train_rows':[[-2],[-1],[1],[2]],'train_labels':[0,0,1,1],
              'test_rows':[[-3],[3]],'test_labels':[0,1]}
    controlled = dict(binary,widths=[1,2,2],validation_rows=[[-1.5],[1.5]],
                      validation_labels=[0,1],epochs=2)
    regression = {'train_rows':[[-2],[-1],[1],[2]],'train_targets':[0]*4,
                  'test_rows':[[-3],[3]],'test_targets':[0,0]}
    state = _zero_state()
    return (
        ('metrics',{'labels':[0,1],'probabilities':[.1,.9]},
         {'accuracy':(1,0),'brier':(.01,1e-12)}),
        ('ai_dataset_audit',regression,{'review_required':False,'overlap_unique_count':(0,0)}),
        ('tree_classify',binary,{'predictions':[(0,0),(1,0)],'test_accuracy':(1,0)}),
        ('forest_classify',dict(binary,trees=4,seed=7),{'tree_count':(4,0),'test_count':(2,0),'probabilities_calibrated':False}),
        ('linear_fit',{'rows':[[0],[1]],'targets':[0,0],'epochs':2},
         {'weights':[zero],'bias':zero,'training_mse_after':zero,'checkpoint':{'steps':(2,0)}}),
        ('evaluate_linear',dict(regression,epochs=2),{'test_mse':zero,'predictions':[zero,zero]}),
        ('dense_evaluate',dict(binary,widths=[1,2,2],epochs=2),{'architecture':[(1,0),(2,0),(2,0)],'test_count':(2,0)}),
        ('dense_train_controlled',controlled,{'epochs_completed':(2,0),'backend':'python_cpu'}),
        ('dense_train_backend',dict(controlled,backend='python_cpu'),
         {'backend':'python_cpu','device':'cpu','peak_memory_certified':False}),
        ('dense_continual_update',{'model':state,'new_rows':[[-2],[2]],'new_labels':[0,1],
                                  'replay_rows':[[-1],[1]],'replay_labels':[0,1],
                                  'retention_rows':[[-1.5],[1.5]],'retention_labels':[0,1],
                                  'adaptation_rows':[[-3],[3]],'adaptation_labels':[0,1],
                                  'epochs':2,'min_adaptation_loss_gain':1},
         {'accepted':False,'decision':'retain_parent','selected_sha256':state['sha256'],'registry_modified':False}),
        ('dense_compression_evaluate',{'model':state,'validation_rows':[[-1],[1]],'validation_labels':[0,1]},
         {'accepted':True,'max_probability_error':zero,'raw_quantized_bytes':(20,0),'integer_inference':False}),
        ('dense_inference',{'model':state,'rows':[[-1],[1]],'batch_size':1},
         {'probabilities':[[half,half],[half,half]],'predictions':[(0,0),(0,0)],'timing_measured':False}),
        ('classification_report',{'labels':[0,1],'probabilities':[[.5,.5],[.5,.5]]},
         {'accuracy':half,'brier':half,'ece':zero,'log_loss':(math.log(2),1e-12)}),
        ('dense_explain',{'model':state,'row':[1],'baseline':[0]},
         {'baseline_probability':half,'probability':half,'contributions':[zero],'additivity_residual':zero}),
        ('multihead_attention',{'query':[[0],[0]],'key':[[1],[2]],'value':[[2],[4]],'causal':True},
         {'output':[[(2,0)],[(3,0)]],'weights':[[[(1,0),zero],[half,half]]]}),
        ('transformer_sequence',{'rows':[[0,0],[0,0]],'heads':2,'layers':2,'positions':False},
         {'output':[[zero,zero],[zero,zero]],'parameter_count':(64,0),'trained':False}),
        ('ridge_evaluate',regression,{'predictions':[zero,zero],'test_metrics':{'rmse':zero}}),
        ('scaled_ridge_evaluate',regression,{'predictions':[zero,zero],'feature_means':[zero]}),
        ('ridge_select',dict(regression,alphas=[.1,1],folds=2),
         {'selected_alpha':(.1,1e-12),'selected_cv_rmse':zero,'evaluation':{'predictions':[zero,zero]}}),
    )


def gradient_check():
    """Compare analytic backprop to central differences on a tiny dense model."""
    model = DenseNetwork([2,2,2],seed=7)
    row,label = [.3,-.4],1
    _,analytic = model._graph(row,label)
    errors = []
    h = 1e-5
    for i,p in enumerate(model.parameters):
        try:
            model.parameters[i] = p+h
            plus = _evaluate(model,[row],[label])['cross_entropy']
            model.parameters[i] = p-h
            minus = _evaluate(model,[row],[label])['cross_entropy']
        finally:
            model.parameters[i] = p
        errors.append(abs(analytic[i]-(plus-minus)/(2*h)))
    maximum = max(errors)
    return {'parameters_checked':len(errors),'max_absolute_error':maximum,
            'tolerance':1e-7,'passed':math.isfinite(maximum) and maximum<=1e-7}


def audit_prometheus(operations, run_plan, verify_report):
    """Run each fixed CPU fixture twice; never automatically invoke CUDA."""
    fixtures = references()
    names = [name for name,_,_ in fixtures]
    inventory = {name for name,(module,_) in operations.items() if module=='PROMETHEUS'}
    inventory_errors = []
    if inventory != set(names) or len(names)!=len(set(names)):
        inventory_errors.append('PROMETHEUS reference inventory mismatch')
    results = []
    for name,params,expected in fixtures:
        errors = []
        envelopes = []
        try:
            for _ in range(2):
                plan = [{'id':'reference','operation':name,'parameters':copy.deepcopy(params)}]
                envelope = run_plan(plan)
                if not verify_report(envelope):
                    raise ValueError('report integrity failed')
                records = envelope['report']['results']
                if (len(records)!=1 or records[0].get('id')!='reference'
                        or records[0].get('module')!='PROMETHEUS'
                        or records[0].get('status')!='ok'
                        or envelope['report']['plan']!=plan):
                    raise ValueError('operation routing failed')
                value = records[0]['result']
                errors.extend(reference_errors(value,expected))
                if 'model' in value:
                    restore_model(value['model'])
                if 'quantized_candidate' in value:
                    restore_quantized_model(value['quantized_candidate'])
                if name=='forest_classify':
                    for votes in value['vote_fractions']:
                        if len(votes)!=2 or any(not 0<=p<=1 for p in votes) or abs(math.fsum(votes)-1)>1e-12:
                            errors.append('invalid vote fractions')
                if name in ('dense_train_controlled','dense_train_backend'):
                    best = min(value['validation_history'],key=lambda h:(h['validation_cross_entropy'],h['epoch']))
                    if (value['best_epoch']!=best['epoch'] or
                            abs(value['validation']['cross_entropy']-best['validation_cross_entropy'])>1e-10):
                        errors.append('validation selection mismatch')
                envelopes.append(envelope)
            if envelopes[0]!=envelopes[1]:
                errors.append('CPU repeat mismatch')
        except (ValueError,TypeError,ArithmeticError,KeyError,IndexError,RuntimeError,OSError) as exc:
            errors.append('execution exception: '+type(exc).__name__)
        results.append({'operation':name,'passed':not errors,'errors':errors})
    try:
        gradients = gradient_check()
    except (ValueError,TypeError,ArithmeticError,RuntimeError) as exc:
        gradients = {'passed':False,'error':type(exc).__name__}
    return {'schema':1,'scope':'bounded_prometheus_cpu_acceptance',
            'expected_operations':len(inventory),'reference_cases':len(results),
            'passed_cases':sum(r['passed'] for r in results),
            'inventory_errors':inventory_errors,'results':results,'gradient_check':gradients,
            'passed':not inventory_errors and all(r['passed'] for r in results) and gradients['passed'],
            'gpu_verified':False,'industrial_certification':False}


def main():
    from omega_operations import OPERATIONS
    from omega_workbench import run_plan, verify_report
    report = audit_prometheus(OPERATIONS,run_plan,verify_report)
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
