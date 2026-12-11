"""Bounded partitioned aggregation of verified ATHENA typed tables."""
import hashlib
from fractions import Fraction
from omega_table import restore_table, _canonical

MAX_PARTITIONS = 8
MAX_BATCH_BYTES = 32768
MAX_GROUPS = 32


def _empty():
    return {'rows':0,'count':0,'sum':Fraction(0),'squares':Fraction(0),
            'min':None,'max':None}


def _add(acc,value):
    acc['rows'] += 1
    if value is None:
        return
    x = Fraction(value)
    acc['count'] += 1
    acc['sum'] += x
    acc['squares'] += x*x
    acc['min'] = value if acc['min'] is None else min(acc['min'],value)
    acc['max'] = value if acc['max'] is None else max(acc['max'],value)


def _merge(a,b):
    a['rows'] += b['rows']
    a['count'] += b['count']
    a['sum'] += b['sum']
    a['squares'] += b['squares']
    if b['count']:
        a['min'] = b['min'] if a['min'] is None else min(a['min'],b['min'])
        a['max'] = b['max'] if a['max'] is None else max(a['max'],b['max'])


def _summary(key,acc,integer):
    count = acc['count']
    total = acc['sum']
    mean = total/count if count else None
    variance = acc['squares']/count-mean*mean if count else None
    return {'group':key,'row_count':acc['rows'],'non_null_count':count,
            'null_count':acc['rows']-count,'minimum':acc['min'],'maximum':acc['max'],
            'sum':float(total),'integer_sum_decimal':str(total.numerator) if integer else None,
            'mean':float(mean) if count else None,
            'population_variance':float(variance) if count else None}


def table_batch_aggregate(tables, value_column, group_column=None):
    """Aggregate up to eight verified same-schema partitions, no concatenation.

    Exact rational accumulation of the supplied integer or binary Float64
    values, followed by Float64 output conversion. Grouping includes null
    keys, ordered by first appearance. Null numeric values are excluded.
    Repeated partition hashes count again but are explicitly reported.
    """
    if not isinstance(tables,list) or not 1<=len(tables)<=MAX_PARTITIONS:
        raise ValueError('invalid partition count')
    if not isinstance(value_column,str) or (group_column is not None and not isinstance(group_column,str)):
        raise ValueError('invalid aggregation column')
    groups = {} if group_column is not None else {None:_empty()}
    schema = None
    digests = []
    size = total_rows = 0
    for table in tables:
        body = restore_table(table)
        size += len(_canonical(table))
        if size>MAX_BATCH_BYTES:
            raise ValueError('partition byte budget exceeded')
        if schema is None:
            schema = body['columns']
            names = [c['name'] for c in schema]
            if value_column not in names or (group_column is not None and group_column not in names):
                raise ValueError('unknown aggregation column')
            vi = names.index(value_column)
            gi = names.index(group_column) if group_column is not None else None
            if schema[vi]['type'] not in ('integer','float'):
                raise ValueError('aggregation requires a numeric value column')
        elif body['columns']!=schema:
            raise ValueError('partition schemas differ')
        digests.append(table['sha256'])
        total_rows += len(body['rows'])
        partial = {}
        for row in body['rows']:
            key = row[gi] if gi is not None else None
            if key not in groups:
                if len(groups)>=MAX_GROUPS:
                    raise ValueError('aggregation group budget exceeded')
                groups[key] = _empty()
            if key not in partial:
                partial[key] = _empty()
            _add(partial[key],row[vi])
        for key,acc in partial.items():
            _merge(groups[key],acc)
    manifest = {'schema':1,'partitions':digests,'value_column':value_column,
                'group_column':group_column}
    return {'method':'partitioned_exact_moments','schema':1,
            'manifest_sha256':hashlib.sha256(_canonical(manifest)).hexdigest(),
            'partition_sha256':digests,'partition_count':len(tables),
            'repeated_partition_count':len(digests)-len(set(digests)),
            'total_rows':total_rows,'canonical_partition_bytes':size,
            'value_column':value_column,'group_column':group_column,
            'group_count':len(groups),'groups':[_summary(k,a,schema[vi]['type']=='integer')
                                               for k,a in groups.items()],
            'integrity_verified':True,'authenticity_verified':False,
            'parallel_execution':False,'out_of_core':False,'persisted':False}
