"""Robust descriptive statistics on verified typed tables."""
import math
from fractions import Fraction
from omega_table import restore_table


def _numeric_indices(body, columns, maximum):
    if (not isinstance(columns,list) or not 1<=len(columns)<=maximum
            or any(not isinstance(c,str) for c in columns)
            or len(set(columns))!=len(columns)):
        raise ValueError('invalid statistical column selection')
    lookup = {c['name']:(i,c['type']) for i,c in enumerate(body['columns'])}
    if any(c not in lookup or lookup[c][1] not in ('integer','float') for c in columns):
        raise ValueError('statistics require named numeric columns')
    return [lookup[c][0] for c in columns]


def _quantile(sorted_values,p):
    h = (len(sorted_values)-1)*p
    i = h.numerator//h.denominator
    f = h-i
    return sorted_values[i]+f*(sorted_values[min(i+1,len(sorted_values)-1)]-sorted_values[i])


def table_robust_statistics(table, columns, fence_multiplier=1.5):
    """Type-7 quantiles, median absolute deviation and Tukey fences.

    Exact rational intermediate calculations on the stored binary values;
    output is Float64. Missing values excluded per column. Outlier indices
    are zero-based original row indices, exploratory flags only.
    """
    if type(fence_multiplier) not in (int,float) or not .5<=fence_multiplier<=10:
        raise ValueError('invalid fence multiplier')
    body = restore_table(table)
    indices = _numeric_indices(body,columns,16)
    results = []
    for name,j in zip(columns,indices):
        observed = [(i,Fraction(row[j])) for i,row in enumerate(body['rows']) if row[j] is not None]
        count = len(observed)
        result = {'name':name,'count':count,'null_count':len(body['rows'])-count,
                  'minimum':None,'maximum':None,'mean':None,'population_variance':None,
                  'q1':None,'median':None,'q3':None,'iqr':None,'mad':None,
                  'lower_fence':None,'upper_fence':None,'outlier_indices':[],
                  'zero_iqr':None}
        if count:
            x = sorted(v for _,v in observed)
            mean = sum(x)/count
            q1,median,q3 = [_quantile(x,p) for p in (Fraction(1,4),Fraction(1,2),Fraction(3,4))]
            iqr = q3-q1
            mad = _quantile(sorted(abs(v-median) for v in x),Fraction(1,2))
            lower = q1-Fraction(fence_multiplier)*iqr
            upper = q3+Fraction(fence_multiplier)*iqr
            result.update(minimum=float(x[0]),maximum=float(x[-1]),mean=float(mean),
                          population_variance=float(sum((v-mean)**2 for v in x)/count),
                          q1=float(q1),median=float(median),q3=float(q3),iqr=float(iqr),
                          mad=float(mad),lower_fence=float(lower),upper_fence=float(upper),
                          zero_iqr=iqr==0,
                          outlier_indices=[i for i,v in observed if v<lower or v>upper])
        results.append(result)
    return {'method':'type7_quantiles_tukey_fences','table_sha256':table['sha256'],
            'row_count':len(body['rows']),'fence_multiplier':float(fence_multiplier),
            'columns':results,'missing_policy':'per_column_exclusion',
            'outlier_flags_are_diagnostics':True,'hypothesis_test_performed':False}


def _ranks(values):
    order = sorted(range(len(values)),key=values.__getitem__)
    ranks = [None]*len(values)
    i = 0
    while i<len(order):
        j = i+1
        while j<len(order) and values[order[j]]==values[order[i]]:
            j += 1
        rank = Fraction(i+1+j,2)
        for k in order[i:j]:
            ranks[k] = rank
        i = j
    return ranks


def _moments(x,y,sample):
    n = len(x)
    if n<2:
        return None,None
    mx,my = sum(x)/n,sum(y)/n
    a,b = [v-mx for v in x],[v-my for v in y]
    xx,yy,xy = sum(v*v for v in a),sum(v*v for v in b),sum(u*v for u,v in zip(a,b))
    # Compute squared correlation exactly before conversion to avoid overflow,
    # cancellation and underflow of individual variance products.
    correlation = None
    if xx and yy:
        correlation = math.copysign(math.sqrt(float(xy*xy/(xx*yy))),-1 if xy<0 else 1)
    return float(xy/(n-int(sample))),correlation


def table_correlations(table, columns, missing='pairwise', sample=True):
    """Covariance, Pearson and Spearman matrices with explicit sample counts.

    Pairwise deletion may yield a non-positive-semidefinite matrix.
    Complete-case deletion uses the same rows for every pair. No imputation,
    significance tests, causal inference or correction for multiple testing.
    """
    if missing not in ('pairwise','complete_case') or type(sample) is not bool:
        raise ValueError('invalid correlation settings')
    body = restore_table(table)
    indices = _numeric_indices(body,columns,8)
    rows = [[row[j] for j in indices] for row in body['rows']]
    complete = [r for r in rows if all(v is not None for v in r)]
    data = complete if missing=='complete_case' else rows
    n = len(columns)
    covariance = [[None]*n for _ in range(n)]
    pearson = [[None]*n for _ in range(n)]
    spearman = [[None]*n for _ in range(n)]
    counts = [[0]*n for _ in range(n)]
    for i in range(n):
        for j in range(i,n):
            pairs = [(Fraction(row[i]),Fraction(row[j])) for row in data
                     if row[i] is not None and row[j] is not None]
            counts[i][j] = counts[j][i] = len(pairs)
            if len(pairs)<2:
                continue
            x,y = map(list,zip(*pairs))
            cov,r = _moments(x,y,sample)
            _,rho = _moments(_ranks(x),_ranks(y),sample)
            covariance[i][j] = covariance[j][i] = cov
            pearson[i][j] = pearson[j][i] = r
            spearman[i][j] = spearman[j][i] = rho
    return {'method':'exact_centered_moments_average_tie_ranks',
            'table_sha256':table['sha256'],'columns':columns[:],
            'row_count':len(rows),'complete_case_count':len(complete),
            'missing_policy':missing,'sample_covariance':sample,
            'pair_counts':counts,'covariance':covariance,'pearson':pearson,'spearman':spearman,
            'psd_guaranteed':False,'hypothesis_test_performed':False,'causal_inference':False}
