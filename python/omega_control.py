"""Loopback-only scientific control bus for the cockpit and structured plans."""
import argparse
import base64
from omega_ports import LocalHTTPServer, open_port
from dataclasses import asdict
from omega_config import PROFILES, read_config, resolve_config
import threading
import hashlib
import json
import math
import os
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from omega_telemetry import Telemetry, resident_bytes
from omega_resources import MAX_CREDITS, PlanBudgetError, estimate_validated, validate_budget
from omega_events import EventJournal
from omega_observability import summarize_events
from omega_updates import check_update
from omega_benchmark import benchmark
from omega_catalog import catalog
from omega_ai_contract import ai_capabilities
from omega_knowledge import search_reports, predict_saved
from omega_registry import ModelRegistry
from omega_table_registry import TableRegistry
from omega_table_governance import DatasetGovernance
from omega_titan import capabilities, compare_backends
from omega_atlas import analyze_plan
from omega_backup import verify_database
from omega_atlas_workers import WorkerRegistry
from omega_atlas_balance import balance_registered
from omega_atlas_recovery import RecoveryRegistry
from omega_studio_projects import ProjectRegistry
from omega_studio_editor import compile_experiment
from omega_studio_visualization import visualization_catalog, visualization_data
from omega_studio_ai import prepare_ai_plan
from omega_studio_simulation import prepare_simulation_plan, trajectory_view
from omega_studio_resources import resource_preview
from omega_studio_preferences import PROFESSIONAL_PAGES, render_professional_page
from omega_studio_exports import export_experiment, verify_bundle
from omega_simulation_contract import simulation_capabilities
from omega_persistent_tasks import PersistentTasks
from omega_workbench import canonical, run_plan, verify_report, describe, dot, polynomial, vector, validate_plan, report_capacity

STUDIO = Path(__file__).resolve().parents[1] / 'studio'
RELEASE = "0.99.2"
MAX_BODY = 65536
RETENTION = 64


class ReportStore:
    def __init__(self, path):
        self.path = path
        with closing(self.connect()) as db, db:
            db.execute('CREATE TABLE IF NOT EXISTS omega_reports (seq INTEGER PRIMARY KEY, kind TEXT NOT NULL, payload TEXT NOT NULL, digest TEXT NOT NULL)')

    def connect(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.execute('PRAGMA max_page_count=8192')
        return db

    def save(self, kind, value):
        with closing(self.connect()) as db, db:
            self.save_in_transaction(db,kind,value)
        return value

    def save_in_transaction(self, db, kind, value):
        if kind not in ('mission', 'plan', 'benchmark') or (kind == 'plan' and not verify_report(value)):
            raise ValueError('invalid report')
        payload = canonical(value)
        digest = hashlib.sha256(payload.encode()).hexdigest()
        db.execute('INSERT INTO omega_reports(kind,payload,digest) VALUES (?,?,?)', (kind,payload,digest))
        db.execute('DELETE FROM omega_reports WHERE kind=? AND seq NOT IN (SELECT seq FROM omega_reports WHERE kind=? ORDER BY seq DESC LIMIT ?)', (kind,kind,RETENTION))

    def history(self, kind):
        if kind not in ('mission', 'plan', 'benchmark'):
            raise ValueError('invalid report kind')
        with closing(self.connect()) as db:
            rows = db.execute('SELECT payload,digest FROM omega_reports WHERE kind=? ORDER BY seq DESC LIMIT ?', (kind,RETENTION+1)).fetchall()
        if len(rows)>RETENTION:
            raise ValueError('report retention exceeded')
        result = []
        for payload,digest in reversed(rows):
            if (not isinstance(payload,str) or len(payload.encode())>65536
                    or hashlib.sha256(payload.encode()).hexdigest()!=digest):
                raise ValueError('report checksum mismatch')
            value = json.loads(payload,object_pairs_hook=unique_object,parse_constant=reject_constant)
            canonical(value)
            if kind == 'plan' and not verify_report(value):
                raise ValueError('plan checksum mismatch')
            result.append(value)
        return result


def nums(s):
    if not isinstance(s,str) or len(s)>4000 or not s.strip():
        raise ValueError('invalid numeric input')
    return vector([float(x) for x in s.replace(',',' ').split()])


def groups(s):
    parts=s.split(';')
    if len(parts)!=2:
        raise ValueError('expected two groups')
    return [nums(x) for x in parts]


def calculate(module, s):
    if not isinstance(s,str) or len(s)>4000:
        raise ValueError('invalid input')
    if module=='CORE':
        a=nums(s); r=describe(a)
        return dict(n=r['count'],moyenne=r['mean'],variance=r['variance'],min=min(a),max=max(a))
    if module=='TITAN':
        a,b=groups(s)
        return dict(produit=dot(a,b)['dot'],normeA=math.hypot(*a),normeB=math.hypot(*b))
    if module=='NEWTON':
        a,b=groups(s)
        if len(b)!=1: raise ValueError('expected one x')
        r=polynomial(a[::-1],b[0])
        return dict(evaluation=r['value'],derivee=r['derivative'])
    if module=='PROMETHEUS':
        a=nums(s); top=max(a); e=[math.exp(x-top) for x in a]; total=math.fsum(e)
        return dict(probabilites=[x/total for x in e])
    if module=='COSMOS':
        a=nums(s)
        if len(a)==2 and a[0]>=0: return dict(energieJ=.5*a[0]*a[1]**2)
    if module=='MIRAGE':
        a=nums(s)
        if len(a)==2 and min(a)>0:
            w=math.sqrt(a[1]/a[0]); return dict(pulsation_rad_s=w,periode_s=2*math.pi/w,frequence_Hz=w/(2*math.pi))
    if module=='ORACLE':
        a=nums(s)
        if len(a)==3:
            d=abs(a[0]+a[1]-a[2]); return dict(ecart=d,coherent=d<=1e-9*max(1,abs(a[2])))
    if module=='DAEDALUS': return dict(caracteres=len(s),mots=len(s.split()),lignes=len(s.split('\n')))
    if module=='SPECTRE': return dict(sha256=hashlib.sha256(s.encode()).hexdigest())
    if module=='ATHENA': return dict(note='Rapports disponibles dans SQLite')
    raise ValueError('unsupported operation or parameters')


def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError('duplicate JSON key')
        result[key]=value
    return result


def reject_constant(value):
    raise ValueError('nonfinite JSON constant')


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup(); self.connection.settimeout(5)

    def respond(self, status, body, html=False):
        data=body if html else json.dumps(body,ensure_ascii=False,allow_nan=False).encode()
        self.send_response(status)
        for key,value in {'Content-Type':('text/html' if html else 'application/json')+'; charset=utf-8','Content-Length':str(len(data)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}.items():
            self.send_header(key,value)
        self.end_headers(); self.wfile.write(data)

    def allowed(self, post=False):
        host=f'127.0.0.1:{self.server.server_port}'; origin=self.headers.get('Origin')
        return self.headers.get('Host')==host and origin in (('http://'+host,) if post else (None,'http://'+host)) and self.headers.get('Sec-Fetch-Site') not in ('cross-site','same-site')

    def do_GET(self):
        if not self.allowed(): return self.respond(403,{'error':'Origine refusée'})
        try:
            if self.path in ('/','/workbench'):
                return self.respond(200,(STUDIO/('index.html' if self.path=='/' else 'workbench.html')).read_bytes(),True)
            if self.path in PROFESSIONAL_PAGES:
                return self.respond(200,render_professional_page(STUDIO,self.path),True)
            if self.path=='/api/simulation-studio/capabilities': return self.respond(200,simulation_capabilities())
            if self.path=='/api/visualization': return self.respond(200,visualization_catalog(self.server.store))
            if self.path=='/api/earth-texture':
                with (STUDIO/'earth.b64').open('rb') as texture:
                    raw=texture.read(24001)
                if not 0<len(raw)<=24000: raise ValueError('texture budget exceeded')
                data=raw.decode('ascii')
                jpeg=base64.b64decode(data,validate=True)
                if not jpeg.startswith(b'\xff\xd8') or not jpeg.endswith(b'\xff\xd9'):
                    raise ValueError('invalid JPEG markers')
                return self.respond(200,{'jpeg':data})
            if self.path=='/api/status':
                return self.respond(200,dict(version=RELEASE,backend='Python',threads=os.cpu_count(),uptime_s=round(time.monotonic()-self.server.started,1),reports=len(self.server.store.history('mission')),telemetry=self.server.telemetry.sample(self.server.store.path)))
            if self.path=='/api/audit':
                audit=verify_database(self.server.store.path)
                return self.respond(200,{'checksums':'verified','report_counts':audit['reports'],'queued_tasks':audit['queued_tasks'],'finished_tasks':audit['finished_tasks'],'models':audit['models'],'tables':audit['tables'],'dataset_versions':audit['dataset_versions'],'datasets':audit['datasets'],'workers':audit['workers'],'recovery_jobs':audit['recovery_jobs'],'receipt_channels':audit['receipt_channels'],'projects':audit['projects'],'experiments':audit['experiments'],'experiment_revisions':audit['experiment_revisions']})
            if self.path=='/api/hardware': return self.respond(200,capabilities())
            if self.path=='/api/registry': return self.respond(200,self.server.registry.list())
            if self.path=='/api/tables': return self.respond(200,self.server.tables.list())
            if self.path=='/api/datasets': return self.respond(200,self.server.governance.list())
            if self.path=='/api/events': return self.respond(200,self.server.events.snapshot())
            if self.path=='/api/events/summary': return self.respond(200,summarize_events(self.server.events.snapshot()))
            if self.path=='/api/catalog': return self.respond(200,catalog())
            if self.path=='/api/ai/capabilities': return self.respond(200,ai_capabilities())
            if self.path=='/api/jobs': return self.respond(200,self.server.tasks.snapshot())
            if self.path=='/api/workers': return self.respond(200,self.server.workers.list())
            if self.path=='/api/recovery': return self.respond(200,self.server.recovery.list())
            if self.path=='/api/projects': return self.respond(200,self.server.projects.list())
            if self.path=='/api/benchmarks': return self.respond(200,self.server.store.history('benchmark'))
            if self.path in ('/api/history','/api/plans'):
                return self.respond(200,self.server.store.history('mission' if self.path=='/api/history' else 'plan'))
            self.respond(404,{'error':'Route inconnue'})
        except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,sqlite3.Error): self.respond(500,{'error':'Lecture ou intégrité du stockage impossible'})

    def do_POST(self):
        if not self.allowed(True): return self.respond(403,{'error':'Origine refusée'})
        try:
            lengths=self.headers.get_all('Content-Length',[])
            if len(lengths)!=1 or self.headers.get('Transfer-Encoding') is not None:
                raise ValueError('invalid body framing')
            n=int(lengths[0])
            if not 0<n<=MAX_BODY or self.headers.get('Content-Type')!='application/json': raise ValueError('invalid body')
            raw=self.rfile.read(n)
            if len(raw)!=n: raise ValueError('incomplete body')
            p=json.loads(raw,object_pairs_hook=unique_object,parse_constant=reject_constant)
            if self.path=='/api/backend-comparison':
                if not isinstance(p,dict) or set(p)!={'repeats'}: raise ValueError('invalid request')
                return self.respond(200,compare_backends(p['repeats']))
            if self.path=='/api/datasets/publish':
                if (not isinstance(p,dict) or not {'name','table_id','expected_head'}<=set(p)
                        or not set(p)<={'name','table_id','expected_head','description','classification'}): raise ValueError('invalid request')
                return self.respond(200,self.server.governance.publish(**p))
            if self.path=='/api/datasets/history':
                if not isinstance(p,dict) or set(p)!={'name'}: raise ValueError('invalid request')
                return self.respond(200,self.server.governance.history(p['name']))
            if self.path=='/api/tables/pin':
                if not isinstance(p,dict) or set(p)!={'report_sha256','operation_id'}: raise ValueError('invalid request')
                return self.respond(200,self.server.tables.pin(**p))
            if self.path=='/api/tables/load':
                if not isinstance(p,dict) or set(p)!={'id'}: raise ValueError('invalid request')
                return self.respond(200,self.server.tables.load(p['id']))
            if self.path=='/api/tables/search':
                if not isinstance(p,dict) or set(p)!={'column'}: raise ValueError('invalid request')
                return self.respond(200,self.server.tables.search(p['column']))
            if self.path=='/api/tables/remove':
                if not isinstance(p,dict) or set(p)!={'id','confirm'} or p['confirm'] is not True: raise ValueError('confirmation required')
                return self.respond(200,self.server.tables.remove(p['id']))
            if self.path=='/api/registry/pin':
                if not isinstance(p,dict) or set(p)!={'report_sha256','operation_id'}: raise ValueError('invalid request')
                return self.respond(200,self.server.registry.pin(**p))
            if self.path=='/api/registry/predict':
                if not isinstance(p,dict) or set(p)!={'id','rows'}: raise ValueError('invalid request')
                return self.respond(200,self.server.registry.predict(p['id'],p['rows']))
            if self.path=='/api/registry/compare':
                if not isinstance(p,dict) or set(p)!={'ids','rows','labels'}: raise ValueError('invalid request')
                return self.respond(200,self.server.registry.compare(**p))
            if self.path=='/api/registry/remove':
                if not isinstance(p,dict) or set(p)!={'id','confirm'} or p['confirm'] is not True: raise ValueError('confirmation required')
                return self.respond(200,self.server.registry.remove(p['id']))
            if self.path=='/api/knowledge/search':
                if not isinstance(p,dict) or set(p)!={'query'}: raise ValueError('invalid request')
                return self.respond(200,search_reports(self.server.store,p['query']))
            if self.path=='/api/models/predict':
                if not isinstance(p,dict) or set(p)!={'report_sha256','operation_id','rows'}: raise ValueError('invalid request')
                return self.respond(200,predict_saved(self.server.store,**p))
            if self.path=='/api/benchmark':
                if not isinstance(p,dict) or set(p)!={'repeats'}: raise ValueError('invalid request')
                report=benchmark(p['repeats']); report['date']=datetime.now(timezone.utc).isoformat()
                return self.respond(200,self.server.store.save('benchmark',report))
            if self.path=='/api/update-check':
                if p!={}: raise ValueError('invalid request')
                try:
                    return self.respond(200,check_update(RELEASE))
                except (OSError,ValueError):
                    return self.respond(503,{'error':'Version distante indisponible'})
            if self.path=='/api/plan/resources':
                plan = validate_plan(p)
                result = estimate_validated(plan, self.server.plan_budget)
                result.update(input_bytes=len(canonical(plan).encode()), process_rss_bytes=resident_bytes())
                result.update(report_capacity(plan))
                result['credit_admissible'] = result['admissible']
                result['admissible'] = result['credit_admissible'] and result['report_admissible']
                return self.respond(200,result)
            if self.path=='/api/plan/analyze': return self.respond(200,analyze_plan(p))
            if self.path=='/api/resources-studio/preview':
                if not isinstance(p,dict) or set(p)!={'operation','parameters'}: raise ValueError('invalid request')
                return self.respond(200,resource_preview(budget=self.server.plan_budget,**p))
            if self.path=='/api/simulation-studio/run':
                if not isinstance(p,dict) or set(p)!={'operation','parameters'}: raise ValueError('invalid request')
                plan=prepare_simulation_plan(budget=self.server.plan_budget,**p)
                envelope=run_plan(plan,events=self.server.events,budget=self.server.plan_budget)
                trajectory=trajectory_view(envelope)
                self.server.store.save('plan',envelope)
                return self.respond(200,{'envelope':envelope,'trajectory':trajectory})
            if self.path=='/api/ai-studio/run':
                if not isinstance(p,dict) or not {'operation','parameters'}<=set(p) or not set(p)<={'operation','parameters','model_id'}: raise ValueError('invalid request')
                plan=prepare_ai_plan(registry=self.server.registry,budget=self.server.plan_budget,**p)
                return self.respond(200,self.server.store.save('plan',run_plan(plan,events=self.server.events,budget=self.server.plan_budget)))
            if self.path=='/api/visualization/data':
                if not isinstance(p,dict) or 'primary' not in p or not set(p)<={'primary','secondary'}: raise ValueError('invalid request')
                return self.respond(200,visualization_data(self.server.store,**p))
            if self.path=='/api/editor/compile':
                if not isinstance(p,dict) or set(p)!={'nodes'}: raise ValueError('invalid request')
                return self.respond(200,compile_experiment(p['nodes'],budget=self.server.plan_budget))
            if self.path=='/api/exports/experiment':
                if not isinstance(p,dict) or set(p)!={'project','experiment','revision','report_sha256s'}: raise ValueError('invalid request')
                return self.respond(200,export_experiment(self.server.store,studio_release=RELEASE,**p))
            if self.path=='/api/exports/verify':
                if not isinstance(p,dict) or set(p)!={'text'}: raise ValueError('invalid request')
                return self.respond(200,verify_bundle(p['text']))
            if self.path=='/api/projects/save':
                if not isinstance(p,dict) or set(p)!={'project','experiment','title','plan','expected_head'}: raise ValueError('invalid request')
                return self.respond(200,self.server.projects.save(**p))
            if self.path=='/api/projects/history':
                if not isinstance(p,dict) or set(p)!={'project','experiment'}: raise ValueError('invalid request')
                return self.respond(200,self.server.projects.history(**p))
            if self.path=='/api/projects/load':
                if not isinstance(p,dict) or set(p)!={'project','experiment','revision'}: raise ValueError('invalid request')
                return self.respond(200,self.server.projects.load(**p))
            if self.path=='/api/recovery/create':
                if not isinstance(p,dict) or set(p)!={'plan'}: raise ValueError('invalid request')
                return self.respond(200,self.server.recovery.create(p['plan']))
            if self.path=='/api/recovery/load':
                if not isinstance(p,dict) or set(p)!={'id'}: raise ValueError('invalid request')
                return self.respond(200,self.server.recovery.load(p['id']))
            if self.path=='/api/recovery/advance':
                if not isinstance(p,dict) or set(p)!={'id','expected_sha256'}: raise ValueError('invalid request')
                return self.respond(200,self.server.recovery.advance(**p))
            if self.path=='/api/recovery/remove':
                if not isinstance(p,dict) or set(p)!={'id','expected_sha256','confirm'} or p['confirm'] is not True: raise ValueError('confirmation required')
                return self.respond(200,self.server.recovery.remove(p['id'],p['expected_sha256']))
            if self.path=='/api/workers/balance':
                if (not isinstance(p,dict) or not {'jobs','used_credits'}<=set(p)
                        or not set(p)<={'jobs','used_credits','aging_interval'}): raise ValueError('invalid request')
                return self.respond(200,balance_registered(self.server.workers,**p))
            if self.path=='/api/workers/register':
                if not isinstance(p,dict) or set(p)!={'declaration'}: raise ValueError('invalid request')
                return self.respond(200,self.server.workers.register(p['declaration']))
            if self.path=='/api/workers/refresh':
                if not isinstance(p,dict) or set(p)!={'id','expected_sha256','state'}: raise ValueError('invalid request')
                return self.respond(200,self.server.workers.refresh(**p))
            if self.path=='/api/workers/remove':
                if not isinstance(p,dict) or set(p)!={'id','expected_sha256','confirm'} or p['confirm'] is not True: raise ValueError('confirmation required')
                return self.respond(200,self.server.workers.remove(p['id'],p['expected_sha256']))
            if self.path=='/api/jobs/priority':
                if not isinstance(p,dict) or set(p)!={'id','priority'}: raise ValueError('invalid request')
                return self.respond(200,self.server.tasks.prioritize(p['id'],p['priority']))
            if self.path=='/api/jobs': return self.respond(200,self.server.tasks.enqueue(p))
            if self.path=='/api/jobs/run':
                if p!={}: raise ValueError('invalid request')
                return self.respond(200,self.server.tasks.run_next(self.server.store, events=self.server.events))
            if self.path=='/api/jobs/cancel':
                if not isinstance(p,dict) or set(p)!={'id'}: raise ValueError('invalid request')
                return self.respond(200,self.server.tasks.cancel(p['id']))
            if self.path=='/api/shutdown':
                if p!={'confirm':True} or p['confirm'] is not True: raise ValueError('confirmation required')
                self.respond(200,{'status':'stopping'})
                threading.Thread(target=self.server.shutdown,daemon=True).start()
                return
            if self.path=='/api/calculate':
                if not isinstance(p,dict) or set(p)!={'module','input'}: raise ValueError('invalid request')
                start=time.perf_counter(); r=calculate(p['module'],p['input'])
                return self.respond(200,dict(module=p['module'],result=r,ms=(time.perf_counter()-start)*1000,backend='Python'))
            if self.path=='/api/plan': return self.respond(200,self.server.store.save('plan',run_plan(p, events=self.server.events, budget=self.server.plan_budget)))
            if self.path=='/api/report':
                if not isinstance(p,list) or not 1<=len(p)<=8 or any(not isinstance(i,dict) or set(i)!={'module','input'} for i in p): raise ValueError('invalid mission')
                r=dict(date=datetime.now(timezone.utc).isoformat(),backend='python',results=[dict(module=i['module'],result=calculate(i['module'],i['input'])) for i in p])
                return self.respond(200,self.server.store.save('mission',r))
            self.respond(404,{'error':'Route inconnue'})
        except PlanBudgetError: self.respond(400,{'error':'Budget de crédits du plan dépassé'})
        except (ValueError,TypeError,ArithmeticError,RecursionError): self.respond(400,{'error':'Paramètres ou budget invalides'})
        except sqlite3.Error: self.respond(500,{'error':'Stockage indisponible'})

    def log_message(self,*args): pass


def create_server(port, path, *, plan_budget=MAX_CREDITS):
    validate_budget(plan_budget)
    store=ReportStore(path); tasks=PersistentTasks(store, budget=plan_budget); registry=ModelRegistry(store); tables=TableRegistry(store); governance=DatasetGovernance(store); workers=WorkerRegistry(store); recovery=RecoveryRegistry(store,budget=plan_budget); projects=ProjectRegistry(store)
    server=LocalHTTPServer(('127.0.0.1',port),Handler); server.store=store; server.started=time.monotonic(); server.telemetry=Telemetry(); server.tasks=tasks; server.registry=registry; server.tables=tables; server.governance=governance; server.workers=workers; server.recovery=recovery; server.projects=projects; server.events=EventJournal(); server.plan_budget=plan_budget
    return server


def open_server(port, path, next_port=False, *, plan_budget=MAX_CREDITS):
    return open_port(port, lambda candidate: create_server(candidate, path, plan_budget=plan_budget), next_port)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--version', action='version', version=RELEASE)
    parser.add_argument('--config',help='Fichier JSON de configuration explicite')
    parser.add_argument('--profile',choices=tuple(PROFILES),help='Profil de crédits scientifiques')
    parser.add_argument('--check-config',action='store_true',help='Afficher les réglages sans démarrer le serveur')
    parser.add_argument('--port',type=int,help='Port local (0 = attribution automatique)')
    parser.add_argument('--next-port',action=argparse.BooleanOptionalAction,default=None,help='Essayer jusqu’à dix ports consécutifs')
    parser.add_argument('--db',help='Chemin de la base SQLite')
    parser.add_argument('--plan-budget',type=int,help='Crédits par plan (1–128)')
    args=parser.parse_args()
    try:
        overrides = {key: getattr(args, key) for key in ('profile','port','next_port','db','plan_budget')
                     if getattr(args, key) is not None}
        config = resolve_config(read_config(args.config) if args.config is not None else {}, overrides)
        if args.check_config:
            print(json.dumps(asdict(config), indent=2, ensure_ascii=True))
            return 0
        with open_server(config.port,config.db,config.next_port,plan_budget=config.plan_budget) as server:
            print(f'OMEGA Studio {RELEASE} : http://127.0.0.1:{server.server_port}',flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (ValueError,OSError,sqlite3.Error) as exc:
        parser.exit(1,f'OMEGA : {exc}\n')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
