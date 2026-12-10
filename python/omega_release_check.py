"""Read-only version consistency check for a scientific source candidate."""
import argparse
import ast
import json
import re
import tomllib
from pathlib import Path

LIMIT = 256 * 1024
FIELDS = ('studio', 'rust', 'native', 'report_schema')


def _read(root, name):
    with (root / name).open('rb') as stream:
        raw = stream.read(LIMIT + 1)
    if len(raw) > LIMIT:
        raise ValueError('version source too large: ' + name)
    return raw.decode('utf-8')


def _version(value):
    if not isinstance(value, str) or not re.fullmatch(r'(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})', value):
        raise ValueError('invalid version')
    return value


def _constant(root, path, name):
    tree = ast.parse(_read(root, path))
    matches = [n.value for n in tree.body if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == name for t in n.targets)]
    if len(matches) != 1 or not isinstance(matches[0], ast.Constant):
        raise ValueError('missing or ambiguous literal: ' + name)
    return _version(matches[0].value)


def _package(root, path):
    return _version(tomllib.loads(_read(root, path))['package']['version'])


def check_release(root):
    root = Path(root)
    declared = json.loads(_read(root, 'docs/SCIENCE_RELEASE.json'))
    if not isinstance(declared, dict) or set(declared) != {'status', 'versions'} or declared['status'] != 'candidate':
        raise ValueError('invalid candidate declaration')
    versions = declared['versions']
    if not isinstance(versions, dict) or set(versions) != set(FIELDS):
        raise ValueError('invalid version fields')
    expected = {key: _version(versions[key]) for key in FIELDS}
    observed = {'studio': _constant(root, 'python/omega_control.py', 'RELEASE'),
                'rust': _package(root, 'Cargo.toml'),
                'native': _package(root, 'bindings/python/Cargo.toml'),
                'report_schema': _constant(root, 'python/omega_workbench.py', 'VERSION')}
    mismatches = [key for key in FIELDS if expected[key] != observed[key]]
    return {'status': 'candidate', 'expected': expected, 'observed': observed,
            'mismatches': mismatches, 'versions_match': not mismatches,
            'distribution_verified': False, 'scope': 'static_version_metadata_only'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    try:
        report = check_release(args.root)
    except (OSError, ValueError, TypeError, KeyError, SyntaxError) as exc:
        parser.exit(1, 'OMEGA release metadata: ' + str(exc) + '\n')
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['versions_match'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
