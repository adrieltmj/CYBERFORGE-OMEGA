"""Read-only numeric visualization of verified retained scientific reports."""
import re
from omega_workbench import verify_report

MAX_POINTS = 512
MAX_FIELDS = 48
MAX_MATRIX = 32


def _number(value):
    return type(value) in (int,float) and -1e100<=value<=1e100


def _vector(value):
    return isinstance(value,list) and 1<=len(value)<=MAX_POINTS and all(_number(v) for v in value)


def _matrix(value):
    return (isinstance(value,list) and 1<=len(value)<=MAX_MATRIX
            and all(_vector(row) and len(row)<=MAX_MATRIX for row in value)
            and all(len(row)==len(value[0]) for row in value)
            and len(value)*len(value[0])<=MAX_POINTS)


def _fields(result):
    found = []
    if not isinstance(result,dict):
        return found
    for name,value in sorted(result.items()):
        if not isinstance(name,str) or not 1<=len(name)<=64:
            continue
        if _vector(value):
            found.append({'field':name,'kind':'series','shape':[len(value)]})
        elif _matrix(value):
            found.append({'field':name,'kind':'matrix','shape':[len(value),len(value[0])]})
        elif _number(value):
            found.append({'field':name,'kind':'scalar','shape':[]})
        if len(found)>=MAX_FIELDS:
            break
    return found


def _reports(store):
    records = {}
    for envelope in store.history('plan'):
        if not verify_report(envelope):
            raise ValueError('invalid scientific report')
        # Ordered dictionaries retain the first insertion position on overwrite.
        # Move repeated reports to their latest retained position.
        records.pop(envelope['sha256'],None)
        records[envelope['sha256']] = envelope['report']
    return records


def _steps(report):
    return [(p,r) for p,r in zip(report['plan'],report['results']) if r['status']=='ok']


def visualization_catalog(store):
    out = []
    for digest,report in reversed(list(_reports(store).items())):
        steps = []
        for p,r in _steps(report):
            fields = _fields(r['result'])
            if fields:
                steps.append({'id':p['id'],'operation':p['operation'],'module':r['module'],'fields':fields})
        if steps:
            out.append({'sha256':digest,'steps':steps})
    return out


def _extract(records,selection):
    if not isinstance(selection,dict) or set(selection)!={'report_sha256','operation_id','field'}:
        raise ValueError('invalid visualization selection')
    digest,key,field = (selection[k] for k in ('report_sha256','operation_id','field'))
    if not isinstance(digest,str) or not re.fullmatch('[0-9a-f]{64}',digest):
        raise ValueError('invalid report digest')
    if any(not isinstance(v,str) or not 1<=len(v)<=64 for v in (key,field)):
        raise ValueError('invalid field selection')
    report = records.get(digest)
    if report is None:
        raise ValueError('report not retained')
    for p,r in _steps(report):
        if p['id']!=key:
            continue
        spec = next((f for f in _fields(r['result']) if f['field']==field),None)
        if spec is None:
            raise ValueError('field not visualizable')
        value = r['result'][field]
        flat = [x for row in value for x in row] if spec['kind']=='matrix' else value if spec['kind']=='series' else [value]
        return dict(spec,report_sha256=digest,operation_id=key,operation=p['operation'],
                    values=value,minimum=min(flat),maximum=max(flat),
                    integrity_verified=True,authenticity_verified=False,
                    axis='index',units_inferred=False)
    raise ValueError('successful operation not found')


def visualization_data(store,primary,secondary=None):
    records = _reports(store)
    first = _extract(records,primary)
    second = _extract(records,secondary) if secondary is not None else None
    delta = None
    if second is not None:
        if any(first[k]!=second[k] for k in ('operation','field','kind','shape')):
            raise ValueError('comparison requires matching operation, field and shape')
        a,b = first['values'],second['values']
        if first['kind']=='matrix':
            delta = [[y-x for x,y in zip(ar,br)] for ar,br in zip(a,b)]
        elif first['kind']=='series':
            delta = [y-x for x,y in zip(a,b)]
        else:
            delta = b-a
    return {'schema':1,'primary':first,'secondary':second,'difference':delta,
            'comparison_alignment':'index_only','scientific_comparability_verified':False,
            'execution_performed':False,'persisted':False}
