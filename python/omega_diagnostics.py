"""Explicit local diagnostic checks, not a release or hardware certification."""
import shutil
import sqlite3
from pathlib import Path
from omega_backup import verify_database
from omega_catalog import catalog
from omega_cpu_policy import check_admission,AdmissionPaused

def diagnostics(store,studio,tune):
    checks=[]
    def record(name,status,detail):
        checks.append(dict(name=name,status=status,detail=detail))
    try:
        c=catalog()
        record('operation_catalogue','pass',dict(operations=c['operation_count']))
    except (ValueError,TypeError,KeyError,RuntimeError):
        record('operation_catalogue','fail','catalogue inconsistent')
    try:
        audit=verify_database(store.path)
        record('storage_integrity','pass',audit)
    except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,sqlite3.Error):
        record('storage_integrity','fail','storage audit rejected')
    studio=Path(studio)
    missing=[name for name in ('index.html','workbench.html','atelier.html','earth.b64')
             if not (studio/name).is_file() or (studio/name).is_symlink()]
    record('studio_assets','fail' if missing else 'pass',dict(missing_or_linked=missing))
    try:
        free=shutil.disk_usage(Path(store.path).resolve().parent).free
        record('disk_headroom','pass' if free>=64*1024**2 else 'warning',dict(free_bytes=free,advisory_minimum_bytes=64*1024**2))
    except OSError:
        record('disk_headroom','unknown','measurement unavailable')
    try:
        check_admission(tune)
        record('current_admission','pass','new work permitted by current policy')
    except AdmissionPaused:
        record('current_admission','warning','new work paused by current policy')
    record('native_and_browser_validation','not_run','requires explicit final validation')
    return dict(schema=1,checks=checks,local_checks_passed=all(c['status']=='pass' for c in checks if c['status']!='not_run'),
                release_validated=False,automatic_repair=False)
