"""Bounded declarative transformations and joins for verified ATHENA tables."""
import hashlib
import operator
from omega_table import restore_table, table_create, _cell, _canonical, MAX_ROWS

COMPARISONS = {'eq':operator.eq,'ne':operator.ne,'lt':operator.lt,
               'le':operator.le,'gt':operator.gt,'ge':operator.ge}
STEP_FIELDS = {
    'select':{'columns'}, 'rename':{'column','name'},
    'filter':{'column','comparison','value'},
    'fill_null':{'column','value'}, 'deduplicate':{'columns'},
    'sort':{'column','descending'},
}


def _index(columns,name):
    if not isinstance(name,str):
        raise ValueError('invalid column name')
    for i,c in enumerate(columns):
        if c['name']==name:
            return i
    raise ValueError('unknown column')


def _indices(columns,names):
    if not isinstance(names,list) or not 1<=len(names)<=len(columns):
        raise ValueError('invalid column selection')
    indices = [_index(columns,name) for name in names]
    if len(set(indices))!=len(indices):
        raise ValueError('duplicate selected column')
    return indices


def table_pipeline(table, steps):
    """Execute up to eight declarative steps, validating every intermediate.

    Input is never mutated; no persistence or external I/O. Trace includes
    each step's normalized output digest and row counts. Null comparisons
    are explicit: eq/ne with null test nullness; other predicates exclude
    nulls. Stable sort always places nulls last.
    """
    body = restore_table(table)
    if not isinstance(steps,list) or not 1<=len(steps)<=8:
        raise ValueError('invalid pipeline length')
    columns,rows = body['columns'],body['rows']
    previous = table['sha256']
    trace = []
    for step in steps:
        if not isinstance(step,dict) or not isinstance(step.get('op'),str):
            raise ValueError('invalid pipeline step')
        op = step['op']
        if op not in STEP_FIELDS or set(step)!=STEP_FIELDS[op]|{'op'}:
            raise ValueError('unsupported pipeline step or fields')
        before = len(rows)
        if op=='select':
            ids = _indices(columns,step['columns'])
            columns = [columns[i] for i in ids]
            rows = [[row[i] for i in ids] for row in rows]
        elif op=='rename':
            i = _index(columns,step['column'])
            columns[i] = dict(columns[i],name=step['name'])
        elif op=='filter':
            i = _index(columns,step['column'])
            cmp = step['comparison']
            if not isinstance(cmp,str) or cmp not in COMPARISONS:
                raise ValueError('unknown comparison')
            value = step['value']
            if value is None:
                if cmp not in ('eq','ne'):
                    raise ValueError('null ordering unsupported')
                rows = [r for r in rows if (r[i] is None)==(cmp=='eq')]
            else:
                value = _cell(value,columns[i])
                if columns[i]['type']=='boolean' and cmp not in ('eq','ne'):
                    raise ValueError('boolean ordering unsupported')
                rows = [r for r in rows if r[i] is not None and COMPARISONS[cmp](r[i],value)]
        elif op=='fill_null':
            i = _index(columns,step['column'])
            value = _cell(step['value'],columns[i])
            if value is None:
                raise ValueError('fill value must be nonnull')
            rows = [r[:i]+[value if r[i] is None else r[i]]+r[i+1:] for r in rows]
        elif op=='deduplicate':
            ids = _indices(columns,step['columns'])
            seen = set()
            unique = []
            for r in rows:
                key = tuple(r[i] for i in ids)
                if key not in seen:
                    seen.add(key)
                    unique.append(r)
            rows = unique
        else:
            i = _index(columns,step['column'])
            if type(step['descending']) is not bool:
                raise ValueError('invalid sort direction')
            rows = sorted((r for r in rows if r[i] is not None),
                          key=lambda r:r[i],reverse=step['descending'])+[r for r in rows if r[i] is None]
        result = table_create(columns,rows)
        output = result['table']
        trace.append({'index':len(trace),'operation':op,'input_sha256':previous,
                      'output_sha256':output['sha256'],'rows_before':before,'rows_after':len(rows)})
        previous = output['sha256']
        columns,rows = output['columns'],output['rows']
    manifest = {'schema':1,'input_sha256':table['sha256'],'steps':steps,'trace':trace}
    return {'method':'declarative_typed_pipeline','table':output,'trace':trace,
            'manifest_sha256':hashlib.sha256(_canonical(manifest)).hexdigest(),
            'input_sha256':table['sha256'],'row_count':len(rows),'column_count':len(columns),
            'step_count':len(trace),'persisted':False,'authenticity_verified':False}


def table_join(left, right, left_keys, right_keys, how='inner'):
    """Deterministic equijoin, exact matching types, null keys never match.

    Right key columns omitted; remaining right columns prefixed right_.
    Left join makes right payload nullable. Many-to-many expansion bounded
    before appending each match. Original left/right row order preserved.
    """
    a,b = restore_table(left),restore_table(right)
    if how not in ('inner','left'):
        raise ValueError('unsupported join type')
    ac,bc = a['columns'],b['columns']
    ai,bi = _indices(ac,left_keys),_indices(bc,right_keys)
    if len(ai)!=len(bi) or any(ac[i]['type']!=bc[j]['type'] for i,j in zip(ai,bi)):
        raise ValueError('join key types or widths differ')
    payload = [i for i in range(len(bc)) if i not in bi]
    columns = ac+[dict(bc[i],name='right_'+bc[i]['name'],
                       nullable=how=='left' or bc[i]['nullable']) for i in payload]
    # Check names and width even if the join has no output rows.
    table_create(columns,[])
    def key(row,indices):
        values = tuple(row[i] for i in indices)
        return None if any(x is None for x in values) else values
    index = {}
    for j,row in enumerate(b['rows']):
        k = key(row,bi)
        if k is not None:
            index.setdefault(k,[]).append(j)
    rows = []
    matched_left = 0
    matched_right = set()
    pair_count = 0
    for row in a['rows']:
        matches = index.get(key(row,ai),[])
        if len(rows)+ (len(matches) if matches else int(how=='left'))>MAX_ROWS:
            raise ValueError('join output row budget exceeded')
        if matches:
            matched_left += 1
            matched_right.update(matches)
            pair_count += len(matches)
            rows.extend(row+[b['rows'][j][i] for i in payload] for j in matches)
        elif how=='left':
            rows.append(row+[None]*len(payload))
    result = table_create(columns,rows)
    result.update(method='typed_hash_equijoin',join_type=how,
                  left_sha256=left['sha256'],right_sha256=right['sha256'],
                  matched_left_rows=matched_left,matched_right_rows=len(matched_right),
                  unmatched_left_rows=len(a['rows'])-matched_left,
                  unmatched_right_rows=len(b['rows'])-len(matched_right),
                  matched_pairs=pair_count,null_keys_match=False,
                  authenticity_verified=False)
    return result
