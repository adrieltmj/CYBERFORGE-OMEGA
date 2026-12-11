"""Bounded portable experiment bundles, without importing or executing plans."""
import argparse
import hashlib
import json
import platform
import re
from contextlib import closing
from omega_atlas_contract import atlas_job_manifest
from omega_studio_projects import verify_projects, _name, _title, _digest, _encode, MAX_HISTORY
from omega_workbench import canonical, verify_report, VERSION

MAX_BUNDLE_BYTES = 48000
MAX_REPORTS = 4
FORMAT = 'omega_experiment_bundle'


def _hash(value):
    return hashlib.sha256(canonical(value).encode('utf-8')).hexdigest()


def _unique(pairs):
    value = {}
    for key,item in pairs:
        if key in value:
            raise ValueError('duplicate JSON key')
        value[key] = item
    return value


def _constant(value):
    raise ValueError('nonfinite JSON constant')


def _size(text):
    if not isinstance(text,str) or not 1<=len(text.encode('utf-8'))<=MAX_BUNDLE_BYTES:
        raise ValueError('bundle byte budget exceeded')
    # The existing HTTP request limit also applies to the JSON-wrapped text.
    canonical({'text':text})


def verify_bundle(text):
    """Validate the complete revision prefix and exact selected-plan reports."""
    _size(text)
    envelope = json.loads(text,object_pairs_hook=_unique,parse_constant=_constant)
    if not isinstance(envelope,dict) or set(envelope)!={'bundle','sha256'}:
        raise ValueError('invalid bundle envelope')
    body = envelope['bundle']
    _digest(envelope['sha256'])
    if _hash(body)!=envelope['sha256']:
        raise ValueError('bundle checksum mismatch')
    if (not isinstance(body,dict) or set(body)!={'schema','format','studio_release',
            'python_version','report_schema','project','experiment','revision','revisions','reports'}
            or type(body['schema']) is not int or body['schema']!=1
            or body['format']!=FORMAT or body['report_schema']!=VERSION):
        raise ValueError('unsupported bundle schema')
    for key in ('studio_release','python_version'):
        if not isinstance(body[key],str) or not re.fullmatch(r'[0-9A-Za-z.+_-]{1,64}',body[key]):
            raise ValueError('invalid version metadata')
    project,experiment = _name(body['project']),_name(body['experiment'])
    history,reports = body['revisions'],body['reports']
    revision = body['revision']
    if (type(revision) is not int or not 1<=revision<=MAX_HISTORY
            or not isinstance(history,list) or len(history)!=revision
            or not isinstance(reports,list) or len(reports)>MAX_REPORTS):
        raise ValueError('invalid bundle inventory')
    previous = None
    for i,record in enumerate(history,1):
        if not isinstance(record,dict) or set(record)!={'schema','project','experiment','revision',
                'title','plan','manifest_sha256','previous_sha256','sha256'}:
            raise ValueError('invalid revision structure')
        _digest(record['sha256'])
        payload = {k:v for k,v in record.items() if k!='sha256'}
        if (_encode(payload)[1]!=record['sha256'] or type(record['schema']) is not int
                or record['schema']!=1 or type(record['revision']) is not int or record['revision']!=i
                or record['project']!=project or record['experiment']!=experiment
                or record['previous_sha256']!=previous):
            raise ValueError('revision chain mismatch')
        _title(record['title'])
        manifest = atlas_job_manifest(record['plan'],[])['manifest']
        if record['manifest_sha256']!=manifest['sha256']:
            raise ValueError('revision manifest mismatch')
        previous = record['sha256']
    seen = set()
    for report in reports:
        if not verify_report(report) or report['report']['version']!=VERSION:
            raise ValueError('invalid included report')
        if report['sha256'] in seen or canonical(report['report']['plan'])!=canonical(history[-1]['plan']):
            raise ValueError('duplicate report or mismatched selected plan')
        seen.add(report['sha256'])
    if [r['sha256'] for r in reports]!=sorted(seen):
        raise ValueError('noncanonical report order')
    return {'sha256':envelope['sha256'],'project':project,'experiment':experiment,
            'revision':revision,'revision_count':len(history),'report_count':len(reports),
            'selected_revision_sha256':previous,'integrity_verified':True,
            'authenticity_verified':False,'reproducibility_verified':False,
            'execution_performed':False,'imported':False}


def export_experiment(store,project,experiment,revision,report_sha256s,*,studio_release):
    """Read a consistent local SQLite snapshot; return a portable JSON string."""
    _name(project)
    _name(experiment)
    if type(revision) is not int or not 1<=revision<=MAX_HISTORY:
        raise ValueError('invalid revision')
    if not isinstance(report_sha256s,list) or len(report_sha256s)>MAX_REPORTS:
        raise ValueError('invalid report selection')
    for digest in report_sha256s:
        _digest(digest)
    wanted = set(report_sha256s)
    if len(wanted)!=len(report_sha256s):
        raise ValueError('duplicate report selection')
    with closing(store.connect()) as db,db:
        db.execute('BEGIN')
        history = verify_projects(db).get((project,experiment),[])
        if revision>len(history):
            raise ValueError('experiment revision not found')
        history = history[:revision]
        selected = {}
        if wanted:
            rows = db.execute("SELECT payload,digest FROM omega_reports WHERE kind='plan' ORDER BY seq DESC LIMIT 65").fetchall()
            if len(rows)>64:
                raise ValueError('report retention exceeded')
            for raw,digest in rows:
                if not isinstance(raw,str) or len(raw.encode())>65536 or hashlib.sha256(raw.encode()).hexdigest()!=digest:
                    raise ValueError('stored report checksum mismatch')
                report = json.loads(raw,object_pairs_hook=_unique,parse_constant=_constant)
                if not verify_report(report):
                    raise ValueError('stored report integrity failure')
                if report['sha256'] in wanted:
                    selected[report['sha256']] = report
            if set(selected)!=wanted:
                raise ValueError('selected report not retained')
        body = {'schema':1,'format':FORMAT,'studio_release':studio_release,
                'python_version':platform.python_version(),'report_schema':VERSION,
                'project':project,'experiment':experiment,'revision':revision,
                'revisions':history,'reports':[selected[k] for k in sorted(selected)]}
        raw = canonical({'bundle':body,'sha256':_hash(body)})
        summary = verify_bundle(raw)
    return {'bundle_json':raw,'verification':summary}


def main():
    parser = argparse.ArgumentParser(description='Verify an OMEGA experiment bundle without executing it.')
    parser.add_argument('bundle')
    args = parser.parse_args()
    try:
        with open(args.bundle,'rb') as f:
            raw = f.read(MAX_BUNDLE_BYTES+1)
        if len(raw)>MAX_BUNDLE_BYTES:
            raise ValueError('bundle byte budget exceeded')
        result = verify_bundle(raw.decode('utf-8'))
        print(json.dumps(result,indent=2,ensure_ascii=False))
        return 0
    except (OSError,ValueError,TypeError,ArithmeticError,RecursionError) as exc:
        print(json.dumps({'integrity_verified':False,'error':str(exc)}))
        return 1


if __name__=='__main__':
    raise SystemExit(main())
