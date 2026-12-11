"""Preregistered factorial simulation designs, not observations or causal proof."""
import itertools
import json
import random
from contextlib import closing
from omega_genesis import _hash,_id,_text
from omega_genesis_model import number,preview_model,MAX_POINTS
from omega_genesis_dimensions import check_dimensions
from omega_workbench import canonical
from omega_aegis import unique_object,reject_constant,_finite_float

LIMIT=16
MAX_BYTES=32000
FIELDS={'title','hypothesis_id','model','factors','fixed','outputs','repetitions','seed','criteria'}

def parse_design(text):
    return json.loads(_text(text,MAX_BYTES),object_pairs_hook=unique_object,
                      parse_constant=reject_constant,parse_float=_finite_float)

def _range(value,variable):
    q=number(value)
    if not number(variable['lower'])<=q<=number(variable['upper']):
        raise ValueError('factor or fixed value outside model domain')
    return str(q)

def prepare_design(design):
    if not isinstance(design,dict) or set(design)!=FIELDS or len(canonical(design).encode())>MAX_BYTES:
        raise ValueError('invalid experiment design')
    h=design['hypothesis_id']
    if h is not None:_id(h)
    title=_text(design['title'],160)
    mp=preview_model(design['model'],h);model=mp['model']
    dims=check_dimensions(model,h)
    if not dims['all_consistent']:raise ValueError('experiment requires dimensionally consistent coherent SI model')
    variables={v['name']:v for v in model['variables']}
    factors=design['factors']
    if not isinstance(factors,list) or not 1<=len(factors)<=2:
        raise ValueError('one or two independent factors required')
    seen=set();normalized=[]
    for f in factors:
        if not isinstance(f,dict) or set(f)!={'name','levels'}:raise ValueError('invalid factor schema')
        key=f['name']
        if not isinstance(key,str) or key not in variables or key in seen:raise ValueError('invalid factor symbol')
        seen.add(key)
        if not isinstance(f['levels'],list) or not 2<=len(f['levels'])<=4:
            raise ValueError('two to four factor levels required')
        levels=[_range(v,variables[key]) for v in f['levels']]
        if len(set(levels))!=len(levels):raise ValueError('duplicate factor levels')
        normalized.append(dict(name=key,levels=levels))
    fixed=design['fixed']
    if not isinstance(fixed,dict) or set(fixed)!=variables.keys()-seen:
        raise ValueError('all remaining variables must be fixed')
    fixed={k:_range(v,variables[k]) for k,v in sorted(fixed.items())}
    outputs=design['outputs']
    if not isinstance(outputs,list) or not 1<=len(outputs)<=6 or any(not isinstance(o,str) or o not in model['outputs'] for o in outputs) or len(set(outputs))!=len(outputs):
        raise ValueError('invalid dependent variables')
    repetitions=design['repetitions'];seed=design['seed']
    if type(repetitions) is not int or not 1<=repetitions<=3 or type(seed) is not int or not 0<=seed<2**32:
        raise ValueError('invalid repetitions or seed')
    conditions=[]
    for i,levels in enumerate(itertools.product(*(f['levels'] for f in normalized))):
        point={**fixed,**{f['name']:v for f,v in zip(normalized,levels)}}
        conditions.append(dict(id=f'c{i}',reference=i==0,inputs=point))
    if len(conditions)*repetitions>MAX_POINTS:raise ValueError('total evaluation point budget')
    criteria=design['criteria']
    if not isinstance(criteria,list) or not 1<=len(criteria)<=6:raise ValueError('preregistered criteria required')
    ids={c['id'] for c in conditions};seen=set();checked=[]
    for c in criteria:
        if not isinstance(c,dict) or set(c)!={'condition_id','output','kind','lower','upper','absolute_uncertainty'}:
            raise ValueError('invalid criterion schema')
        key,out,kind=c['condition_id'],c['output'],c['kind']
        if not isinstance(key,str) or key not in ids or not isinstance(out,str) or out not in outputs or kind not in ('value','difference_from_reference'):
            raise ValueError('invalid criterion target')
        if kind=='difference_from_reference' and key=='c0':raise ValueError('reference cannot contrast itself')
        sig=(key,out,kind)
        if sig in seen:raise ValueError('duplicate criterion')
        seen.add(sig)
        lo,hi,u=map(number,(c['lower'],c['upper'],c['absolute_uncertainty']))
        if lo>hi or u<0:raise ValueError('invalid criterion interval or uncertainty')
        checked.append(dict(condition_id=key,output=out,kind=kind,lower=str(lo),upper=str(hi),absolute_uncertainty=str(u)))
    schedule=[dict(condition_id=c['id'],repeat=r+1,inputs=c['inputs'])
              for c in conditions for r in range(repetitions)]
    # Stable order for a given runtime/seed, with the actual schedule fingerprinted.
    random.Random(seed).shuffle(schedule)
    schedule=[dict(run_id=i+1,**r) for i,r in enumerate(schedule)]
    spec=dict(title=title,hypothesis_id=h,model=model,factors=normalized,fixed=fixed,
              outputs=outputs[:],repetitions=repetitions,seed=seed,criteria=checked)
    body=dict(schema=1,design=spec,model_sha256=mp['model_sha256'],dimensions_sha256=dims['sha256'],
              conditions=conditions,schedule=schedule)
    if len(canonical(body).encode())>65536:raise ValueError('expanded protocol byte budget')
    units={e['name']:e['unit'] for e in model['equations']}
    return dict(**body,id=_hash(body),reference_id='c0',
                independent_variables=[f['name'] for f in normalized],dependent_variables=outputs[:],
                output_units={o:units[o] for o in outputs},run_count=len(schedule),
                registered=False,executed=False,observations_collected=False,
                scientific_validity_proven=False,
                limitation='Deterministic simulation design only. Repeats do not create independent samples. Reference is the first combination, not an empirical control. Uncertainty is user-declared, not estimated; no power or causal inference.')

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>65536:raise ValueError('protocol storage budget')
    body=json.loads(raw)
    if not isinstance(body,dict) or set(body)!={'schema','design','model_sha256','dimensions_sha256','conditions','schedule'}:
        raise ValueError('protocol schema')
    p=prepare_design(body['design'])
    if p['id']!=key or canonical({k:p[k] for k in body})!=raw:raise ValueError('protocol identity mismatch')
    return p

def audit_experiments(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_genesis_design'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_genesis_design LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('experiment retention exceeded')
    for key,raw in rows:_read(key,raw)
    return len(rows)

class ExperimentStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_genesis_design (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def register(self,design,expected_id,confirm):
        if confirm is not True:raise ValueError('explicit protocol registration required')
        p=prepare_design(design);key=_id(expected_id)
        if key!=p['id']:raise ValueError('protocol changed since preview')
        raw=canonical({k:p[k] for k in ('schema','design','model_sha256','dimensions_sha256','conditions','schedule')})
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_experiments(db)
            if p['design']['hypothesis_id'] is not None:
                from omega_genesis import _read as read_hypothesis
                h=p['design']['hypothesis_id']
                source=db.execute('SELECT payload FROM omega_genesis WHERE id=?',(h,)).fetchone()
                if source is None:raise ValueError('linked hypothesis not registered')
                read_hypothesis(h,source[0])
            existing=db.execute('SELECT payload FROM omega_genesis_design WHERE id=?',(key,)).fetchone()
            if existing is None:
                if count>=LIMIT:raise ValueError('experiment registry full')
                db.execute('INSERT INTO omega_genesis_design VALUES (?,?)',(key,raw))
            elif existing[0]!=raw:raise ValueError('protocol identity conflict')
        return dict(id=key,registered=True,duplicate=existing is not None,executed=False,state='planned')
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_genesis_design WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('protocol not found')
        p=_read(key,row[0]);p.update(registered=True,state='planned')
        return p
    def history(self):
        with closing(self.store.connect()) as db:
            audit_experiments(db)
            rows=db.execute('SELECT id,payload FROM omega_genesis_design ORDER BY id').fetchall()
        out=[]
        for key,raw in rows:
            p=_read(key,raw)
            out.append(dict(id=key,title=p['design']['title'],run_count=p['run_count'],
                            hypothesis_id=p['design']['hypothesis_id'],state='planned'))
        return dict(records=out,capacity=LIMIT)
    def remove(self,key,confirm):
        _id(key)
        if confirm is not True:raise ValueError('explicit removal required')
        with closing(self.store.connect()) as db,db:
            if not db.execute('DELETE FROM omega_genesis_design WHERE id=?',(key,)).rowcount:
                raise ValueError('protocol not found')
        return dict(removed=key,backups_removed=False)
