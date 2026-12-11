"""Bounded multiclass evaluation and baseline-relative exact Shapley values."""
import math
from omega_dense_control import _integer, _number
from omega_inference import _validate_output, _prepare_python
from omega_knowledge import restore_model
from omega_model_compress import restore_quantized_model


def classification_report(labels, probabilities, bins=5, confidence_threshold=.5):
    """Evaluate supplied class probabilities; never fit a calibrator.

    Confusion rows are true classes, columns predicted classes. Macro-F1
    includes classes with actual or predicted support, not absent classes.
    Log loss floors true-class probabilities at 1e-15. Brier is the sum
    over classes, averaged over samples. ECE is top-label, equal-width.
    """
    bins = _integer(bins,2,10)
    threshold = _number(confidence_threshold,0,1)
    if (not isinstance(probabilities,list) or not 1<=len(probabilities)<=64
            or not isinstance(probabilities[0],list) or not 2<=len(probabilities[0])<=16):
        raise ValueError('invalid probability dimensions')
    n,k = len(probabilities),len(probabilities[0])
    _validate_output(probabilities,n,k)
    if (not isinstance(labels,list) or len(labels)!=n
            or any(type(y) is not int or not 0<=y<k for y in labels)):
        raise ValueError('invalid class labels')
    predictions = [max(range(k),key=p.__getitem__) for p in probabilities]
    confidence = [p[c] for p,c in zip(probabilities,predictions)]
    correct = [int(a==b) for a,b in zip(labels,predictions)]
    confusion = [[0]*k for _ in range(k)]
    groups = [[] for _ in range(bins)]
    for i,(y,c,p) in enumerate(zip(labels,predictions,confidence)):
        confusion[y][c] += 1
        groups[min(bins-1,int(p*bins))].append(i)
    per_class = []
    for c in range(k):
        tp = confusion[c][c]
        support = sum(confusion[c])
        predicted = sum(row[c] for row in confusion)
        per_class.append({'class':c,'support':support,'predicted_count':predicted,
                          'precision':tp/predicted if predicted else None,
                          'recall':tp/support if support else None,
                          'f1':2*tp/(support+predicted) if support+predicted else None})
    f1 = [r['f1'] for r in per_class if r['f1'] is not None]
    recall = [r['recall'] for r in per_class if r['recall'] is not None]
    calibration = []
    for i,indices in enumerate(groups):
        count = len(indices)
        calibration.append({'lower':i/bins,'upper':(i+1)/bins,'count':count,
                            'mean_confidence':math.fsum(confidence[j] for j in indices)/count if count else None,
                            'accuracy':sum(correct[j] for j in indices)/count if count else None})
    ece = math.fsum(b['count']*abs(b['mean_confidence']-b['accuracy'])
                    for b in calibration if b['count'])/n
    selected = [i for i,p in enumerate(confidence) if p>=threshold]
    entropy = [-math.fsum(p*math.log(p) for p in row if p>0) for row in probabilities]
    return {'method':'multiclass_probability_diagnostics','count':n,'class_count':k,
            'accuracy':sum(correct)/n,'macro_f1':math.fsum(f1)/len(f1),
            'balanced_accuracy':math.fsum(recall)/len(recall),
            'confusion_matrix':confusion,'per_class':per_class,
            'predictions':predictions,'confidence':confidence,
            'error_indices':[i for i,c in enumerate(correct) if not c],
            'log_loss':-math.fsum(math.log(max(p[y],1e-15)) for p,y in zip(probabilities,labels))/n,
            'log_loss_floor':1e-15,
            'brier':math.fsum((p[c]-int(c==y))**2 for p,y in zip(probabilities,labels)
                               for c in range(k))/n,
            'ece':ece,'calibration_bins':calibration,
            'mean_predictive_entropy_nats':math.fsum(entropy)/n,
            'confidence_threshold':threshold,'coverage':len(selected)/n,
            'selected_accuracy':sum(correct[i] for i in selected)/len(selected) if selected else None,
            'abstained_count':n-len(selected),'calibrator_fitted':False,
            'independence_verified':False,'epistemic_uncertainty_estimated':False}


def dense_explain(model, row, baseline, target_class=None):
    """Exact Shapley allocation for one baseline replacement game (<=8 features).

    Every coalition uses observed features from row and remaining features
    from baseline. This is not conditional/causal SHAP or population-level
    feature importance. The target is a fixed class probability.
    """
    quantized = isinstance(model,dict) and model.get('format')=='dense_symmetric_int8'
    restored = restore_quantized_model(model) if quantized else restore_model(model)
    x,b = list(restored._row(row)),list(restored._row(baseline))
    d = len(x)
    if d>8 or (1<<d)*len(restored.parameters)>150_000:
        raise ValueError('explanation budget exceeded')
    predict = _prepare_python(restored)
    full = predict([x])[0]
    target = max(range(len(full)),key=full.__getitem__) if target_class is None else _integer(target_class,0,len(full)-1)
    masks = 1<<d
    values = []
    for start in range(0,masks,32):
        batch = [[x[i] if mask & (1<<i) else b[i] for i in range(d)]
                 for mask in range(start,min(start+32,masks))]
        result = predict(batch)
        _validate_output(result,len(batch),len(full))
        values.extend(p[target] for p in result)
    contributions = []
    for i in range(d):
        bit = 1<<i
        contribution = math.fsum((values[mask|bit]-values[mask])/
                                  (d*math.comb(d-1,mask.bit_count()))
                                  for mask in range(masks) if not mask & bit)
        contributions.append(contribution)
    delta = values[-1]-values[0]
    residual = abs(math.fsum(contributions)-delta)
    if residual>1e-12:
        raise ValueError('Shapley additivity mismatch')
    return {'method':'exact_baseline_replacement_shapley',
            'model_sha256':model['sha256'],'target_class':target,
            'baseline_probability':values[0],'probability':values[-1],
            'probability_delta':delta,'contributions':contributions,
            'features_by_absolute_contribution':sorted(range(d),key=lambda i:(-abs(contributions[i]),i)),
            'additivity_residual':residual,'coalitions_evaluated':masks,
            'feature_count':d,'baseline':b,'row':x,'causal_explanation':False,
            'population_importance':False,'backend':'python_cpu_float64'}
