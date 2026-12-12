"""Check local release evidence and artifact binding; never publishes anything.

Evidence reports must be produced and authenticated by trusted release operators.
This gate verifies completeness and hashes, not the truth of human attestations.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

PLATFORMS={'windows','linux','macos','android'}
CHECKS={'source_clean','host_tests','native_build','browser_smoke','resolved_dependency_audit',
        'sbom','android_merged_manifest','android_16k_runtime','android_physical_install',
        'android_update','android_backup_crypto','desktop_install_smoke','production_signing',
        'privacy_review','operator_approval'}
MAX_EVIDENCE=4*1024*1024
MAX_ARTIFACT=4*1024**3
HEX=re.compile('[a-f0-9]{64}')
SHA=re.compile('[a-f0-9]{40}')

def load(path):
    with Path(path).open('rb') as f:raw=f.read(MAX_EVIDENCE+1)
    if len(raw)>MAX_EVIDENCE:raise ValueError('evidence too large')
    def unique(pairs):
        d={}
        for k,v in pairs:
            if k in d:raise ValueError('duplicate JSON key')
            d[k]=v
        return d
    return json.loads(raw,object_pairs_hook=unique)

def file_hash(root,name,max_bytes):
    if not isinstance(name,str) or not re.fullmatch('[A-Za-z0-9][A-Za-z0-9._-]{0,179}',name):
        raise ValueError('invalid local filename')
    path=Path(root)/name
    if path.is_symlink() or not path.is_file():raise ValueError('missing or linked evidence: '+name)
    size=path.stat().st_size
    if not 0<size<=max_bytes:raise ValueError('invalid file size: '+name)
    h=hashlib.sha256();count=0
    with path.open('rb') as f:
        for part in iter(lambda:f.read(65536),b''):
            count+=len(part)
            if count>max_bytes:raise ValueError('file grew beyond budget')
            h.update(part)
    if size!=count:raise ValueError('file size changed')
    return h.hexdigest()

def verify(manifest,directory,commit):
    if not isinstance(commit,str) or not SHA.fullmatch(commit):raise ValueError('full commit SHA required')
    if not isinstance(manifest,dict) or set(manifest)!={'schema','commit','artifacts','checks'}:
        raise ValueError('invalid distribution manifest')
    if type(manifest['schema']) is not int or manifest['schema']!=1 or manifest['commit']!=commit:
        raise ValueError('release commit mismatch')
    artifacts=manifest['artifacts'];checks=manifest['checks']
    if not isinstance(artifacts,dict) or set(artifacts)!=PLATFORMS:raise ValueError('four platform artifacts required')
    if not isinstance(checks,dict) or set(checks)!=CHECKS:raise ValueError('required release evidence missing')
    names=set();digests={}
    for platform,row in artifacts.items():
        if not isinstance(row,dict) or set(row)!={'file','sha256'}:raise ValueError('invalid artifact record')
        name=row['file'];digest=row['sha256']
        if not isinstance(digest,str) or not HEX.fullmatch(digest):raise ValueError('invalid artifact digest')
        if not isinstance(name,str) or name in names:raise ValueError('duplicate artifact')
        if platform=='android' and not name.endswith('.apk'):raise ValueError('Android installable APK required')
        if file_hash(directory,name,MAX_ARTIFACT)!=digest:raise ValueError('artifact checksum mismatch')
        names.add(name);digests[platform]=digest
    for check,row in checks.items():
        if not isinstance(row,dict) or set(row)!={'file','sha256'}:raise ValueError('invalid evidence record')
        name=row['file'];digest=row['sha256']
        if not isinstance(name,str) or name in names or not name.endswith('.json'):raise ValueError('duplicate or invalid evidence file')
        if not isinstance(digest,str) or not HEX.fullmatch(digest):raise ValueError('invalid evidence digest')
        if file_hash(directory,name,MAX_EVIDENCE)!=digest:raise ValueError('evidence checksum mismatch')
        report=load(Path(directory)/name)
        if not isinstance(report,dict) or report.get('check')!=check or report.get('commit')!=commit or report.get('passed') is not True:
            raise ValueError('missing passing evidence: '+check)
        if report.get('artifact_sha256')!=digests:raise ValueError('evidence not bound to release artifacts')
        names.add(name)
    return {'schema':1,'commit':commit,'evidence_bundle_consistent':True,
            'artifacts':digests,'checks':sorted(CHECKS),
            'publication_performed':False,'independent_attestation_verified':False}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('manifest',type=Path);p.add_argument('--commit',required=True)
    a=p.parse_args()
    try:result=verify(load(a.manifest),a.manifest.parent,a.commit)
    except (ValueError,OSError,TypeError) as exc:p.exit(1,'Release gate rejected: '+str(exc)+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
