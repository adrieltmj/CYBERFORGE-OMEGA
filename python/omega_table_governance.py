"""Local named dataset version histories; integrity is not authentication."""
import hashlib
import json
import re
from contextlib import closing
from omega_table import _canonical
from omega_table_registry import verify_table_registry, _digest

MAX_DATASETS = 16
MAX_VERSIONS = 64
MAX_HISTORY = 16


def _dataset(name):
    if not isinstance(name,str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,47}',name):
        raise ValueError('invalid dataset name')
    return name


def _metadata(description,classification):
    if (not isinstance(description,str) or len(description)>256
            or any(not c.isprintable() for c in description)
            or classification not in ('public','internal','restricted')):
        raise ValueError('invalid dataset metadata')
    if len(description.encode('utf-8'))>512:
        raise ValueError('metadata byte budget exceeded')


def verify_governance(db,records=None):
    """Verify every bounded history and its references in a single snapshot."""
    exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='athena_versions'").fetchone()
    if not exists:
        return {}
    records = verify_table_registry(db) if records is None else records
    tables = {meta['id']:meta for _,meta in records}
    rows = db.execute('SELECT name,version,table_id,payload,digest FROM athena_versions ORDER BY name,version LIMIT ?',
                      (MAX_VERSIONS+1,)).fetchall()
    if len(rows)>MAX_VERSIONS:
        raise ValueError('dataset version budget exceeded')
    histories = {}
    for name,version,table_id,raw,digest in rows:
        _dataset(name)
        _digest(table_id)
        _digest(digest)
        if table_id not in tables or not isinstance(raw,str) or len(raw.encode('utf-8'))>4096:
            raise ValueError('invalid dataset version record')
        if hashlib.sha256(raw.encode('utf-8')).hexdigest()!=digest:
            raise ValueError('dataset version checksum mismatch')
        value = json.loads(raw)
        if (not isinstance(value,dict) or set(value)!={'schema','dataset','version','table_id',
                'previous_sha256','description','classification','source_report','operation'}
                or _canonical(value).decode('utf-8')!=raw):
            raise ValueError('invalid canonical version record')
        h = histories.setdefault(name,[])
        previous = h[-1]['sha256'] if h else None
        if (type(value['schema']) is not int or value['schema']!=1
                or type(version) is not int or type(value['version']) is not int
                or version!=len(h)+1 or value['version']!=version
                or value['dataset']!=name or value['table_id']!=table_id
                or value['previous_sha256']!=previous
                or value['source_report']!=tables[table_id]['source_report']
                or value['operation']!=tables[table_id]['operation']):
            raise ValueError('dataset version chain mismatch')
        _metadata(value['description'],value['classification'])
        h.append(dict(value,sha256=digest))
        if len(h)>MAX_HISTORY or len(histories)>MAX_DATASETS:
            raise ValueError('dataset history budget exceeded')
    return histories


class DatasetGovernance:
    def __init__(self,store):
        self.store = store
        with closing(store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS athena_versions (name TEXT NOT NULL, version INTEGER NOT NULL, table_id TEXT NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(name,version))')
            db.execute('CREATE INDEX IF NOT EXISTS athena_version_table ON athena_versions(table_id)')
            verify_governance(db)

    def publish(self,name,table_id,expected_head,description='',classification='internal'):
        _dataset(name)
        _digest(table_id)
        if expected_head is not None:
            _digest(expected_head)
        _metadata(description,classification)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            records = verify_table_registry(db)
            histories = verify_governance(db,records)
            h = histories.get(name,[])
            head = h[-1]['sha256'] if h else None
            if expected_head!=head:
                raise ValueError('dataset head conflict')
            tables = {meta['id']:meta for _,meta in records}
            if table_id not in tables:
                raise ValueError('registered table not found')
            if (len(h)>=MAX_HISTORY or sum(map(len,histories.values()))>=MAX_VERSIONS
                    or (name not in histories and len(histories)>=MAX_DATASETS)):
                raise ValueError('dataset version budget exceeded')
            if h and all(h[-1][k]==v for k,v in (('table_id',table_id),
                        ('description',description),('classification',classification))):
                raise ValueError('unchanged dataset version')
            meta = tables[table_id]
            value = {'schema':1,'dataset':name,'version':len(h)+1,'table_id':table_id,
                     'previous_sha256':head,'description':description,'classification':classification,
                     'source_report':meta['source_report'],'operation':meta['operation']}
            raw = _canonical(value)
            digest = hashlib.sha256(raw).hexdigest()
            db.execute('INSERT INTO athena_versions VALUES (?,?,?,?,?)',
                       (name,value['version'],table_id,raw.decode('utf-8'),digest))
        return dict(value,sha256=digest)

    def list(self):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            histories = verify_governance(db)
            return [{'name':name,'version_count':len(h),'head':h[-1]}
                    for name,h in histories.items()]

    def history(self,name):
        _dataset(name)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            h = verify_governance(db).get(name)
            if not h:
                raise ValueError('dataset not found')
            return {'name':name,'versions':h,'integrity_verified':True,
                    'authenticity_verified':False,'classification_enforced':False,
                    'transformation_verified':False}
