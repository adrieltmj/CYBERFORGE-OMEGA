"""Bounded deterministic CPU classifier search and controlled model selection."""
import hashlib
import json
import math
import random
from prometheus_deep import DenseNetwork
from prometheus_math import Adam
from omega_knowledge import export_model,restore_model

MAX_WORK=300000
MAX_CANDIDATES=4


def _fingerprint(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def prepare_search(candidates,train_rows,train_labels,validation_rows,validation_labels,
                   test_rows,test_labels,epochs=60,patience=10,seed=42,batch_size=4):
    """Validate data and compute an admission bound without training."""
    if not isinstance(candidates,list) or not 1<=len(candidates)<=MAX_CANDIDATES:
        raise ValueError('invalid candidate count')
    if type(epochs) is not int or not 1<=epochs<=100 or type(patience) is not int or not 1<=patience<=epochs:
        raise ValueError('invalid stopping settings')
    if type(seed) is not int or not 0<=seed<2**32 or type(batch_size) is not int or not 1<=batch_size<=16:
        raise ValueError('invalid seed or batch size')
    configs=[];seen=set()
    for candidate in candidates:
        if not isinstance(candidate,dict) or set(candidate)!={'widths','rate'}:
            raise ValueError('invalid candidate')
        widths=candidate['widths'];rate=candidate['rate']
        if not isinstance(widths,list) or not 3<=len(widths)<=5 or type(rate) not in (int,float) or not 1e-5<=rate<=.2:
            raise ValueError('invalid architecture or learning rate')
        model=DenseNetwork(widths,seed)
        key=(tuple(widths),float(rate))
        if key in seen: raise ValueError('duplicate candidate')
        seen.add(key);configs.append((model,float(rate)))
    first=configs[0][0]
    if any(m.widths[0]!=first.widths[0] or m.widths[-1]!=first.widths[-1] for m,_ in configs):
        raise ValueError('incompatible candidate dimensions')
    def dataset(rows,labels):
        if not isinstance(rows,list) or not 1<=len(rows)<=64 or not isinstance(labels,list) or len(rows)!=len(labels):
            raise ValueError('invalid dataset')
        for row,label in zip(rows,labels):
            first._row(row)
            if type(label) is not int or not 0<=label<first.widths[-1]:
                raise ValueError('invalid class')
        return [tuple(map(float,row)) for row in rows],labels[:]
    train=dataset(train_rows,train_labels);validation=dataset(validation_rows,validation_labels);test=dataset(test_rows,test_labels)
    sets=[set(x[0]) for x in (train,validation,test)]
    if any(sets[i]&sets[j] for i in range(3) for j in range(i+1,3)):
        raise ValueError('overlapping feature rows between data splits')
    if set(train[1])!=set(range(first.widths[-1])):
        raise ValueError('training set must cover every class')
    work=sum((epochs*len(train[0])*3+(epochs+1)*len(validation[0])+len(train[0]))*len(m.parameters) for m,_ in configs)
    work+=max(len(m.parameters) for m,_ in configs)*len(test[0])
    if work>MAX_WORK: raise ValueError('model search work budget exceeded')
    return configs,train,validation,test,work


def _evaluate(model,data,details=False):
    rows,labels=data;losses=[];pred=[];classes=model.widths[-1]
    confusion=[[0]*classes for _ in range(classes)]
    brier=[]
    for row,label in zip(rows,labels):
        logits=model._graph(row);top=max(logits)
        exp=[math.exp(v-top) for v in logits];total=math.fsum(exp)
        loss=(top-logits[label])+math.log(total)
        if not math.isfinite(loss): raise ValueError('nonfinite evaluation loss')
        losses.append(loss)
        prob=[v/total for v in exp];chosen=max(range(classes),key=prob.__getitem__)
        pred.append(chosen);confusion[label][chosen]+=1
        brier.append(math.fsum((v-int(j==label))**2 for j,v in enumerate(prob)))
    result=dict(cross_entropy=math.fsum(losses)/len(rows),accuracy=sum(a==b for a,b in zip(pred,labels))/len(rows))
    if details:
        result.update(predictions=pred,confusion_matrix=confusion,brier_multiclass=math.fsum(brier)/len(rows))
    return result


def dense_model_search(candidates,train_rows,train_labels,validation_rows,validation_labels,
                       test_rows,test_labels,epochs=60,patience=10,seed=42,batch_size=4):
    """Train candidates, select by validation cross-entropy, test only the winner."""
    configs,train,validation,test,work=prepare_search(candidates,train_rows,train_labels,validation_rows,validation_labels,test_rows,test_labels,epochs,patience,seed,batch_size)
    summaries=[];winner=None;winner_key=None
    for i,(model,rate) in enumerate(configs):
        opt=Adam(len(model.parameters),rate=rate)
        rng=random.Random(seed);order=list(range(len(train[0])))
        initial=_evaluate(model,validation)
        best=initial;best_state=model.parameters[:];best_epoch=0;stale=0
        history=[initial['cross_entropy']]
        for epoch in range(1,epochs+1):
            rng.shuffle(order)
            for start in range(0,len(order),batch_size):
                batch=order[start:start+batch_size];grad=[0.]*len(model.parameters)
                for j in batch:
                    _,g=model._graph(train[0][j],train[1][j])
                    grad=[a+b for a,b in zip(grad,g)]
                model.parameters=opt.step(model.parameters,[v/len(batch) for v in grad])
            metric=_evaluate(model,validation);history.append(metric['cross_entropy'])
            if metric['cross_entropy']<best['cross_entropy']:
                best=metric;best_state=model.parameters[:];best_epoch=epoch;stale=0
            else:
                stale+=1
                if stale>=patience: break
        model.parameters=best_state
        summary=dict(index=i,architecture=list(model.widths),rate=rate,parameter_count=len(best_state),
                     epochs_run=epoch,best_epoch=best_epoch,early_stopped=epoch<epochs,
                     validation=best,validation_loss_history=history)
        summaries.append(summary)
        key=(best['cross_entropy'],len(best_state),i)
        if winner_key is None or key<winner_key:
            winner_key=key;winner=model
    state=export_model(winner)
    restore_model(state)
    # Selection and checkpoint restoration are complete before test evaluation.
    final_test=_evaluate(winner,test,details=True)
    return dict(model=state,selected_candidate=winner_key[2],selection_metric='validation_cross_entropy',
                candidates=summaries,training=_evaluate(winner,train),test=final_test,
                data_fingerprints={k:_fingerprint(v) for k,v in zip(('train','validation','test'),(train,validation,test))},
                split_counts={k:len(v[0]) for k,v in zip(('train','validation','test'),(train,validation,test))},
                work_budget_units=work,seed=seed,backend='python_cpu')
