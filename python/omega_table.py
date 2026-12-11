"""Versioned, bounded typed tables for ATHENA; no filesystem or network I/O."""
import hashlib
import json
import math
import unicodedata

MAX_ROWS = 128
MAX_COLUMNS = 16
MAX_TEXT_BYTES = 256
MAX_TABLE_BYTES = 24576
TYPES = ('integer','float','boolean','text')


def _canonical(value):
    try:
        return json.dumps(value,sort_keys=True,separators=(',',':'),
                          ensure_ascii=False,allow_nan=False).encode('utf-8')
    except (TypeError,ValueError,UnicodeError) as exc:
        raise ValueError('invalid canonical table data') from exc


def _name(value):
    if (not isinstance(value,str) or not 1<=len(value)<=48
            or not value.isprintable() or value!=value.strip()
            or unicodedata.normalize('NFC',value)!=value):
        raise ValueError('invalid column name')
    return value


def _columns(columns):
    if not isinstance(columns,list) or not 1<=len(columns)<=MAX_COLUMNS:
        raise ValueError('invalid column count')
    result = []
    seen = set()
    for col in columns:
        if not isinstance(col,dict) or set(col)!={'name','type','nullable'}:
            raise ValueError('invalid column schema')
        name = _name(col['name'])
        if (name.casefold() in seen or col['type'] not in TYPES
                or type(col['nullable']) is not bool):
            raise ValueError('duplicate name or invalid column type')
        seen.add(name.casefold())
        result.append({'name':name,'type':col['type'],'nullable':col['nullable']})
    return result


def _cell(value,col):
    if value is None:
        if not col['nullable']:
            raise ValueError('missing nonnullable cell')
        return None
    kind = col['type']
    if kind=='integer':
        if type(value) is not int or abs(value)>2**53-1:
            raise ValueError('invalid safe integer cell')
        return value
    if kind=='float':
        if type(value) not in (int,float) or not -1e12<=value<=1e12:
            raise ValueError('invalid finite float cell')
        return float(value) if value else 0.0
    if kind=='boolean':
        if type(value) is not bool:
            raise ValueError('invalid boolean cell')
        return value
    if not isinstance(value,str) or any(unicodedata.category(c)=='Cc' for c in value):
        raise ValueError('invalid text cell')
    try:
        size = len(value.encode('utf-8'))
    except UnicodeError as exc:
        raise ValueError('invalid text encoding') from exc
    if size>MAX_TEXT_BYTES:
        raise ValueError('text cell byte budget exceeded')
    return value


def _body(columns,rows):
    schema = _columns(columns)
    if not isinstance(rows,list) or not 0<=len(rows)<=MAX_ROWS:
        raise ValueError('invalid row count')
    data = []
    for row in rows:
        if not isinstance(row,list) or len(row)!=len(schema):
            raise ValueError('invalid table row width')
        data.append([_cell(x,col) for x,col in zip(row,schema)])
    body = {'schema':1,'format':'athena_typed_table','columns':schema,'rows':data}
    raw = _canonical(body)
    if len(raw)>MAX_TABLE_BYTES:
        raise ValueError('canonical table byte budget exceeded')
    return body,raw


def table_create(columns,rows):
    """Create a detached canonical table with a content digest."""
    body,raw = _body(columns,rows)
    return {'table':dict(body,sha256=hashlib.sha256(raw).hexdigest()),
            'row_count':len(body['rows']),'column_count':len(body['columns']),
            'canonical_bytes':len(raw),'persisted':False}


def restore_table(table):
    """Validate schema, normalized representation and digest before reuse."""
    if (not isinstance(table,dict)
            or set(table)!={'schema','format','columns','rows','sha256'}
            or type(table['schema']) is not int or table['schema']!=1
            or table['format']!='athena_typed_table'):
        raise ValueError('invalid typed table envelope')
    body,raw = _body(table['columns'],table['rows'])
    supplied = {k:v for k,v in table.items() if k!='sha256'}
    if _canonical(supplied)!=raw or table['sha256']!=hashlib.sha256(raw).hexdigest():
        raise ValueError('table integrity or canonical representation mismatch')
    return body


def table_profile(table):
    """Verified typed-table overview; nulls excluded from column summaries."""
    body = restore_table(table)
    rows,columns = body['rows'],body['columns']
    profiles = []
    for i,col in enumerate(columns):
        vals = [row[i] for row in rows if row[i] is not None]
        stats = {'name':col['name'],'type':col['type'],
                 'null_count':len(rows)-len(vals),'non_null_count':len(vals),
                 'distinct_non_null_count':len(set(vals))}
        if col['type'] in ('integer','float'):
            stats.update(minimum=min(vals) if vals else None,
                         maximum=max(vals) if vals else None,
                         mean=math.fsum(vals)/len(vals) if vals else None)
        elif col['type']=='boolean':
            stats.update(true_count=sum(vals),false_count=len(vals)-sum(vals))
        profiles.append(stats)
    return {'method':'verified_typed_table_profile','table_sha256':table['sha256'],
            'row_count':len(rows),'column_count':len(columns),
            'duplicate_rows':len(rows)-len({tuple(row) for row in rows}),
            'columns':profiles,'integrity_verified':True,
            'authenticity_verified':False,'persisted':False}
