"""Local scientific projects. No filesystem paths, execution or external access."""
import hashlib
import json
import re
import uuid
from contextlib import closing
from omega_workbench import canonical, validate_plan

LIMIT=128
MAX_PAYLOAD=48000
KINDS=('project','folder','experiment','dataset','note','report','model')
CONTAINERS=('project','folder')


def identifier(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{32}',value):
        raise ValueError('invalid node ID')
    return value


def name_value(value):
    if not isinstance(value,str) or not 1<=len(value.strip())<=80 or any(ord(c)<32 or ord(c)==127 for c in value):
        raise ValueError('invalid name')
    return value.strip()


def content_value(kind,value):
    if kind in CONTAINERS:
        if value is not None: raise ValueError('container content must be null')
    elif kind=='experiment':
        value=validate_plan(value)
    elif kind=='dataset':
        if not isinstance(value,list) or not 1<=len(value)<=256 or not all(isinstance(r,list) for r in value):
            raise ValueError('invalid dataset')
        width=len(value[0])
        if not 1<=width<=32 or any(len(r)!=width for r in value): raise ValueError('ragged dataset')
        if any(type(v) not in (int,float,str,bool,type(None)) or isinstance(v,str) and len(v)>256 for r in value for v in r):
            raise ValueError('invalid dataset cell')
    elif kind=='note':
        if not isinstance(value,str) or len(value)>12000: raise ValueError('invalid note')
    elif kind in ('report','model'):
        if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
            raise ValueError('invalid reference fingerprint')
    else: raise ValueError('invalid node type')
    raw=canonical(value)
    if len(raw.encode())>MAX_PAYLOAD: raise ValueError('content exceeds project budget')
    return raw


def digest(raw): return hashlib.sha256(raw.encode()).hexdigest()


def audit_projects(db):
    """Read-only audit, including existing databases without the project schema."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='omega_project_nodes'").fetchone():
        return 0
    rows=db.execute('SELECT id,parent,kind,name,payload,digest,revision FROM omega_project_nodes LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT: raise ValueError('project node budget exceeded')
    nodes={r[0]:r for r in rows}
    for key,parent,kind,name,raw,checksum,revision in rows:
        identifier(key)
        if name!=name_value(name) or kind not in KINDS or type(revision) is not int or revision<1:
            raise ValueError('invalid project metadata')
        if not isinstance(raw,str) or len(raw.encode())>MAX_PAYLOAD or digest(raw)!=checksum or content_value(kind,json.loads(raw))!=raw:
            raise ValueError('project content checksum mismatch')
        if (parent is None)!=(kind=='project'): raise ValueError('invalid project root')
        seen={key}; depth=0
        while parent is not None:
            if parent in seen or parent not in nodes or nodes[parent][2] not in CONTAINERS:
                raise ValueError('invalid project tree')
            seen.add(parent);depth+=1
            if depth>5: raise ValueError('project nesting limit')
            parent=nodes[parent][1]
    return len(rows)


class ProjectStore:
    def __init__(self,store):
        self.store=store
        with closing(store.connect()) as db,db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_project_nodes (id TEXT PRIMARY KEY,parent TEXT,kind TEXT NOT NULL,name TEXT NOT NULL,payload TEXT NOT NULL,digest TEXT NOT NULL,revision INTEGER NOT NULL)')
            db.execute('CREATE INDEX IF NOT EXISTS omega_project_parent ON omega_project_nodes(parent)')

    def _row(self,db,key):
        identifier(key)
        row=db.execute('SELECT id,parent,kind,name,payload,digest,revision FROM omega_project_nodes WHERE id=?',(key,)).fetchone()
        if row is None: raise ValueError('project node not found')
        return row

    def _view(self,row,full=False):
        key,parent,kind,name,raw,checksum,revision=row
        out=dict(id=key,parent=parent,kind=kind,name=name,revision=revision,sha256=checksum)
        if full: out['content']=json.loads(raw)
        return out

    def list(self):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN')
            audit_projects(db)
            return [self._view(r) for r in db.execute('SELECT id,parent,kind,name,payload,digest,revision FROM omega_project_nodes ORDER BY name COLLATE NOCASE,id')]

    def read(self,key):
        with closing(self.store.connect()) as db:
            db.execute('BEGIN');audit_projects(db)
            return self._view(self._row(db,key),True)

    def _reference(self,kind,value):
        if kind=='report' and not any(r['sha256']==value for r in self.store.history('plan')):
            raise ValueError('report not found')
        if kind=='model':
            from omega_registry import ModelRegistry
            ModelRegistry(self.store).load(value)

    def create(self,parent,kind,name,content):
        if not isinstance(kind,str) or kind not in KINDS: raise ValueError('invalid node kind')
        name=name_value(name);raw=content_value(kind,content)
        self._reference(kind,content)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');count=audit_projects(db)
            if count>=LIMIT: raise ValueError('project storage full')
            if (parent is None)!=(kind=='project'): raise ValueError('invalid parent')
            if parent is not None:
                if self._row(db,parent)[2] not in CONTAINERS: raise ValueError('parent is not a folder')
            key=uuid.uuid4().hex
            db.execute('INSERT INTO omega_project_nodes VALUES (?,?,?,?,?,?,1)',(key,parent,kind,name,raw,digest(raw)))
            audit_projects(db)
            return self._view(self._row(db,key),True)

    def update(self,key,revision,name,content):
        if type(revision) is not int or revision<1: raise ValueError('invalid revision')
        name=name_value(name)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');audit_projects(db);row=self._row(db,key)
            if row[6]!=revision: raise ValueError('revision conflict; reload')
            raw=content_value(row[2],content)
            # Reference links are immutable; create a new link to another item.
            if row[2] in ('model','report') and raw!=row[4]: raise ValueError('reference is immutable')
            db.execute('UPDATE omega_project_nodes SET name=?,payload=?,digest=?,revision=revision+1 WHERE id=?',(name,raw,digest(raw),key))
            return self._view(self._row(db,key),True)

    def delete(self,key,revision,confirm):
        if confirm is not True or type(revision) is not int: raise ValueError('confirmation and revision required')
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE');audit_projects(db);row=self._row(db,key)
            if row[6]!=revision: raise ValueError('revision conflict; reload')
            if db.execute('SELECT 1 FROM omega_project_nodes WHERE parent=? LIMIT 1',(key,)).fetchone():
                raise ValueError('folder is not empty')
            db.execute('DELETE FROM omega_project_nodes WHERE id=?',(key,))
            return {'removed':key}
