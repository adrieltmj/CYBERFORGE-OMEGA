"""Private staging for Android Keystore-encrypted scientific snapshots.
Encryption is performed by the Android platform, not this module.
"""
import os
import stat
from pathlib import Path
from omega_backup import snapshot,verify_database

MAX_PLAINTEXT=16*1024*1024
NAMES=('snapshot.sqlite3','verify.sqlite3')

def _directory(cache_dir):
    p=Path(cache_dir)/'omega-private-backup'
    p.mkdir(mode=0o700,exist_ok=True)
    if p.is_symlink() or not p.is_dir():raise ValueError('invalid private staging directory')
    if os.name!='nt':p.chmod(0o700)
    return p

def cleanup(cache_dir):
    root=_directory(cache_dir)
    for name in NAMES:
        p=root/name
        if p.is_symlink():raise ValueError('unexpected staging link')
        if p.exists():
            if not p.is_file():raise ValueError('unexpected staging entry')
            p.unlink()
    return str(root)

def prepare(data_dir,cache_dir):
    root=Path(cleanup(cache_dir))
    src=Path(data_dir)/'omega.sqlite3'
    if not src.is_file() or src.is_symlink():raise ValueError('scientific database unavailable')
    dest=root/NAMES[0]
    try:
        snapshot(src,dest)
        if not 0<dest.stat().st_size<=MAX_PLAINTEXT:raise ValueError('mobile snapshot exceeds 16 MiB')
        if os.name!='nt':dest.chmod(0o600)
        return str(dest)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise

def verify_staged(cache_dir):
    p=_directory(cache_dir)/NAMES[1]
    if p.is_symlink() or not p.is_file() or not 0<p.stat().st_size<=MAX_PLAINTEXT:
        raise ValueError('invalid verification snapshot')
    return verify_database(p)
