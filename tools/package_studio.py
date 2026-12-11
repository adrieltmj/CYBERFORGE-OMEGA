"""Build a portable OMEGA archive from a compiled, matching source revision."""
import argparse
import hashlib
import json
import re
import shutil
import zipfile
from pathlib import Path
from verify_studio_archive import verify_archive

ROOT=Path(__file__).resolve().parents[1]
TARGETS=('windows-amd64','windows-arm64','linux-x86_64','linux-aarch64','macos-x86_64','macos-arm64','android-arm64')


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(65536),b''): h.update(chunk)
    return h.hexdigest()


def package(binary,target,commit,output,root=ROOT):
    root=Path(root); binary=Path(binary); output=Path(output)
    if target not in TARGETS or not re.fullmatch('[0-9a-f]{40}',commit):
        raise ValueError('invalid target or commit')
    if not binary.is_file() or binary.stat().st_size==0:
        raise ValueError('missing compiled binary')
    name='cyberforge-omega.exe' if target.startswith('windows-') else 'cyberforge-omega'
    payload={'target/release/'+name:binary}
    for p in sorted((root/'python').glob('*.py')):
        if not p.name.startswith('test_'):
            payload['python/'+p.name]=p
    for rel in ('studio/index.html','studio/workbench.html','studio/atelier.html','studio/earth.b64',
                'LICENSE','README.md','launch.py','start-omega.cmd','start-omega.sh','docs/PORTABLE_STUDIO.md'):
        payload[rel]=root/rel
    for rel,p in payload.items():
        if not p.is_file() or p.is_symlink(): raise ValueError('missing or linked payload: '+rel)
    if 'python/omega_control.py' not in payload: raise ValueError('server missing')
    version_match=re.search(r"^PRODUCT_VERSION = '([^']+)'$",payload['python/omega_version.py'].read_text(encoding='utf-8'),re.M)
    cargo_match=re.search(r'^version = "([^"]+)"
        rel:dict(bytes=p.stat().st_size,sha256=sha(p)) for rel,p in payload.items()})
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for rel,p in payload.items():
            info=zipfile.ZipInfo(rel,date_time=(2020,1,1,0,0,0))
            info.create_system=3
            info.external_attr=((0o100755 if rel.startswith('target/') or rel.endswith('.sh') else 0o100644)<<16)
            info.compress_type=zipfile.ZIP_DEFLATED
            with p.open('rb') as src,z.open(info,'w') as dst: shutil.copyfileobj(src,dst)
        z.writestr('manifest.json',json.dumps(manifest,sort_keys=True,indent=2)+'\n')
    verify_archive(output)
    with output.with_suffix(output.suffix+'.sha256').open('x',encoding='ascii') as f:
        f.write(sha(output)+'  '+output.name+'\n')
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary',type=Path,required=True)
    p.add_argument('--target',choices=TARGETS,required=True)
    p.add_argument('--commit',required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    package(a.binary,a.target,a.commit,a.output)
    print(a.output)


if __name__=='__main__': main()
,(root/'Cargo.toml').read_text(encoding='utf-8'),re.M)
    if not version_match or not cargo_match or version_match.group(1)!=cargo_match.group(1):
        raise ValueError('product and Rust version mismatch')
    manifest=dict(schema=1,version=version_match.group(1),target=target,commit=commit,files={
        rel:dict(bytes=p.stat().st_size,sha256=sha(p)) for rel,p in payload.items()})
    output.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(output,'x',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for rel,p in payload.items():
            info=zipfile.ZipInfo(rel,date_time=(2020,1,1,0,0,0))
            info.create_system=3
            info.external_attr=((0o100755 if rel.startswith('target/') or rel.endswith('.sh') else 0o100644)<<16)
            info.compress_type=zipfile.ZIP_DEFLATED
            with p.open('rb') as src,z.open(info,'w') as dst: shutil.copyfileobj(src,dst)
        z.writestr('manifest.json',json.dumps(manifest,sort_keys=True,indent=2)+'\n')
    verify_archive(output)
    with output.with_suffix(output.suffix+'.sha256').open('x',encoding='ascii') as f:
        f.write(sha(output)+'  '+output.name+'\n')
    return manifest


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--binary',type=Path,required=True)
    p.add_argument('--target',choices=TARGETS,required=True)
    p.add_argument('--commit',required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    package(a.binary,a.target,a.commit,a.output)
    print(a.output)


if __name__=='__main__': main()
