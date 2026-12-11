"""Bounded, transactional exchange of standalone scientific project trees."""
import hashlib
import json
import uuid
from contextlib import closing
from omega_projects import (LIMIT,CONTAINERS,audit_projects,identifier,name_value,content_value,digest)
from omega_workbench import canonical

PORTABLE_KINDS=frozenset({'project','folder','experiment','dataset','note'})
MAX_NODES=32
MAX_BUNDLE_BYTES=48000

def _hash(body):
    return hashlib.sha256(canonical(body).encode()).hexdigest()

def _validate(body):
    if not isinstance(body,dict) or set(body)!={'schema','kind','nodes'} or type(body['schema']) is not int or body['schema']!=1 or body['kind']!='omega_project_bundle':
        raise ValueError('unsupported project bundle')
    nodes=body['nodes']
    if not isinstance(nodes,list) or not 1<=len(nodes)<=MAX_NODES:
        raise ValueError('project bundle node limit')
    depths=[];kinds=[]
    for i,n in enumerate(nodes):
        if not isinstance(n,dict) or set(n)!={'parent','kind','name','content'} or not isinstance(n['kind'],str) or n['kind'] not in PORTABLE_KINDS:
            raise ValueError('invalid portable node')
        parent=n['parent'];kind=n['kind']
        if i==0:
            if parent is not None or kind!='project': raise ValueError('project root required')
            depth=0
        else:
            if type(parent) is not int or not 0<=parent<i or kinds[parent] not in CONTAINERS or kind=='project':
                raise ValueError('invalid portable parent')
            depth=depths[parent]+1
        if depth>5: raise ValueError('project nesting limit')
        if name_value(n['name'])!=n['name']: raise ValueError('noncanonical project name')
        content_value(kind,n['content'])
        depths.append(depth);kinds.append(kind)
    if len(canonical(body).encode())>MAX_BUNDLE_BYTES:
        raise ValueError('project bundle byte limit')
    return nodes

def export_project(projects,key):
    identifier(key)
    with closing(projects.store.connect()) as db:
        db.execute('BEGIN');audit_projects(db)
        rows=db.execute('SELECT id,parent,kind,name,payload FROM omega_project_nodes ORDER BY id').fetchall()
        by_id={r[0]:r for r in rows}
        if key not in by_id or by_id[key][2]!='project':
            raise ValueError('project root not found')
        nodes=[]
        def visit(node_id,parent):
            if len(nodes)>=MAX_NODES: raise ValueError('project bundle node limit')
            _,_,kind,name,raw=by_id[node_id]
            if kind not in PORTABLE_KINDS:
                raise ValueError('report/model links are not standalone; export a project without those links')
            index=len(nodes)
            nodes.append(dict(parent=parent,kind=kind,name=name,content=json.loads(raw)))
            for child in rows:
                if child[1]==node_id: visit(child[0],index)
        visit(key,None)
    body=dict(schema=1,kind='omega_project_bundle',nodes=nodes)
    _validate(body)
    return dict(body=body,sha256=_hash(body))

def preview_project(bundle):
    if not isinstance(bundle,dict) or set(bundle)!={'body','sha256'}:
        raise ValueError('invalid bundle envelope')
    nodes=_validate(bundle['body'])
    if bundle['sha256']!=_hash(bundle['body']):
        raise ValueError('project bundle checksum mismatch')
    return dict(name=nodes[0]['name'],node_count=len(nodes),sha256=bundle['sha256'],
                kinds=sorted({n['kind'] for n in nodes}),imported=False)

def import_project(projects,bundle,confirm):
    if confirm is not True: raise ValueError('confirmation required')
    # Snapshot caller input before validation and transaction.
    bundle=json.loads(canonical(bundle))
    preview=preview_project(bundle);nodes=bundle['body']['nodes']
    with closing(projects.store.connect()) as db,db:
        db.execute('BEGIN IMMEDIATE')
        if audit_projects(db)+len(nodes)>LIMIT: raise ValueError('project storage full')
        ids=[]
        for n in nodes:
            key=uuid.uuid4().hex
            parent=None if n['parent'] is None else ids[n['parent']]
            raw=content_value(n['kind'],n['content'])
            db.execute('INSERT INTO omega_project_nodes VALUES (?,?,?,?,?,?,1)',
                       (key,parent,n['kind'],n['name'],raw,digest(raw)))
            ids.append(key)
        audit_projects(db)
    return dict(root_id=ids[0],node_count=len(ids),source_sha256=preview['sha256'],
                imported=True,existing_projects_overwritten=False)
