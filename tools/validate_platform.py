"""Explicit local release checks; no automatic downloads or deployments."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def run_step(name, args, timeout, root):
    start = time.monotonic()
    try:
        result = subprocess.run(args, cwd=root, timeout=timeout, check=False, stdout=sys.stderr, stderr=sys.stderr)
        status = 'passed' if result.returncode == 0 else 'failed'
        code = result.returncode
    except subprocess.TimeoutExpired:
        status, code = 'timeout', None
    except OSError:
        status, code = 'unavailable', None
    return dict(name=name, status=status, exit_code=code,
                seconds=round(time.monotonic()-start, 3))


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(65536), b''):
            h.update(chunk)
    return dict(name=path.name, bytes=path.stat().st_size, sha256=h.hexdigest())


def source_revision(root):
    """Identify tracked source; unavailable Git evidence is not a release pass."""
    try:
        def git(*args):
            return subprocess.run(['git',*args],cwd=root,check=True,
                                  capture_output=True,text=True,encoding='utf-8',
                                  timeout=10).stdout.strip()
        revision=git('rev-parse','HEAD')
        dirty=bool(git('status','--porcelain','--untracked-files=no'))
        return dict(commit=revision, tracked_dirty=dirty)
    except (OSError,subprocess.SubprocessError,UnicodeError):
        return dict(commit=None,tracked_dirty=None)


def validate(root=ROOT, python_only=False):
    root = Path(root).resolve()
    source_before = source_revision(root)
    rows = []
    cargo = shutil.which('cargo')
    artifact = None
    if not python_only:
        if cargo:
            lock_flag = ['--locked'] if (root/'Cargo.lock').is_file() else []
            target = ['--target-dir',str(root/'target')]
            # The default workspace has no external dependencies.
            rows.append(run_step('rust_tests',[cargo,'test','--offline',*lock_flag,*target,'--workspace','--all-targets'],900,root))
            rows.append(run_step('rust_build',[cargo,'build','--offline','--locked',*target,'--workspace','--release'],900,root))
        else:
            rows.extend(dict(name=n,status='unavailable',exit_code=None,seconds=0)
                        for n in ('rust_tests','rust_build'))
        if rows[-1]['status'] == 'passed':
            binary = root/'target'/'release'/('cyberforge-omega.exe' if os.name=='nt' else 'cyberforge-omega')
            rows.append(run_step('native_cli',[str(binary),'stats','1','2','3'],15,root))
            if rows[-1]['status'] == 'passed':
                rows.append(run_step('native_bridge',[sys.executable,'-c',
                    'from omega_bridge import summarize, matmul; '
                    'r=summarize([1,2,3]); '
                    'raise SystemExit(0 if r["count"]==3 and r["mean"]==2 and '
                    'matmul([[2]],[[3]])==[[6.0]] else 1)'],30,root/'python'))
                try:
                    artifact=digest(binary)
                except OSError:
                    rows.append(dict(name='artifact_hash',status='failed',exit_code=None,seconds=0))
        else:
            rows.append(dict(name='native_cli',status='skipped',exit_code=None,seconds=0))
    rows.append(run_step('python_tests',[sys.executable,'-m','unittest','discover','-s','python','-p','test_*.py','-v'],900,root))
    rows.append(run_step('validator_tests',[sys.executable,'-m','unittest','discover','-s','tools','-p','test_validate_platform.py','-v'],60,root))
    source_after = source_revision(root)
    source_unchanged=(source_before==source_after and isinstance(source_before.get('commit'),str) and len(source_before['commit'])==40 and source_before.get('tracked_dirty') is False)
    passed = all(row['status']=='passed' for row in rows)
    return dict(schema=1, source_before=source_before, source_after=source_after, scope='python_only' if python_only else 'local_native_and_python',
                system=platform.system(), machine=platform.machine(), python=platform.python_version(),
                steps=rows, artifact=artifact, passed=passed,
                full_local_gate_passed=passed and not python_only and artifact is not None and source_unchanged)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--python-only',action='store_true')
    parser.add_argument('--report',type=Path)
    args=parser.parse_args()
    report=validate(python_only=args.python_only)
    output=json.dumps(report,indent=2,allow_nan=False)
    if args.report:
        with args.report.open('x',encoding='utf-8') as stream:
            stream.write(output+'\n')
    print(output)
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
