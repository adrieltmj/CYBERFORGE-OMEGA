"""Bounded scientific AI preflight contracts; no training or model mutation."""
import hashlib
import json
from collections import Counter

MAX_ROWS = 64
MAX_FEATURES = 16
MAX_CLASSES = 16


def _number(value):
    if type(value) not in (int, float) or not -1e6 <= value <= 1e6:
        raise ValueError('invalid finite dataset number')
    number = float(value)
    return number if number else 0.0


def _split(rows, targets, task, width=None):
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ROWS:
        raise ValueError('invalid dataset size')
    if not isinstance(rows[0], list) or not 1 <= len(rows[0]) <= MAX_FEATURES:
        raise ValueError('invalid feature count')
    n = len(rows[0])
    if width is not None and n != width:
        raise ValueError('incompatible feature count')
    if any(not isinstance(row, list) or len(row) != n for row in rows):
        raise ValueError('ragged dataset')
    if not isinstance(targets, list) or len(targets) != len(rows):
        raise ValueError('invalid target count')
    features = [tuple(map(_number, row)) for row in rows]
    if task == 'classification':
        if any(type(v) is not int or not 0 <= v < MAX_CLASSES for v in targets):
            raise ValueError('invalid class label')
        labels = targets[:]
    else:
        labels = list(map(_number, targets))
    return features, labels


def _fingerprint(rows, targets, task):
    data = json.dumps({'rows':rows, 'targets':targets, 'task':task},
                      sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def ai_dataset_audit(train_rows, train_targets, test_rows, test_targets,
                     task='regression'):
    """Inspect exact feature overlap and basic split quality without fitting.

    This does not establish statistical independence, temporal correctness,
    absence of target leakage or compatibility with any specific engine.
    """
    if task not in ('regression', 'classification'):
        raise ValueError('unsupported learning task')
    a, y = _split(train_rows, train_targets, task)
    b, z = _split(test_rows, test_targets, task, len(a[0]))
    train_set, test_set = set(a), set(b)
    overlap = train_set & test_set
    train_constant = [i for i, col in enumerate(zip(*a)) if min(col) == max(col)]
    issues = []
    if overlap:
        issues.append('exact_feature_overlap')
    if len(a) != len(train_set):
        issues.append('duplicate_training_features')
    if len(b) != len(test_set):
        issues.append('duplicate_test_features')
    if train_constant:
        issues.append('constant_training_features')
    result = {'schema':1, 'task':task, 'feature_count':len(a[0]),
              'train_count':len(a), 'test_count':len(b),
              'train_duplicate_count':len(a)-len(train_set),
              'test_duplicate_count':len(b)-len(test_set),
              'overlap_unique_count':len(overlap),
              'overlap_test_row_count':sum(row in overlap for row in b),
              'constant_training_features':train_constant,
              'train_sha256':_fingerprint(a,y,task),
              'test_sha256':_fingerprint(b,z,task),
              'issues':issues, 'training_performed':False,
              'independence_verified':False, 'engine_compatibility_verified':False}
    if task == 'classification':
        counts, test_counts = Counter(y), Counter(z)
        unseen = sorted(set(z)-set(y))
        result.update(train_class_counts=[[k,counts[k]] for k in sorted(counts)],
                      test_class_counts=[[k,test_counts[k]] for k in sorted(test_counts)],
                      unseen_test_classes=unseen)
        if len(counts) < 2:
            issues.append('single_training_class')
        if unseen:
            issues.append('unseen_test_classes')
    result['review_required'] = bool(issues)
    return result


def ai_capabilities():
    """Read-only registry inventory, not an availability or performance probe."""
    from omega_operations import OPERATIONS, SIGNATURES, CREDITS
    operations = [
        {'name':name, 'parameters':list(SIGNATURES[name].parameters),
         'credits':CREDITS[name]}
        for name, (module, _) in sorted(OPERATIONS.items()) if module == 'PROMETHEUS'
    ]
    return {'schema':1, 'module':'PROMETHEUS', 'scope':'scientific_numeric_ai',
            'operations':operations, 'operation_count':len(operations),
            'dataset_audit_limits':{'rows_per_split':MAX_ROWS,
                                    'features':MAX_FEATURES, 'classes':MAX_CLASSES},
            'runtime_verified':False, 'gpu_training_verified':False,
            'automatic_training':False, 'industrial_certification':False}
