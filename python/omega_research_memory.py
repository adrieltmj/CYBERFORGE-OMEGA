"""Local SQLite revision archive for paired scientific measurements."""
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from omega_research import research_compare

MAX_REVISIONS = 128
MAX_BYTES = 16384


def _canonical(value):
    raw = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    if len(raw.encode()) > MAX_BYTES:
        raise ValueError('revision byte budget exceeded')
    return raw


def _id(value):
    if not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', value):
        raise ValueError('invalid experiment id')
    return value


class ResearchMemory:
    def __init__(self, path):
        self.path = path
        with closing(self._connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS research_revisions (experiment TEXT NOT NULL, revision INTEGER NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL, PRIMARY KEY(experiment, revision))')

    def _connect(self):
        return sqlite3.connect(self.path, timeout=5)

    @staticmethod
    def _verify(row):
        experiment, revision, payload, digest = row
        if len(payload.encode()) > MAX_BYTES or hashlib.sha256(payload.encode()).hexdigest() != digest:
            raise ValueError('revision integrity mismatch')
        body = json.loads(payload)
        if not isinstance(body, dict) or body.get('schema') != 1 or body.get('experiment') != experiment or body.get('revision') != revision or not isinstance(body.get('comparison'), dict):
            raise ValueError('revision metadata mismatch')
        return dict(body, sha256=digest)

    def save(self, experiment, baseline, candidate, lower_is_better=True, tie_tolerance=0):
        experiment = _id(experiment)
        result = research_compare(baseline, candidate, lower_is_better, tie_tolerance)
        with closing(self._connect()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            row = db.execute('SELECT * FROM research_revisions WHERE experiment=? ORDER BY revision DESC LIMIT 1', (experiment,)).fetchone()
            latest = self._verify(row) if row else None
            if latest and latest['comparison']['input_sha256'] == result['input_sha256']:
                return latest
            if db.execute('SELECT COUNT(*) FROM research_revisions').fetchone()[0] >= MAX_REVISIONS:
                raise ValueError('archive full; no automatic deletion')
            revision = latest['revision']+1 if latest else 1
            body = {'schema':1, 'experiment':experiment, 'revision':revision,
                    'inputs':{'baseline':list(map(float,baseline)), 'candidate':list(map(float,candidate)),
                              'lower_is_better':lower_is_better, 'tie_tolerance':float(tie_tolerance)},
                    'comparison':result}
            payload = _canonical(body)
            digest = hashlib.sha256(payload.encode()).hexdigest()
            db.execute('INSERT INTO research_revisions VALUES (?,?,?,?)', (experiment,revision,payload,digest))
            return dict(body,sha256=digest)

    def history(self, experiment):
        experiment = _id(experiment)
        with closing(self._connect()) as db:
            rows = db.execute('SELECT * FROM research_revisions WHERE experiment=? ORDER BY revision', (experiment,)).fetchall()
            if len(rows) > MAX_REVISIONS or any(row[1] != i for i,row in enumerate(rows,1)):
                raise ValueError('revision sequence mismatch')
            return [self._verify(row) for row in rows]
