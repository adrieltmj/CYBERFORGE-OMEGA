"""Reproducible exact-answer reasoning checks; not an intelligence certification."""
import hashlib
import json
import random
import re
import time
from fractions import Fraction
from contextlib import closing
from omega_workbench import canonical
from omega_logos import ask,_request

VERSION='exact_reasoning_v1'
LIMIT=24
DOMAINS=('arithmetic','algebra','physics','logic')
MODES=('direct','review')

def _hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

def cases(seed,count):
    if type(seed) is not int or not 0<=seed<2**32 or type(count) is not int or not 4<=count<=12:
        raise ValueError('invalid benchmark configuration')
    rng=random.Random(seed);rows=[]
    for i in range(count):
        domain=DOMAINS[i%4];a=rng.randint(2,20);b=rng.randint(2,20);c=rng.randint(2,20)
        if domain=='arithmetic':
            q=f'Compute ({a}+{b})*{c} exactly.';answer=(a+b)*c
        elif domain=='algebra':
            q=f'Solve for x: {a}*x+{b}={a*c+b}.';answer=c
        elif domain=='physics':
            q=f'A body of mass {a} kg accelerates at {b} m/s^2. What is net force in newtons?';answer=a*b
        else:
            q=f'A box contains {a} red and {b} blue balls. One is removed and it is red. How many red balls remain?';answer=a-1
        rows.append(dict(id=f'q{i+1}',domain=domain,question=q,expected=str(answer)))
    return rows

def preview(provider,model,seed,count,mode,max_tokens):
    rows=cases(seed,count)
    if mode not in MODES or type(max_tokens) is not int or not 128<=max_tokens<=512:
        raise ValueError('invalid benchmark budget')
    _request(provider,model,'test',max_tokens)
    spec=dict(version=VERSION,provider=provider,model=model,seed=seed,count=count,mode=mode,max_tokens=max_tokens)
    return dict(spec=spec,benchmark_sha256=_hash(spec),suite_sha256=_hash(rows),
                maximum_calls=count,requested_output_tokens=count*max_tokens,
                questions=[{k:v for k,v in r.items() if k!='expected'} for r in rows],
                model_called=False,estimated_cost=None,input_tokens_not_in_budget=True)

def parse_answer(answer):
    if not isinstance(answer,str) or len(answer.encode())>4096:
        return None
    text=answer.strip()
    # Only a whole numeric answer or explicit final line, not a guessed number in prose.
    lines=text.splitlines()
    if lines and lines[-1].startswith('FINAL:'):
        text=lines[-1][6:].strip()
    if not re.fullmatch(r'[+-]?[0-9]{1,40}(?:/[1-9][0-9]{0,39}|\.[0-9]{1,40})?',text):
        return None
    return Fraction(text)

def _summary(spec,rows):
    correct=sum(r['status']=='correct' for r in rows)
    attempted=sum(r['status']!='not_attempted' for r in rows)
    return dict(correct=correct,total=spec['count'],attempted=attempted,
                accuracy=correct/spec['count'],
                completed=attempted==spec['count'] and all(r['status']!='provider_error' for r in rows),
                per_domain={d:dict(correct=sum(r['domain']==d and r['status']=='correct' for r in rows),
                                   total=sum(r['domain']==d for r in rows)) for d in DOMAINS})

def run_benchmark(provider,model,seed,count,mode,max_tokens,benchmark_sha256,confirm,*,caller=None,clock=time.monotonic):
    if confirm is not True: raise ValueError('explicit benchmark consent required')
    p=preview(provider,model,seed,count,mode,max_tokens)
    if benchmark_sha256!=p['benchmark_sha256']: raise ValueError('benchmark preview mismatch')
    spec=p['spec'];caller=ask if caller is None else caller
    rows=[];stopped=False
    for case in cases(seed,count):
        row=dict(case,answer=None,elapsed_ms=None,status='not_attempted')
        if not stopped:
            instruction=('Check your reasoning once before answering. ' if mode=='review' else '')
            prompt=instruction+case['question']+' Give only the numeric answer, or end with FINAL: number.'
            start=clock()
            try:
                result=caller(provider,model,prompt,confirm=True,max_tokens=max_tokens)
                answer=result.get('answer')
                if not isinstance(answer,str): raise ValueError('invalid provider answer')
                raw=answer.encode()
                if len(raw)>4096:
                    row.update(answer=None,status='unparseable')
                else:
                    parsed=parse_answer(answer)
                    row.update(answer=answer,status='unparseable' if parsed is None else
                               ('correct' if parsed==Fraction(case['expected']) else 'incorrect'))
            except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,UnicodeError):
                row['status']='provider_error';stopped=True
            row['elapsed_ms']=round(max(0,clock()-start)*1000)
        rows.append(row)
    result=dict(schema=1,spec=spec,suite_sha256=p['suite_sha256'],rows=rows,
                summary=_summary(spec,rows),actual_usage_tokens=None,
                requested_output_tokens=count*max_tokens,independent_general_intelligence_test=False,
                automatic_retry=False,limitation='Small synthetic exact-answer tasks; not a general intelligence score. Review is a prompt variant, not hidden reasoning verification.')
    result['sha256']=_hash(result)
    canonical(result)
    return result

def validate_record(record):
    if not isinstance(record,dict) or set(record)!={'schema','spec','suite_sha256','rows','summary','actual_usage_tokens','requested_output_tokens','independent_general_intelligence_test','automatic_retry','limitation','sha256'}:
        raise ValueError('invalid benchmark record')
    raw=dict(record);key=raw.pop('sha256')
    if key!=_hash(raw) or record['schema']!=1: raise ValueError('benchmark checksum mismatch')
    spec=record['spec']
    if not isinstance(spec,dict) or set(spec)!={'version','provider','model','seed','count','mode','max_tokens'} or spec['version']!=VERSION:
        raise ValueError('invalid benchmark spec')
    p=preview(**{k:v for k,v in spec.items() if k!='version'})
    if record['suite_sha256']!=p['suite_sha256']:raise ValueError('suite mismatch')
    expected=cases(spec['seed'],spec['count']);rows=record['rows']
    if not isinstance(rows,list) or len(rows)!=len(expected):raise ValueError('invalid row count')
    stopped=False
    for e,r in zip(expected,rows):
        if not isinstance(r,dict) or set(r)!=set(e)|{'answer','elapsed_ms','status'} or any(r[k]!=v for k,v in e.items()):
            raise ValueError('case mismatch')
        status=r['status'];answer=r['answer'];elapsed=r['elapsed_ms']
        if stopped:
            if status!='not_attempted' or answer is not None or elapsed is not None:raise ValueError('invalid unattempted row')
            continue
        if type(elapsed) is not int or elapsed<0:raise ValueError('invalid elapsed time')
        if status=='provider_error':
            if answer is not None:raise ValueError('invalid failed row')
            stopped=True
        else:
            if answer is not None and (not isinstance(answer,str) or len(answer.encode())>4096):
                raise ValueError('invalid answer')
            parsed=parse_answer(answer)
            actual='unparseable' if parsed is None else ('correct' if parsed==Fraction(e['expected']) else 'incorrect')
            if status!=actual:raise ValueError('incorrect stored score')
    if record['summary']!=_summary(spec,rows) or record['requested_output_tokens']!=p['requested_output_tokens'] or record['actual_usage_tokens'] is not None or record['independent_general_intelligence_test'] is not False or record['automatic_retry'] is not False:
        raise ValueError('invalid benchmark summary')
    return record

def audit_benchmark(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_logos_bench'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM omega_logos_bench LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('benchmark retention exceeded')
    for key,raw in rows:
        if not isinstance(raw,str) or len(raw.encode())>65536:raise ValueError('invalid benchmark size')
        r=validate_record(json.loads(raw))
        if r['sha256']!=key or canonical(r)!=raw:raise ValueError('benchmark identity mismatch')
    return len(rows)

class BenchmarkStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_logos_bench (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def save(self,record):
        validate_record(record);raw=canonical(record);key=record['sha256']
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_benchmark(db)
            if not db.execute('SELECT 1 FROM omega_logos_bench WHERE id=?',(key,)).fetchone():
                if count>=LIMIT:raise ValueError('benchmark archive full')
                db.execute('INSERT INTO omega_logos_bench VALUES (?,?)',(key,raw))
        return record
    def history(self):
        with closing(self.store.connect()) as db:
            audit_benchmark(db)
            rows=db.execute('SELECT payload FROM omega_logos_bench ORDER BY id').fetchall()
        return [dict(id=r['sha256'],spec=r['spec'],suite_sha256=r['suite_sha256'],summary=r['summary']) for r in map(lambda x:json.loads(x[0]),rows)]
    def compare(self):
        # Only like-for-like complete runs. No automatic routing changes.
        groups={}
        for r in self.history():
            if not r['summary']['completed']:continue
            s=r['spec'];key=(s['provider'],s['model'],r['suite_sha256'],s['max_tokens'])
            groups.setdefault(key,{'direct':[],'review':[]})[s['mode']].append(r['summary']['accuracy'])
        out=[]
        for key,modes in groups.items():
            if all(modes.values()):
                out.append(dict(provider=key[0],model=key[1],suite_sha256=key[2],max_tokens=key[3],
                                direct_runs=len(modes['direct']),review_runs=len(modes['review']),
                                direct_mean=sum(modes['direct'])/len(modes['direct']),
                                review_mean=sum(modes['review'])/len(modes['review']),
                                recommendation='experimental_only'))
        return dict(groups=out,routing_changed=False)
    def remove(self,key,confirm):
        if confirm is not True or not isinstance(key,str) or not re.fullmatch('[0-9a-f]{64}',key):raise ValueError('confirmation required')
        with closing(self.store.connect()) as db,db:
            if not db.execute('DELETE FROM omega_logos_bench WHERE id=?',(key,)).rowcount:raise ValueError('benchmark not found')
        return dict(removed=key)
