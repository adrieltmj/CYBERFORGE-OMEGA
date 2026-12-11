"""Bounded dense CPU training with validation-selected model restoration."""
import math
import random
from prometheus_deep import DenseNetwork
from prometheus_math import Adam
from omega_knowledge import export_model, restore_model
from omega_ai_contract import _split, _fingerprint

MAX_WORK = 150_000


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('invalid neural training budget')
    return value


def _number(value, low, high):
    if type(value) not in (int,float) or not low <= value <= high:
        raise ValueError('invalid neural training setting')
    return float(value)


def _evaluate(model, rows, labels):
    losses, predictions = [], []
    for row,label in zip(rows,labels):
        logits = model._graph(row)
        top = max(logits)
        losses.append(math.log(math.fsum(math.exp(v-top) for v in logits))
                      + (top-logits[label]))
        predictions.append(max(range(len(logits)),key=logits.__getitem__))
    return {'cross_entropy':math.fsum(losses)/len(rows),
            'accuracy':sum(a==b for a,b in zip(predictions,labels))/len(rows),
            'predictions':predictions}


def dense_train_controlled(widths, train_rows, train_labels,
                           validation_rows, validation_labels, test_rows, test_labels,
                           epochs=60, rate=.03, batch_size=4, seed=42,
                           l2=.001, clip_norm=1.0, patience=8, min_delta=1e-5):
    """Train tanh dense classifier; select by validation CE, never test CE.

    L2 objective is half lambda times squared weights (not biases).
    Clip the combined mean batch gradient and regularization by global L2 norm.
    Epoch zero is eligible for selection. Return existing dense model schema.
    """
    if not isinstance(widths,list) or not 3<=len(widths)<=5:
        raise ValueError('expected at least one hidden layer')
    model = DenseNetwork(widths,seed=seed)
    epochs = _integer(epochs,1,100)
    batch_size = _integer(batch_size,1,64)
    patience = _integer(patience,1,100)
    rate = _number(rate,1e-6,1)
    l2 = _number(l2,0,1)
    clip_norm = _number(clip_norm,1e-6,100)
    min_delta = _number(min_delta,0,1)
    a,y = _split(train_rows,train_labels,'classification',widths[0])
    v,z = _split(validation_rows,validation_labels,'classification',widths[0])
    b,t = _split(test_rows,test_labels,'classification',widths[0])
    for rows,labels in ((a,y),(v,z),(b,t)):
        for row,label in zip(rows,labels):
            model._row(row)
            if label >= widths[-1]:
                raise ValueError('invalid model class')
    if set(y) != set(range(widths[-1])):
        raise ValueError('training must cover every output class')
    if set(a)&set(v) or set(a)&set(b) or set(v)&set(b):
        raise ValueError('overlapping feature rows between splits')
    size = len(model.parameters)
    # Conservative parameter-row accounting, not a FLOP or latency estimate.
    work = size*((epochs+2)*len(a)+(epochs+1)*len(v)+len(b))
    if work > MAX_WORK:
        raise ValueError('experiment budget exceeded')
    mask = []
    for n,m in zip(widths,widths[1:]):
        mask.extend([True]*(n*m)+[False]*m)
    opt = Adam(size,rate=rate)
    rng = random.Random(seed)
    order = list(range(len(a)))
    initial = _evaluate(model,a,y)
    best_loss = _evaluate(model,v,z)['cross_entropy']
    anchor = best_loss
    best_parameters = model.parameters[:]
    best_epoch = stale = clipped = steps = 0
    history = [{'epoch':0,'validation_cross_entropy':best_loss}]
    max_norm = 0.0
    reason = 'epoch_limit'
    for epoch in range(1,epochs+1):
        rng.shuffle(order)
        for start in range(0,len(order),batch_size):
            batch = order[start:start+batch_size]
            total = [0.0]*size
            for i in batch:
                _,gradient = model._graph(a[i],y[i])
                total = [p+g for p,g in zip(total,gradient)]
            g = [s/len(batch)+(l2*w if regularized else 0.0)
                 for s,w,regularized in zip(total,model.parameters,mask)]
            norm = math.hypot(*g)
            if not math.isfinite(norm):
                raise ValueError('nonfinite gradient norm')
            max_norm = max(max_norm,norm)
            if norm > clip_norm:
                g = [value*(clip_norm/norm) for value in g]
                clipped += 1
            model.parameters = opt.step(model.parameters,g)
            steps += 1
        loss = _evaluate(model,v,z)['cross_entropy']
        history.append({'epoch':epoch,'validation_cross_entropy':loss})
        if loss < best_loss:
            best_loss, best_epoch = loss, epoch
            best_parameters = model.parameters[:]
        if loss < anchor and anchor-loss >= min_delta:
            anchor, stale = loss, 0
        else:
            stale += 1
        if stale >= patience:
            reason = 'validation_patience'
            break
    model.parameters = best_parameters
    state = export_model(model)
    selected = restore_model(state)
    return {'method':'dense_adam_validation_selected','architecture':widths[:],
            'parameter_count':size,'seed':seed,'epochs_requested':epochs,
            'epochs_completed':epoch,'best_epoch':best_epoch,'reason':reason,
            'training_before':initial,'training_after':_evaluate(selected,a,y),
            'validation':_evaluate(selected,v,z),'test':_evaluate(selected,b,t),
            'validation_history':history,'optimizer_steps':steps,
            'clipped_steps':clipped,'max_preclip_gradient_norm':max_norm,
            'l2':l2,'clip_norm':clip_norm,'patience':patience,'min_delta':min_delta,
            'train_sha256':_fingerprint(a,y,'classification'),
            'validation_sha256':_fingerprint(v,z,'classification'),
            'test_sha256':_fingerprint(b,t,'classification'),
            'model':state,'backend':'python_cpu','independence_verified':False,
            'work_budget_units':work}
