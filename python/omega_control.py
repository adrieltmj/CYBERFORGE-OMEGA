"""Loopback-only scientific control bus for the cockpit and structured plans."""
import argparse
import base64
import errno
import threading
import hashlib
import json
import math
import os
import sqlite3
import socket
import time
from contextlib import closing
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from socketserver import ThreadingMixIn, TCPServer
from pathlib import Path
from omega_telemetry import Telemetry, resident_bytes
from omega_hardware_live import HardwareSampler
from omega_autotune import AutoTuner
from omega_compute_cache import ComputeCache
from omega_resources import MAX_CREDITS, PlanBudgetError, estimate_validated, validate_budget
from omega_events import EventJournal
from omega_updates import check_update
from omega_benchmark import benchmark
from omega_catalog import catalog
from omega_knowledge import search_reports, predict_saved
from omega_evidence import EvidenceStore
from omega_oracle import audit_saved,audit_report
from omega_gpu import gpu_capabilities,gpu_benchmark,gpu_matmul_preview
from omega_cpu_policy import check_admission
from omega_registry import ModelRegistry
from omega_model_assessment import evaluate_registered,promotion_preview
from omega_verified_knowledge import verified_search
from omega_projects import ProjectStore
from omega_extensions import create_recipe,preview_recipe
from omega_project_bundle import export_project,preview_project,import_project
from omega_data_exchange import preview_csv
from omega_integration import integration_contract
from omega_titan import capabilities, compare_backends
from omega_titan_infinity import ComputeApprovals,run as titan_compute_run
from omega_titan_parallel import preview as titan_parallel_preview,run as titan_parallel_run
from omega_titan_acceleration import preview as titan_gpu_preview,run as titan_gpu_run
from omega_titan_scalable import ScalableStore,preview as titan_scale_preview
from omega_titan_adaptive import AdaptiveMatrix
from omega_titan_resources import preview as titan_resource_preview,run as titan_resource_run
from omega_titan_validation import preview as titan_validation_preview,run as titan_validation_run
from omega_titan_industrial import IndustrialDispatch,inventory as titan_industrial_inventory
from omega_athena_learning import LearningStore
from omega_athena_acquisition import AcquisitionStore
from omega_athena_sources import SourceChecks
from omega_athena_memory import KnowledgeMemory
from omega_athena_errors import ErrorLessons
from omega_athena_evaluation import SelfEvaluation
from omega_athena_skills import preview as athena_skill_preview,run as athena_skill_run
from omega_athena_research import preview as athena_research_preview,run as athena_research_run
from omega_athena_improvement import ImprovementStore
from omega_unified_intelligence import UnifiedMissions,inventory as unified_inventory
from omega_atlas import analyze_plan
from omega_scheduler import preview_schedule, run_parallel_plan
from omega_creation import skills_catalog, design_goal
from omega_scientific_assistant import (diagnose_goal,compare_designs,review_design,
                                         retained_report,ScientificMemory)
from omega_backup import verify_database,validate_report_structure
from omega_aegis import allowed_headers,read_payload
from omega_diagnostics import diagnostics
from omega_cpu_policy import AdmissionPaused
from omega_persistent_tasks import PersistentTasks
from omega_workbench import canonical, run_plan, verify_report, describe, dot, polynomial, vector, validate_plan

STUDIO = Path(__file__).resolve().parents[1] / 'studio'
from omega_version import PRODUCT_VERSION as RELEASE
from omega_logos import capabilities as logos_capabilities,preview_proposal,ask as logos_ask
from omega_scale import estimate_scale
from omega_prometheus_extreme import NeuralStore,prepare_training
from omega_neural_hardware import preview_adaptive,run_adaptive
from omega_neural_dataset import DatasetStore,prepare_dataset,training_spec
from omega_neural_transformer import prepare as transformer_preview,train as transformer_train,predict as transformer_predict
from omega_neural_language import prepare_language,train_language,generate as language_generate,test_language
from omega_neural_checkpoint import CheckpointStore,preview as checkpoint_preview,summary as checkpoint_summary
from omega_neural_distributed import preview as distributed_preview,run as distributed_run
from omega_neural_external import inventory as external_inventory,preview as external_preview,run as external_run
from omega_neural_continual import ContinualStore,summary as continual_summary
from omega_neural_missions import NeuralMissions,run as neural_mission_run
from omega_logos_problem import prepare_prompt,compare_problem,review_problem
from omega_logos_tools import ToolApprovals,execute_approved,synthesis_prompt
from omega_logos_critique import parse_claims,review_claims,correction_prompt
from omega_logos_agents import configuration as team_configuration,preview_team,run_team
from omega_logos_memory import LogosMemory
from omega_logos_strategy import choose_strategy
from omega_logos_benchmark import BenchmarkStore,preview as benchmark_preview,run_benchmark
from omega_logos_orchestrator import Missions,run_mission
from omega_genesis import HypothesisStore,parse_hypothesis,preview as genesis_preview,draft_prompt as genesis_prompt
from omega_genesis_model import parse_model,preview_model,evaluate_model
from omega_genesis_dimensions import check_dimensions,evaluate_physical
from omega_genesis_experiment import ExperimentStore,parse_design,prepare_design
from omega_genesis_simulation import SimulationStore
from omega_genesis_comparison import compare_retained
from omega_genesis_counterexample import prepare_search,run_search
from omega_genesis_optimization import prepare_optimization,run_optimization
from omega_genesis_reproducibility import ReproducibilityStore,_summary as replay_summary
from omega_genesis_research import ResearchCampaigns,run_campaign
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
        if kind not in ('mission', 'plan', 'benchmark'):
            raise ValueError('invalid report')
        if kind=='plan': validate_report_structure(value)
        payload = canonical(value)
        digest = hashlib.sha256(payload.encode()).hexdigest()
        db.execute('INSERT INTO omega_reports(kind,payload,digest) VALUES (?,?,?)', (kind,payload,digest))
        db.execute('DELETE FROM omega_reports WHERE kind=? AND seq NOT IN (SELECT seq FROM omega_reports WHERE kind=? ORDER BY seq DESC LIMIT ?)', (kind,kind,RETENTION))

    def history(self, kind):
        if kind not in ('mission', 'plan', 'benchmark'):
            raise ValueError('invalid report kind')
        with closing(self.connect()) as db:
            rows = db.execute('SELECT payload,digest FROM omega_reports WHERE kind=? ORDER BY seq DESC LIMIT ?', (kind,RETENTION)).fetchall()
        result = []
        for payload,digest in reversed(rows):
            if hashlib.sha256(payload.encode()).hexdigest() != digest:
                raise ValueError('report checksum mismatch')
            value = json.loads(payload)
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
        self.close_connection=True
        self.send_response(status)
        for key,value in {'Connection':'close','Referrer-Policy':'no-referrer','Content-Type':('text/html' if html else 'application/json')+'; charset=utf-8','Content-Length':str(len(data)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}.items():
            self.send_header(key,value)
        self.end_headers(); self.wfile.write(data)

    def allowed(self, post=False):
        if not allowed_headers(self.headers,self.server.server_port,post):return False
        token=getattr(self.server,'android_token',None)
        if token is None:return True
        from omega_android_diagnostics import session_matches
        return session_matches(self.headers,token)

    def do_GET(self):
        if not self.allowed(): return self.respond(403,{'error':'Origine refusée'})
        if self.path == '/api/live':
            if not self.allowed(): return self.respond(403,{'error':'Origine refusée'})
            with self.server.live_lock:
                tune=self.server.autotune.snapshot()
                data = dict(schema=1, telemetry=self.server.live_telemetry.sample(self.server.store.path),
                            journal=self.server.events.snapshot(),hardware=tune['sensors'],autotune=tune)
            return self.respond(200,data)
        if not self.server.operation_lock.acquire(timeout=.1):
            return self.respond(503,{'error':'Moteur occupé'})
        try:
            return self._get_serial()
        finally:
            self.server.operation_lock.release()

    def _get_serial(self):
        if not self.allowed(): return self.respond(403,{'error':'Origine refusée'})
        try:
            studio=getattr(self.server,'android_studio',STUDIO)
            if self.path=='/api/android/diagnostics':
                report=getattr(self.server,'android_diagnostics',None)
                return self.respond(200,report) if report is not None else self.respond(404,{'error':'Android diagnostic unavailable'})
            pages={'/':'index.html','/workbench':'workbench.html','/atelier':'atelier.html'}
            if self.path in pages:
                return self.respond(200,(studio/pages[self.path]).read_bytes(),True)
            if self.path=='/api/earth-texture':
                with (studio/'earth.b64').open('rb') as texture:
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
                return self.respond(200,{'checksums':'verified','report_counts':audit['reports'],'queued_tasks':audit['queued_tasks'],'finished_tasks':audit['finished_tasks'],'models':audit['models']})
            if self.path=='/api/cache': return self.respond(200,self.server.compute_cache.status(self.server.autotune.snapshot()['profile']))
            if self.path=='/api/thermal': return self.respond(200,self.server.autotune.snapshot()['thermal'])
            if self.path=='/api/energy': return self.respond(200,self.server.autotune.snapshot())
            if self.path=='/api/autotune': return self.respond(200,self.server.autotune.snapshot())
            if self.path=='/api/gpu': return self.respond(200,gpu_capabilities())
            if self.path=='/api/hardware': return self.respond(200,capabilities())
            if self.path=='/api/projects': return self.respond(200,self.server.projects.list())
            if self.path=='/api/registry': return self.respond(200,self.server.registry.list())
            if self.path=='/api/events': return self.respond(200,self.server.events.snapshot())
            if self.path=='/api/catalog': return self.respond(200,catalog())
            if self.path=='/api/integration': return self.respond(200,integration_contract(self.server.autotune.snapshot(),self.server.plan_budget))
            if self.path=='/api/diagnostics': return self.respond(200,diagnostics(self.server.store,studio,self.server.autotune.snapshot()))
            if self.path=='/api/creation/skills': return self.respond(200,skills_catalog())
            if self.path=='/api/logos/capabilities': return self.respond(200,logos_capabilities())
            if self.path=='/api/logos/team/configuration': return self.respond(200,team_configuration())
            if self.path=='/api/recovery':
                from omega_aegis_recovery import inventory
                return self.respond(200,inventory(self.server.tasks))
            if self.path=='/api/jobs': return self.respond(200,self.server.tasks.snapshot())
            if self.path=='/api/benchmarks': return self.respond(200,self.server.store.history('benchmark'))
            if self.path in ('/api/history','/api/plans'):
                return self.respond(200,self.server.store.history('mission' if self.path=='/api/history' else 'plan'))
            self.respond(404,{'error':'Route inconnue'})
        except (ValueError,TypeError,ArithmeticError,RecursionError,OSError,sqlite3.Error): self.respond(500,{'error':'Lecture ou intégrité du stockage impossible'})

    def do_POST(self):
        if not self.allowed(True): return self.respond(403,{'error':'Origine refusée'})
        try:
            p=read_payload(self.headers,self.rfile,self.connection,MAX_BODY)
        except TimeoutError:
            return self.respond(408,{'error':'Délai de réception dépassé'})
        except (ValueError,TypeError,ArithmeticError,RecursionError,UnicodeError):
            return self.respond(400,{'error':'Requête JSON invalide'})
        except OSError:
            self.close_connection=True
            return
        if self.path=='/api/logos/chat': return self._logos_chat(p)
        if self.path=='/api/logos/team/run': return self._logos_team(p)
        if self.path=='/api/logos/benchmark/run': return self._logos_benchmark(p)
        if self.path=='/api/logos/mission/run': return self._logos_mission(p)
        if not self.server.operation_lock.acquire(timeout=.1):
            return self.respond(503,{'error':'Moteur occupé'})
        try:
            return self._post_serial(p)
        finally:
            self.server.operation_lock.release()

    def _logos_chat(self,p):
        # External model latency must not occupy the scientific operation lock.
        if not isinstance(p,dict) or set(p)!={'provider','model','question','history','confirm','max_tokens'}:
            return self.respond(400,{'error':'Requête LOGOS invalide'})
        if not self.server.logos_lock.acquire(blocking=False):
            return self.respond(503,{'error':'Une requête LOGOS est déjà en cours'})
        try:
            result=logos_ask(**p)
            return self.respond(200,result)
        except (ValueError,TypeError,ArithmeticError,RecursionError,UnicodeError):
            return self.respond(400,{'error':'LOGOS : vérifier le modèle, les paramètres, la clé ou la disponibilité du fournisseur'})
        finally:
            self.server.logos_lock.release()

    def _logos_team(self,p):
        if not isinstance(p,dict) or set(p)!={'provider','model','question','roles','total_tokens','team_sha256','confirm'}:
            return self.respond(400,{'error':'Requête équipe LOGOS invalide'})
        if not self.server.logos_lock.acquire(blocking=False):
            return self.respond(503,{'error':'Une requête LOGOS est déjà en cours'})
        try:
            return self.respond(200,run_team(**p))
        except (ValueError,TypeError,ArithmeticError,RecursionError,UnicodeError):
            return self.respond(400,{'error':'Équipe LOGOS : paramètres, budget ou autorisation invalides'})
        finally:
            self.server.logos_lock.release()

    def _logos_benchmark(self,p):
        if not isinstance(p,dict) or set(p)!={'provider','model','seed','count','mode','max_tokens','benchmark_sha256','confirm'}:
            return self.respond(400,{'error':'Configuration benchmark invalide'})
        if not self.server.logos_lock.acquire(blocking=False):
            return self.respond(503,{'error':'Une requête LOGOS est déjà en cours'})
        try:
            result=run_benchmark(**p)
            # Preserve measured results in the response even if retention is full.
            try:
                self.server.logos_bench.save(result);saved=True
            except (ValueError,sqlite3.Error):
                saved=False
            return self.respond(200,dict(result=result,saved=saved))
        except (ValueError,TypeError,ArithmeticError,RecursionError,UnicodeError):
            return self.respond(400,{'error':'Benchmark : paramètres, budget ou autorisation invalides'})
        finally:
            self.server.logos_lock.release()

    def _logos_mission(self,p):
        if not isinstance(p,dict) or set(p)!={'ticket','mission_sha256','confirm'}:
            return self.respond(400,{'error':'Mission LOGOS invalide'})
        try:
            action=self.server.logos_missions.action(p['ticket'],p['mission_sha256'],p['confirm'])
        except (ValueError,TypeError):
            return self.respond(400,{'error':'Autorisation de mission invalide'})
        lock=self.server.logos_lock if action in ('single_model','multi_role_review') else self.server.operation_lock
        if not lock.acquire(blocking=False):
            return self.respond(503,{'error':'Moteur occupé'})
        try:
            return self.respond(200,run_mission(self.server.logos_missions,self.server,**p))
        except (ValueError,TypeError,ArithmeticError,RecursionError,UnicodeError):
            return self.respond(400,{'error':'Mission interrompue ou modifiée. Préparez une nouvelle mission.'})
        except sqlite3.Error:
            return self.respond(500,{'error':'Stockage indisponible'})
        finally:
            lock.release()

    def _post_serial(self,p):
        if not self.allowed(True): return self.respond(403,{'error':'Origine refusée'})
        try:
            if self.path=='/api/extensions/create':
                if not isinstance(p,dict) or set(p)!={'name','version','plan'}: raise ValueError('invalid recipe request')
                return self.respond(200,create_recipe(**p))
            if self.path=='/api/extensions/preview':
                if not isinstance(p,dict) or set(p)!={'recipe'}: raise ValueError('invalid recipe preview')
                return self.respond(200,preview_recipe(p['recipe'],self.server.plan_budget))
            if self.path=='/api/data/csv-preview':
                if not isinstance(p,dict) or set(p)!={'text','delimiter','header','mode'}: raise ValueError('invalid CSV request')
                return self.respond(200,preview_csv(**p))
            if self.path=='/api/projects/bundle-export':
                if not isinstance(p,dict) or set(p)!={'key'}: raise ValueError('invalid export request')
                return self.respond(200,export_project(self.server.projects,p['key']))
            if self.path=='/api/projects/bundle-preview':
                if not isinstance(p,dict) or set(p)!={'bundle'}: raise ValueError('invalid bundle preview')
                return self.respond(200,preview_project(p['bundle']))
            if self.path=='/api/projects/bundle-import':
                if not isinstance(p,dict) or set(p)!={'bundle','confirm'}: raise ValueError('invalid bundle import')
                return self.respond(200,import_project(self.server.projects,**p))
            if self.path.startswith('/api/projects/'):
                routes={'/api/projects/read':({'key'},self.server.projects.read),
                        '/api/projects/create':({'parent','kind','name','content'},self.server.projects.create),
                        '/api/projects/update':({'key','revision','name','content'},self.server.projects.update),
                        '/api/projects/delete':({'key','revision','confirm'},self.server.projects.delete)}
                route=routes.get(self.path)
                if route is None: return self.respond(404,{'error':'Route inconnue'})
                if not isinstance(p,dict) or set(p)!=route[0]: raise ValueError('invalid project request')
                try: return self.respond(200,route[1](**p))
                except ValueError as exc: return self.respond(400,{'error':str(exc)})
            if self.path=='/api/hypercore/threads/preview':
                from omega_hypercore_threads import preview
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid native thread preview')
                return self.respond(200,preview(p['spec'],self.server.autotune.snapshot()))
            if self.path=='/api/hypercore/threads/run':
                from omega_hypercore_threads import run
                if not isinstance(p,dict) or set(p)!={'spec','execution_sha256','confirm'}:raise ValueError('invalid native thread request')
                return self.respond(200,run(self.server.autotune,**p))
            if self.path=='/api/hypercore/gpu/inspect':
                from omega_hypercore_gpu import inspect
                if not isinstance(p,dict) or set(p)!={'device','memory_mib'}:raise ValueError('invalid GPU inspection request')
                return self.respond(200,inspect(self.server.autotune.snapshot(),**p))
            if self.path=='/api/hypercore/gpu/qualify':
                from omega_hypercore_gpu import qualify
                if not isinstance(p,dict) or set(p)!={'device','memory_mib','qualification_sha256','confirm'}:raise ValueError('invalid GPU qualification request')
                return self.respond(200,qualify(self.server.autotune,**p))
            if self.path=='/api/gpu/preview':
                if not isinstance(p,dict) or set(p)!={'rows','inner','cols','memory_mib'}: raise ValueError('invalid GPU preview request')
                return self.respond(200,gpu_matmul_preview(**p))
            if self.path=='/api/gpu/benchmark':
                if not isinstance(p,dict) or set(p)!={'size','repeats','device','memory_mib'}: raise ValueError('invalid GPU benchmark request')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,gpu_benchmark(**p))
            if self.path=='/api/backend-comparison':
                if not isinstance(p,dict) or set(p)!={'repeats'}: raise ValueError('invalid request')
                return self.respond(200,compare_backends(p['repeats']))
            if self.path=='/api/registry/pin':
                if not isinstance(p,dict) or set(p)!={'report_sha256','operation_id'}: raise ValueError('invalid request')
                return self.respond(200,self.server.registry.pin(**p))
            if self.path=='/api/registry/predict':
                if not isinstance(p,dict) or set(p)!={'id','rows'}: raise ValueError('invalid request')
                return self.respond(200,self.server.registry.predict(p['id'],p['rows']))
            if self.path=='/api/registry/evaluate':
                if not isinstance(p,dict) or set(p)!={'id','rows','labels'}: raise ValueError('invalid evaluation request')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,evaluate_registered(self.server.registry,p['id'],p['rows'],p['labels']))
            if self.path=='/api/registry/promotion-preview':
                if not isinstance(p,dict) or set(p)!={'baseline_id','candidate_id','rows','labels','min_loss_improvement','max_accuracy_drop'}: raise ValueError('invalid promotion request')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,promotion_preview(self.server.registry,**p))
            if self.path=='/api/knowledge/verified-search':
                if not isinstance(p,dict) or set(p)!={'operation','limit'}: raise ValueError('invalid knowledge request')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,verified_search(self.server.store,**p))
            if self.path=='/api/registry/compare':
                if not isinstance(p,dict) or set(p)!={'ids','rows','labels'}: raise ValueError('invalid request')
                return self.respond(200,self.server.registry.compare(**p))
            if self.path=='/api/registry/remove':
                if not isinstance(p,dict) or set(p)!={'id','confirm'} or p['confirm'] is not True: raise ValueError('confirmation required')
                return self.respond(200,self.server.registry.remove(p['id']))
            if self.path=='/api/oracle/verify':
                if not isinstance(p,dict): raise ValueError('invalid verification request')
                if set(p)=={'report_sha256'}: value=audit_saved(self.server.store,p['report_sha256'])
                elif set(p)=={'evidence_id'}: value=audit_report(self.server.evidence.get(p['evidence_id'])['source'])
                else: raise ValueError('invalid verification source')
                return self.respond(200,value)
            if self.path=='/api/omega/unified/inventory':
                if p!={}:raise ValueError('invalid unified inventory')
                return self.respond(200,unified_inventory())
            if self.path=='/api/omega/unified/prepare':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid unified preparation')
                return self.respond(200,self.server.unified_missions.prepare(self.server,p['spec']))
            if self.path=='/api/omega/unified/run':
                if not isinstance(p,dict) or set(p)!={'ticket','approval_sha256','confirm'}:raise ValueError('invalid unified execution')
                return self.respond(200,self.server.unified_missions.run(self.server,**p))
            if self.path.startswith('/api/athena/improvement/'):
                i=self.server.athena_improvement
                routes={'/api/athena/improvement/preview':({'target','action','expected_revision'},i.preview),
                        '/api/athena/improvement/register':({'target','action','expected_revision','expected_sha256','confirm'},i.register),
                        '/api/athena/improvement/history':(set(),i.history)}
                if self.path not in routes:raise ValueError('unknown improvement route')
                fields,action=routes[self.path]
                if not isinstance(p,dict) or set(p)!=fields:raise ValueError('invalid improvement request')
                return self.respond(200,action(self.server.autotune,**p))
            if self.path=='/api/athena/research/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid research preview')
                return self.respond(200,athena_research_preview(self.server,p['spec']))
            if self.path=='/api/athena/research/run':
                if not isinstance(p,dict) or set(p)!={'spec','approval_sha256','confirm'}:raise ValueError('invalid research execution')
                return self.respond(200,athena_research_run(self.server,**p))
            if self.path=='/api/athena/skills/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid skill preview')
                return self.respond(200,athena_skill_preview(self.server,p['spec']))
            if self.path=='/api/athena/skills/run':
                if not isinstance(p,dict) or set(p)!={'spec','approval_sha256','confirm'}:raise ValueError('invalid skill execution')
                return self.respond(200,athena_skill_run(self.server,**p))
            if self.path.startswith('/api/athena/evaluation/'):
                e=self.server.athena_evaluation
                routes={'/api/athena/evaluation/preview':({'seed','rounds'},e.preview),
                        '/api/athena/evaluation/run':({'seed','rounds','approval_sha256','confirm'},e.run),
                        '/api/athena/evaluation/history':(set(),e.history),
                        '/api/athena/evaluation/read':({'key'},e.read),
                        '/api/athena/evaluation/compare':({'baseline','candidate'},e.compare)}
                if self.path not in routes:raise ValueError('unknown evaluation route')
                fields,action=routes[self.path]
                if not isinstance(p,dict) or set(p)!=fields:raise ValueError('invalid evaluation request')
                return self.respond(200,action(self.server.autotune,**p))
            if self.path.startswith('/api/athena/errors/'):
                e=self.server.athena_errors
                routes={'/api/athena/errors/preview':({'refs'},e.preview),
                        '/api/athena/errors/register':({'refs','expected_sha256','confirm'},e.register),
                        '/api/athena/errors/history':(set(),e.history),
                        '/api/athena/errors/read':({'key'},e.read),
                        '/api/athena/errors/preflight':({'plan'},e.preflight)}
                if self.path not in routes:raise ValueError('unknown error learning route')
                fields,action=routes[self.path]
                if not isinstance(p,dict) or set(p)!=fields:raise ValueError('invalid error learning request')
                return self.respond(200,action(self.server.autotune,**p))
            if self.path.startswith('/api/athena/memory/'):
                m=self.server.athena_memory
                routes={'/api/athena/memory/preview':({'ref','labels','enabled','expected_revision'},m.preview),
                        '/api/athena/memory/register':({'ref','labels','enabled','expected_revision','expected_sha256','confirm'},m.register),
                        '/api/athena/memory/search':({'query','kind','include_disabled','limit'},m.search),
                        '/api/athena/memory/read':({'node'},m.read)}
                if self.path not in routes:raise ValueError('unknown memory route')
                fields,action=routes[self.path]
                if not isinstance(p,dict) or set(p)!=fields:raise ValueError('invalid memory request')
                return self.respond(200,action(self.server.autotune,**p))
            if self.path.startswith('/api/athena/sources/'):
                s=self.server.athena_sources
                routes={'/api/athena/sources/preview':({'refs'},s.preview),
                        '/api/athena/sources/register':({'refs','expected_sha256','confirm'},s.register),
                        '/api/athena/sources/history':(set(),s.history),
                        '/api/athena/sources/read':({'key'},s.get)}
                if self.path not in routes:raise ValueError('unknown source check route')
                fields,action=routes[self.path]
                if not isinstance(p,dict) or set(p)!=fields:raise ValueError('invalid source check request')
                return self.respond(200,action(self.server.autotune,**p))
            if self.path.startswith('/api/athena/acquisition/'):
                a=self.server.athena_acquisition
                routes={'/api/athena/acquisition/search':({'provider','query','limit','confirm'},lambda **kw:a.search(self.server.autotune,**kw)),
                        '/api/athena/acquisition/register':({'ticket','expected_sha256','confirm'},lambda **kw:a.register(self.server.autotune,**kw)),
                        '/api/athena/acquisition/history':(set(),a.history),
                        '/api/athena/acquisition/read':({'key'},a.get)}
                if self.path not in routes:raise ValueError('unknown acquisition route')
                fields,action=routes[self.path]
                if not isinstance(p,dict) or set(p)!=fields:raise ValueError('invalid acquisition request')
                return self.respond(200,action(**p))
            if self.path.startswith('/api/athena/learning/'):
                learning=self.server.athena_learning
                routes={'/api/athena/learning/preview':({'report_sha256','operation_id'},learning.preview),
                        '/api/athena/learning/register':({'report_sha256','operation_id','candidate_sha256','confirm'},learning.register),
                        '/api/athena/learning/history':(set(),learning.history),
                        '/api/athena/learning/activate':({'topic','target','expected_active','confirm'},learning.activate),
                        '/api/athena/learning/recall':({'operation','parameters'},learning.recall)}
                if self.path not in routes:raise ValueError('unknown learning route')
                fields,action=routes[self.path]
                if not isinstance(p,dict) or set(p)!=fields:raise ValueError('invalid learning request')
                return self.respond(200,action(self.server.autotune,**p))
            if self.path.startswith('/api/evidence/'):
                routes={'/api/evidence/preview':({'report_sha256','criteria'},self.server.evidence.preview),
                        '/api/evidence/archive':({'report_sha256','title','tags','criteria'},self.server.evidence.archive),
                        '/api/evidence/read':({'key'},self.server.evidence.get),
                        '/api/evidence/search':({'query','accepted_only'},self.server.evidence.search),
                        '/api/evidence/compare':({'ids'},self.server.evidence.compare),
                        '/api/evidence/remove':({'key','confirm'},self.server.evidence.remove)}
                route=routes.get(self.path)
                if route is None: return self.respond(404,{'error':'Route inconnue'})
                if not isinstance(p,dict) or set(p)!=route[0]: raise ValueError('invalid evidence request')
                return self.respond(200,route[1](**p))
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
                return self.respond(200,result)
            if self.path=='/api/logos/problem/prepare':
                if not isinstance(p,dict) or set(p)!={'objective','modules'}:
                    raise ValueError('invalid problem prompt')
                return self.respond(200,prepare_prompt(**p))
            if self.path=='/api/logos/problem/compare':
                if not isinstance(p,dict) or set(p)!={'problem'}:
                    raise ValueError('invalid problem comparison')
                return self.respond(200,compare_problem(p['problem'],self.server.plan_budget))
            if self.path=='/api/logos/problem/review':
                if not isinstance(p,dict) or set(p)!={'problem','reports'} or not isinstance(p['reports'],dict) or not 2<=len(p['reports'])<=4:
                    raise ValueError('invalid problem review')
                check_admission(self.server.autotune.snapshot())
                reports={key:retained_report(self.server.store,sha) for key,sha in p['reports'].items()}
                return self.respond(200,review_problem(p['problem'],reports,self.server.plan_budget))
            if self.path in ('/api/logos/critique/review','/api/logos/critique/correction'):
                if not isinstance(p,dict) or set(p)!={'report_sha256','text'}:
                    raise ValueError('invalid critique request')
                check_admission(self.server.autotune.snapshot())
                envelope=retained_report(self.server.store,p['report_sha256'])
                claims=parse_claims(p['text'])
                action=review_claims if self.path.endswith('/review') else correction_prompt
                return self.respond(200,action(envelope,claims))
            if self.path=='/api/logos/tools/prepare':
                if not isinstance(p,dict) or set(p)!={'text'}: raise ValueError('invalid tool proposal')
                return self.respond(200,self.server.tool_approvals.prepare(p['text'],self.server.plan_budget))
            if self.path=='/api/logos/tools/execute':
                if not isinstance(p,dict) or set(p)!={'ticket','plan_sha256','confirm'}:
                    raise ValueError('invalid tool approval')
                return self.respond(200,execute_approved(self.server.tool_approvals,self.server.store,
                    self.server.autotune,budget=self.server.plan_budget,events=self.server.events,**p))
            if self.path=='/api/logos/tools/synthesis':
                if not isinstance(p,dict) or set(p)!={'report_sha256'}: raise ValueError('invalid synthesis request')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,synthesis_prompt(retained_report(self.server.store,p['report_sha256'])))
            if self.path=='/api/logos/memory/archive':
                if not isinstance(p,dict) or set(p)!={'title','tags','report_sha256','text','confirm'}:
                    raise ValueError('invalid memory archive')
                if p['confirm'] is not True: raise ValueError('retention consent required')
                check_admission(self.server.autotune.snapshot())
                envelope=retained_report(self.server.store,p['report_sha256'])
                return self.respond(200,self.server.logos_memory.archive(p['title'],p['tags'],envelope,parse_claims(p['text']),p['confirm']))
            if self.path=='/api/logos/memory/search':
                if not isinstance(p,dict) or set(p)!={'query'}: raise ValueError('invalid memory query')
                return self.respond(200,self.server.logos_memory.search(p['query']))
            if self.path=='/api/logos/memory/recall':
                if not isinstance(p,dict) or set(p)!={'key'}: raise ValueError('invalid memory recall')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,self.server.logos_memory.recall(p['key']))
            if self.path=='/api/logos/memory/context':
                if not isinstance(p,dict) or set(p)!={'keys','objective'}: raise ValueError('invalid memory context')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,self.server.logos_memory.context(**p))
            if self.path=='/api/logos/memory/remove':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}: raise ValueError('invalid memory removal')
                return self.respond(200,self.server.logos_memory.remove(**p))
            if self.path=='/api/logos/benchmark/preview':
                if not isinstance(p,dict) or set(p)!={'provider','model','seed','count','mode','max_tokens'}:
                    raise ValueError('invalid benchmark preview')
                return self.respond(200,benchmark_preview(**p))
            if self.path=='/api/logos/benchmark/history':
                if p!={}: raise ValueError('invalid benchmark history')
                return self.respond(200,dict(records=self.server.logos_bench.history(),comparison=self.server.logos_bench.compare()))
            if self.path=='/api/logos/benchmark/remove':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}: raise ValueError('invalid benchmark removal')
                return self.respond(200,self.server.logos_bench.remove(**p))
            if self.path=='/api/genesis/research/prepare':
                return self.respond(200,self.server.genesis_campaigns.prepare(self.server,p))
            if self.path=='/api/genesis/research/run':
                if not isinstance(p,dict) or set(p)!={'ticket','campaign_sha256','confirm'}:raise ValueError('invalid campaign authorization')
                return self.respond(200,run_campaign(self.server,**p))
            if self.path=='/api/genesis/reproducibility/run':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}:raise ValueError('invalid replay request')
                return self.respond(200,self.server.genesis_replays.run(self.server.genesis_simulations,self.server.autotune,**p))
            if self.path=='/api/genesis/reproducibility/history':
                if p!={}:raise ValueError('invalid replay history')
                return self.respond(200,self.server.genesis_replays.history())
            if self.path=='/api/genesis/reproducibility/read':
                if not isinstance(p,dict) or set(p)!={'key'}:raise ValueError('invalid replay read')
                return self.respond(200,replay_summary(self.server.genesis_replays.get(p['key'])))
            if self.path=='/api/genesis/reproducibility/dossier':
                if not isinstance(p,dict) or set(p)!={'key'}:raise ValueError('invalid replay dossier request')
                return self.respond(200,self.server.genesis_replays.get(p['key']))
            if self.path=='/api/genesis/reproducibility/remove':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}:raise ValueError('invalid replay removal')
                return self.respond(200,self.server.genesis_replays.remove(**p))
            if self.path in ('/api/genesis/optimization/preview','/api/genesis/optimization/run'):
                running=self.path.endswith('/run')
                expected={'spec','optimization_sha256','confirm'} if running else {'spec'}
                if not isinstance(p,dict) or set(p)!=expected or not isinstance(p['spec'],dict):raise ValueError('invalid optimization request')
                key=p['spec'].get('hypothesis_id')
                if key is not None:self.server.genesis.get(key)
                if running:
                    check_admission(self.server.autotune.snapshot())
                    return self.respond(200,run_optimization(**p,admit=lambda:check_admission(self.server.autotune.snapshot())))
                return self.respond(200,prepare_optimization(p['spec']))
            if self.path in ('/api/genesis/counterexample/preview','/api/genesis/counterexample/run'):
                running=self.path.endswith('/run')
                expected={'spec','search_sha256','confirm'} if running else {'spec'}
                if not isinstance(p,dict) or set(p)!=expected or not isinstance(p['spec'],dict):raise ValueError('invalid counterexample request')
                key=p['spec'].get('hypothesis_id')
                if key is not None:self.server.genesis.get(key)
                if running:
                    check_admission(self.server.autotune.snapshot())
                    return self.respond(200,run_search(**p,admit=lambda:check_admission(self.server.autotune.snapshot())))
                return self.respond(200,prepare_search(p['spec']))
            if self.path=='/api/genesis/comparison/review':
                if not isinstance(p,dict) or set(p)!={'keys'}:raise ValueError('invalid simulation comparison')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,compare_retained(self.server.genesis_simulations,p['keys']))
            if self.path=='/api/genesis/simulation/run':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}:raise ValueError('invalid simulation request')
                return self.respond(200,self.server.genesis_simulations.run(self.server.genesis_experiments,self.server.autotune,**p))
            if self.path=='/api/genesis/simulation/history':
                if p!={}:raise ValueError('invalid simulation history')
                return self.respond(200,self.server.genesis_simulations.history())
            if self.path=='/api/genesis/simulation/read':
                if not isinstance(p,dict) or set(p)!={'key'}:raise ValueError('invalid simulation read')
                return self.respond(200,self.server.genesis_simulations.get(p['key']))
            if self.path=='/api/genesis/simulation/remove':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}:raise ValueError('invalid simulation removal')
                return self.respond(200,self.server.genesis_simulations.remove(**p))
            if self.path=='/api/genesis/experiment/preview':
                if not isinstance(p,dict) or set(p)!={'text'}:raise ValueError('invalid experiment preview')
                design=parse_design(p['text'])
                r=prepare_design(design)
                if r['design']['hypothesis_id'] is not None:self.server.genesis.get(r['design']['hypothesis_id'])
                return self.respond(200,r)
            if self.path=='/api/genesis/experiment/register':
                if not isinstance(p,dict) or set(p)!={'text','expected_id','confirm'}:raise ValueError('invalid experiment registration')
                return self.respond(200,self.server.genesis_experiments.register(parse_design(p['text']),p['expected_id'],p['confirm']))
            if self.path=='/api/genesis/experiment/history':
                if p!={}:raise ValueError('invalid experiment history')
                return self.respond(200,self.server.genesis_experiments.history())
            if self.path=='/api/genesis/experiment/read':
                if not isinstance(p,dict) or set(p)!={'key'}:raise ValueError('invalid experiment read')
                return self.respond(200,self.server.genesis_experiments.get(p['key']))
            if self.path=='/api/genesis/experiment/remove':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}:raise ValueError('invalid experiment removal')
                return self.respond(200,self.server.genesis_experiments.remove(**p))
            if self.path in ('/api/genesis/dimensions/check','/api/genesis/dimensions/evaluate'):
                evaluation=self.path.endswith('/evaluate')
                expected={'text','hypothesis_id','points','model_sha256','dimensions_sha256','confirm'} if evaluation else {'text','hypothesis_id'}
                if not isinstance(p,dict) or set(p)!=expected:raise ValueError('invalid dimensions request')
                key=p['hypothesis_id']
                if key is not None:self.server.genesis.get(key)
                model=parse_model(p['text'])
                if evaluation:
                    check_admission(self.server.autotune.snapshot())
                    return self.respond(200,evaluate_physical(model,p['points'],p['model_sha256'],p['dimensions_sha256'],p['confirm'],key))
                return self.respond(200,check_dimensions(model,key))
            if self.path in ('/api/genesis/model/preview','/api/genesis/model/evaluate'):
                evaluation=self.path.endswith('/evaluate')
                expected={'text','hypothesis_id','points','model_sha256','confirm'} if evaluation else {'text','hypothesis_id'}
                if not isinstance(p,dict) or set(p)!=expected:raise ValueError('invalid model request')
                key=p['hypothesis_id']
                if key is not None:self.server.genesis.get(key)
                model=parse_model(p['text'])
                if evaluation:
                    check_admission(self.server.autotune.snapshot())
                    return self.respond(200,evaluate_model(model,p['points'],p['model_sha256'],p['confirm'],key))
                return self.respond(200,preview_model(model,key))
            if self.path=='/api/genesis/draft':
                if not isinstance(p,dict) or set(p)!={'objective','modules'}:raise ValueError('invalid hypothesis draft')
                return self.respond(200,genesis_prompt(**p))
            if self.path=='/api/genesis/preview':
                if not isinstance(p,dict) or set(p)!={'text'}:raise ValueError('invalid hypothesis preview')
                return self.respond(200,genesis_preview(parse_hypothesis(p['text']),self.server.plan_budget))
            if self.path=='/api/genesis/register':
                if not isinstance(p,dict) or set(p)!={'text','expected_id','confirm'}:raise ValueError('invalid hypothesis registration')
                return self.respond(200,self.server.genesis.register(parse_hypothesis(p['text']),p['expected_id'],p['confirm'],self.server.plan_budget))
            if self.path=='/api/genesis/search':
                if not isinstance(p,dict) or set(p)!={'query'}:raise ValueError('invalid hypothesis search')
                return self.respond(200,self.server.genesis.search(p['query']))
            if self.path=='/api/genesis/read':
                if not isinstance(p,dict) or set(p)!={'key'}:raise ValueError('invalid hypothesis read')
                return self.respond(200,self.server.genesis.get(p['key']))
            if self.path=='/api/genesis/remove':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}:raise ValueError('invalid hypothesis removal')
                return self.respond(200,self.server.genesis.remove(**p))
            if self.path=='/api/logos/mission/prepare':
                return self.respond(200,self.server.logos_missions.prepare(self.server.logos_memory,
                    self.server.logos_bench,self.server.autotune.snapshot(),self.server.plan_budget,p))
            if self.path=='/api/logos/strategy/preview':
                if not isinstance(p,dict) or set(p)!={'objective','domain','complexity','mode','provider','model','allow_model','total_tokens','memory_query','plan'}:
                    raise ValueError('invalid strategy request')
                return self.respond(200,choose_strategy(self.server.logos_memory,self.server.autotune.snapshot(),
                    budget=self.server.plan_budget,**p))
            if self.path=='/api/logos/team/preview':
                if not isinstance(p,dict) or set(p)!={'provider','model','question','roles','total_tokens'}:
                    raise ValueError('invalid team preview')
                return self.respond(200,preview_team(**p))
            if self.path=='/api/logos/preview':
                if not isinstance(p,dict) or set(p)!={'plan'}: raise ValueError('invalid proposal')
                return self.respond(200,preview_proposal(p['plan'],self.server.plan_budget))
            if self.path=='/api/neural/mission/prepare':
                return self.respond(200,self.server.neural_missions.prepare(self.server,p))
            if self.path=='/api/neural/mission/run':
                if not isinstance(p,dict) or set(p)!={'ticket','mission_sha256','confirm'}:raise ValueError('invalid neural mission execution')
                return self.respond(200,neural_mission_run(self.server,**p))
            if self.path.startswith('/api/neural/continual/'):
                c=self.server.continual;d=self.server.datasets;t=self.server.autotune
                routes={'start':({'artifact_id','dataset_id','confirm'},lambda **v:c.start(self.server.neural,d,**v)),
                        'preview':({'key','new_dataset','settings'},lambda **v:c.preview(d,**v)),
                        'run':({'key','new_dataset','settings','improvement_sha256','confirm'},lambda **v:c.run(d,t,**v)),
                        'history':(set(),c.history),
                        'read':({'key'},lambda key:continual_summary(c.get(key))),
                        'activate':({'key','version','expected_sha256','confirm'},c.activate),
                        'predict':({'key','rows'},c.predict),
                        'remove':({'key','expected_sha256','confirm'},c.remove)}
                route=routes.get(self.path.rsplit('/',1)[-1])
                if route is None or not isinstance(p,dict) or set(p)!=route[0]:raise ValueError('invalid continual request')
                if self.path.endswith('/predict'):check_admission(t.snapshot())
                return self.respond(200,route[1](**p))
            if self.path=='/api/neural/external/inventory':
                if not isinstance(p,dict) or set(p)!={'confirm'}:raise ValueError('invalid external inventory request')
                return self.respond(200,external_inventory(**p))
            if self.path=='/api/neural/external/preview':
                if not isinstance(p,dict) or set(p)!={'name','prompt','max_tokens','context','confirm'}:raise ValueError('invalid external preview')
                return self.respond(200,external_preview(self.server.autotune.snapshot(),**p))
            if self.path=='/api/neural/external/run':
                if not isinstance(p,dict) or set(p)!={'name','prompt','max_tokens','context','execution_sha256','confirm'}:raise ValueError('invalid external inference')
                if not self.server.logos_lock.acquire(blocking=False):return self.respond(409,{'error':'Moteur de langage occupé'})
                try:return self.respond(200,external_run(self.server.autotune,**p))
                finally:self.server.logos_lock.release()
            if self.path=='/api/neural/distributed/preview':
                if not isinstance(p,dict) or set(p)!={'key','workers','max_steps'}:raise ValueError('invalid parallel preview')
                return self.respond(200,distributed_preview(self.server.checkpoints.get(p['key']),self.server.autotune.snapshot(),p['workers'],p['max_steps']))
            if self.path=='/api/neural/distributed/run':
                if not isinstance(p,dict) or set(p)!={'key','expected_sha256','workers','max_steps','execution_sha256','confirm'}:raise ValueError('invalid parallel run')
                return self.respond(200,distributed_run(self.server.checkpoints,self.server.autotune,**p))
            if self.path.startswith('/api/neural/checkpoint/'):
                routes={'preview':({'spec','accumulation'},checkpoint_preview),
                        'start':({'spec','accumulation','training_sha256','confirm'},self.server.checkpoints.start),
                        'run':({'key','expected_sha256','max_steps','confirm'},lambda **v:self.server.checkpoints.run(self.server.autotune,**v)),
                        'history':(set(),self.server.checkpoints.history),
                        'read':({'key'},lambda key:checkpoint_summary(self.server.checkpoints.get(key))),
                        'export':({'key','confirm'},self.server.checkpoints.export),
                        'evaluate':({'key','confirm'},lambda **v:self.server.checkpoints.evaluate(self.server.autotune,**v)),
                        'remove':({'key','expected_sha256','confirm'},self.server.checkpoints.remove)}
                route=routes.get(self.path.rsplit('/',1)[-1])
                if route is None or not isinstance(p,dict) or set(p)!=route[0]:raise ValueError('invalid checkpoint request')
                return self.respond(200,route[1](**p))
            if self.path=='/api/neural/language/preview':
                if not isinstance(p,dict) or set(p)!={'key','settings'}:raise ValueError('invalid language preview')
                return self.respond(200,prepare_language(self.server.datasets.get(p['key']),p['settings']))
            if self.path=='/api/neural/language/train':
                if not isinstance(p,dict) or set(p)!={'key','settings','language_sha256','confirm'}:raise ValueError('invalid language training')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,train_language(self.server.datasets.get(p['key']),p['settings'],p['language_sha256'],p['confirm'],admit=lambda:check_admission(self.server.autotune.snapshot())))
            if self.path=='/api/neural/language/generate':
                if not isinstance(p,dict) or set(p)!={'bundle','prompt','max_new_tokens','confirm'}:raise ValueError('invalid text generation')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,language_generate(**p,admit=lambda:check_admission(self.server.autotune.snapshot())))
            if self.path=='/api/neural/language/test':
                if not isinstance(p,dict) or set(p)!={'key','bundle','confirm'}:raise ValueError('invalid language test')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,test_language(self.server.datasets.get(p['key']),p['bundle'],p['confirm'],admit=lambda:check_admission(self.server.autotune.snapshot())))
            if self.path=='/api/neural/transformer/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid transformer preview')
                return self.respond(200,transformer_preview(p['spec']))
            if self.path=='/api/neural/transformer/train':
                if not isinstance(p,dict) or set(p)!={'spec','training_sha256','confirm'}:raise ValueError('invalid transformer training')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,transformer_train(**p,admit=lambda:check_admission(self.server.autotune.snapshot())))
            if self.path=='/api/neural/transformer/predict':
                if not isinstance(p,dict) or set(p)!={'artifact','tokens'}:raise ValueError('invalid transformer prediction')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,transformer_predict(**p))
            if self.path=='/api/neural/dataset/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid dataset preview')
                return self.respond(200,prepare_dataset(p['spec']))
            if self.path=='/api/neural/dataset/register':
                if not isinstance(p,dict) or set(p)!={'spec','expected_id','confirm'}:raise ValueError('invalid dataset registration')
                return self.respond(200,self.server.datasets.register(**p))
            if self.path=='/api/neural/dataset/history':
                if p!={}:raise ValueError('invalid dataset history')
                return self.respond(200,self.server.datasets.history())
            if self.path=='/api/neural/dataset/read':
                if not isinstance(p,dict) or set(p)!={'key'}:raise ValueError('invalid dataset read')
                return self.respond(200,self.server.datasets.get(p['key']))
            if self.path=='/api/neural/dataset/remove':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}:raise ValueError('invalid dataset removal')
                return self.respond(200,self.server.datasets.remove(**p))
            if self.path=='/api/neural/dataset/training':
                if not isinstance(p,dict) or set(p)!={'key','settings'}:raise ValueError('invalid dataset training preparation')
                return self.respond(200,training_spec(self.server.datasets.get(p['key']),p['settings']))
            if self.path=='/api/neural/dataset/test':
                if not isinstance(p,dict) or set(p)!={'key','artifact_id','confirm'}:raise ValueError('invalid dataset test')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,self.server.datasets.test(self.server.neural,self.server.autotune,**p))
            if self.path=='/api/neural/adaptive/preview':
                if not isinstance(p,dict) or set(p)!={'spec','target_parameters','weight_bits','probe_gpu'}:raise ValueError('invalid adaptive preview')
                return self.respond(200,preview_adaptive(p['spec'],self.server.autotune.snapshot(),
                    target_parameters=p['target_parameters'],weight_bits=p['weight_bits'],probe_gpu=p['probe_gpu']))
            if self.path=='/api/neural/adaptive/run':
                if not isinstance(p,dict) or set(p)!={'spec','training_sha256','confirm'}:raise ValueError('invalid adaptive training')
                return self.respond(200,run_adaptive(self.server.neural,self.server.autotune,**p))
            if self.path=='/api/neural/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid neural preview')
                return self.respond(200,prepare_training(p['spec']))
            if self.path=='/api/neural/train':
                if not isinstance(p,dict) or set(p)!={'spec','training_sha256','confirm'}:raise ValueError('invalid neural training')
                return self.respond(200,self.server.neural.run(self.server.autotune,**p))
            if self.path=='/api/neural/history':
                if p!={}:raise ValueError('invalid neural history')
                return self.respond(200,self.server.neural.history())
            if self.path=='/api/neural/read':
                if not isinstance(p,dict) or set(p)!={'key'}:raise ValueError('invalid neural read')
                return self.respond(200,self.server.neural.get(p['key']))
            if self.path=='/api/neural/predict':
                if not isinstance(p,dict) or set(p)!={'key','rows'}:raise ValueError('invalid neural prediction')
                check_admission(self.server.autotune.snapshot())
                return self.respond(200,self.server.neural.predict(**p))
            if self.path=='/api/neural/remove':
                if not isinstance(p,dict) or set(p)!={'key','confirm'}:raise ValueError('invalid neural removal')
                return self.respond(200,self.server.neural.remove(**p))
            if self.path=='/api/scale/estimate':
                if not isinstance(p,dict) or set(p)!={'parameters','weight_bits','available_bytes','training_bytes_per_parameter'}:
                    raise ValueError('invalid scale estimate')
                return self.respond(200,estimate_scale(**p))
            if self.path=='/api/creation/diagnose':
                if not isinstance(p,dict) or set(p)!={'goal','parameters'}: raise ValueError('invalid diagnostic request')
                return self.respond(200,diagnose_goal(p['goal'],p['parameters'],self.server.plan_budget))
            if self.path=='/api/creation/compare':
                if not isinstance(p,dict) or set(p)!={'goal','variants'}: raise ValueError('invalid comparison request')
                return self.respond(200,compare_designs(p['goal'],p['variants'],self.server.plan_budget))
            if self.path in ('/api/creation/review','/api/creation/observe'):
                if not isinstance(p,dict) or set(p)!={'goal','parameters','report_sha256','criteria'}: raise ValueError('invalid evidence request')
                envelope=retained_report(self.server.store,p['report_sha256'])
                action=review_design if self.path=='/api/creation/review' else self.server.scientific_memory.observe
                return self.respond(200,action(p['goal'],p['parameters'],envelope,p['criteria'],self.server.plan_budget))
            if self.path=='/api/creation/recall':
                if not isinstance(p,dict) or set(p)!={'goal','parameters'}: raise ValueError('invalid recall request')
                return self.respond(200,self.server.scientific_memory.recall(p['goal'],p['parameters'],self.server.plan_budget))
            if self.path=='/api/creation/memory/clear':
                if not isinstance(p,dict) or set(p)!={'confirm'}: raise ValueError('invalid memory request')
                return self.respond(200,self.server.scientific_memory.clear(p['confirm']))
            if self.path=='/api/creation/design':
                if not isinstance(p,dict) or set(p)!={'goal','parameters'}: raise ValueError('invalid creation request')
                return self.respond(200,design_goal(p['goal'],p['parameters'],self.server.plan_budget))
            if self.path=='/api/cache/clear':
                if p!={'confirm':True} or p['confirm'] is not True: raise ValueError('confirmation required')
                return self.respond(200,self.server.compute_cache.clear(True))
            if self.path=='/api/plan/cache':
                if not isinstance(p,dict) or set(p)!={'plan'}: raise ValueError('invalid cache request')
                value,state=self.server.compute_cache.execute(p['plan'],self.server.autotune,budget=self.server.plan_budget,events=self.server.events)
                self.server.store.save('plan',value)
                return self.respond(200,dict(report=value,cache=state))
            if self.path=='/api/energy/mode':
                if not isinstance(p,dict) or set(p)!={'mode'}: raise ValueError('invalid energy request')
                return self.respond(200,self.server.autotune.set_energy_mode(p['mode']))
            if self.path=='/api/titan/industrial/inventory':
                if p!={}:raise ValueError('invalid industrial inventory')
                return self.respond(200,titan_industrial_inventory())
            if self.path=='/api/titan/industrial/prepare':
                return self.respond(200,self.server.titan_industrial.prepare(self.server,p))
            if self.path=='/api/titan/industrial/run':
                if not isinstance(p,dict) or set(p)!={'ticket','approval_sha256','confirm'}:raise ValueError('invalid industrial execution')
                return self.respond(200,self.server.titan_industrial.run(self.server,**p))
            if self.path=='/api/titan/validation/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid validation preview')
                return self.respond(200,titan_validation_preview(p['spec'],self.server.autotune.snapshot()))
            if self.path=='/api/titan/validation/run':
                if not isinstance(p,dict) or set(p)!={'spec','approval_sha256','confirm'}:raise ValueError('invalid validation execution')
                return self.respond(200,titan_validation_run(self.server.autotune,**p))
            if self.path=='/api/titan/resources/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid resource preview')
                return self.respond(200,titan_resource_preview(self.server.tasks,p['spec'],self.server.autotune.snapshot()))
            if self.path=='/api/titan/resources/run':
                if not isinstance(p,dict) or set(p)!={'spec','approval_sha256','confirm'}:raise ValueError('invalid resource execution')
                return self.respond(200,titan_resource_run(self.server.tasks,self.server.autotune,events=self.server.events,**p))
            if self.path=='/api/titan/adaptive/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid adaptive preview')
                return self.respond(200,self.server.titan_adaptive.prepare(p['spec'],self.server.autotune.snapshot()))
            if self.path in ('/api/titan/adaptive/benchmark','/api/titan/adaptive/run'):
                if not isinstance(p,dict) or set(p)!={'spec','approval_sha256','confirm'}:raise ValueError('invalid adaptive execution')
                action=self.server.titan_adaptive.benchmark if self.path.endswith('/benchmark') else self.server.titan_adaptive.run
                return self.respond(200,action(self.server.autotune,**p))
            if self.path=='/api/titan/adaptive/clear':
                if not isinstance(p,dict) or set(p)!={'confirm'}:raise ValueError('invalid adaptive clear')
                return self.respond(200,self.server.titan_adaptive.clear(**p))
            if self.path=='/api/titan/scalable/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid scale preview')
                return self.respond(200,titan_scale_preview(p['spec']))
            if self.path=='/api/titan/scalable/start':
                if not isinstance(p,dict) or set(p)!={'spec','spec_sha256','confirm'}:raise ValueError('invalid scale start')
                return self.respond(200,self.server.titan_scalable.start(**p))
            if self.path=='/api/titan/scalable/history':
                if p!={}:raise ValueError('invalid scale history')
                return self.respond(200,self.server.titan_scalable.history())
            if self.path=='/api/titan/scalable/run':
                if not isinstance(p,dict) or set(p)!={'key','expected_sha256','max_chunks','max_seconds','confirm'}:raise ValueError('invalid scale run')
                return self.respond(200,self.server.titan_scalable.run(self.server.autotune,**p))
            if self.path=='/api/titan/scalable/remove':
                if not isinstance(p,dict) or set(p)!={'key','expected_sha256','confirm'}:raise ValueError('invalid scale remove')
                return self.respond(200,self.server.titan_scalable.remove(**p))
            if self.path=='/api/titan/acceleration/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid GPU preview')
                return self.respond(200,titan_gpu_preview(p['spec'],self.server.autotune.snapshot()))
            if self.path=='/api/titan/acceleration/run':
                if not isinstance(p,dict) or set(p)!={'spec','execution_sha256','confirm'}:raise ValueError('invalid GPU execution')
                return self.respond(200,titan_gpu_run(self.server.autotune,**p))
            if self.path=='/api/titan/parallel/preview':
                if not isinstance(p,dict) or set(p)!={'spec'}:raise ValueError('invalid matrix block preview')
                return self.respond(200,titan_parallel_preview(p['spec'],self.server.autotune.snapshot()))
            if self.path=='/api/titan/parallel/run':
                if not isinstance(p,dict) or set(p)!={'spec','execution_sha256','confirm'}:raise ValueError('invalid matrix block execution')
                return self.respond(200,titan_parallel_run(self.server.autotune,**p))
            if self.path=='/api/titan/compute/prepare':
                return self.respond(200,self.server.titan_approvals.prepare(self.server,p))
            if self.path=='/api/titan/compute/run':
                if not isinstance(p,dict) or set(p)!={'ticket','execution_sha256','confirm'}:raise ValueError('invalid unified compute execution')
                return self.respond(200,titan_compute_run(self.server,**p))
            if self.path=='/api/plan/auto':
                if not isinstance(p,dict) or set(p)!={'plan','mode'}: raise ValueError('invalid adaptive plan request')
                value=self.server.autotune.execute(p['plan'],mode=p['mode'],budget=self.server.plan_budget,events=self.server.events)
                return self.respond(200,self.server.store.save('plan',value))
            if self.path in ('/api/plan/schedule','/api/plan/parallel'):
                if not isinstance(p,dict) or set(p)!={'plan','workers'}: raise ValueError('invalid scheduling request')
                if self.path=='/api/plan/schedule':
                    return self.respond(200,preview_schedule(p['plan'],p['workers'],self.server.plan_budget))
                value=run_parallel_plan(p['plan'],p['workers'],budget=self.server.plan_budget,events=self.server.events)
                return self.respond(200,self.server.store.save('plan',value))
            if self.path=='/api/plan/analyze': return self.respond(200,analyze_plan(p))
            if self.path=='/api/jobs/priority':
                if not isinstance(p,dict) or set(p)!={'id','priority'}: raise ValueError('invalid request')
                return self.respond(200,self.server.tasks.prioritize(p['id'],p['priority']))
            if self.path=='/api/jobs': return self.respond(200,self.server.tasks.enqueue(p))
            if self.path=='/api/jobs/preview':
                if p!={}: raise ValueError('invalid queue preview request')
                return self.respond(200,self.server.tasks.preview())
            if self.path=='/api/jobs/batch':
                if not isinstance(p,dict) or set(p)!={'max_tasks','max_seconds'}: raise ValueError('invalid batch request')
                return self.respond(200,self.server.tasks.run_batch(self.server.store,self.server.autotune,events=self.server.events,**p))
            if self.path=='/api/recovery/resume':
                from omega_aegis_recovery import resume
                if not isinstance(p,dict) or set(p)!={'task_id','plan_sha256','confirm'}:raise ValueError('invalid recovery request')
                return self.respond(200,resume(self.server.tasks,self.server.autotune,events=self.server.events,**p))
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
                module=p['module']
                if not isinstance(module,str) or module not in ('CORE','TITAN','NEWTON','PROMETHEUS','COSMOS','MIRAGE','ORACLE','DAEDALUS','SPECTRE','ATHENA'):
                    raise ValueError('unsupported operation')
                start=time.perf_counter()
                with self.server.events.plan('direct',1) as run:
                    self.server.events.operation(run,1,module,'calculate')
                    try:
                        r=calculate(module,p['input'])
                    except Exception:
                        self.server.events.operation(run,1,module,'calculate','error')
                        raise
                    self.server.events.operation(run,1,module,'calculate','ok')
                    self.server.events.computed(run,0)
                return self.respond(200,dict(module=p['module'],result=r,ms=(time.perf_counter()-start)*1000,backend='Python'))
            if self.path=='/api/plan': return self.respond(200,self.server.store.save('plan',run_plan(p, events=self.server.events, budget=self.server.plan_budget)))
            if self.path=='/api/report':
                if not isinstance(p,list) or not 1<=len(p)<=8 or any(not isinstance(i,dict) or set(i)!={'module','input'} for i in p): raise ValueError('invalid mission')
                r=dict(date=datetime.now(timezone.utc).isoformat(),backend='python',results=[dict(module=i['module'],result=calculate(i['module'],i['input'])) for i in p])
                return self.respond(200,self.server.store.save('mission',r))
            self.respond(404,{'error':'Route inconnue'})
        except AdmissionPaused: self.respond(503,{'error':'Calcul suspendu par la politique de ressources','retryable':True})
        except PlanBudgetError: self.respond(400,{'error':'Budget de crédits du plan dépassé'})
        except (ValueError,TypeError,ArithmeticError,RecursionError): self.respond(400,{'error':'Paramètres ou budget invalides'})
        except sqlite3.Error: self.respond(500,{'error':'Stockage indisponible'})

    def log_message(self,*args): pass


class LoopbackHTTPServer(ThreadingMixIn, HTTPServer):
    """Prevent multiple listeners sharing a Windows loopback port."""
    allow_reuse_address = os.name != 'nt'
    allow_reuse_port = False
    daemon_threads = False
    block_on_close = True

    def __init__(self,*args,**kwargs):
        self.slots=threading.BoundedSemaphore(8)
        self.operation_lock=threading.Lock()
        self.logos_lock=threading.Lock()
        self.logos_missions=Missions()
        self.tool_approvals=ToolApprovals()
        self.live_lock=threading.Lock()
        super().__init__(*args,**kwargs)

    def process_request(self,request,client_address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,client_address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self,request,client_address):
        try:
            super().process_request_thread(request,client_address)
        finally:
            self.slots.release()

    def server_bind(self):
        if os.name == 'nt':
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            # The server only binds a numeric loopback address. Avoid HTTPServer's
            # unnecessary reverse DNS lookup, which can block startup.
            TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]
        except OSError as exc:
            # Winsock can report address-in-use or access-denied for an
            # exclusive/reserved port. Normalize only errors from bind.
            if os.name == 'nt' and getattr(exc, 'winerror', None) in (10048, 10013):
                raise OSError(errno.EADDRINUSE, 'Loopback port unavailable') from exc
            raise


def create_server(port, path, *, plan_budget=MAX_CREDITS):
    validate_budget(plan_budget)
    store=ReportStore(path); tasks=PersistentTasks(store, budget=plan_budget); registry=ModelRegistry(store); projects=ProjectStore(store)
    server=LoopbackHTTPServer(('127.0.0.1',port),Handler); server.store=store; server.started=time.monotonic(); server.telemetry=Telemetry(wall=time.perf_counter); server.live_telemetry=Telemetry(wall=time.perf_counter); server.hardware_sampler=HardwareSampler(); server.autotune=AutoTuner(server.hardware_sampler); server.scientific_memory=ScientificMemory(); server.logos_memory=LogosMemory(store); server.logos_bench=BenchmarkStore(store); server.genesis=HypothesisStore(store); server.genesis_experiments=ExperimentStore(store); server.genesis_simulations=SimulationStore(store); server.genesis_replays=ReproducibilityStore(store); server.genesis_campaigns=ResearchCampaigns(); server.neural=NeuralStore(store); server.datasets=DatasetStore(store); server.checkpoints=CheckpointStore(store); server.continual=ContinualStore(store); server.neural_missions=NeuralMissions(); server.titan_approvals=ComputeApprovals(); server.titan_scalable=ScalableStore(store); server.titan_adaptive=AdaptiveMatrix(store); server.titan_industrial=IndustrialDispatch(); server.athena_learning=LearningStore(store); server.athena_acquisition=AcquisitionStore(store); server.athena_sources=SourceChecks(store); server.athena_memory=KnowledgeMemory(store); server.athena_errors=ErrorLessons(store); server.athena_evaluation=SelfEvaluation(store); server.athena_improvement=ImprovementStore(store); server.unified_missions=UnifiedMissions(); server.compute_cache=ComputeCache(store); server.tasks=tasks; server.registry=registry; server.projects=projects; server.evidence=EvidenceStore(store); server.events=EventJournal(); server.plan_budget=plan_budget
    return server


def open_server(port, path, next_port=False, *, plan_budget=MAX_CREDITS):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('invalid port')
    for candidate in range(port, min(65536, port+(10 if next_port else 1))):
        try:
            return create_server(candidate, path, plan_budget=plan_budget)
        except OSError as exc:
            if exc.errno != errno.EADDRINUSE:
                raise
    raise OSError(errno.EADDRINUSE, 'Port occupé : arrêter le serveur existant ou utiliser --next-port.')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--version', action='version', version=RELEASE)
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--next-port',action='store_true',help='Essayer jusqu’à dix ports consécutifs')
    parser.add_argument('--db',default='omega-studio.sqlite3')
    parser.add_argument('--plan-budget',type=int,default=MAX_CREDITS,help='Crédits par plan (1–128, défaut 128)')
    args=parser.parse_args()
    try:
        with open_server(args.port,args.db,args.next_port,plan_budget=args.plan_budget) as server:
            print(f'OMEGA Studio {RELEASE} : http://127.0.0.1:{server.server_port}',flush=True)
            tune=server.autotune.snapshot()
            print(f"Auto-réglage : {tune['profile']} · {tune['limits']['workers']} processus CPU maximum (auto)",flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (ValueError,OSError,sqlite3.Error) as exc:
        parser.exit(1,f'OMEGA : {exc}\n')
    return 0


if __name__=='__main__':
    raise SystemExit(main())
