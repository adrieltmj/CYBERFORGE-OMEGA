"""Bounded CART classification and seeded random-forest evaluation."""
import math
import random
from collections import Counter
from omega_ai_contract import _split, _fingerprint

MAX_TREES = 16
MAX_DEPTH = 5


def _integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError('invalid tree budget')
    return value


def _majority(counts):
    return min(counts, key=lambda c: (-counts[c], c))


def _dataset(train_rows, train_labels, test_rows, test_labels):
    a, y = _split(train_rows, train_labels, 'classification')
    b, z = _split(test_rows, test_labels, 'classification', len(a[0]))
    if len(a) < 2 or len(set(y)) < 2 or not set(z) <= set(y):
        raise ValueError('invalid classification coverage')
    if set(a) & set(b):
        raise ValueError('overlapping feature rows')
    return a, y, b, z


def _tree(rows, labels, indices, depth, min_leaf, rng, feature_count, usage):
    counts = Counter(labels[i] for i in indices)
    node = {'class': _majority(counts), 'samples':len(indices)}
    n = len(indices)
    if depth == 0 or len(counts) == 1 or n < 2*min_leaf:
        return node
    width = len(rows[0])
    features = list(range(width)) if rng is None else sorted(rng.sample(range(width),feature_count))
    parent = sum(v*v for v in counts.values())/n
    best = None
    for feature in features:
        order = sorted(indices, key=lambda i: rows[i][feature])
        left, right = Counter(), counts.copy()
        ls, rs = 0, sum(v*v for v in right.values())
        for j, i in enumerate(order[:-1], 1):
            c = labels[i]
            ls += 2*left[c]+1
            rs += 1-2*right[c]
            left[c] += 1
            right[c] -= 1
            lo, hi = rows[i][feature], rows[order[j]][feature]
            if j < min_leaf or n-j < min_leaf or lo == hi:
                continue
            # Increase in weighted squared class proportions (Gini decrease*n).
            gain = ls/j + rs/(n-j) - parent
            if gain <= 1e-12:
                continue
            threshold = lo+(hi-lo)/2
            if threshold >= hi:
                threshold = lo
            candidate = (-gain, feature, threshold)
            if best is None or candidate < best:
                best = candidate
    if best is None:
        return node
    _, feature, threshold = best
    left = [i for i in indices if rows[i][feature] <= threshold]
    right = [i for i in indices if rows[i][feature] > threshold]
    usage[feature] += 1
    node.update(feature=feature, threshold=threshold,
                left=_tree(rows,labels,left,depth-1,min_leaf,rng,feature_count,usage),
                right=_tree(rows,labels,right,depth-1,min_leaf,rng,feature_count,usage))
    return node


def _predict(tree, row):
    while 'feature' in tree:
        tree = tree['left'] if row[tree['feature']] <= tree['threshold'] else tree['right']
    return tree['class']


def _evaluate(a, y, b, z, trees, usage, method):
    classes = sorted(set(y))
    index = {c:i for i,c in enumerate(classes)}
    def votes(rows):
        result = []
        for row in rows:
            counts = Counter(_predict(tree,row) for tree in trees)
            result.append([counts[c]/len(trees) for c in classes])
        return result
    def predictions(probabilities):
        return [classes[max(range(len(classes)),key=p.__getitem__)] for p in probabilities]
    train = predictions(votes(a))
    probabilities = votes(b)
    test = predictions(probabilities)
    matrix = [[0]*len(classes) for _ in classes]
    for actual,predicted in zip(z,test):
        matrix[index[actual]][index[predicted]] += 1
    return {'method':method, 'classes':classes, 'predictions':test,
            'vote_fractions':probabilities, 'confusion_matrix':matrix,
            'train_accuracy':sum(p==t for p,t in zip(train,y))/len(y),
            'test_accuracy':sum(p==t for p,t in zip(test,z))/len(z),
            'baseline_test_accuracy':sum(t==_majority(Counter(y)) for t in z)/len(z),
            'feature_split_counts':usage, 'tree_count':len(trees),
            'train_count':len(a), 'test_count':len(b),
            'train_sha256':_fingerprint(a,y,'classification'),
            'test_sha256':_fingerprint(b,z,'classification'),
            'probabilities_calibrated':False, 'independence_verified':False}


def tree_classify(train_rows, train_labels, test_rows, test_labels,
                  max_depth=3, min_leaf=1):
    """Greedy numeric CART classifier with deterministic split and class ties."""
    a,y,b,z = _dataset(train_rows,train_labels,test_rows,test_labels)
    depth = _integer(max_depth,1,MAX_DEPTH)
    leaf = _integer(min_leaf,1,8)
    usage = [0]*len(a[0])
    tree = _tree(a,y,list(range(len(a))),depth,leaf,None,len(usage),usage)
    result = _evaluate(a,y,b,z,[tree],usage,'cart_gini')
    result.update(tree=tree,max_depth=depth,min_leaf=leaf)
    return result


def forest_classify(train_rows, train_labels, test_rows, test_labels,
                    trees=8, max_depth=3, min_leaf=1, seed=42, max_features=None):
    """Bootstrap forest with per-node feature sampling and majority voting."""
    a,y,b,z = _dataset(train_rows,train_labels,test_rows,test_labels)
    count = _integer(trees,1,MAX_TREES)
    depth = _integer(max_depth,1,MAX_DEPTH)
    leaf = _integer(min_leaf,1,8)
    seed = _integer(seed,0,2**32-1)
    width = len(a[0])
    features = max(1,math.isqrt(width)) if max_features is None else _integer(max_features,1,width)
    rng = random.Random(seed)
    usage = [0]*width
    ensemble = []
    for _ in range(count):
        sample = [rng.randrange(len(a)) for _ in a]
        ensemble.append(_tree(a,y,sample,depth,leaf,rng,features,usage))
    result = _evaluate(a,y,b,z,ensemble,usage,'bootstrap_random_forest')
    result.update(seed=seed,max_features=features,max_depth=depth,min_leaf=leaf)
    return result
