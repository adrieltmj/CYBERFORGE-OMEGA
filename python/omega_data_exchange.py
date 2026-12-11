"""Explicit bounded CSV-to-dataset conversion without formula execution."""
import csv
import io
import math
import hashlib
from omega_projects import content_value
from omega_workbench import canonical

def preview_csv(text,delimiter=',',header=False,mode='text'):
    if not isinstance(text,str) or not 1<=len(text.encode())<=48000 or '\0' in text:
        raise ValueError('invalid CSV content')
    if delimiter not in (',',';','\t') or type(header) is not bool or mode not in ('text','numeric'):
        raise ValueError('invalid CSV options')
    try:
        rows=list(csv.reader(io.StringIO(text,newline=''),delimiter=delimiter,strict=True))
    except csv.Error as exc:
        raise ValueError('invalid CSV syntax') from exc
    if not rows or len(rows)>256+int(header): raise ValueError('CSV row limit')
    width=len(rows[0])
    if not 1<=width<=32 or any(len(r)!=width for r in rows):
        raise ValueError('invalid CSV shape')
    if any(len(v)>256 for r in rows for v in r): raise ValueError('CSV cell limit')
    names=rows.pop(0) if header else None
    if names is not None and (any(not n.strip() for n in names) or len(set(names))!=width):
        raise ValueError('empty or duplicate column name')
    if mode=='numeric':
        try: rows=[[float(v) for v in r] for r in rows]
        except (ValueError,OverflowError) as exc: raise ValueError('numeric CSV requires finite numbers') from exc
        if any(not math.isfinite(v) for r in rows for v in r): raise ValueError('nonfinite CSV value')
    raw=content_value('dataset',rows)
    out=dict(rows=rows,columns=names,row_count=len(rows),column_count=width,
             mode=mode,source_sha256=hashlib.sha256(text.encode()).hexdigest(),
             dataset_sha256=hashlib.sha256(raw.encode()).hexdigest(),imported=False,
             formula_execution=False)
    canonical(out)
    return out
