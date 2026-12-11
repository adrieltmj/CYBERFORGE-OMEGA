"""Local scientific input identity and cooperative preparation budgets."""
import os
import stat

def identity(info):
    if not stat.S_ISREG(info.st_mode):
        raise ValueError('scientific input must be a regular file')
    return (info.st_dev,info.st_ino,info.st_size,info.st_mtime_ns,info.st_ctime_ns)

def verify_input(path,stream,expected):
    if identity(os.fstat(stream.fileno()))!=expected or identity(path.stat())!=expected:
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
