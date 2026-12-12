"""Bounded public bibliographic acquisition; collected records are not verified facts."""
import datetime
import hashlib
import http.client
import json
import re
import secrets
import ssl
import time
import unicodedata
from collections import OrderedDict
from contextlib import closing
from threading import RLock
from urllib.parse import urlencode,quote
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_cpu_policy import check_admission,AdmissionPaused,HOST_RESERVE

POLICY='athena_public_literature_v1'
PROVIDERS={'crossref':('api.crossref.org','/works'),
           'europe_pmc':('www.ebi.ac.uk','/europepmc/webservices/rest/search')}
MAX_RESPONSE=512*1024
CAPACITY=24
TTL=180
DOI=re.compile(r'10\.[0-9]{4,9}/[^\s\x00-\x1f\x7f]{1,240}',re.ASCII)
SOURCE_ID=re.compile(r'[A-Za-z0-9._-]{1,80}')

def _text(value,limit):
    if not isinstance(value,str):return ''
    # Treat provider text as data only. Remove controls and directional overrides.
    return ' '.join(''.join(c if unicodedata.category(c)[0]!='C' else ' ' for c in value).split())[:limit]

def _first(value,limit):
    return _text(value[0],limit) if isinstance(value,list) and value else ''

def _query(provider,query,limit):
    if not isinstance(provider,str) or provider not in PROVIDERS or not isinstance(query,str) or not 1<=len(query.strip())<=160:
        raise ValueError('invalid public literature query')
    if any(unicodedata.category(c)[0]=='C' for c in query) or len(query.encode())>640:
        raise ValueError('invalid query text')
    if type(limit) is not int or not 1<=limit<=5:raise ValueError('query result budget')
    return dict(provider=provider,query=query.strip(),limit=limit)

def _path(q):
    host,path=PROVIDERS[q['provider']]
    if q['provider']=='crossref':
        params={'query.bibliographic':q['query'],'rows':q['limit'],
                'select':'DOI,title,container-title,published,type,author'}
    else:
        params={'query':q['query'],'format':'json','resultType':'lite','pageSize':q['limit']}
    return host,path+'?'+urlencode(params)

def _fetch(host,path,*,clock=time.monotonic):
    # Direct verified TLS, fixed host/path from _path; no proxy, redirects or arbitrary URLs.
    start=clock()
    conn=http.client.HTTPSConnection(host,timeout=8,context=ssl.create_default_context())
    try:
        conn.request('GET',path,headers={'Accept':'application/json','Accept-Encoding':'identity',
                                        'User-Agent':'OMEGA-ATHENA/1.0 (interactive scholarly lookup)'})
        response=conn.getresponse()
        if response.status!=200:raise ValueError('literature provider HTTP '+str(response.status))
        if response.getheader('Content-Encoding','identity').lower()!='identity':
            raise ValueError('unsupported response encoding')
        if response.getheader('Content-Type','').split(';')[0].strip().lower()!='application/json':
            raise ValueError('provider did not return JSON')
        length=response.getheader('Content-Length')
        if length is not None and (not length.isdigit() or int(length)>MAX_RESPONSE):
            raise ValueError('provider response budget')
        chunks=[];size=0
        while True:
            if clock()-start>=15:raise ValueError('provider download time budget')
            chunk=response.read1(min(16384,MAX_RESPONSE+1-size))
            if not chunk:break
            size+=len(chunk)
            if size>MAX_RESPONSE:raise ValueError('provider response budget')
            chunks.append(chunk)
        if clock()-start>=15:raise ValueError('provider download time budget')
        return b''.join(chunks)
    except (OSError,http.client.HTTPException) as exc:raise ValueError('literature provider unavailable') from exc
    finally:conn.close()

def _doi(value):
    return value.lower() if isinstance(value,str) and DOI.fullmatch(value) and value.isascii() else None

def _year(value):
    if type(value) is int and 1000<=value<=2100:return value
    if isinstance(value,str) and re.fullmatch('[0-9]{4}',value):return _year(int(value))
    return None

def _record(provider,item):
    if not isinstance(item,dict):return None
    if provider=='crossref':
        doi=_doi(item.get('DOI'))
        if not doi:return None
        title=_first(item.get('title'),400);journal=_first(item.get('container-title'),180)
        parts=item.get('published');parts=parts.get('date-parts') if isinstance(parts,dict) else None
        year=_year(parts[0][0]) if isinstance(parts,list) and parts and isinstance(parts[0],list) and parts[0] else None
        people=item.get('author');names=[]
        if isinstance(people,list):
            for person in people[:8]:
                if isinstance(person,dict):
                    names.append(_text(_text(person.get('given'),80)+' '+_text(person.get('family'),80),160))
        authors='; '.join(n for n in names if n)[:400];kind=_text(item.get('type'),80)
        source_id=doi;url='https://doi.org/'+quote(doi,safe='/')
    else:
        source=item.get('source');sid=item.get('id')
        if not isinstance(source,str) or not SOURCE_ID.fullmatch(source) or not isinstance(sid,str) or not SOURCE_ID.fullmatch(sid):return None
        doi=_doi(item.get('doi'));title=_text(item.get('title'),400);journal=_text(item.get('journalTitle'),180)
        year=_year(item.get('pubYear'));authors=_text(item.get('authorString'),400);kind=_text(item.get('pubType'),80)
        source_id=source+'/'+sid;url='https://europepmc.org/article/'+quote(source,safe='')+'/'+quote(sid,safe='')
    if not title:return None
    return dict(provider=provider,source_id=source_id,doi=doi,title=title,journal=journal,
                year=year,authors=authors,publication_type=kind,source_url=url)

def _parse(q,raw):
    if not isinstance(raw,bytes) or len(raw)>MAX_RESPONSE:raise ValueError('invalid provider response budget')
    data=json.loads(raw)
    if not isinstance(data,dict):raise ValueError('invalid provider schema')
    parent=data.get('message' if q['provider']=='crossref' else 'resultList')
    if not isinstance(parent,dict):raise ValueError('invalid result envelope')
    items=parent.get('items' if q['provider']=='crossref' else 'result')
    if not isinstance(items,list) or len(items)>q['limit']:raise ValueError('provider exceeded result budget')
    records=[];seen=set()
    for item in items:
        r=_record(q['provider'],item)
        if r and r['source_id'] not in seen:
            seen.add(r['source_id']);records.append(r)
    return records

def _validate(key,raw):
    _id(key)
    if not isinstance(raw,str) or len(raw.encode())>24000:raise ValueError('acquisition record budget')
    r=json.loads(raw)
    if not isinstance(r,dict) or set(r)!={'policy','query','retrieved_at','response_sha256','records','id'}:raise ValueError('acquisition schema')
    body=dict(r);ident=body.pop('id')
    if ident!=key or _hash(body)!=key or r['policy']!=POLICY or canonical(r)!=raw:raise ValueError('acquisition checksum')
    if _query(**r['query'])!=r['query']:raise ValueError('query binding')
    _id(r['response_sha256'])
    dt=datetime.datetime.fromisoformat(r['retrieved_at'])
    if dt.utcoffset()!=datetime.timedelta(0):raise ValueError('invalid retrieval time')
    rows=r['records']
    if not isinstance(rows,list) or len(rows)>r['query']['limit']:raise ValueError('acquisition count')
    seen=set()
    for x in rows:
        if not isinstance(x,dict) or set(x)!={'provider','source_id','doi','title','journal','year','authors','publication_type','source_url'}:raise ValueError('record schema')
        provider=x['provider'];sid=x['source_id'];doi=x['doi']
        if provider!=r['query']['provider'] or not isinstance(sid,str) or sid in seen or (doi is not None and _doi(doi)!=doi):
            raise ValueError('source identity')
        seen.add(sid)
        if provider=='crossref':
            if doi is None or sid!=doi:raise ValueError('DOI binding')
            url='https://doi.org/'+quote(doi,safe='/')
        else:
            parts=sid.split('/')
            if len(parts)!=2 or any(not SOURCE_ID.fullmatch(p) for p in parts):raise ValueError('article identity')
            url='https://europepmc.org/article/'+ '/'.join(quote(p,safe='') for p in parts)
        if x['source_url']!=url or not x['title'] or (x['year'] is not None and _year(x['year'])!=x['year']):
            raise ValueError('source metadata')
        for field,n in [('title',400),('journal',180),('authors',400),('publication_type',80)]:
            if not isinstance(x[field],str) or _text(x[field],n)!=x[field]:raise ValueError('invalid source text')
    return r

def audit_acquisition(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='athena_acquisitions'").fetchone():return 0
    rows=db.execute('SELECT id,payload FROM athena_acquisitions LIMIT ?', (CAPACITY+1,)).fetchall()
    if len(rows)>CAPACITY:raise ValueError('acquisition capacity')
    for key,raw in rows:_validate(key,raw)
    return len(rows)

def _guard(tuner):
    state=tuner.snapshot();check_admission(state)
    free=state.get('hardware',{}).get('available_bytes')
    if type(free) is int and free<HOST_RESERVE:raise AdmissionPaused('memory reserve')

class AcquisitionStore:
    def __init__(self,store,clock=time.monotonic):
        self.store=store;self.clock=clock;self.pending=OrderedDict();self.lock=RLock();self.last_request=None
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS athena_acquisitions (id TEXT PRIMARY KEY,payload TEXT NOT NULL)')
    def search(self,tuner,provider,query,limit,confirm,*,fetch=_fetch):
        q=_query(provider,query,limit)
        if confirm is not True:raise ValueError('explicit public query transmission required')
        _guard(tuner)
        with self.lock:
            now=self.clock()
            if self.last_request is not None and now-self.last_request<3:raise ValueError('literature query rate limit')
            self.last_request=now
        raw=fetch(*_path(q));records=_parse(q,raw);_guard(tuner)
        body=dict(policy=POLICY,query=q,retrieved_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  response_sha256=hashlib.sha256(raw).hexdigest(),records=records)
        r=dict(**body,id=_hash(body));encoded=canonical(r);_validate(r['id'],encoded)
        with self.lock:
            now=self.clock()
            for k in list(self.pending):
                if self.pending[k][0]<=now:del self.pending[k]
            while len(self.pending)>=4:self.pending.popitem(last=False)
            ticket=secrets.token_hex(24);self.pending[ticket]=(now+TTL,encoded)
        return dict(batch=r,ticket=ticket,expires_in_seconds=TTL,registered=False,
                    source_verified=False,metadata_only=True,model_weights_changed=False)
    def register(self,tuner,ticket,expected_sha256,confirm):
        if confirm is not True or not isinstance(ticket,str) or len(ticket)!=48:raise ValueError('explicit acquisition registration required')
        _id(expected_sha256);_guard(tuner)
        with self.lock:
            e=self.pending.get(ticket)
            if e is None or e[0]<=self.clock():raise ValueError('expired acquisition ticket')
            r=_validate(expected_sha256,e[1])
            with closing(self.store.connect()) as db,db:
                db.execute('BEGIN IMMEDIATE');n=audit_acquisition(db)
                duplicate=db.execute('SELECT 1 FROM athena_acquisitions WHERE id=?',(expected_sha256,)).fetchone() is not None
                if not duplicate:
                    if n>=CAPACITY:raise ValueError('acquisition registry full')
                    db.execute('INSERT INTO athena_acquisitions VALUES (?,?)',(expected_sha256,e[1]))
            del self.pending[ticket]
        return dict(id=r['id'],registered=True,duplicate=duplicate,source_verified=False)
    def history(self):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');audit_acquisition(db)
            rows=db.execute('SELECT id,payload FROM athena_acquisitions ORDER BY id').fetchall()
            records=[_validate(k,raw) for k,raw in rows]
        return dict(batches=[dict(id=r['id'],query=r['query'],retrieved_at=r['retrieved_at'],records=len(r['records'])) for r in records],capacity=CAPACITY)
    def get(self,key):
        _id(key)
        with closing(self.store.connect()) as db:
            row=db.execute('SELECT payload FROM athena_acquisitions WHERE id=?',(key,)).fetchone()
        if row is None:raise ValueError('acquisition not found')
        return dict(batch=_validate(key,row[0]),source_verified=False,metadata_only=True)
