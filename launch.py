"""Launch a local OMEGA Studio installation; Python 3.10+ required."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import sqlite3
import sys
import threading
import webbrowser

ROOT=Path(__file__).resolve().parent


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(65536),b''): h.update(chunk)
    return h.hexdigest()


def target():
    machine=platform.machine().lower()
    arm=machine in ('arm64','aarch64')
    x64=machine in ('x86_64','amd64')
    if not arm and not x64: raise ValueError('architecture non prise en charge')
    system=platform.system()
    if sys.platform=='android' or hasattr(sys,'getandroidapilevel') or (system=='Linux' and '/com.termux/' in os.environ.get('PREFIX','')):
        if not arm: raise ValueError('Android ARM64 requis')
        return 'android-arm64'
    if system=='Windows': return 'windows-'+('arm64' if arm else 'amd64')
    if system=='Darwin': return 'macos-'+('arm64' if arm else 'x86_64')
    if system=='Linux': return 'linux-'+('aarch64' if arm else 'x86_64')
    raise ValueError('système non pris en charge')


def verify(root=ROOT,expected=None):
    root=Path(root).resolve()
    manifest=root/'manifest.json'
    if not manifest.is_file() or manifest.stat().st_size>262144: raise ValueError('manifest absent ou invalide')
    m=json.loads(manifest.read_text(encoding='utf-8'))
    if not isinstance(m,dict) or m.get('schema')!=1 or m.get('target')!=(expected or target()) or not re.fullmatch('[0-9a-f]{40}',str(m.get('commit',''))):
        raise ValueError('distribution incompatible ou manifest invalide')
    files=m.get('files')
    if not isinstance(files,dict) or not 1<=len(files)<=256: raise ValueError('manifest invalide')
    native='target/release/cyberforge-omega'+('.exe' if m['target'].startswith('windows-') else '')
    required={native,'launch.py','python/omega_control.py','studio/index.html','studio/workbench.html','studio/atelier.html','studio/earth.b64'}
    if not required<=files.keys(): raise ValueError('distribution incomplète')
    for name,row in files.items():
        p=PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name or ':' in name or not isinstance(row,dict):
            raise ValueError('chemin de manifest invalide')
        f=root.joinpath(*p.parts)
        if not f.is_file() or f.is_symlink() or not f.resolve().is_relative_to(root):
            raise ValueError('fichier absent ou non sûr : '+name)
        if type(row.get('bytes')) is not int or row['bytes']!=f.stat().st_size or row.get('sha256')!=digest(f):
            raise ValueError('intégrité incorrecte : '+name)
    version=m.get('version')
    if not isinstance(version,str) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+(?:-rc\.[0-9]+)?',version):
        raise ValueError('version de distribution invalide')
    identity='python/omega_version.py'
    if identity not in files or files[identity]['bytes']>4096: raise ValueError('identité produit absente')
    match=re.search(r"^PRODUCT_VERSION = '([^']+)'$",(root/identity).read_text(encoding='utf-8'),re.M)
    if not match or match.group(1)!=version: raise ValueError('versions incompatibles')
    return m


def data_dir():
    home=Path.home()
    if os.name=='nt': return Path(os.environ.get('LOCALAPPDATA',str(home/'AppData'/'Local')))/'OMEGA'
    if platform.system()=='Darwin': return home/'Library'/'Application Support'/'OMEGA'
    return Path(os.environ.get('XDG_DATA_HOME',str(home/'.local'/'share')))/'omega'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--verify-only',action='store_true')
    p.add_argument('--version',action='store_true',help='Afficher la version vérifiée du produit')
    p.add_argument('--no-browser',action='store_true')
    p.add_argument('--atelier',action='store_true',help='Ouvrir directement l’atelier scientifique')
    p.add_argument('--db',type=Path)
    p.add_argument('--port',type=int,default=8765,help='0 : port local attribué par le système')
    a=p.parse_args()
    try:
        if sys.version_info<(3,10): raise ValueError('Python 3.10 ou supérieur requis')
        m=verify()
        if a.version:
            print(m['version']);return 0
        print('OMEGA '+m['version']+' · intégrité vérifiée · '+m['commit'][:12],flush=True)
        if a.verify_only: return 0
        if os.name!='nt':
            binary=ROOT/'target'/'release'/'cyberforge-omega'
            binary.chmod(binary.stat().st_mode|0o100)
        db=(a.db or data_dir()/'studio.sqlite3').resolve()
        db.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        sys.path.insert(0,str(ROOT/'python'))
        from omega_control import open_server, create_server
        with (create_server(0,db) if a.port==0 else open_server(a.port,db,True)) as server:
            url=f'http://127.0.0.1:{server.server_port}'+('/atelier' if a.atelier else '')
            print('OMEGA Studio : '+url,flush=True)
            tune=server.autotune.snapshot()
            print(f"Auto-réglage : {tune['profile']} · {tune['limits']['workers']} processus CPU maximum (auto)",flush=True)
            if not a.no_browser: threading.Thread(target=webbrowser.open,args=(url,),daemon=True).start()
            server.serve_forever()
    except KeyboardInterrupt: return 0
    except (ValueError,OSError,sqlite3.Error) as e:
        p.exit(1,'OMEGA : '+str(e)+'\n')
    return 0


if __name__=='__main__': raise SystemExit(main())
