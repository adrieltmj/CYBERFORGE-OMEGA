"""Bounded private lifecycle journal. No stack traces, paths, tokens or user content."""
import json
import os
import tempfile
import threading
from pathlib import Path

EVENTS=frozenset(('startup_started','startup_ready','startup_degraded','startup_failed',
                  'startup_interrupted','renderer_crashed','renderer_terminated',
                  'renderer_retry','session_failed'))
LIMIT=32
MAX_BYTES=8192
_lock=threading.RLock()

class IncidentJournal:
    def __init__(self,directory):
        self.path=Path(directory)/'android-incidents.json'

    def _read(self):
        try:
            with self.path.open('rb') as f:raw=f.read(MAX_BYTES+1)
        except FileNotFoundError:return []
        if len(raw)>MAX_BYTES:raise ValueError('incident journal exceeds limit')
        data=json.loads(raw)
        if not isinstance(data,list) or len(data)>LIMIT:raise ValueError('invalid incident journal')
        for row in data:
            if (not isinstance(row,dict) or set(row)!={'sequence','event'}
                or type(row['sequence']) is not int or not 1<=row['sequence']<=2**63-1
                or not isinstance(row['event'],str) or row['event'] not in EVENTS):
                raise ValueError('invalid incident event')
        if any(b['sequence']!=a['sequence']+1 for a,b in zip(data,data[1:])):
            raise ValueError('invalid incident sequence')
        return data

    def _write(self,rows):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        fd,name=tempfile.mkstemp(prefix='.incidents-',dir=self.path.parent)
        try:
            with os.fdopen(fd,'w',encoding='utf-8') as f:
                json.dump(rows,f,separators=(',',':'));f.flush();os.fsync(f.fileno())
            os.replace(name,self.path)
        finally:
            if os.path.exists(name):os.unlink(name)

    def _append(self,rows,event):
        seq=rows[-1]['sequence']+1 if rows else 1
        if seq>2**63-1:raise ValueError('incident sequence exhausted')
        rows.append(dict(sequence=seq,event=event))
        return rows[-LIMIT:]

    def record(self,event):
        if not isinstance(event,str) or event not in EVENTS:raise ValueError('unknown incident event')
        with _lock:
            rows=self._read()
            self._write(self._append(rows,event))

    def begin(self):
        with _lock:
            rows=self._read()
            previous=next((r['event'] for r in reversed(rows) if r['event'].startswith('startup_')),None)
            interrupted=previous=='startup_started'
            if interrupted:rows=self._append(rows,'startup_interrupted')
            self._write(self._append(rows,'startup_started'))
            return interrupted

    def summary(self):
        with _lock:
            rows=self._read()
            return dict(schema=1,events=rows,retention=LIMIT,
                        physical_crash_proven=False,automatic_repair_performed=False)

def safe_record(directory,event):
    try:IncidentJournal(directory).record(event);return True
    except (ValueError,OSError,UnicodeError):return False
