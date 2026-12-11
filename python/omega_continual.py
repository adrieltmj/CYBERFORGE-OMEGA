"""Explicit warm-start adaptation with replay and two validation gates."""
import copy
from omega_knowledge import restore_model, export_model
from omega_ai_contract import _split, _fingerprint
from omega_dense_control import _integer, _number, _evaluate

MAX_WORK = 150_000


def dense_continual_update(model, new_rows, new_labels, replay_rows, replay_labels,
                           retention_rows, retention_labels, adaptation_rows, adaptation_labels,
                           epochs=20, rate=.01, batch_size=4, seed=42,
                           max_retention_loss_increase=.02,
                           max_retention_accuracy_drop=0.0,
                           min_adaptation_loss_gain=.001,
                           max_adaptation_accuracy_drop=0.0):
    """Adapt a verified dense state with caller-provided replay examples.

    Both holdouts select whether to recommend the candidate. They are
    validation sets, not independent final test sets. Adam restarts; this
    is a warm start, not exact optimizer checkpoint resumption.
    No database write, promotion, scheduling or in-place model mutation.
    """
    parent = restore_model(model)
    epochs = _integer(epochs,1,100)
    batch_size = _integer(batch_size,1,64)
    seed = _integer(seed,0,2**32-1)
    rate = _number(rate,1e-6,1)
    old_loss_limit = _number(max_retention_loss_increase,0,10)
    old_acc_limit = _number(max_retention_accuracy_drop,0,1)
    gain_limit = _number(min_adaptation_loss_gain,0,10)
    new_acc_limit = _number(max_adaptation_accuracy_drop,0,1)
    inputs, classes = parent.widths[0], parent.widths[-1]
    splits = {}
    for name, rows, labels in (
            ('new',new_rows,new_labels), ('replay',replay_rows,replay_labels),
            ('retention',retention_rows,retention_labels),
            ('adaptation',adaptation_rows,adaptation_labels)):
        x,y = _split(rows,labels,'classification',inputs)
        for row,label in zip(x,y):
            parent._row(row)
            if label >= classes:
                raise ValueError('invalid model class')
        splits[name] = (x,y)
    seen = set()
    for x,y in splits.values():
        unique = set(x)
        if seen & unique:
            raise ValueError('overlapping feature rows between splits')
        seen.update(unique)
    a,y = splits['new']
    r,s = splits['replay']
    old,old_y = splits['retention']
    fresh,fresh_y = splits['adaptation']
    if set(y+s) != set(range(classes)):
        raise ValueError('combined training must cover every output class')
    if set(old_y) != set(range(classes)):
        raise ValueError('retention validation must cover every output class')
    if not set(y) <= set(fresh_y):
        raise ValueError('adaptation validation must cover new training classes')
    size = len(parent.parameters)
    work = size*(epochs*(len(a)+len(r))+2*(len(old)+len(fresh)))
    if work > MAX_WORK:
        raise ValueError('continual learning budget exceeded')
    retention_before = _evaluate(parent,old,old_y)
    adaptation_before = _evaluate(parent,fresh,fresh_y)
    candidate = parent.train(a+r,y+s,epochs=epochs,rate=rate,
                             batch_size=batch_size,seed=seed)
    candidate_state = export_model(candidate)
    verified = restore_model(candidate_state)
    retention_after = _evaluate(verified,old,old_y)
    adaptation_after = _evaluate(verified,fresh,fresh_y)
    loss_increase = retention_after['cross_entropy']-retention_before['cross_entropy']
    acc_drop = retention_before['accuracy']-retention_after['accuracy']
    gain = adaptation_before['cross_entropy']-adaptation_after['cross_entropy']
    new_acc_drop = adaptation_before['accuracy']-adaptation_after['accuracy']
    failures = []
    if loss_increase > old_loss_limit:
        failures.append('retention_loss_regression')
    if acc_drop > old_acc_limit:
        failures.append('retention_accuracy_regression')
    if gain < gain_limit:
        failures.append('insufficient_adaptation_gain')
    if new_acc_drop > new_acc_limit:
        failures.append('adaptation_accuracy_regression')
    accepted = not failures
    selected = candidate_state if accepted else copy.deepcopy(model)
    return {'method':'dense_warm_start_replay_gate',
            'decision':'recommend_candidate' if accepted else 'retain_parent',
            'accepted':accepted,'gate_failures':failures,
            'parent_sha256':model['sha256'],'candidate_sha256':candidate_state['sha256'],
            'selected_sha256':selected['sha256'],'model':selected,
            'retention_before':retention_before,'retention_candidate':retention_after,
            'adaptation_before':adaptation_before,'adaptation_candidate':adaptation_after,
            'retention_loss_increase':loss_increase,'retention_accuracy_drop':acc_drop,
            'adaptation_loss_gain':gain,'adaptation_accuracy_drop':new_acc_drop,
            'thresholds':{'max_retention_loss_increase':old_loss_limit,
                          'max_retention_accuracy_drop':old_acc_limit,
                          'min_adaptation_loss_gain':gain_limit,
                          'max_adaptation_accuracy_drop':new_acc_limit},
            'splits':{name:{'count':len(x),'sha256':_fingerprint(x,labels,'classification')}
                      for name,(x,labels) in splits.items()},
            'epochs':epochs,'seed':seed,'work_budget_units':work,
            'optimizer_resumed':False,'registry_modified':False,
            'independent_final_test_performed':False,
            'independence_verified':False,'backend':'python_cpu'}
