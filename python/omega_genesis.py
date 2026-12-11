"""GENESIS preregistration of falsifiable numerical hypotheses, not physical proof."""
import hashlib
import json
import re
from contextlib import closing
from omega_workbench import canonical,validate_plan
from omega_operations import bind_parameters
from omega_resources import MAX_CREDITS
from omega_logos import preview_proposal
from omega_catalog import catalog
from omega_oracle import SUPPORTED,CHECKED_FIELDS
from omega_aegis import unique_object,reject_constant,_finite_float

LIMIT=24
MAX_BYTES=16000
FIELDS={'title','hypothesis','assumptions','scope','plan','predictions'}

def _hash(v):
    return hashlib.sha256(canonical(v).encode()).hexdigest()

def _text(v,limit):
    if not isinstance(v,str) or not v.strip() or len(v.encode())>limit or any(ord(c)<32 and c not in '\n\t' for c in v):
        raise ValueError('invalid hypothesis text')
    return v.strip()

def _id(v):
    if not isinstance(v,str) or not re.fullmatch('[0-9a-f]{64}',v):
        raise ValueError('invalid hypothesis identifier')
    return v

def parse_hypothesis(text):
    text=_text(text,MAX_BYTES)
    if text.startswith(chr(96)*3):
        m=re.fullmatch(r'\x60{3}(?:json)?[ \t]*\r?\n(.*?)\r?\n\x60{3}',text,re.S|re.I)
        if not m:raise ValueError('one JSON document required')
        text=m.group(1)
    return json.loads(text,object_pairs_hook=unique_object,parse_constant=reject_constant,parse_float=_finite_float)

def _number(v):
    return type(v) in (int,float) and -1e100<=v<=1e100

def normalize(hypothesis):
    if not isinstance(hypothesis,dict) or set(hypothesis)!=FIELDS:
        raise ValueError('invalid hypothesis schema')
    if len(canonical(hypothesis).encode())>MAX_BYTES:raise ValueError('hypothesis size budget')
    h=json.loads(canonical(hypothesis))
    for k,n in [('title',160),('hypothesis',2048),('scope',1024)]:h[k]=_text(h[k],n)
    if not isinstance(h['assumptions'],list) or not 1<=len(h['assumptions'])<=8:
        raise ValueError('assumptions required')
    h['assumptions']=[_text(a,512) for a in h['assumptions']]
    h['plan']=validate_plan(h['plan'])
    for b in h['plan']:bind_parameters(b['operation'],b['parameters'])
    ids={b['id'] for b in h['plan']}
    if not isinstance(h['predictions'],list) or not 1<=len(h['predictions'])<=6:
        raise ValueError('numeric predictions required')
    seen=set()
    for p in h['predictions']:
        if not isinstance(p,dict) or set(p)!={'operation_id','field','lower','upper','unit','condition'}:
            raise ValueError('invalid prediction schema')
        key,field=p['operation_id'],p['field']
        if not isinstance(key,str) or key not in ids or not isinstance(field,str) or len(field)>96 or not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*){0,3}',field):
            raise ValueError('invalid prediction target')
        if (key,field) in seen:raise ValueError('duplicate prediction target')
        seen.add((key,field))
        if not _number(p['lower']) or not _number(p['upper']) or p['lower']>p['upper']:
            raise ValueError('invalid finite prediction interval')
        p['unit']=_text(p['unit'],64);p['condition']=_text(p['condition'],512)
    if len(canonical(h).encode())>MAX_BYTES:raise ValueError('hypothesis size budget')
    return h

def preview(hypothesis,budget=MAX_CREDITS):
    h=normalize(hypothesis)
    p=preview_proposal(h['plan'],budget)
    ops={b['id']:b['operation'] for b in h['plan']}
    checks=[dict(operation_id=x['operation_id'],field=x['field'],
                 potential_independent_check=x['field'] in CHECKED_FIELDS.get(ops[x['operation_id']],set()))
            for x in h['predictions']]
    return dict(schema=1,id=_hash(h),hypothesis=h,resources=p['resources'],prediction_checks=checks,
                state='proposed',numerical_refutation_rule='Outside the inclusive interval under stated conditions; missing/failed measurement is inconclusive.',
                registered=False,executed=False,model_called=False,scientific_validity_proven=False,
                limitation='Structural testability only. Units, assumptions, observable fields and empirical validity are not certified.')

def draft_prompt(objective,modules):
    objective=_text(objective,2048)
    if not isinstance(modules,list) or not 1<=len(modules)<=3 or any(not isinstance(m,str) for m in modules) or len(set(modules))!=len(modules):
        raise ValueError('invalid modules')
    available={m['id']:m for m in catalog()['modules'] if m['operations']}
    if not set(modules)<=available.keys():raise ValueError('unknown scientific module')
    ops=[dict(operation=o['name'],example=o['example']) for m in modules for o in available[m]['operations']]
    prompt=('Propose one falsifiable numerical hypothesis, not an established law or an executed experiment. '
            'Return only JSON with title, hypothesis, assumptions (1-8 strings), scope, '
            'plan (registered operations with id, operation, parameters), and predictions (1-6 objects '
            'with operation_id, field, lower, upper, unit, condition). Each inclusive finite numerical interval '
            'must be set before computing; explain physical conditions in scope and assumptions. '
            'Use only listed operations. Distinguish simulation from physical observations. '
            'Do not claim novelty or invent evidence. If impossible, explain why instead of fabricating JSON. '
            'Objective: '+json.dumps(objective,ensure_ascii=False)+'\nRegistered operation examples: '+canonical(ops))
    if len(prompt.encode())>16384:raise ValueError('prompt budget exceeded')
    return dict(prompt=prompt,sent=False,model_called=False,executed=False,operation_count=len(ops))

def _read(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>MAX_BYTES:
        raise ValueError('hypothesis storage budget')
    h=normalize(json.loads(raw))
    if _hash(h)!=key or canonical(h)!=raw:raise ValueError('hypothesis identity mismatch')
    return h

def audit_genesis(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_genesis'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_genesis LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('hypothesis retention exceeded')
    for key,raw in rows:_read(key,raw)
    return len(rows)

class HypothesisStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_genesis (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def register(self,hypothesis,expected_id,confirm,budget):
        if confirm is not True:raise ValueError('explicit registration required')
        p=preview(hypothesis,budget);key=_id(expected_id)
        if p['id']!=key:raise ValueError('hypothesis changed since preview')
        raw=canonical(p['hypothesis'])
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_genesis(db)
            existing=db.execute('SELECT payload FROM omega_genesis WHERE id=?',(key,)).fetchone()
            if existing is None:
                if count>=LIMIT:raise ValueError('hypothesis registry full')
                db.execute('INSERT INTO omega_genesis VALUES (?,?)',(key,raw))
            elif existing[0]!=raw:raise ValueError('hypothesis identity conflict')
        return dict(id=key,registered=True,duplicate=existing is not None,state='untested',
                    scientific_validity_proven=False)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_genesis WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('hypothesis not found')
        return dict(id=key,hypothesis=_read(key,row[0]),state='untested',registered=True)
    def search(self,query=''):
        if not isinstance(query,str) or len(query.encode())>256:raise ValueError('invalid search')
        terms=query.casefold().split()
        if len(terms)>12:raise ValueError('too many search terms')
        with closing(self.store.connect()) as db:
            audit_genesis(db)
            rows=db.execute('SELECT id,payload FROM omega_genesis ORDER BY id').fetchall()
        out=[]
        for key,raw in rows:
            h=_read(key,raw)
            hay=' '.join([h['title'],h['hypothesis'],h['scope'],*(b['operation'] for b in h['plan'])]).casefold()
            if all(t in hay for t in terms):
                out.append(dict(id=key,title=h['title'],prediction_count=len(h['predictions']),state='untested'))
        return dict(records=out,capacity=LIMIT)
    def remove(self,key,confirm):
        _id(key)
        if confirm is not True:raise ValueError('explicit removal required')
        with closing(self.store.connect()) as db,db:
            if not db.execute('DELETE FROM omega_genesis WHERE id=?',(key,)).rowcount:raise ValueError('hypothesis not found')
        return dict(removed=key,backups_removed=False)
