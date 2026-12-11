"""Whole-source architecture inventory for the bounded local scientific system."""
import argparse
import ast
import json
import re
from pathlib import Path

MAX_FILES=512
MAX_BYTES=256*1024
OPTIONAL_NATIVE={'omega_native'}


def _read(path):
    with path.open('rb') as stream:
        data=stream.read(MAX_BYTES+1)
    if len(data)>MAX_BYTES:
        raise ValueError('source budget exceeded')
    return data.decode('utf-8')


def _assign(tree,name):
    for node in tree.body:
        if isinstance(node,ast.Assign) and any(isinstance(t,ast.Name) and t.id==name for t in node.targets):
            return node.value
    raise ValueError('missing assignment: '+name)


def _imports(nodes):
    result=set()
    for n in nodes:
        if isinstance(n,ast.Import):
            result.update(a.name.split('.')[0] for a in n.names)
        elif isinstance(n,ast.ImportFrom) and n.level==0 and n.module:
            result.add(n.module.split('.')[0])
    return result


def dependency_inventory(trees):
    names=set(trees)
    direct={name:_imports(tree.body)&names for name,tree in trees.items()}
    deferred={name:(_imports(ast.walk(tree))- _imports(tree.body))&names for name,tree in trees.items()}
    missing=[]
    for name,tree in sorted(trees.items()):
        for dependency in sorted(_imports(ast.walk(tree))-names-OPTIONAL_NATIVE):
            if dependency.startswith(('omega_','prometheus_')):
                missing.append({'module':name,'dependency':dependency})
    # Strongly connected components using bounded reachability; no recursion.
    reachable={}
    for name in sorted(names):
        pending=list(direct[name])
        seen=set()
        while pending:
            current=pending.pop()
            if current not in seen:
                seen.add(current)
                pending.extend(direct[current]-seen)
        reachable[name]=seen
    groups=[]
    remaining=set(names)
    while remaining:
        n=min(remaining)
        group=sorted({n}|{m for m in reachable[n] if n in reachable[m]})
        remaining.difference_update(group)
        if len(group)>1 or n in direct[n]:
            groups.append(group)
    return {'modules':len(names),'direct_edges':sum(map(len,direct.values())),
            'deferred_edges':sum(map(len,deferred.values())),
            'direct_cycles':groups,'missing_local_imports':missing,
            'direct_dependencies':{k:sorted(v) for k,v in sorted(direct.items())}}


def route_inventory(control,catalogue,preferences):
    handler=next(n for n in control.body if isinstance(n,ast.ClassDef) and n.name=='Handler')
    pages=ast.literal_eval(_assign(preferences,'PROFESSIONAL_PAGES'))
    implemented=set()
    for function in handler.body:
        if not isinstance(function,ast.FunctionDef) or function.name not in ('do_GET','do_POST'):
            continue
        method=function.name[3:]
        for node in ast.walk(function):
            if not isinstance(node,ast.Compare) or len(node.ops)!=1:
                continue
            left=node.left
            if not (isinstance(left,ast.Attribute) and left.attr=='path'
                    and isinstance(left.value,ast.Name) and left.value.id=='self'):
                continue
            right=node.comparators[0]
            values=[]
            if isinstance(node.ops[0],ast.Eq) and isinstance(right,ast.Constant):
                values=[right.value]
            elif isinstance(node.ops[0],ast.In) and isinstance(right,(ast.Tuple,ast.List)):
                values=[v.value for v in right.elts if isinstance(v,ast.Constant)]
            elif isinstance(node.ops[0],ast.In) and isinstance(right,ast.Name) and right.id=='PROFESSIONAL_PAGES':
                values=list(pages)
            implemented.update(method+' '+r for r in values if isinstance(r,str) and r.startswith('/'))
    services=ast.literal_eval(_assign(catalogue,'SERVICES'))
    declared={s.split(' (',1)[0] for rows in services.values() for s in rows
              if s.startswith(('GET /','POST /'))}
    return {'implemented':sorted(implemented),'declared':sorted(declared),
            'missing_documented_routes':sorted(declared-implemented),
            'undocumented_routes':sorted(implemented-declared),
            'professional_pages':dict(sorted(pages.items()))}


def _version(path):
    matches=re.findall(r'^version\s*=\s*"([^"]+)"\s*$',_read(path),re.M)
    if len(matches)!=1:
        raise ValueError('ambiguous package version: '+path.name)
    return matches[0]


def audit_source(root):
    root=Path(root)
    paths=sorted(p for p in (root/'python').glob('*.py')
                 if not p.name.startswith('test_') and not p.name.endswith('_test.py'))
    if not 1<=len(paths)<=MAX_FILES:
        raise ValueError('source file inventory outside budget')
    trees={}
    errors=[]
    for path in paths:
        try:
            trees[path.stem]=ast.parse(_read(path),filename=path.name)
        except (OSError,ValueError,SyntaxError,RecursionError) as exc:
            errors.append({'check':'parse','file':path.name,'error':type(exc).__name__})
    dependencies=dependency_inventory(trees)
    for item in dependencies['missing_local_imports']:
        errors.append(dict(item,check='missing_import'))
    for group in dependencies['direct_cycles']:
        errors.append({'check':'direct_import_cycle','modules':group})
    versions={}
    routes={}
    registry={}
    try:
        control=trees['omega_control']
        catalog=trees['omega_catalog']
        operations=trees['omega_operations']
        versions={'studio':ast.literal_eval(_assign(control,'RELEASE')),
                  'report_schema':ast.literal_eval(_assign(trees['omega_workbench'],'VERSION')),
                  'rust':_version(root/'Cargo.toml'),
                  'native':_version(root/'bindings/python/Cargo.toml')}
        meta=json.loads(_read(root/'docs/SCIENCE_RELEASE.json'))
        if versions!=meta['versions'] or versions['native']!=_version(root/'bindings/python/pyproject.toml'):
            errors.append({'check':'version_metadata_mismatch'})
        if '## Current scientific source candidate — '+versions['studio'] not in _read(root/'README.md'):
            errors.append({'check':'readme_version_mismatch'})
        rows=_assign(operations,'_DECLARATIONS')
        if not isinstance(rows,ast.Tuple):
            raise ValueError('unexpected operation declaration')
        declarations=[]
        for entry in rows.elts:
            name,module,fn,credits=entry.elts
            if not isinstance(fn,ast.Name):
                raise ValueError('operation must be named callable')
            declarations.append((ast.literal_eval(name),ast.literal_eval(module),fn.id,ast.literal_eval(credits)))
        names=[r[0] for r in declarations]
        examples=ast.literal_eval(_assign(catalog,'EXAMPLES'))
        modules=ast.literal_eval(_assign(catalog,'MODULES'))
        registry={'operations':len(names),'modules':len(modules),
                  'operations_by_module':{m:sum(r[1]==m for r in declarations) for m in sorted(modules)}}
        if len(names)!=len(set(names)) or set(names)!=set(examples):
            errors.append({'check':'operation_catalogue_mismatch'})
        if any(m not in modules or type(c) is not int or not 1<=c<=128 for _,m,_,c in declarations):
            errors.append({'check':'operation_credit_or_owner'})
        routes=route_inventory(control,catalog,trees['omega_studio_preferences'])
        for route in routes['missing_documented_routes']:
            errors.append({'check':'missing_documented_route','route':route})
        for route in routes['undocumented_routes']:
            errors.append({'check':'undocumented_route','route':route})
        for route,filename in routes['professional_pages'].items():
            if not isinstance(filename,str) or Path(filename).name!=filename or not (root/'studio'/filename).is_file():
                errors.append({'check':'missing_page','route':route})
    except (OSError,ValueError,KeyError,TypeError,AttributeError,StopIteration,RecursionError) as exc:
        errors.append({'check':'metadata_inventory','error':type(exc).__name__,'detail':str(exc)[:180]})
    return {'schema':1,'scope':'static_source_architecture','versions':versions,'registry':registry,
            'dependencies':dependencies,'routes':routes,'errors':errors,'passed':not errors,
            'solvers_executed':False,'imports_executed':False,'build_verified':False,
            'industrial_certification':False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    args=parser.parse_args()
    report=audit_source(args.root)
    print(json.dumps(report,indent=2,ensure_ascii=False))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
