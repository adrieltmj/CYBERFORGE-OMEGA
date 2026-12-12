"""Source inventory and optional public OSV lookup. Does not resolve or build dependencies."""
import argparse
import json
import re
import tomllib
from pathlib import Path
from urllib.request import Request,build_opener,HTTPRedirectHandler

ROOT=Path(__file__).resolve().parents[1]
OSV='https://api.osv.dev/v1/querybatch'
VERSION=re.compile(r'\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.-]+)?')
ACTION=re.compile(r'^\s*(?:-\s*)?uses:\s*([^\s#]+)',re.M)
PLUGIN=re.compile(r"id\s+['\"]([^'\"]+)['\"]\s+version\s+['\"]([^'\"]+)['\"]")
COORDS={'com.android.application':'com.android.tools.build:gradle','com.chaquo.python':'com.chaquo.python:gradle'}
FOCUSED='.github/workflows/ultimate-evolution-checks.yml'

def inventory(root=ROOT):
    root=Path(root)
    exact=set();unresolved=[];actions=[]
    def add(eco,name,version,source):
        if VERSION.fullmatch(version):exact.add((eco,name,version))
        else:unresolved.append({'source':source,'name':name,'requirement':version})
    for rel in ('Cargo.toml','crates/omega-experiment/Cargo.toml','bindings/python/Cargo.toml'):
        doc=tomllib.loads((root/rel).read_text())
        for name,spec in doc.get('dependencies',{}).items():
            if isinstance(spec,dict) and 'path' in spec:
                if not (root/rel).parent.joinpath(spec['path'],'Cargo.toml').resolve().is_relative_to(root.resolve()):
                    raise ValueError('external local Cargo path')
                continue
            version=spec if isinstance(spec,str) else spec.get('version','unresolved')
            add('crates.io',name,version[1:] if version.startswith('=') else 'range:'+version,rel)
    py='bindings/python/pyproject.toml'
    doc=tomllib.loads((root/py).read_text())
    for requirement in doc['build-system']['requires']+doc.get('project',{}).get('dependencies',[]):
        match=re.fullmatch(r'([A-Za-z0-9_.-]+)==(.+)',requirement)
        if match:add('PyPI',*match.groups(),py)
        else:unresolved.append({'source':py,'name':requirement,'requirement':'not exact'})
    gradle='android/build.gradle'
    for name,version in PLUGIN.findall((root/gradle).read_text()):
        if name not in COORDS:unresolved.append({'source':gradle,'name':name,'requirement':version})
        else:add('Maven',COORDS[name],version,gradle)
    for path in sorted((root/'.github/workflows').glob('*.yml')):
        rel=path.relative_to(root).as_posix();s=path.read_text()
        for value in ACTION.findall(s):
            if value.startswith('./'):continue
            name,sep,ref=value.rpartition('@')
            pinned=bool(sep and re.fullmatch('[a-f0-9]{40}',ref))
            actions.append({'workflow':rel,'action':name if sep else value,'ref':ref,'immutable':pinned})
        for version in re.findall(r'\bplaywright@([0-9][A-Za-z0-9.+-]*)',s):
            add('npm','playwright',version,rel)
    focused=[x for x in actions if x['workflow']==FOCUSED]
    if not focused or any(not x['immutable'] for x in focused):
        raise ValueError('focused workflow actions must be pinned to full commit SHA')
    if any(not x['immutable'] for x in actions):
        raise ValueError('all workflow actions must be pinned to full commit SHA')
    s=(root/FOCUSED).read_text()
    if not re.search(r'^permissions:\n  contents: read\s*$',s,re.M) or 'persist-credentials: false' not in s:
        raise ValueError('focused workflow token policy missing')
    packages=[{'ecosystem':e,'name':n,'version':v} for e,n,v in sorted(exact)]
    return {'schema':1,'packages':packages,'unresolved_requirements':unresolved,'actions':actions,
            'mutable_action_count':sum(not a['immutable'] for a in actions),
            'transitive_dependencies_verified':False,
            'lockfiles':{p:(root/p).is_file() for p in ('Cargo.lock','bindings/python/Cargo.lock','android/gradle.lockfile','package-lock.json')},
            'scope':'selected direct public packages and workflow references'}

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None

def request_osv(payload):
    req=Request(OSV,data=json.dumps(payload).encode(),headers={'Content-Type':'application/json'},method='POST')
    with build_opener(NoRedirect()).open(req,timeout=20) as r:
        raw=r.read(1024*1024+1)
    if len(raw)>1024*1024:raise ValueError('OSV response too large')
    return json.loads(raw)

def advisories(packages,query=request_osv):
    if not 1<=len(packages)<=100:raise ValueError('invalid audit package count')
    result=query({'queries':[{'package':{'name':p['name'],'ecosystem':p['ecosystem']},'version':p['version']} for p in packages]})
    rows=result.get('results')
    if not isinstance(rows,list) or len(rows)!=len(packages):raise ValueError('incomplete OSV response')
    findings=[]
    for p,row in zip(packages,rows):
        if not isinstance(row,dict) or set(row)-{'vulns','next_page_token'} or row.get('next_page_token'):
            raise ValueError('invalid or paginated OSV result')
        vulns=row.get('vulns',[])
        if not isinstance(vulns,list):raise ValueError('invalid OSV findings')
        for v in vulns:
            if not isinstance(v,dict) or not isinstance(v.get('id'),str) or not re.fullmatch('[A-Za-z0-9_.:-]{1,128}',v['id']):
                raise ValueError('invalid advisory ID')
            findings.append(dict(p,advisory=v['id']))
    return {'status':'findings' if findings else 'no_listed_advisories_for_queried_versions','findings':findings,
            'checked_packages':len(packages),'complete_dependency_audit':False}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--online',action='store_true')
    args=parser.parse_args()
    report=inventory()
    status=0
    if args.online:
        try:
            report['osv']=advisories(report['packages'])
            if report['osv']['findings']:status=1
        except (OSError,ValueError,TypeError,AttributeError) as exc:
            report['osv']={'status':'unavailable_or_incomplete','error_type':type(exc).__name__}
            status=2
    else:report['osv']={'status':'not_queried'}
    print(json.dumps(report,indent=2))
    return status

if __name__=='__main__':raise SystemExit(main())
