"""Versioned concept index over audited ATHENA records, not a semantic truth engine."""
import json
import re
import unicodedata
from contextlib import closing
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_athena_learning import _state as learning_state
from omega_athena_sources import _read as read_check,_source,_norm
from omega_athena_acquisition import _guard

POLICY='athena_concept_memory_v1'
LIMIT=32
REVISION_LIMIT=96
KINDS=('calculation','document','source_check')

def _labels(labels):
    if not isinstance(labels,list) or not 1<=len(labels)<=8:raise ValueError('invalid concept count')
    out=set()
    for label in labels:
        if not isinstance(label,str) or not 1<=len(label)<=64 or any(unicodedata.category(c)[0]=='C' for c in label):
            raise ValueError('invalid concept label')
        normalized=_norm(label)
        if not normalized or len(normalized)>64:raise ValueError('invalid normalized concept')
        out.add(normalized)
    return sorted(out)

def _ref(ref):
    if not isinstance(ref,dict) or ref.get('kind') not in KINDS:raise ValueError('invalid knowledge reference')
    kind=ref['kind']
    fields={'kind','key','source_id'} if kind=='document' else {'kind','key'}
    if set(ref)!=fields:raise ValueError('knowledge reference schema')
    _id(ref['key'])
    if kind=='document' and (not isinstance(ref['source_id'],str) or not 1<=len(ref['source_id'])<=260):
        raise ValueError('invalid document reference')
    return dict(ref)

def _resolve(db,ref,learning=None):
    ref=_ref(ref);kind=ref['kind'];key=ref['key']
    if kind=='calculation':
        c,a,h=learning if learning is not None else learning_state(db)
        if key not in c:raise ValueError('calculation candidate missing')
        v=c[key];active=a.get(v['topic'])==key
        return dict(title=v['question']['operation'],identity=v['topic'],
                    status='checked_active' if active else 'checked_inactive',
                    content=dict(question=v['question'],answer=v['answer'],
                                 source_sha256=v['source']['sha256'],oracle_sha256=v['oracle_sha256']),
                    comparison=dict(answer_sha256=_hash(v['answer'])))
    if kind=='document':
        v=_source(db,key,ref['source_id']);r=v['record']
        return dict(title=r['title'],identity=r['doi'],status='metadata_unverified',
                    content=v,comparison=dict(title=_norm(r['title']),year=r['year'],journal=_norm(r['journal'])))
    row=db.execute('SELECT payload FROM athena_source_checks WHERE id=?',(key,)).fetchone()
    if row is None:raise ValueError('source check missing')
    r=read_check(db,key,row[0]);a,b=[x['record'] for x in r['sources']]
    return dict(title=a['title'],identity=a['doi'] if r['identity']=='same_doi' else None,
                status=r['status'],content=dict(report_id=key,refs=r['refs'],fields=r['fields'],alerts=r['alerts']),
                comparison=dict(status=r['status']))

def _event(n,ref,labels,enabled,previous):
    body=dict(policy=POLICY,revision=n,ref=ref,node=_hash(ref),labels=labels,
              enabled=enabled,previous=previous)
    return dict(**body,sha256=_hash(body))

def _state(db):
    rows=db.execute('SELECT revision,payload FROM athena_memory_events ORDER BY revision LIMIT ?', (REVISION_LIMIT+1,)).fetchall()
    if len(rows)>REVISION_LIMIT:raise ValueError('memory revision limit')
    nodes={};events=[]
    for n,(revision,raw) in enumerate(rows,1):
        if revision!=n or not isinstance(raw,str) or len(raw.encode())>4096:raise ValueError('memory revision sequence')
        v=json.loads(raw)
        if not isinstance(v,dict) or set(v)!={'policy','revision','ref','node','labels','enabled','previous','sha256'}:
            raise ValueError('memory event schema')
        ref=_ref(v['ref']);labels=_labels(v['labels']);node=_hash(ref)
        old=nodes.get(node);previous=old['sha256'] if old else None
        if type(v['enabled']) is not bool or (old is None and not v['enabled']):
            raise ValueError('invalid memory state')
        if old and old['labels']==labels and old['enabled']==v['enabled']:raise ValueError('redundant memory event')
        if canonical(_event(n,ref,labels,v['enabled'],previous))!=raw:raise ValueError('memory event integrity')
        nodes[node]=v;events.append(v)
    if len(nodes)>LIMIT:raise ValueError('memory node limit')
    learning=learning_state(db) if any(v['ref']['kind']=='calculation' for v in nodes.values()) else None
    resolved={k:_resolve(db,v['ref'],learning) for k,v in nodes.items()}
    return nodes,events,resolved

def audit_memory(db):
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='athena_memory_events'").fetchone():return 0
    return len(_state(db)[0])

def _preview(db,ref,labels,enabled,expected_revision):
    ref=_ref(ref);labels=_labels(labels)
    if type(enabled) is not bool:raise ValueError('invalid enabled flag')
    if expected_revision is not None:_id(expected_revision)
    nodes,events,resolved=_state(db);node=_hash(ref);old=nodes.get(node)
    if (old['sha256'] if old else None)!=expected_revision:raise ValueError('stale memory revision')
    if old is None and (not enabled or len(nodes)>=LIMIT):raise ValueError('memory node admission')
    if old and old['labels']==labels and old['enabled']==enabled:raise ValueError('no memory change')
    if len(events)>=REVISION_LIMIT:raise ValueError('memory revision limit')
    value=resolved[node] if old else _resolve(db,ref)
    event=_event(len(events)+1,ref,labels,enabled,expected_revision)
    return dict(event=event,source_status=value['status'],title=value['title'],registered=False)

def _summary(event,value):
    return dict(node=event['node'],revision_sha256=event['sha256'],ref=event['ref'],
                labels=event['labels'],enabled=event['enabled'],title=value['title'],
                identity=value['identity'],status=value['status'])

def _relation(a,b,va,vb):
    common=sorted(set(a['labels'])&set(b['labels']))
    kind_a,kind_b=a['ref']['kind'],b['ref']['kind']
    same=bool(va['identity'] and va['identity']==vb['identity'])
    if not common and not same:return None
    flags=[]
    if same and kind_a==kind_b=='calculation' and va['comparison']!=vb['comparison']:
        flags.append('different_checked_answers_review')
    if same and kind_a==kind_b=='document':
        for field in ('title','year','journal'):
            x,y=va['comparison'][field],vb['comparison'][field]
            if x and y and x!=y:flags.append('different_metadata_'+field)
    if same and ('review_required' in (va['status'],vb['status']) or 'metadata_disagreement' in (va['status'],vb['status'])):
        flags.append('source_review_required')
    return dict(node=b['node'],shared_concepts=common,shared_identity=same,review_flags=flags,
                relation='explicit_tags_or_exact_identity',scientific_contradiction_proven=False)

class KnowledgeMemory:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS athena_memory_events (revision INTEGER PRIMARY KEY,payload TEXT NOT NULL)')
    def preview(self,tuner,ref,labels,enabled,expected_revision):
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');p=_preview(db,ref,labels,enabled,expected_revision)
        _guard(tuner);return p
    def register(self,tuner,ref,labels,enabled,expected_revision,expected_sha256,confirm):
        if confirm is not True:raise ValueError('explicit memory change required')
        _id(expected_sha256);_guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');p=_preview(db,ref,labels,enabled,expected_revision);event=p['event']
            if event['sha256']!=expected_sha256:raise ValueError('memory preview changed')
            _guard(tuner)
            db.execute('INSERT INTO athena_memory_events VALUES (?,?)',(event['revision'],canonical(event)))
        return dict(event=event,registered=True,model_weights_changed=False)
    def search(self,tuner,query,kind,include_disabled,limit):
        if not isinstance(query,str) or len(query)>128 or any(unicodedata.category(c)[0]=='C' for c in query):
            raise ValueError('invalid memory query')
        if kind not in ('all',*KINDS) or type(include_disabled) is not bool or type(limit) is not int or not 1<=limit<=16:
            raise ValueError('invalid memory search settings')
        q=_norm(query);tokens=q.split()
        _guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');nodes,events,resolved=_state(db)
        results=[]
        for k,v in nodes.items():
            if (not include_disabled and not v['enabled']) or (kind!='all' and v['ref']['kind']!=kind):continue
            value=resolved[k]
            words=set(_norm(' '.join([value['title'],*v['labels'],value['identity'] or ''])).split())
            if not all(t in words for t in tokens):continue
            results.append(_summary(v,value))
        results.sort(key=lambda r:(r['title'].casefold(),r['node']))
        _guard(tuner)
        return dict(results=results[:limit],total_matches=len(results),nodes=len(nodes),revisions=len(events),
                    capacity=LIMIT,semantic_search=False,network_called=False)
    def read(self,tuner,node):
        _id(node);_guard(tuner)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN');nodes,events,resolved=_state(db)
        if node not in nodes:raise ValueError('memory node missing')
        v=nodes[node];value=resolved[node]
        links=[]
        for k,b in nodes.items():
            if k==node or not v['enabled'] or not b['enabled']:continue
            relation=_relation(v,b,value,resolved[k])
            if relation:links.append(relation)
        _guard(tuner)
        return dict(record=_summary(v,value),content=value['content'],history=[e for e in events if e['node']==node],
                    related=links,scientific_truth_inferred=False,network_called=False)
