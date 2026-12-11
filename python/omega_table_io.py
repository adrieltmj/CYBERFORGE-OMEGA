"""Typed CSV and integrity-checked JSON interchange, without external I/O."""
import csv
import hashlib
import io
import json
import re
from omega_table import _canonical, _columns, table_create, restore_table, MAX_ROWS

MAX_SOURCE_BYTES = 32768
NULL = r'\N'
INTEGER = re.compile(r'[+-]?[0-9]+')
FLOAT = re.compile(r'[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?')


def _bytes(text):
    if not isinstance(text,str):
        raise ValueError('expected supplied text')
    try:
        raw = text.encode('utf-8')
    except UnicodeError as exc:
        raise ValueError('invalid Unicode source') from exc
    if not 1<=len(raw)<=MAX_SOURCE_BYTES or '\x00' in text:
        raise ValueError('invalid interchange source byte count or NUL')
    return raw


def _settings(format,delimiter):
    if format not in ('csv','json') or delimiter not in (',',';'):
        raise ValueError('unsupported interchange settings')


def _unique_object(pairs):
    result = {}
    for k,v in pairs:
        if k in result:
            raise ValueError('duplicate JSON object key')
        result[k] = v
    return result


def _reject_constant(value):
    raise ValueError('nonfinite JSON constant')


def _formula_like(text):
    return text.lstrip().startswith(('=','+','-','@'))


def _escape_text(text):
    return '\\'+text if text.startswith('\\') or _formula_like(text) else text


def _decode_cell(text,col):
    if text==NULL:
        return None
    kind = col['type']
    if kind=='text':
        if text.startswith('\\') and (text[1:].startswith('\\') or _formula_like(text[1:])):
            return text[1:]
        return text
    if kind=='boolean':
        if text not in ('true','false'):
            raise ValueError('invalid typed CSV boolean')
        return text=='true'
    if len(text)>64:
        raise ValueError('numeric CSV field too long')
    if kind=='integer' and INTEGER.fullmatch(text):
        return int(text)
    if kind=='float' and FLOAT.fullmatch(text):
        return float(text)
    raise ValueError('invalid typed CSV numeric field')


def _encode_cell(value,col):
    if value is None:
        return NULL
    if col['type']=='text':
        return _escape_text(value)
    if col['type']=='boolean':
        return 'true' if value else 'false'
    return repr(value)


def typed_table_import(text, format, columns=None, delimiter=','):
    r"""Import explicit typed CSV, or a verified version-1 table JSON envelope.

    CSV uses literal \N for null, empty string for empty text, and reversible
    backslash escaping for text starting with backslash or spreadsheet-formula
    prefixes. CSV header names must exactly match the supplied schema.
    JSON must contain the original table digest; duplicate keys are rejected.
    """
    _settings(format,delimiter)
    raw = _bytes(text)
    if format=='json':
        if columns is not None:
            raise ValueError('JSON carries its own column schema')
        try:
            table = json.loads(text,object_pairs_hook=_unique_object,
                               parse_constant=_reject_constant)
        except (ValueError,RecursionError) as exc:
            raise ValueError('invalid typed JSON envelope') from exc
        body = restore_table(table)
        result = table_create(body['columns'],body['rows'])
    else:
        schema = _columns(columns)
        reader = csv.reader(io.StringIO(text,newline=''),delimiter=delimiter,strict=True)
        rows = []
        try:
            if next(reader,[])!=[col['name'] for col in schema]:
                raise ValueError('CSV header differs from schema')
            for record in reader:
                if len(rows)>=MAX_ROWS or len(record)!=len(schema):
                    raise ValueError('CSV row count or width exceeded')
                rows.append([_decode_cell(value,col) for value,col in zip(record,schema)])
        except csv.Error as exc:
            raise ValueError('malformed typed CSV') from exc
        result = table_create(schema,rows)
    result.update(source_format=format,source_bytes=len(raw),
                  source_sha256=hashlib.sha256(raw).hexdigest(),
                  embedded_digest_verified=format=='json')
    return result


def typed_table_export(table, format='json', delimiter=','):
    """Export verified data as machine-oriented CSV or canonical JSON text.

    Formula-like text values receive a reversible prefix; formula-like
    headers are rejected for CSV. This is not a guarantee of safe behavior
    in every spreadsheet application. CSV requires the schema on reimport.
    """
    _settings(format,delimiter)
    body = restore_table(table)
    if format=='json':
        text = _canonical(table).decode('utf-8')
    else:
        columns = body['columns']
        headers = [col['name'] for col in columns]
        if any(_formula_like(name) for name in headers):
            raise ValueError('formula-like CSV header not supported')
        stream = io.StringIO(newline='')
        writer = csv.writer(stream,delimiter=delimiter,lineterminator='\r\n')
        writer.writerow(headers)
        for row in body['rows']:
            writer.writerow([_encode_cell(value,col) for value,col in zip(row,columns)])
        text = stream.getvalue()
    raw = _bytes(text)
    return {'format':format,'text':text,'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
            'table_sha256':table['sha256'],'columns':body['columns'],
            'csv_schema_required':format=='csv','spreadsheet_safety_certified':False}
