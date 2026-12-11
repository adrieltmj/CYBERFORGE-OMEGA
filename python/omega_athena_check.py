"""Explicit ATHENA acceptance suite using synthetic data and temporary storage."""
import copy
import hashlib
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from omega_newton_check import reference_errors

ERRORS = (ValueError,TypeError,ArithmeticError,KeyError,IndexError,RuntimeError,
          OSError,sqlite3.Error,RecursionError)


def fixture():
    body = {'schema':1,'format':'athena_typed_table',
            'columns':[{'name':'id','type':'integer','nullable':False}],
            'rows':[[1],[2],[2]]}
    raw = json.dumps(body,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')
    return dict(body,sha256=hashlib.sha256(raw).hexdigest())


def references():
    t = fixture()
    n = lambda x: (x,1e-12)
    summary = {'group':None,'row_count':n(3),'non_null_count':n(3),
               'null_count':n(0),'minimum':n(1),'maximum':n(2),
               'sum':n(5),'integer_sum_decimal':'5','mean':n(5/3),
               'population_variance':n(2/9)}
    return (
        ('research_compare',{'baseline':[10,20,30],'candidate':[8,20,32]},
         {'count':n(3),'wins':n(1),'losses':n(1),'ties':n(1),
          'mean_improvement':n(0),'improvement_sample_sd':n(2),
          'improvements':[n(2),n(0),n(-2)]}),
        ('knowledge_search',{'documents':[{'id':'a','title':'Température',
                            'text':'Mesure de température','source':'synthetic'}],
                            'query':'temperature'},
         {'query_terms':['temperature'],'match_count':n(1),
          'matches':[{'id':'a','score':n(4),'source':'synthetic'}],
          'source_truth_verified':False}),
        ('dataset_import',{'csv_text':'x,y\n1,10\n3,30\n1,10\n'},
         {'row_count':n(3),'column_count':n(2),'duplicate_rows':n(1),
          'columns':['x','y'],'rows':[[n(1),n(10)],[n(3),n(30)],[n(1),n(10)]]}),
        ('table_create',{'columns':t['columns'],'rows':t['rows']},
         {'table':t,'row_count':n(3),'column_count':n(1),'persisted':False}),
        ('table_profile',{'table':t},
         {'table_sha256':t['sha256'],'duplicate_rows':n(1),'integrity_verified':True,
          'columns':[{'name':'id','distinct_non_null_count':n(2),'mean':n(5/3)}]}),
        ('typed_table_import',{'text':'id\n1\n2\n2\n','format':'csv','columns':t['columns']},
         {'table':t,'source_format':'csv','embedded_digest_verified':False}),
        ('typed_table_export',{'table':t,'format':'csv'},
         {'text':'id\r\n1\r\n2\r\n2\r\n','table_sha256':t['sha256'],'csv_schema_required':True}),
        ('table_batch_aggregate',{'tables':[t],'value_column':'id'},
         {'groups':[summary],'total_rows':n(3),'repeated_partition_count':n(0)}),
        ('table_robust_statistics',{'table':t,'columns':['id']},
         {'columns':[{'q1':n(1.5),'median':n(2),'q3':n(2),'iqr':n(.5),
                      'mad':n(0),'outlier_indices':[]}]}),
        ('table_correlations',{'table':t,'columns':['id']},
         {'covariance':[[n(1/3)]],'pearson':[[n(1)]],'spearman':[[n(1)]],
          'pair_counts':[[n(3)]]}),
        ('table_pipeline',{'table':t,'steps':[{'op':'deduplicate','columns':['id']}]},
         {'table':{'rows':[[1],[2]]},'row_count':n(2),
          'trace':[{'input_sha256':t['sha256'],'rows_before':n(3),'rows_after':n(2)}]}),
        ('table_join',{'left':t,'right':t,'left_keys':['id'],'right_keys':['id']},
         {'table':{'rows':[[1],[2],[2],[2],[2]]},'matched_pairs':n(5),'null_keys_match':False}),
        ('stream_window_update',{'events':[[0,0,4],[1,10,None],[2,1000,6]],'finish':True},
         {'total_events':n(3),'closed_window_count':n(2),'finished':True,
          'closed_windows':[{'start_ms':n(0),'row_count':n(2),'sum':n(4),'null_count':n(1),'mean':n(4)},
                            {'start_ms':n(1000),'row_count':n(1),'sum':n(6),'mean':n(6)}],
          'checkpoint':{'next_sequence':n(3),'closed_events':n(3),'open_window':None}}),
        ('table_parallel_aggregate',{'tables':[t],'value_column':'id','workers':1},
         {'groups':[summary],'backend':'serial','reference_match':True,'parallel_execution':False,
          'timing_measured':False}),
    )


def rejection_cases():
    t = fixture()
    broken = copy.deepcopy(t)
    broken['rows'][0][0] = 3
    return (
        ('table_profile',{'table':broken}),
        ('table_create',{'columns':t['columns'],'rows':[[True]]}),
        ('typed_table_import',{'format':'json','text':'{"schema":1,"schema":1}'}),
        ('typed_table_import',{'format':'csv','text':'id\n1.2','columns':t['columns']}),
        ('table_pipeline',{'table':t,'steps':[{'op':'select','columns':['missing']}]}),
        ('table_batch_aggregate',{'tables':[t]*9,'value_column':'id'}),
        ('stream_window_update',{'events':[[1,0,1]]}),
        ('table_parallel_aggregate',{'tables':[t],'value_column':'id','workers':5}),
    )


def _run(run_plan,verify_report,name,params,status='ok'):
    plan = [{'id':'reference','operation':name,'parameters':copy.deepcopy(params)}]
    envelope = run_plan(plan)
    if not verify_report(envelope):
        raise ValueError('report integrity failed')
    report = envelope['report']
    rows = report['results']
    if (report['plan']!=plan or len(rows)!=1 or rows[0].get('id')!='reference'
            or rows[0].get('module')!='ATHENA' or rows[0].get('status')!=status):
        raise ValueError('unexpected routing or execution status')
    return envelope,rows[0].get('result')


def _require(condition,message):
    if not condition:
        raise ValueError(message)


def _interchange(run_plan,verify_report):
    t = fixture()
    for fmt in ('csv','json'):
        _,exported = _run(run_plan,verify_report,'typed_table_export',{'table':t,'format':fmt})
        params = {'format':fmt,'text':exported['text']}
        if fmt=='csv':
            params['columns'] = t['columns']
        _,imported = _run(run_plan,verify_report,'typed_table_import',params)
        _require(imported['table']==t,'table roundtrip mismatch')
        _require(imported['source_sha256']==exported['sha256'],'source digest mismatch')


def _stream(run_plan,verify_report):
    events = [[0,0,1],[1,900,None],[2,1000,3],[3,2500,4]]
    _,whole = _run(run_plan,verify_report,'stream_window_update',{'events':events,'finish':True})
    _,a = _run(run_plan,verify_report,'stream_window_update',{'events':events[:2]})
    _,b = _run(run_plan,verify_report,'stream_window_update',
               {'events':events[2:],'checkpoint':a['checkpoint'],'finish':True})
    _require(whole['checkpoint']==b['checkpoint'],'resumed checkpoint mismatch')
    _require(whole['closed_windows']==a['closed_windows']+b['closed_windows'],'resumed windows mismatch')


def _storage():
    from omega_control import ReportStore
    from omega_registry import ModelRegistry
    from omega_persistent_tasks import PersistentTasks
    from omega_table_registry import TableRegistry
    from omega_table_governance import DatasetGovernance
    from omega_backup import snapshot,verify_database
    from omega_workbench import run_plan,verify_report

    with tempfile.TemporaryDirectory(prefix='omega-athena-') as directory:
        src,dst = Path(directory)/'source.db',Path(directory)/'snapshot.db'
        store = ReportStore(src)
        ModelRegistry(store)
        PersistentTasks(store)
        registry = TableRegistry(store)
        governance = DatasetGovernance(store)
        t = fixture()
        versions = []
        for rows in (t['rows'],[[1],[3]]):
            envelope,result = _run(run_plan,verify_report,'table_create',
                                   {'columns':t['columns'],'rows':rows})
            store.save('plan',envelope)
            meta = registry.pin(envelope['sha256'],'reference')
            _require(registry.load(meta['id'])['table']==result['table'],'stored table mismatch')
            head = versions[-1]['sha256'] if versions else None
            versions.append(governance.publish('acceptance',meta['id'],head))
        try:
            registry.remove(versions[0]['table_id'])
        except ValueError:
            pass
        else:
            raise ValueError('referenced table removal was allowed')
        expected = verify_database(src)
        _require(expected['tables']==2 and expected['dataset_versions']==2,'storage counts mismatch')
        _require(snapshot(src,dst)==expected,'snapshot audit mismatch')
        restored = ReportStore(dst)
        _require(DatasetGovernance(restored).history('acceptance')['versions']==versions,
                 'restored history mismatch')
        _require(len(TableRegistry(restored).search('id'))==2,'restored index mismatch')
        with closing(restored.connect()) as db,db:
            db.execute('DELETE FROM athena_columns')
        try:
            verify_database(dst)
        except ValueError:
            pass
        else:
            raise ValueError('corrupt index was accepted')
        _require(verify_database(src)==expected,'source affected by snapshot corruption')


def audit_athena(operations,run_plan,verify_report,storage=True):
    """Explicit bounded acceptance; never run automatically on server startup."""
    fixtures = references()
    names = [name for name,_,_ in fixtures]
    inventory = {name for name,(module,_) in operations.items() if module=='ATHENA'}
    inventory_errors = [] if len(names)==len(set(names)) and set(names)==inventory else ['ATHENA reference inventory mismatch']
    results = []
    for name,params,expected in fixtures:
        errors = []
        try:
            a,result = _run(run_plan,verify_report,name,params)
            b,repeat = _run(run_plan,verify_report,name,params)
            errors.extend(reference_errors(result,expected))
            errors.extend(reference_errors(repeat,expected))
            if a!=b:
                errors.append('repeat mismatch')
        except ERRORS as exc:
            errors.append('execution exception: '+type(exc).__name__)
        results.append({'operation':name,'passed':not errors,'errors':errors})
    rejections = []
    for name,params in rejection_cases():
        errors = []
        try:
            _run(run_plan,verify_report,name,params,'error')
        except ERRORS as exc:
            errors.append('rejection contract failed: '+type(exc).__name__)
        rejections.append({'operation':name,'passed':not errors,'errors':errors})
    scenarios = []
    checks = [('interchange_roundtrip',lambda:_interchange(run_plan,verify_report)),
              ('stream_resume',lambda:_stream(run_plan,verify_report))]
    if storage:
        checks.append(('temporary_storage_recovery',_storage))
    for name,check in checks:
        errors = []
        try:
            check()
        except ERRORS as exc:
            errors.append('scenario exception: '+type(exc).__name__)
        scenarios.append({'name':name,'passed':not errors,'errors':errors})
    return {'schema':1,'scope':'bounded_athena_acceptance','expected_operations':len(inventory),
            'reference_cases':len(results),'passed_cases':sum(r['passed'] for r in results),
            'inventory_errors':inventory_errors,'results':results,'rejection_cases':rejections,
            'scenarios':scenarios,'storage_checked':bool(storage),'multiprocess_verified':False,
            'industrial_certification':False,
            'passed':not inventory_errors and all(r['passed'] for r in results+rejections+scenarios)}


def main():
    from omega_operations import OPERATIONS
    from omega_workbench import run_plan,verify_report
    result = audit_athena(OPERATIONS,run_plan,verify_report)
    print(json.dumps(result,indent=2,allow_nan=False))
    return 0 if result['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
