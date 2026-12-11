"""Persistent, content-addressed ATHENA tables in the local SQLite store."""
import hashlib
import json
import re
from contextlib import closing
from omega_table import restore_table, _canonical, _name, MAX_TABLE_BYTES

LIMIT = 32
MAX_RECORD_BYTES = MAX_TABLE_BYTES+1024


def _digest(value):
    if not isinstance(value,str) or not re.fullmatch('[0-9a-f]{64}',value):
        raise ValueError('invalid table fingerprint')
    return value


def _operation(value):
    if not isinstance(value,str) or not 1<=len(value)<=64:
        raise ValueError('invalid operation ID')
    return value


def _read(row):
    key,raw,digest = row
    _digest(key)
    if (not isinstance(raw,str) or len(raw.encode('utf-8'))>MAX_RECORD_BYTES
            or hashlib.sha256(raw.encode('utf-8')).hexdigest()!=digest):
        raise ValueError('table storage checksum mismatch')
    record = json.loads(raw)
    if not isinstance(record,dict) or set(record)!={'table','source_report','operation'}:
        raise ValueError('invalid table storage record')
    if _canonical(record).decode('utf-8')!=raw:
        raise ValueError('noncanonical table storage record')
    body = restore_table(record['table'])
    if record['table']['sha256']!=key:
        raise ValueError('table storage fingerprint mismatch')
    _digest(record['source_report'])
    _operation(record['operation'])
    metadata = {'id':key,'source_report':record['source_report'],'operation':record['operation'],
                'row_count':len(body['rows']),'column_count':len(body['columns']),
                'columns':[c['name'] for c in body['columns']]}
    return record['table'],metadata


def verify_table_registry(db):
    """Validate stored payloads and derived column index in one DB snapshot.

    Older databases with neither table are accepted as empty registries.
    A partially present registry or an inconsistent index is rejected.
    """
    present = {r[0] for r in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('athena_tables','athena_columns')")}
    if not present:
        return []
    if present!={'athena_tables','athena_columns'}:
        raise ValueError('incomplete ATHENA storage schema')
    rows = db.execute('SELECT id,payload,digest FROM athena_tables ORDER BY id LIMIT ?', (LIMIT+1,)).fetchall()
    if len(rows)>LIMIT:
        raise ValueError('table registry retention exceeded')
    records = [_read(row) for row in rows]
    expected = {(meta['id'],name) for _,meta in records for name in meta['columns']}
    actual = db.execute('SELECT table_id,column_name FROM athena_columns LIMIT ?', (LIMIT*16+1,)).fetchall()
    if len(actual)!=len(expected) or set(actual)!=expected:
        raise ValueError('table column index mismatch')
    return records


class TableRegistry:
    def __init__(self,store):
        self.store = store
        with closing(store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS athena_tables (id TEXT PRIMARY KEY, payload TEXT NOT NULL, digest TEXT NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS athena_columns (table_id TEXT NOT NULL, column_name TEXT NOT NULL, PRIMARY KEY(table_id,column_name))')
            db.execute('CREATE INDEX IF NOT EXISTS athena_column_lookup ON athena_columns(column_name,table_id)')

    def pin(self,report_sha256,operation_id):
        _digest(report_sha256)
        _operation(operation_id)
        table = None
        # ReportStore.history verifies the stored report and its own digest.
        for envelope in self.store.history('plan'):
            if envelope['sha256']!=report_sha256:
                continue
            for result in envelope['report']['results']:
                if result['id']==operation_id and result['status']=='ok':
                    table = result['result'].get('table')
                    break
            break
        body = restore_table(table)
        key = table['sha256']
        record = {'table':table,'source_report':report_sha256,'operation':operation_id}
        raw = _canonical(record)
        if len(raw)>MAX_RECORD_BYTES:
            raise ValueError('table storage record budget exceeded')
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            records = verify_table_registry(db)
            for existing,meta in records:
                if meta['id']==key:
                    if _canonical(existing)!=_canonical(table):
                        raise ValueError('table registry conflict')
                    # First verified source is retained for identical content.
                    return dict(meta,already_registered=True)
            if len(records)>=LIMIT:
                raise ValueError('table registry full')
            db.execute('INSERT INTO athena_tables VALUES (?,?,?)',
                       (key,raw.decode('utf-8'),hashlib.sha256(raw).hexdigest()))
            db.executemany('INSERT INTO athena_columns VALUES (?,?)',
                           [(key,c['name']) for c in body['columns']])
            _,meta = _read((key,raw.decode('utf-8'),hashlib.sha256(raw).hexdigest()))
        return dict(meta,already_registered=False)

    def list(self):
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            return [meta for _,meta in verify_table_registry(db)]

    def load(self,id):
        _digest(id)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            for table,meta in verify_table_registry(db):
                if meta['id']==id:
                    return {'table':table,'metadata':meta}
        raise ValueError('registered table not found')

    def search(self,column):
        _name(column)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN')
            records = verify_table_registry(db)
            ids = {r[0] for r in db.execute(
                'SELECT table_id FROM athena_columns WHERE column_name=?',(column,))}
            return [meta for _,meta in records if meta['id'] in ids]

    def remove(self,id):
        _digest(id)
        with closing(self.store.connect()) as db,db:
            db.execute('BEGIN IMMEDIATE')
            records = verify_table_registry(db)
            from omega_table_governance import verify_governance
            histories = verify_governance(db,records)
            if any(v['table_id']==id for h in histories.values() for v in h):
                raise ValueError('table referenced by dataset history')
            if not db.execute('DELETE FROM athena_tables WHERE id=?',(id,)).rowcount:
                raise ValueError('registered table not found')
            db.execute('DELETE FROM athena_columns WHERE table_id=?',(id,))
        return {'removed':id}
