"""Explicit, bounded numeric result transfers between registered operations."""
import math

KINDS = ('scalar', 'vector', 'matrix')


def validate_reference(value, seen):
    keys = set(value)
    if (keys not in ({'$ref', 'field'}, {'$ref', 'field', 'kind'})
            or not isinstance(value['$ref'], str) or value['$ref'] not in seen
            or not isinstance(value['field'], str) or not 1 <= len(value['field']) <= 64
            or value.get('kind', 'scalar') not in KINDS):
        raise ValueError('invalid earlier result reference')


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


def _row(value, limit):
    if not isinstance(value, list) or not 1 <= len(value) <= limit or any(
            not _finite(x) or abs(x) > 1e6 for x in value):
        raise ValueError('invalid transferred numeric vector')
    return list(value)


def resolve_reference(reference, prior):
    """Copy a successful earlier result of the declared shape; no coercion."""
    value = prior.get(reference['$ref'], {}).get(reference['field'])
    kind = reference.get('kind', 'scalar')
    if kind == 'scalar' and _finite(value):
        return value
    if kind == 'vector':
        return _row(value, 128)
    if kind == 'matrix':
        if not isinstance(value, list) or not 1 <= len(value) <= 16:
            raise ValueError('invalid transferred matrix')
        rows = [_row(row, 16) for row in value]
        if any(len(row) != len(rows[0]) for row in rows):
            raise ValueError('ragged transferred matrix')
        return rows
    raise ValueError('unavailable numeric reference')
