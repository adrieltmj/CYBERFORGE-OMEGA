"""Bounded local scientific project and experiment revision histories."""
import hashlib
import json
import re
from contextlib import closing
from omega_atlas_contract import atlas_job_manifest
from omega_workbench import canonical

MAX_PROJECTS = 8
MAX_EXPERIMENTS = 16
MAX_REVISIONS = 64
MAX_HISTORY = 8
MAX_RECORD_BYTES = 20000


def _name(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}',value):
        raise ValueError('invalid project or experiment slug')
    return value


def _title(value):
    if (not isinstance(value,str) or not 1<=len(value)<=100 or value!=value.strip()
            or not value.isprintable() or len(value.encode('utf-8'))>300):
        raise ValueError('invalid experiment title')
    return value


def _digest(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
        raise ValueError('invalid revision digest')
    return value


def _encode(body):
    raw = canonical(body)
    if len(raw.encode())>MAX_RECORD_BYTES:
        raise ValueError('experiment revision byte budget exceeded')
    return raw,hashlib.sha256(raw.encode()).hexdigest()


def verify_projects(db):
    """Validate all bounded histories inside the caller's transaction."""
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='studio_experiments'").fetchone():
        return {}
    rows = db.execute('SELECT project,experiment,revision,payload,digest FROM studio_experiments ORDER BY project,experiment,revision LIMIT ?',
                      (MAX_REVISIONS+1,)).fetchall()
    if len(rows)>MAX_REVISIONS:
        raise ValueError('experiment revision budget exceeded')
    histories = {}
    for project,experiment,revision,raw,digest in rows:
        _name(project)
        _name(experiment)
        _digest(digest)
        if not isinstance(raw,str) or len(raw.encode())>MAX_RECORD_BYTES or hashlib.sha256(raw.encode()).hexdigest()!=digest:
            raise ValueError('experiment revision checksum mismatch')
        record = json.loads(raw)
        h = histories.setdefault((project,experiment),[])
        if (not isinstance(record,dict) or set(record)!={'schema','project','experiment','revision','title','plan','manifest_sha256','previous_sha256'}
                or type(record['schema']) is not int or record['schema']!=1
                or type(record['revision']) is not int or type(revision) is not int
                or revision!=len(h)+1 or record['revision']!=revision
                or record['project']!=project or record['experiment']!=experiment
                or record['previous_sha256']!=(h[-1]['sha256'] if h else None)
                or canonical(record)!=raw):
            raise ValueError('invalid experiment revision chain')
        _title(record['title'])
        manifest = atlas_job_manifest(record['plan'],[])['manifest']
        if record['manifest_sha256']!=manifest['sha256']:
            raise ValueError('experiment manifest mismatch')
        h.append(dict(record,sha256=digest))
        if len(h)>MAX_HISTORY or len(histories)>MAX_EXPERIMENTS or len({p for p,_ in histories})>MAX_PROJECTS:
            raise ValueError('project capacity exceeded')
    return histories


def _metadata(record):
    return {k:v for k,v in record.items() if k!='plan'}


class ProjectRegistry:
    def __init__(self,store):
        self.store = store
        with closing(store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS studio_experiments (project TEXT NOT NULL,experiment TEXT NOT NULL,revision INTEGER NOT NULL,payload TEXT NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(project,experiment,revision))')
            verify_projects(db)

    def save(self,project,experiment,title,plan,expected_head):
        _name(project)
        _name(experiment)
        _title(title)
        if expected_head is not None:
            _digest(expected_head)
        plan = json.loads(canonical(plan))
        manifest = atlas_job_manifest(plan,[])['manifest']
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            histories = verify_projects(db)
            key = (project,experiment)
            h = histories.get(key,[])
            head = h[-1]['sha256'] if h else None
            if expected_head!=head:
                raise ValueError('experiment revision conflict')
            if h and h[-1]['title']==title and h[-1]['manifest_sha256']==manifest['sha256']:
                raise ValueError('unchanged experiment revision')
            if (len(h)>=MAX_HISTORY or sum(map(len,histories.values()))>=MAX_REVISIONS
                    or (key not in histories and len(histories)>=MAX_EXPERIMENTS)
                    or (project not in {p for p,_ in histories} and len({p for p,_ in histories})>=MAX_PROJECTS)):
                raise ValueError('project capacity exceeded')
            body = {'schema':1,'project':project,'experiment':experiment,'revision':len(h)+1,
                    'title':title,'plan':plan,'manifest_sha256':manifest['sha256'],
                    'previous_sha256':head}
            raw,digest = _encode(body)
            db.execute('INSERT INTO studio_experiments VALUES (?,?,?,?,?)',
                       (project,experiment,body['revision'],raw,digest))
        return _metadata(dict(body,sha256=digest))

    def list(self):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            histories = verify_projects(db)
            return [{'project':p,'experiment':e,'revision_count':len(h),'head':_metadata(h[-1])}
                    for (p,e),h in histories.items()]

    def history(self,project,experiment):
        _name(project)
        _name(experiment)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            h = verify_projects(db).get((project,experiment))
            if not h:
                raise ValueError('experiment not found')
            return [_metadata(r) for r in h]

    def load(self,project,experiment,revision):
        _name(project)
        _name(experiment)
        if type(revision) is not int or not 1<=revision<=MAX_HISTORY:
            raise ValueError('invalid experiment revision')
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            h = verify_projects(db).get((project,experiment),[])
            if revision>len(h):
                raise ValueError('experiment revision not found')
            return dict(h[revision-1],integrity_verified=True,authenticity_verified=False,
                        execution_performed=False)
