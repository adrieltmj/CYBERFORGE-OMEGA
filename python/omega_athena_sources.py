"""Conservative cross-catalog bibliographic reconciliation; not fact verification."""
import json
import re
import unicodedata
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_athena_acquisition import _validate,_guard

POLICY='athena_metadata_reconciliation_v1'
LIMIT=32

def _norm(text):
    return ' '.join(re.findall(r'[^\W_]+',unicodedata.normalize('NFKC',text).casefold()))

def _flag(record):
    text=_norm(record['title']+' '+record['publication_type'])
    return bool(re.search(r'\b(retract\w*|withdraw\w*|expression of concern)\b',text))

def _source(db,batch,source_id):
    _id(batch)
    if not isinstance(source_id,str) or not 1<=len(source_id)<=260:raise ValueError('invalid source identifier')
    row=db.execute('SELECT payload FROM athena_acquisitions WHERE id=?',(batch,)).fetchone()
    if row is None:raise ValueError('acquisition missing')
    b=_validate(batch,row[0])
    r=next((x for x in b['records'] if x['source_id']==source_id),None)
    if r is None:raise ValueError('source missing')
    return dict(batch_id=batch,retrieved_at=b['retrieved_at'],response_sha256=b['response_sha256'],record=r)

def _compare(db,refs):
    if not isinstance(refs,list) or len(refs)!=2:raise ValueError('two source references required')
    for r in refs:
        if not isinstance(r,dict) or set(r)!={'batch','source_id'}:raise ValueError('invalid source reference')
    sources=sorted((_source(db,**r) for r in refs),key=lambda x:(x['record']['provider'],x['batch_id'],x['record']['source_id']))
    a,b=[s['record'] for s in sources]
    if a['provider']==b['provider']:raise ValueError('different catalogs required')
    if not a['doi'] or not b['doi']:identity='missing_doi'
    elif a['doi']!=b['doi']:identity='different_doi'
    else:identity='same_doi'
    fields={}
    for k in ('title','journal','year'):
        x,y=a[k],b[k]
        if k!='year':x,y=_norm(x),_norm(y)
        fields[k]='unavailable' if not x or not y else ('match' if x==y else 'different')
    alerts=[dict(provider=r['provider'],kind='possible_retraction_or_concern_text') for r in (a,b) if _flag(r)]
    if identity!='same_doi':status='identity_unconfirmed'
    elif alerts:status='review_required'
    elif 'different' in fields.values():status='metadata_disagreement'
    elif fields['title']=='match' and fields['year']=='match':status='metadata_corroborated'
    else:status='insufficient_metadata'
    body=dict(policy=POLICY,refs=[dict(batch=s['batch_id'],source_id=s['record']['source_id']) for s in sources],
              sources=sources,identity=identity,fields=fields,alerts=alerts,status=status,
              metadata_only=True,scientific_claims_verified=False,peer_review_verified=False,
              retraction_status_verified=False,independent_original_evidence=False)
    return dict(**body,id=_hash(body))

def _read(db,key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>16000:raise ValueError('verification record budget')
    r=json.loads(raw)
    if not isinstance(r,dict) or 'refs' not in r:raise ValueError('verification schema')
    rebuilt=_compare(db,r['refs'])
    if rebuilt['id']!=key or canonical(rebuilt)!=raw:raise ValueError('verification integrity')
    return rebuilt

def audit_sources(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='athena_source_checks'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM athena_source_checks LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:raise ValueError('verification capacity')
    for key,raw in rows:_read(db,key,raw)
    return len(rows)

class SourceChecks:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS athena_source_checks (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def preview(self,tuner,refs):
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');r=_compare(db,refs)
        _guard(tuner)
        return dict(report=r,registered=False,network_called=False)
    def register(self,tuner,refs,expected_sha256,confirm):
        if confirm is not True:raise ValueError('explicit source check registration required')
        _id(expected_sha256);_guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');r=_compare(db,refs)
            if r['id']!=expected_sha256:raise ValueError('source comparison changed')
            count=audit_sources(db);_guard(tuner)
            duplicate=db.execute('SELECT 1 FROM athena_source_checks WHERE id=?',(r['id'],)).fetchone() is not None
            if not duplicate:
                if count>=LIMIT:raise ValueError('source check registry full')
                db.execute('INSERT INTO athena_source_checks VALUES (?,?)',(r['id'],canonical(r)))
        return dict(id=r['id'],status=r['status'],registered=True,duplicate=duplicate)
    def history(self,tuner):
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            rows=db.execute('SELECT id,payload FROM athena_source_checks ORDER BY id LIMIT ?', (LIMIT+1,)).fetchall()
            if len(rows)>LIMIT:raise ValueError('verification capacity')
            results=[_read(db,k,v) for k,v in rows]
        _guard(tuner)
        return dict(records=[dict(id=r['id'],status=r['status'],identity=r['identity'],refs=r['refs']) for r in results],capacity=LIMIT)
    def get(self,tuner,key):
        _id(key);_guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');row=db.execute('SELECT payload FROM athena_source_checks WHERE id=?',(key,)).fetchone()
            if row is None:raise ValueError('verification not found')
            r=_read(db,key,row[0])
        _guard(tuner)
        return dict(report=r,registered=True,network_called=False)
