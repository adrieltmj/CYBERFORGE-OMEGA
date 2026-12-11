"""Local scientific input identity and cooperative preparation budgets."""
import os
import stat

def identity(info):
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('scientific input must be a regular file')
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)

def capture_input(path,stream,expected_path=None):
    """Track pathname and descriptor snapshots separately.

    Windows stat/fstat can report different file IDs and timestamps for the same
    open file. Never equate those representations on Windows; compare each
    against its own initial snapshot, including size and modification time.
    This is a cooperative local integrity check, not an adversarial race guard.
    """
    pathname=identity(path.stat())
    descriptor=identity(os.fstat(stream.fileno()))
    if expected_path is not None and pathname!=expected_path:
        raise ValueError('scientific input changed before processing')
    if pathname[2]!=descriptor[2] or (os.name!='nt' and pathname!=descriptor):
        raise ValueError('scientific input changed during opening')
    if identity(path.stat())!=pathname:
        raise ValueError('scientific input changed during opening')
    return pathname,descriptor

def verify_input(path,stream,expected):
    pathname,descriptor=expected
    if identity(os.fstat(stream.fileno()))!=descriptor or identity(path.stat())!=pathname:
        raise ValueError('scientific input changed during processing')

class PreparationPaused(ValueError):
    def __init__(self,reason):
        super().__init__(reason)
        self.reason=reason

def preparation_guard(clock,started,max_seconds,pressure):
    if clock()-started>=max_seconds:
        raise PreparationPaused('invocation_budget')
    if pressure():
        raise PreparationPaused('resource_pressure')
