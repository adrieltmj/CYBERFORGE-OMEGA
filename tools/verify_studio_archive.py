"""Read-only bounded validation of a portable ZIP before extraction."""
import hashlib
import json
import re
import stat
import zipfile
from pathlib import PurePosixPath

MAX_TOTAL=128*1024**2
MAX_MEMBER=64*1024**2
MAX_MANIFEST=262144

def verify_archive(path):
    with zipfile.ZipFile(path) as z:
        members=z.infolist()
        if not 2<=len(members)<=257 or sum(i.file_size for i in members)>MAX_TOTAL:
            raise ValueError('archive capacity exceeded')
        names=set();folded=set()
        for i in members:
            name=i.filename;p=PurePosixPath(name)
            if (not name or name!=p.as_posix() or p.is_absolute() or '..' in p.parts or
                any(not re.fullmatch(r'[A-Za-z0-9_.-]+',part) or part.endswith('.') or part.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*[f'COM{n}' for n in range(1,10)],*[f'LPT{n}' for n in range(1,10)]} for part in p.parts) or
                name.casefold() in folded or i.is_dir() or i.flag_bits&1 or
                stat.S_IFMT(i.external_attr>>16) not in (0,stat.S_IFREG) or i.file_size>MAX_MEMBER):
                raise ValueError('invalid archive member')
            names.add(name);folded.add(name.casefold())
        if 'manifest.json' not in names or z.getinfo('manifest.json').file_size>MAX_MANIFEST:
            raise ValueError('invalid archive manifest')
        manifest=json.loads(z.read('manifest.json'))
        if not isinstance(manifest,dict) or manifest.get('schema')!=1 or not re.fullmatch('[0-9a-f]{40}',str(manifest.get('commit',''))):
            raise ValueError('invalid archive manifest')
        targets={'windows-amd64','windows-arm64','linux-x86_64','linux-aarch64','macos-x86_64','macos-arm64','android-arm64'}
        target=manifest.get('target')
        if not isinstance(target,str) or target not in targets: raise ValueError('unsupported target')
        native='target/release/cyberforge-omega'+('.exe' if target.startswith('windows-') else '')
        files=manifest.get('files')
        required={native,'launch.py','python/omega_control.py','studio/index.html','studio/workbench.html','studio/atelier.html','studio/earth.b64'}
        if not isinstance(files,dict) or set(files)!=names-{'manifest.json'} or not required<=files.keys():
            raise ValueError('archive manifest membership mismatch')
        for name,row in files.items():
            if not isinstance(row,dict) or set(row)!={'bytes','sha256'} or type(row['bytes']) is not int or row['bytes']!=z.getinfo(name).file_size:
                raise ValueError('archive member size mismatch')
            h=hashlib.sha256();count=0
            with z.open(name) as stream:
                for chunk in iter(lambda:stream.read(65536),b''):
                    count+=len(chunk)
                    if count>row['bytes']: raise ValueError('expanded member exceeds manifest')
                    h.update(chunk)
            if count!=row['bytes'] or h.hexdigest()!=row['sha256']: raise ValueError('archive checksum mismatch')
        if files[native]['bytes']<=0: raise ValueError('empty native binary')
        version=manifest.get('version')
        if not isinstance(version,str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-rc\.[0-9]+)?',version):
            raise ValueError('invalid release version')
        if 'python/omega_version.py' not in files or files['python/omega_version.py']['bytes']>4096:
            raise ValueError('missing product identity')
        match=re.search(r"^PRODUCT_VERSION = '([^']+)'$",z.read('python/omega_version.py').decode('utf-8').replace('\r\n','\n'),re.M)
        if not match or match.group(1)!=version: raise ValueError('archive release identity mismatch')
        return manifest
