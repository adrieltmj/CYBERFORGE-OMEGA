"""Bounded CSV import of local numeric scientific observations."""
import csv
import hashlib
import io
import json
import re
import statistics

_NUMBER = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def dataset_import(csv_text, delimiter=','):
    """Parse supplied text, never open a path or fetch a source."""
    if not isinstance(csv_text, str) or delimiter not in (',', ';'):
        raise ValueError('invalid CSV input')
    try:
        raw = csv_text.encode('utf-8')
    except UnicodeError as exc:
        raise ValueError('invalid Unicode') from exc
    if not 1 <= len(raw) <= 12288 or '\x00' in csv_text:
        raise ValueError('invalid CSV byte count or NUL')
    reader = csv.reader(io.StringIO(csv_text, newline=''), delimiter=delimiter, strict=True)
    try:
        headers = [s.strip() for s in next(reader, [])]
        if not 1 <= len(headers) <= 8 or any(not 1 <= len(s) <= 48 or not s.isprintable() for s in headers):
            raise ValueError('invalid column headers')
        if len({s.casefold() for s in headers}) != len(headers):
            raise ValueError('duplicate column headers')
        rows = []
        for record in reader:
            if len(rows) >= 128 or len(record) != len(headers):
                raise ValueError('row count or width exceeded')
            row = []
            for cell in record:
                cell = cell.strip()
                if len(cell) > 64 or not _NUMBER.fullmatch(cell):
                    raise ValueError('missing or invalid numeric cell')
                value = float(cell)
                if not -1e6 <= value <= 1e6:
                    raise ValueError('numeric cell out of range')
                row.append(0.0 if value == 0 else value)
            rows.append(row)
    except csv.Error as exc:
        raise ValueError('malformed CSV') from exc
    if not rows:
        raise ValueError('at least one observation required')
    summaries = []
    for name, values in zip(headers, zip(*rows)):
        summaries.append({'column':name, 'min':min(values), 'max':max(values),
                          'mean':statistics.mean(values), 'population_sd':statistics.pstdev(values)})
    normalized = json.dumps({'columns':headers,'rows':rows}, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False)
    return {'method':'numeric-csv-v1','columns':headers,'rows':rows,'row_count':len(rows),
            'column_count':len(headers),'duplicate_rows':len(rows)-len({tuple(r) for r in rows}),
            'summaries':summaries,'delimiter':delimiter,'source_bytes':len(raw),
            'source_sha256':hashlib.sha256(raw).hexdigest(),
            'dataset_sha256':hashlib.sha256(normalized.encode('utf-8')).hexdigest()}
