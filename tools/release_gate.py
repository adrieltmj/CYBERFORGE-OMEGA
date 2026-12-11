"""Verify a local native validation report against the actual release artifact."""
import argparse
import hashlib
import json
from pathlib import Path
import re

REQUIRED = {'rust_tests', 'rust_build', 'native_cli', 'native_bridge',
            'python_tests', 'validator_tests'}


def verify(report, binary, commit):
    if not isinstance(report, dict) or report.get('schema') != 1:
        raise ValueError('invalid report schema')
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('expected full Git commit SHA')
    source = {'commit': commit, 'tracked_dirty': False}
    if report.get('source_before') != source or report.get('source_after') != source:
        raise ValueError('source revision missing, changed or dirty')
    if (report.get('scope') != 'local_native_and_python' or
            report.get('passed') is not True or report.get('full_local_gate_passed') is not True):
        raise ValueError('full native validation did not pass')
    steps = report.get('steps')
    if not isinstance(steps, list) or any(not isinstance(s, dict) for s in steps):
        raise ValueError('invalid step evidence')
    names = [s.get('name') for s in steps]
    if (any(not isinstance(n, str) for n in names) or len(set(names)) != len(names) or
            not REQUIRED.issubset(names)):
        raise ValueError('missing or duplicate step evidence')
    if any(s.get('status') != 'passed' or type(s.get('exit_code')) is not int or
           s['exit_code'] != 0 for s in steps):
        raise ValueError('nonpassing step')
    if not all(isinstance(report.get(k), str) and report[k] for k in ('system', 'machine', 'python')):
        raise ValueError('missing platform identity')
    binary = Path(binary)
    expected_name = 'cyberforge-omega.exe' if report['system'] == 'Windows' else 'cyberforge-omega'
    if binary.name != expected_name or not binary.is_file() or binary.is_symlink():
        raise ValueError('missing or incorrectly named artifact')
    h = hashlib.sha256()
    size = 0
    with binary.open('rb') as stream:
        for chunk in iter(lambda: stream.read(65536), b''):
            size += len(chunk)
            h.update(chunk)
    expected = dict(name=binary.name, bytes=size, sha256=h.hexdigest())
    if size == 0 or report.get('artifact') != expected:
        raise ValueError('artifact size or checksum mismatch')
    return dict(passed=True, commit=commit, system=report['system'], machine=report['machine'], artifact=expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('report', type=Path)
    parser.add_argument('binary', type=Path)
    parser.add_argument('--commit', required=True)
    args = parser.parse_args()
    try:
        with args.report.open(encoding='utf-8') as stream:
            raw=stream.read(262145)
            if len(raw)>262144: raise ValueError('validation report too large')
            result = verify(json.loads(raw), args.binary, args.commit)
    except (ValueError, OSError, TypeError) as exc:
        parser.exit(1, 'Release evidence rejected: '+str(exc)+'\n')
    print(json.dumps(result, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
