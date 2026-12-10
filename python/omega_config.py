"""Explicit, bounded configuration of the local scientific Studio."""
import json
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

from omega_resources import MAX_CREDITS, validate_budget

CONFIG_LIMIT = 8192
PROFILES = MappingProxyType({'mobile': 32, 'balanced': 64, 'standard': MAX_CREDITS})
FIELDS = frozenset({'profile', 'port', 'next_port', 'db', 'plan_budget'})


@dataclass(frozen=True)
class StudioConfig:
    profile: str
    port: int
    next_port: bool
    db: str
    plan_budget: int


def _unique_object(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('duplicate configuration field')
        value[key] = item
    return value


def _invalid_constant(value):
    raise ValueError('invalid JSON constant')


def read_config(path):
    with Path(path).open('rb') as stream:
        raw = stream.read(CONFIG_LIMIT + 1)
    if len(raw) > CONFIG_LIMIT:
        raise ValueError('configuration size limit exceeded')
    try:
        value = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_object,
                           parse_constant=_invalid_constant)
    except RecursionError as exc:
        raise ValueError('configuration depth limit exceeded') from exc
    _validate(value)
    return value


def _validate(values):
    if not isinstance(values, dict) or set(values) - FIELDS:
        raise ValueError('unknown or invalid configuration fields')
    if 'profile' in values and (not isinstance(values['profile'], str)
                                or values['profile'] not in PROFILES):
        raise ValueError('invalid scientific profile')
    if 'port' in values and (type(values['port']) is not int
                             or not 0 <= values['port'] <= 65535):
        raise ValueError('invalid port')
    if 'next_port' in values and type(values['next_port']) is not bool:
        raise ValueError('invalid port retry option')
    if 'db' in values:
        db = values['db']
        if not isinstance(db, str) or not db.strip() or len(db) > 4096 or '\0' in db:
            raise ValueError('invalid database path')
    if 'plan_budget' in values:
        validate_budget(values['plan_budget'])


def resolve_config(file_values=None, cli_values=None):
    """Explicit CLI fields override file fields, then profile defaults."""
    file_values = {} if file_values is None else file_values
    cli_values = {} if cli_values is None else cli_values
    _validate(file_values)
    _validate(cli_values)
    combined = {**file_values, **cli_values}
    profile = combined.get('profile', 'standard')
    return StudioConfig(profile=profile, port=combined.get('port', 8765),
                        next_port=combined.get('next_port', False),
                        db=combined.get('db', 'omega-studio.sqlite3'),
                        plan_budget=combined.get('plan_budget', PROFILES[profile]))
