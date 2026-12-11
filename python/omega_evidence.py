"""Local scientific evidence archive. Assess recorded metrics, never invent evidence."""
import hashlib
import json
import math
import re
from contextlib import closing
from omega_workbench import canonical, verify_report, validate_plan

LIMIT=32
MAX_RECORD_BYTES=65536
COMPARISONS={'le':lambda x,y:x<=y,'ge':lambda x,y:x>=y,'eq':lambda x,y:x==y}


def _digest(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def _identifier(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
        raise ValueError('invalid fingerprint')
    return value


def _text(value,limit):
    if not isinstance(value,str) or not 1<=len(value.strip())<=limit or any(ord(c)<32 for c in value):
        raise ValueError('invalid evidence label')
    return value.strip()


def _number(value):
    return type(value) in (int,float) and -1e100<=value<=1e100


def assess(envelope,criteria):
    """Evaluate explicit numeric conditions on successful recorded operations."""
    if not verify_report(envelope): raise ValueError('invalid source report')
    report=envelope['report']
    if not isinstance(report,dict) or not isinstance(report.get('results'),list):
        raise ValueError('invalid report structure')
    plan=validate_plan(report.get('plan'))
    results=report['results']
    if len(plan)!=len(results) or any(not isinstance(r,dict) or r.get('id')!=p['id'] or r.get('status') not in ('ok','error') for p,r in zip(plan,results)):
        raise ValueError('report and plan mismatch')
    if not isinstance(criteria,list) or not 1<=len(criteria)<=12:
        raise ValueError('invalid criterion count')
    by_id={r['id']:r for r in results};checks=[];seen=set()
    for c in criteria:
        if not isinstance(c,dict) or set(c)!={'operation_id','field','comparison','threshold'}:
            raise ValueError('invalid criterion')
        key=c['operation_id'];field=c['field'];op=c['comparison'];threshold=c['threshold']
        if not isinstance(key,str) or key not in by_id or not isinstance(field,str) or len(field)>96 or not re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*(?:\.[A-Za-z_][A-Za-z_0-9]*){0,3}',field):
            raise ValueError('invalid metric path')
        if not isinstance(op,str) or op not in COMPARISONS or not _number(threshold):
            raise ValueError('invalid threshold')
        identity=(key,field,op,threshold)
        if identity in seen: raise ValueError('duplicate criterion')
        seen.add(identity)
        r=by_id[key];v=r.get('result') if r['status']=='ok' else None
        for segment in field.split('.'):
            v=v.get(segment) if isinstance(v,dict) else None
        known=_number(v)
        checks.append(dict(criterion=c,observed=v if known else None,
                           status=('pass' if COMPARISONS[op](v,threshold) else 'fail') if known else 'unavailable'))
    all_ok=all(r['status']=='ok' for r in results)
    passed=all_ok and all(c['status']=='pass' for c in checks)
    return dict(checks=checks,all_operations_ok=all_ok,accepted=passed,
                criteria_sha256=_digest(criteria),plan_sha256=_digest(plan),
                policy='explicit_numeric_thresholds_v1')


def _build(envelope,title,tags,criteria):
    title=_text(title,100)
    if not isinstance(tags,list) or len(tags)>8: raise ValueError('invalid tags')
    tags=sorted({_text(tag,32).casefold() for tag in tags})
    result=dict(schema=1,title=title,tags=tags,source=envelope,criteria=criteria,assessment=assess(envelope,criteria))
    raw=canonical(result)
    if len(raw.encode())>MAX_RECORD_BYTES: raise ValueError('evidence exceeds storage budget')
    return result


def _read(key,raw):
    _identifier(key)
    if not isinstance(raw,str) or len(raw.encode())>MAX_RECORD_BYTES or hashlib.sha256(raw.encode()).hexdigest()!=key:
        raise ValueError('evidence checksum mismatch')
    value=json.loads(raw)
    if not isinstance(value,dict) or set(value)!={'schema','title','tags','source','criteria','assessment'}:
        raise ValueError('invalid evidence schema')
    rebuilt=_build(value['source'],value['title'],value['tags'],value['criteria'])
    if canonical(rebuilt)!=raw: raise ValueError('evidence assessment mismatch')
    return value


def audit_evidence(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_evidence'").fetchone(): return 0
    rows=db.execute('SELECT id,payload FROM omega_evidence LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT: raise ValueError('evidence retention exceeded')
    for key,raw in rows: _read(key,raw)
    return len(rows)


class EvidenceStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_evidence (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')

    def _source(self,sha):
        _identifier(sha)
        for report in reversed(self.store.history('plan')):
            if report['sha256']==sha: return report
        raise ValueError('source report not retained')

    def preview(self,report_sha256,criteria):
        return assess(self._source(report_sha256),criteria)

    def archive(self,report_sha256,title,tags,criteria):
        value=_build(self._source(report_sha256),title,tags,criteria)
        raw=canonical(value);key=hashlib.sha256(raw.encode()).hexdigest()
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_evidence(db)
            existing=db.execute('SELECT payload FROM omega_evidence WHERE id=?',(key,)).fetchone()
            if existing:
                if existing[0]!=raw: raise ValueError('evidence conflict')
            else:
                if count>=LIMIT: raise ValueError('evidence archive full')
                db.execute('INSERT INTO omega_evidence VALUES (?,?)',(key,raw))
        return self._summary(key,value)

    @staticmethod
    def _summary(key,value):
        a=value['assessment']
        return dict(id=key,title=value['title'],tags=value['tags'],report_sha256=value['source']['sha256'],
                    accepted=a['accepted'],checks=len(a['checks']),plan_sha256=a['plan_sha256'],
                    criteria_sha256=a['criteria_sha256'])

    def get(self,key):
        _identifier(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM omega_evidence WHERE id=?',(key,)).fetchone()
        if not row: raise ValueError('evidence not found')
        return dict(id=key,**_read(key,row[0]))

    def search(self,query='',accepted_only=False):
        if not isinstance(query,str) or len(query)>128 or type(accepted_only) is not bool:
            raise ValueError('invalid evidence search')
        q=query.strip().casefold()
        with closing(self.store.connect()) as db:
            rows=db.execute('SELECT id,payload FROM omega_evidence ORDER BY id LIMIT ?', (LIMIT+1,)).fetchall()
        if len(rows)>LIMIT: raise ValueError('evidence retention exceeded')
        out=[]
        for key,raw in rows:
            value=_read(key,raw)
            labels=[value['title'],*value['tags'],*(b['operation'] for b in value['source']['report']['plan'])]
            if q and not any(q in s.casefold() for s in labels): continue
            if accepted_only and not value['assessment']['accepted']: continue
            out.append(self._summary(key,value))
        return out

    def compare(self,ids):
        if not isinstance(ids,list) or len(ids)!=2 or ids[0]==ids[1]:
            raise ValueError('expected two different evidence IDs')
        a,b=[self.get(key) for key in ids]
        if any(a['assessment'][k]!=b['assessment'][k] for k in ('plan_sha256','criteria_sha256')):
            raise ValueError('comparison requires identical plan and criteria')
        return dict(policy='identical_plan_and_criteria',records=[
            dict(id=v['id'],assessment=v['assessment'],report_sha256=v['source']['sha256']) for v in (a,b)])

    def remove(self,key,confirm):
        _identifier(key)
        if confirm is not True: raise ValueError('confirmation required')
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            if not db.execute('DELETE FROM omega_evidence WHERE id=?',(key,)).rowcount:
                raise ValueError('evidence not found')
        return dict(removed=key)
