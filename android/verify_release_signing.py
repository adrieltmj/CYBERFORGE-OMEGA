"""Release key preflight and APK signer verification. Never prints private credentials."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
KEYS=('OMEGA_KEYSTORE','OMEGA_STORE_PASSWORD','OMEGA_KEY_ALIAS','OMEGA_KEY_PASSWORD','OMEGA_SIGNER_SHA256')
HEX=re.compile(r'[a-fA-F0-9]{64}')

def expected(env):
    value=env.get('OMEGA_SIGNER_SHA256','')
    if not HEX.fullmatch(value):raise ValueError('Expected SHA-256 certificate fingerprint required')
    return value.lower()

def config(env,root=ROOT):
    if any(not env.get(k) for k in KEYS):raise ValueError('Incomplete release signing configuration')
    fingerprint=expected(env)
    path=Path(env['OMEGA_KEYSTORE'])
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ValueError('Use an existing absolute external keystore path')
    path=path.resolve()
    if path.is_relative_to(Path(root).resolve()):raise ValueError('Keystore must be outside repository')
    if path.stat().st_size>32*1024**2:raise ValueError('Keystore exceeds size limit')
    if os.name!='nt' and path.stat().st_mode&0o077:raise ValueError('Restrict keystore access to owner')
    alias=env['OMEGA_KEY_ALIAS']
    if not 1<=len(alias)<=128 or any(ord(c)<32 for c in alias):raise ValueError('Invalid signing alias')
    return path,alias,fingerprint

def execute(args,env):
    try:
        r=subprocess.run(args,env=dict(env),capture_output=True,timeout=30,check=False)
    except (OSError,subprocess.SubprocessError) as exc:
        raise ValueError('Signing verification tool unavailable') from exc
    if r.returncode!=0:raise ValueError('Signing verification tool rejected input')
    return r.stdout

def preflight(env=os.environ,*,runner=execute,root=ROOT):
    path,alias,fingerprint=config(env,root)
    common=['-keystore',str(path),'-alias',alias,'-storepass:env','OMEGA_STORE_PASSWORD']
    cert=runner(['keytool','-exportcert',*common],env)
    if not 0<len(cert)<=65536 or hashlib.sha256(cert).hexdigest()!=fingerprint:
        raise ValueError('Signing certificate does not match expected fingerprint')
    # A certificate-only entry cannot produce a CSR: prove the private key is accessible.
    with tempfile.TemporaryDirectory() as tmp:
        csr=Path(tmp)/'proof.csr'
        runner(['keytool','-certreq',*common,'-keypass:env','OMEGA_KEY_PASSWORD','-file',str(csr)],env)
        if not csr.is_file() or not 0<csr.stat().st_size<=65536:raise ValueError('Private key proof missing')
    return fingerprint

def verify_apk(apk,env=os.environ,*,runner=execute):
    fingerprint=expected(env)
    apk=Path(apk)
    if not apk.is_file() or apk.suffix.lower()!='.apk':raise ValueError('APK required')
    tools=env.get('ANDROID_HOME') or env.get('ANDROID_SDK_ROOT')
    signer=Path(tools)/'build-tools/35.0.0'/('apksigner.bat' if os.name=='nt' else 'apksigner') if tools else None
    if signer is None or not signer.is_file():raise ValueError('Android build tools 35.0.0 required')
    output=runner([str(signer),'verify','--verbose','--print-certs',str(apk.resolve())],env).decode('utf-8',errors='strict')
    found=re.findall(r'^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})\s*$',output,re.M)
    if len(found)!=1 or found[0].lower()!=fingerprint:raise ValueError('APK signer does not match expected certificate')
    if not re.search(r'^Verified using v[23] scheme[^\n]*: true\s*$',output,re.M):raise ValueError('APK v2/v3 signature not verified')
    return fingerprint

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='action',required=True)
    sub.add_parser('preflight')
    sub.add_parser('verify-apk').add_argument('apk')
    args=parser.parse_args()
    try:
        result=preflight() if args.action=='preflight' else verify_apk(args.apk)
    except (ValueError,OSError,UnicodeError) as exc:parser.exit(1,'Signing verification failed: '+str(exc)+'\n')
    print('Verified certificate SHA-256: '+result)

if __name__=='__main__':main()
