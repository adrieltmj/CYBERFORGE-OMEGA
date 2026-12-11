"""Explicit acceptance of bounded ATLAS scientific planning and local persistence."""
import copy
import hashlib
import json
import secrets
import sqlite3
import tempfile
from contextlib import closing
from fractions import Fraction
from itertools import product
from pathlib import Path
from unittest.mock import patch
from omega_newton_check import reference_errors

ERRORS = (ValueError,TypeError,ArithmeticError,KeyError,IndexError,RuntimeError,
          OSError,sqlite3.Error,RecursionError)


def _dot(key='a'):
    return {'id':key,'operation':'dot','parameters':{'left':[1,2],'right':[3,4]}}


def _poly(key='b',parent=None):
    return {'id':key,'operation':'polynomial','parameters':{'coefficients':[1,2],
            'x':1 if parent is None else {'$ref':parent,'field':'dot'}}}


def _worker(key,ops,credits=8):
    return {'id':key,'protocol_version':1,'operations':ops,
            'credit_limit':credits,'plan_bytes_limit':1024}


def _job(key,stage,priority=0):
    return {'id':key,'priority':priority,'waiting_ticks':0,'plan':[stage]}


def _fixture():
    return [_dot(),_poly(parent='a')]


def references():
    p = _fixture()
    w = [_worker('a',['dot','polynomial']),_worker('b',['dot'])]
    jobs = [_job('high',_dot(),2),_job('low',_poly())]
    n = lambda x:(x,1e-12)
    hardware = [{'id':'a','free_cpu_threads':4,'free_host_bytes':4096,
                 'backends':['python_cpu'],'gpus':[]}]
    req = {'a':{'cpu_threads':1,'host_bytes':1024,'device_bytes':0},
           'b':{'cpu_threads':2,'host_bytes':2048,'device_bytes':0}}
    return (
        ('atlas_job_manifest',{'plan':p,'workers':w},
         {'eligible_worker_ids':['a'],'manifest':{'credits':n(3),
          'required_operations':['dot','polynomial'],'stages':[
              {'id':'a','dependencies':[]},{'id':'b','dependencies':['a']}]},
          'workers':[{'id':'a','eligible':True},{'id':'b','eligible':False,
                     'reasons':['unsupported_operations']}],'execution_performed':False}),
        ('atlas_schedule_round',{'jobs':jobs,'workers':w},
         {'job_order':['high','low'],'recommended_count':n(2),
          'jobs':[{'id':'high','worker_id':'b'},{'id':'low','worker_id':'a'}],
          'reservations_performed':False}),
        ('atlas_balance_round',{'jobs':jobs,'workers':w,'used_credits':{'a':0,'b':7}},
         {'recommended_count':n(2),'jobs':[{'worker_id':'b'},{'worker_id':'a'}],
          'workers':[{'id':'a','projected_credits':n(2),'remaining_credits':n(6)},
                     {'id':'b','projected_credits':n(8),'remaining_credits':n(0)}],
          'projected_squared_utilization_sum':n(1.0625)}),
        ('atlas_dag_plan',{'nodes':p[::-1]},
         {'topological_order':['a','b'],'ordered_plan':p,'waves':[['a'],['b']],
          'critical_path':['a','b'],'total_credits':n(3),'critical_path_credits':n(3),
          'critical_node_ids':['a','b'],'execution_performed':False}),
        ('atlas_resource_plan',{'plan':p,'workers':w[:1],'resources':hardware,'requirements':req},
         {'minimum_cpu_threads':n(2),'minimum_host_bytes':n(2048),'minimum_device_bytes':n(0),
          'eligible_worker_ids':['a'],'required_backends':['python_cpu'],
          'workers':[{'eligible':True,'recommended_gpu_index':None}],'hardware_verified':False}),
        ('atlas_performance_compare',{'nodes':[_dot('a'),_dot('b'),_dot('c')],
             'durations_ticks':{'a':1,'b':1,'c':10},'slots':2},
         {'serial_work_ticks':n(12),'lower_bound_ticks':n(10),
          'candidates':[{'policy':'topological','makespan_ticks':n(11)},
                        {'policy':'critical_first','makespan_ticks':n(10)}],
          'recommended_policy':'critical_first','modeled_optimum_certified':True,
          'measured_performance':False}),
    )


def rejection_cases():
    p = _fixture()
    w = [_worker('a',['dot','polynomial'])]
    jobs = [_job('one',_dot())]
    return (
        ('atlas_job_manifest',{'plan':p,'workers':w*2}),
        ('atlas_job_manifest',{'plan':[{'id':'x','operation':'atlas_job_manifest',
                                      'parameters':{'plan':[],'workers':[]}}],'workers':[]}),
        ('atlas_schedule_round',{'jobs':jobs,'workers':w,'busy_worker_ids':['unknown']}),
        ('atlas_balance_round',{'jobs':jobs,'workers':w,'used_credits':{'a':9}}),
        ('atlas_dag_plan',{'nodes':[_poly('a','a')]}),
        ('atlas_dag_plan',{'nodes':[_poly('a','unknown')]}),
        ('atlas_resource_plan',{'plan':p,'workers':w,'resources':[],'requirements':{}}),
        ('atlas_performance_compare',{'nodes':p,'durations_ticks':{'a':0,'b':1}}),
    )


def _require(ok,message):
    if not ok:
        raise ValueError(message)


def _reject(action):
    try:
        action()
    except ValueError:
        return
    raise ValueError('expected rejection did not occur')


def _run(run_plan,verify_report,name,params,status='ok'):
    plan = [{'id':'reference','operation':name,'parameters':copy.deepcopy(params)}]
    envelope = run_plan(plan)
    _require(verify_report(envelope),'report integrity failed')
    report = envelope['report']
    rows = report['results']
    _require(report['plan']==plan and len(rows)==1 and rows[0]['id']=='reference'
             and rows[0]['module']=='ATLAS' and rows[0]['status']==status,
             'unexpected routing or execution status')
    return envelope,rows[0].get('result')


def _allocation_oracle(run_plan,verify_report):
    """Independent exhaustive reference for small three-job matching cases."""
    jobs = [_job('high',_dot(),2),_job('medium',_poly(),1),_job('low',_dot())]
    workers = [_worker('a',['dot','polynomial'],4),_worker('b',['dot'],4),
               _worker('c',['polynomial'],4)]
    for used in ({'a':0,'b':0,'c':0},{'a':3,'b':2,'c':3},{'a':4,'b':4,'c':4}):
        _,r = _run(run_plan,verify_report,'atlas_balance_round',
                    {'jobs':jobs,'workers':workers,'used_credits':used})
        options = [['a','b'],['a','c'],['a','b']]
        costs = [1,2,1]
        best = None
        expected = None
        for choices in product(*[values+[None] for values in options]):
            selected = [w for w in choices if w is not None]
            if len(set(selected))!=len(selected):
                continue
            loads = dict(used)
            for w,c in zip(choices,costs):
                if w is not None:
                    loads[w] += c
            if any(v>4 for v in loads.values()):
                continue
            score = (tuple(-int(w is not None) for w in choices),
                     sum((Fraction(v,4)**2 for v in loads.values()),Fraction(0)),
                     tuple(w if w is not None else '~' for w in choices))
            if best is None or score<best:
                best,expected = score,choices
        _require(tuple(j['worker_id'] for j in r['jobs'])==expected,'allocation oracle mismatch')
        _require(abs(r['projected_squared_utilization_sum']-float(best[1]))<1e-12,
                 'allocation objective mismatch')


def _dag_execution(run_plan,verify_report):
    p = _fixture()
    _,r = _run(run_plan,verify_report,'atlas_dag_plan',{'nodes':p[::-1]})
    report = run_plan(r['ordered_plan'])
    _require(verify_report(report),'compiled plan report invalid')
    rows = report['report']['results']
    _require(len(rows)==2 and all(x['status']=='ok' for x in rows),'compiled plan failed')
    _require(rows[0]['result']['dot']==11 and rows[1]['result']['value']==23,
             'compiled calculation mismatch')


def _storage():
    from omega_control import create_server,ReportStore
    from omega_atlas_workers import WorkerRegistry
    from omega_atlas_balance import balance_registered
    from omega_atlas_recovery import RecoveryRegistry
    from omega_backup import snapshot,verify_database
    from omega_workbench import run_plan,verify_report
    with tempfile.TemporaryDirectory(prefix='omega-atlas-') as directory:
        src,dst = Path(directory)/'source.db',Path(directory)/'snapshot.db'
        with create_server(0,src):
            pass
        store = ReportStore(src)
        workers = WorkerRegistry(store)
        with patch('omega_atlas_workers._now',return_value=100000):
            w = workers.register(_worker('a',['dot','polynomial']))
            w = workers.refresh('a',w['sha256'],'ready')
            r = balance_registered(workers,[{'id':'job','priority':1,'waiting_ticks':0,
                                              'plan':_fixture()}],{'a':0})
            _require(r['recommended_count']==1,'registered worker not eligible')
        with patch('omega_atlas_workers._now',return_value=160001):
            r = balance_registered(workers,[{'id':'job','priority':1,'waiting_ticks':0,
                                              'plan':_fixture()}],{'a':0})
            _require(r['recommended_count']==0,'expired worker eligible')
        registry = RecoveryRegistry(store)
        a = registry.create(_fixture())
        b = registry.advance(a['id'],a['sha256'])
        _require(b['completed_stages']==1,'checkpoint prefix missing')
        _reject(lambda:registry.advance(a['id'],a['sha256']))
        expected = verify_database(src)
        _require(expected['workers']==1 and expected['recovery_jobs']==1,'audit counts mismatch')
        _require(snapshot(src,dst)==expected,'snapshot mismatch')
        restored = ReportStore(dst)
        registry = RecoveryRegistry(restored)
        c = registry.advance(b['id'],b['sha256'])
        report = restored.history('plan')[-1]
        _require(c['state']=='completed' and verify_report(report)
                 and report==run_plan(_fixture()),'restored report mismatch')
        _reject(lambda:registry.advance(c['id'],c['sha256']))
        with closing(restored.connect()) as db,db:
            db.execute("UPDATE atlas_recovery SET digest='bad'")
        _reject(lambda:verify_database(dst))
        _require(verify_database(src)==expected,'source changed during recovery')


def _receipts():
    from omega_control import create_server,ReportStore
    from omega_atlas_receipts import ReceiptVerifier,sign_receipt
    from omega_backup import snapshot,verify_database
    with tempfile.TemporaryDirectory(prefix='omega-atlas-receipt-') as directory:
        src,dst = Path(directory)/'source.db',Path(directory)/'snapshot.db'
        with create_server(0,src):
            pass
        key = secrets.token_bytes(32)
        store = ReportStore(src)
        verifier = ReceiptVerifier(store,'controller',{'peer':key})
        with patch('omega_atlas_receipts._now',return_value=100000):
            msg = sign_receipt('peer','controller','manifest_receipt',1,'a'*64,key,100000)
            _reject(lambda:verifier.accept(dict(msg,content_sha256='b'*64)))
            result = verifier.accept(msg)
            _require(result['authenticated'] and not result['execution_performed'],'receipt contract mismatch')
            _reject(lambda:verifier.accept(msg))
            _require(snapshot(src,dst)['receipt_channels']==1,'ledger missing in snapshot')
            restored = ReceiptVerifier(ReportStore(dst),'controller',{'peer':key})
            _reject(lambda:restored.accept(msg))
            expired = sign_receipt('peer','controller','result_receipt',2,'b'*64,key,39999)
            _reject(lambda:restored.accept(expired))
            newer = sign_receipt('peer','controller','result_receipt',2,'b'*64,key,100000)
            _require(restored.accept(newer)['sequence_accepted'],'new receipt rejected')
        _require(verify_database(src)['receipt_channels']==1,'source ledger missing')


def audit_atlas(operations,run_plan,verify_report,storage=True):
    fixtures = references()
    names = [n for n,_,_ in fixtures]
    inventory = {n for n,(m,_) in operations.items() if m=='ATLAS'}
    inventory_errors = [] if len(names)==len(set(names)) and set(names)==inventory else ['ATLAS reference inventory mismatch']
    results = []
    for name,params,expected in fixtures:
        errors = []
        try:
            a,r = _run(run_plan,verify_report,name,params)
            b,s = _run(run_plan,verify_report,name,params)
            errors.extend(reference_errors(r,expected))
            errors.extend(reference_errors(s,expected))
            if a!=b:
                errors.append('repeat mismatch')
        except ERRORS as exc:
            errors.append('execution exception: '+type(exc).__name__)
        results.append({'operation':name,'passed':not errors,'errors':errors})
    rejected = []
    for name,params in rejection_cases():
        errors = []
        try:
            _run(run_plan,verify_report,name,params,'error')
        except ERRORS as exc:
            errors.append('rejection contract failed: '+type(exc).__name__)
        rejected.append({'operation':name,'passed':not errors,'errors':errors})
    checks = [('allocation_exhaustive_reference',lambda:_allocation_oracle(run_plan,verify_report)),
              ('compiled_local_dag',lambda:_dag_execution(run_plan,verify_report))]
    if storage:
        checks.extend([('worker_checkpoint_snapshot',_storage),('authenticated_receipts',_receipts)])
    scenarios = []
    for name,check in checks:
        errors = []
        try:
            check()
        except ERRORS as exc:
            errors.append('scenario exception: '+type(exc).__name__)
        scenarios.append({'name':name,'passed':not errors,'errors':errors})
    return {'schema':1,'scope':'bounded_local_atlas_acceptance',
            'expected_operations':len(inventory),'reference_cases':len(results),
            'passed_cases':sum(r['passed'] for r in results),'inventory_errors':inventory_errors,
            'results':results,'rejection_cases':rejected,'scenarios':scenarios,
            'storage_checked':bool(storage),'remote_execution_verified':False,
            'hardware_verified':False,'industrial_certification':False,
            'passed':not inventory_errors and all(r['passed'] for r in results+rejected+scenarios)}


def main():
    from omega_operations import OPERATIONS
    from omega_workbench import run_plan,verify_report
    result = audit_atlas(OPERATIONS,run_plan,verify_report)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
