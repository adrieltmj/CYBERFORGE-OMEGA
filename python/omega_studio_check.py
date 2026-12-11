"""Professional studio acceptance: static markup and disposable loopback checks."""
import json
import tempfile
from collections import Counter
from contextlib import contextmanager
from html.parser import HTMLParser
from pathlib import Path
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from omega_studio_preferences import PROFESSIONAL_PAGES, render_professional_page
from omega_workbench import verify_report
from omega_studio_exports import verify_bundle

MAX_PAGE_BYTES=256*1024


class PageInventory(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.ids=[]
        self.labels=[]
        self.links=[]
        self.mains=0
        self.external_assets=[]
        self.lang=None
        self.viewport=False

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if 'id' in a:
            self.ids.append(a['id'])
        if tag=='html':
            self.lang=a.get('lang')
        if tag=='main':
            self.mains+=1
        if tag=='meta' and a.get('name')=='viewport':
            self.viewport=True
        if tag=='label' and 'for' in a:
            self.labels.append(a['for'])
        if tag=='a' and 'href' in a:
            self.links.append(a['href'])
        if tag in ('script','iframe','img','link','object','embed') and any(
                k in a for k in ('src','href','data')):
            self.external_assets.append(tag)


def check_page(raw,route):
    if not isinstance(raw,bytes) or len(raw)>MAX_PAGE_BYTES:
        raise ValueError('page byte budget exceeded')
    page=PageInventory()
    page.feed(raw.decode('utf-8'))
    page.close()
    ids=set(page.ids)
    errors=[]
    if page.lang!='fr' or not page.viewport or page.mains!=1:
        errors.append('language, viewport or main landmark missing')
    if any(n!=1 for n in Counter(page.ids).values()):
        errors.append('duplicate static element ID')
    if not set(page.labels)<=ids:
        errors.append('unresolved static label')
    if page.external_assets:
        errors.append('unexpected linked asset')
    if not {'omega-preference-script','omega-preference-style','omega-pref-panel'}<=ids:
        errors.append('shared preferences missing')
    allowed=set(PROFESSIONAL_PAGES)|{'/','/workbench'}
    for link in page.links:
        if not isinstance(link,str):
            errors.append('invalid static link')
            continue
        if link.startswith('#'):
            if link[1:] not in ids:
                errors.append('unresolved page anchor')
        elif link not in allowed:
            errors.append('unexpected navigation destination')
    if not set(PROFESSIONAL_PAGES)<=set(page.links):
        errors.append('professional navigation incomplete')
    return {'route':route,'passed':not errors,'errors':errors}


def audit_templates(root):
    rows=[]
    for route in PROFESSIONAL_PAGES:
        try:
            row=check_page(render_professional_page(Path(root)/'studio',route),route)
        except (OSError,ValueError,TypeError,RecursionError) as exc:
            row={'route':route,'passed':False,'errors':[type(exc).__name__]}
        rows.append(row)
    return {'pages':rows,'passed':all(r['passed'] for r in rows)}


@contextmanager
def _local_server(path):
    from omega_control import create_server
    with create_server(0,path) as server:
        thread=Thread(target=server.serve_forever,daemon=True)
        thread.start()
        origin=f'http://127.0.0.1:{server.server_port}'
        def request(route,data=None):
            headers={} if data is None else {'Origin':origin,'Content-Type':'application/json'}
            raw=None if data is None else json.dumps(data,allow_nan=False).encode()
            with urlopen(Request(origin+route,data=raw,headers=headers),timeout=10) as response:
                value=response.read()
                return value if response.headers.get_content_type()=='text/html' else json.loads(value)
        try:
            yield request
        finally:
            server.shutdown()
            thread.join(5)


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _reject(req,route,data):
    try:
        req(route,data)
    except HTTPError as exc:
        if exc.code==400:
            return
        raise
    raise ValueError('invalid request accepted')


def _result(envelope):
    _require(verify_report(envelope),'report integrity')
    rows=envelope['report']['results']
    _require(all(r['status']=='ok' for r in rows),'calculation rejected')
    return rows[-1]['result']


def _workflow(req):
    nodes=[{'id':'b','operation':'polynomial','parameters':{'coefficients':[1,2],
                'x':{'$ref':'a','field':'dot'}}},
           {'id':'a','operation':'dot','parameters':{'left':[1,2],'right':[2,3]}}]
    before=req('/api/audit')
    compiled=req('/api/editor/compile',{'nodes':nodes})
    plan=compiled['graph']['ordered_plan']
    _require(compiled['graph']['topological_order']==['a','b'],'invalid DAG order')
    _require(req('/api/audit')==before,'editor modified storage')
    saved=req('/api/projects/save',{'project':'acceptance','experiment':'reference',
              'title':'Reference','plan':plan,'expected_head':None})
    envelope=req('/api/plan',plan)
    _require(_result(envelope)['value']==17,'polynomial reference mismatch')
    selection={'report_sha256':envelope['sha256'],'operation_id':'b','field':'value'}
    view=req('/api/visualization/data',{'primary':selection})
    _require(view['primary']['values']==17,'visualization mismatch')
    exported=req('/api/exports/experiment',{'project':'acceptance','experiment':'reference',
                    'revision':1,'report_sha256s':[envelope['sha256']]})
    proof=verify_bundle(exported['bundle_json'])
    _require(proof==req('/api/exports/verify',{'text':exported['bundle_json']})
             and proof['selected_revision_sha256']==saved['sha256']
             and proof['report_count']==1,'export mismatch')
    after=req('/api/audit')
    _require(after['report_counts']['plan']==before['report_counts']['plan']+1
             and after['experiment_revisions']==before['experiment_revisions']+1,
             'unexpected persisted records')


def _specialists(req):
    before=req('/api/audit')['report_counts']['plan']
    r=req('/api/ai-studio/run',{'operation':'classification_report',
        'parameters':{'labels':[0,1],'probabilities':[[.8,.2],[.3,.7]]}})
    _require(_result(r)['confusion_matrix']==[[1,0],[0,1]],'AI reference mismatch')
    r=req('/api/simulation-studio/run',{'operation':'nonlinear_pendulum',
        'parameters':{'length':1,'mass':1,'angle':.5,'steps':10,'sample_every':5}})
    _result(r['envelope'])
    _require(r['trajectory']['time']==[0,.05,.1],'trajectory axis mismatch')
    before_preview=req('/api/audit')
    r=req('/api/resources-studio/preview',{'operation':'atlas_performance_compare',
        'parameters':{'nodes':[{'id':'a','operation':'dot','parameters':{'left':[1],'right':[2]}}],
                      'durations_ticks':{'a':5},'slots':2}})
    _require(_result(r['envelope'])['recommended_makespan_ticks']==5,'resource reference mismatch')
    _require(req('/api/audit')==before_preview and before_preview['report_counts']['plan']==before+2,
             'preview modified storage')


def _rejections(req):
    before=req('/api/audit')
    for route,data in (
        ('/api/editor/compile',{'nodes':[]}),
        ('/api/ai-studio/run',{'operation':'dot','parameters':{}}),
        ('/api/simulation-studio/run',{'operation':'dot','parameters':{}}),
        ('/api/resources-studio/preview',{'operation':'dot','parameters':{}}),
        ('/api/exports/verify',{'text':'{}'}),
        ('/api/visualization/data',{'primary':{'report_sha256':'0'*64,
                                              'operation_id':'a','field':'dot'}})):
        _reject(req,route,data)
    _require(req('/api/audit')==before,'rejected request modified storage')


def _routes(req):
    catalog=req('/api/catalog')
    module=next(m for m in catalog['modules'] if m['id']=='STUDIO')
    _require(all('GET '+r in module['services'] for r in PROFESSIONAL_PAGES),'catalogue routes missing')
    for route in PROFESSIONAL_PAGES:
        page=check_page(req(route),route)
        _require(page['passed'],route+': '+', '.join(page['errors']))


def audit_studio(root, *, runtime=True):
    static=audit_templates(root)
    scenarios=[]
    if runtime:
        with tempfile.TemporaryDirectory(prefix='omega-studio-qa-') as folder:
            with _local_server(Path(folder)/'qa.db') as req:
                for name,check in (('routes',_routes),('experiment_lifecycle',_workflow),
                                   ('specialist_studios',_specialists),('rejections',_rejections)):
                    errors=[]
                    try:
                        check(req)
                    except (ValueError,TypeError,ArithmeticError,KeyError,IndexError,OSError,RuntimeError,RecursionError,StopIteration) as exc:
                        errors.append(type(exc).__name__+': '+str(exc)[:200])
                    scenarios.append({'name':name,'passed':not errors,'errors':errors})
    return {'schema':1,'scope':'professional_studio_acceptance','templates':static,
            'scenarios':scenarios,'runtime_checked':runtime,'browser_rendering_verified':False,
            'accessibility_certified':False,'industrial_certification':False,
            'passed':static['passed'] and all(s['passed'] for s in scenarios)}


def main():
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--static-only',action='store_true')
    args=parser.parse_args()
    result=audit_studio(Path(__file__).resolve().parents[1],runtime=not args.static_only)
    print(json.dumps(result,indent=2,ensure_ascii=False))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
