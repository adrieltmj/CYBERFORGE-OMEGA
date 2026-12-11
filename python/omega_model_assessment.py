"""Bounded, read-only evaluation and promotion advice for registered classifiers."""
import hashlib
import math
from omega_workbench import canonical

def _hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def reference_logits(model,row):
    """Plain FP64 forward pass, independent of TensorTape graph execution."""
    x=list(map(float,model._row(row)))
    offset=0
    for layer,(n,m) in enumerate(zip(model.widths,model.widths[1:])):
        w=model.parameters[offset:offset+n*m];offset+=n*m
        b=model.parameters[offset:offset+m];offset+=m
        x=[math.fsum([b[j],*(x[i]*w[i*m+j] for i in range(n))]) for j in range(m)]
        if layer<len(model.widths)-2:
            x=[math.tanh(v) for v in x]
    if offset!=len(model.parameters) or not all(math.isfinite(v) for v in x):
        raise ValueError('invalid reference inference')
    return x

def _data(model,rows,labels):
    if not isinstance(rows,list) or not 1<=len(rows)<=64 or not isinstance(labels,list) or len(labels)!=len(rows):
        raise ValueError('invalid evaluation dataset')
    values=[]
    for row,label in zip(rows,labels):
        model._row(row)
        if type(label) is not int or not 0<=label<model.widths[-1]:
            raise ValueError('invalid class')
        values.append([float(x) for x in row])
    if len({tuple(r) for r in values})!=len(values):
        raise ValueError('duplicate evaluation feature rows')
    return values,labels[:]

def evaluate_model(model,rows,labels):
    rows,labels=_data(model,rows,labels)
    classes=model.widths[-1]
    confusion=[[0]*classes for _ in range(classes)]
    losses=[];briers=[];predictions=[];max_delta=0.
    for row,label in zip(rows,labels):
        logits=reference_logits(model,row)
        top=max(logits);exps=[math.exp(z-top) for z in logits];total=math.fsum(exps)
        p=[z/total for z in exps]
        actual=model.predict(row)
        if len(actual)!=classes or any(not math.isfinite(z) or not 0<=z<=1 for z in actual):
            raise ValueError('invalid model probability')
        delta=max(abs(a-b) for a,b in zip(p,actual))
        if delta>1e-9:
            raise ValueError('independent inference disagreement')
        max_delta=max(max_delta,delta)
        chosen=max(range(classes),key=p.__getitem__)
        predictions.append(chosen);confusion[label][chosen]+=1
        losses.append((top-logits[label])+math.log(total))
        briers.append(math.fsum((z-int(i==label))**2 for i,z in enumerate(p)))
    support=[sum(r) for r in confusion]
    recall=[confusion[i][i]/n if n else None for i,n in enumerate(support)]
    known=[r for r in recall if r is not None]
    return dict(count=len(rows),data_sha256=_hash([rows,labels]),
                accuracy=sum(a==b for a,b in zip(predictions,labels))/len(rows),
                cross_entropy=math.fsum(losses)/len(rows),brier_multiclass=math.fsum(briers)/len(rows),
                macro_recall_observed_classes=math.fsum(known)/len(known),
                all_classes_observed=all(support),class_support=support,per_class_recall=recall,
                confusion_matrix=confusion,predictions=predictions,
                inference_check='independent_plain_forward_probability_crosscheck',
                max_probability_difference=max_delta,
                evaluation_scope='user_supplied_rows_independence_not_established')

def evaluate_registered(registry,key,rows,labels):
    return dict(id=key,**evaluate_model(registry.load(key),rows,labels))

def promotion_preview(registry,baseline_id,candidate_id,rows,labels,min_loss_improvement=0.01,max_accuracy_drop=0.0):
    if baseline_id==candidate_id:
        raise ValueError('distinct model IDs required')
    if type(min_loss_improvement) not in (int,float) or not math.isfinite(min_loss_improvement) or not 0<min_loss_improvement<=1:
        raise ValueError('invalid minimum relative loss improvement')
    if type(max_accuracy_drop) not in (int,float) or not math.isfinite(max_accuracy_drop) or not 0<=max_accuracy_drop<=1:
        raise ValueError('invalid maximum accuracy drop')
    a,b=registry.load(baseline_id),registry.load(candidate_id)
    if a.widths[0]!=b.widths[0] or a.widths[-1]!=b.widths[-1]:
        raise ValueError('incompatible model dimensions')
    baseline=evaluate_model(a,rows,labels);candidate=evaluate_model(b,rows,labels)
    loss=baseline['cross_entropy'];gain=(loss-candidate['cross_entropy'])/loss if loss>0 else None
    drop=baseline['accuracy']-candidate['accuracy']
    checks=dict(class_coverage=baseline['all_classes_observed'],
                relative_loss_improvement=gain is not None and gain>=min_loss_improvement,
                accuracy_drop=drop<=max_accuracy_drop)
    result=dict(baseline_id=baseline_id,candidate_id=candidate_id,baseline=baseline,candidate=candidate,
                observed_relative_loss_improvement=gain,observed_accuracy_drop=drop,
                thresholds=dict(min_loss_improvement=min_loss_improvement,max_accuracy_drop=max_accuracy_drop),
                checks=checks,eligible_for_user_review=all(checks.values()),
                promoted=False,weights_updated=False,
                limitation='descriptive comparison on supplied rows; no proof of independence or generalization')
    result['sha256']=_hash(result)
    return result
