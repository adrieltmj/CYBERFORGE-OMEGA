"""Bounded scientific DAG compilation and credit-weighted critical paths."""
import hashlib
import json
from omega_atlas_contract import atlas_job_manifest, MAX_PLAN_BYTES, SCIENTIFIC_MODULES
from omega_exchange import validate_reference


def atlas_dag_plan(nodes):
    """Compile unordered scientific stages to a deterministic sequential plan.

    Edges are existing top-level numeric result references only. A
    topological order is stable by node ID, independent of input ordering.
    Credits weight the critical path; they are not durations. Parallel
    waves represent dependency independence, not hardware availability.
    """
    from omega_operations import OPERATIONS, CREDITS, bind_parameters
    from omega_workbench import canonical

    if not isinstance(nodes,list) or not 1<=len(nodes)<=16:
        raise ValueError('invalid DAG node count')
    raw = canonical(nodes)
    if len(raw.encode('utf-8'))>MAX_PLAN_BYTES:
        raise ValueError('DAG byte budget exceeded')
    nodes = json.loads(raw)
    items = {}
    for item in nodes:
        if not isinstance(item,dict) or set(item)!={'id','operation','parameters'}:
            raise ValueError('invalid DAG node schema')
        key,name,params = item['id'],item['operation'],item['parameters']
        if (not isinstance(key,str) or not 1<=len(key)<=64 or key in items
                or not isinstance(name,str) or name not in OPERATIONS
                or OPERATIONS[name][0] not in SCIENTIFIC_MODULES
                or not isinstance(params,dict)):
            raise ValueError('invalid DAG ID or scientific operation')
        bind_parameters(name,params)
        items[key] = item
    ids = set(items)
    parents = {k:set() for k in ids}
    children = {k:set() for k in ids}
    for key,item in items.items():
        for value in item['parameters'].values():
            if isinstance(value,dict) and '$ref' in value:
                validate_reference(value,ids)
                dep = value['$ref']
                parents[key].add(dep)
                children[dep].add(key)

    # Stable Kahn traversal; readiness is determined by every parent.
    pending = {k:len(p) for k,p in parents.items()}
    ready = sorted(k for k,n in pending.items() if n==0)
    order = []
    while ready:
        key = ready.pop(0)
        order.append(key)
        for child in sorted(children[key]):
            pending[child] -= 1
            if pending[child]==0:
                ready.append(child)
        ready.sort()
    if len(order)!=len(items):
        raise ValueError('cyclic DAG dependencies')

    ordered = [items[k] for k in order]
    manifest = atlas_job_manifest(ordered,[])['manifest']
    costs = {k:CREDITS[items[k]['operation']] for k in order}
    start,finish,level,paths = {},{},{},{}
    waves = []
    for key in order:
        deps = parents[key]
        start[key] = max((finish[p] for p in deps),default=0)
        finish[key] = start[key]+costs[key]
        level[key] = 1+max((level[p] for p in deps),default=0)
        prefix = min((paths[p] for p in deps if finish[p]==start[key]),default=())
        paths[key] = prefix+(key,)
        while len(waves)<level[key]:
            waves.append([])
        waves[level[key]-1].append(key)
    critical = max(finish.values())
    critical_path = min(paths[k] for k in order if finish[k]==critical)
    latest = {}
    for key in reversed(order):
        latest[key] = min((latest[c] for c in children[key]),default=critical)-costs[key]
    details = [{'id':k,'operation':items[k]['operation'],
                'dependencies':sorted(parents[k]),'successors':sorted(children[k]),
                'credits':costs[k],'wave':level[k],
                'earliest_start_credits':start[k],'earliest_finish_credits':finish[k],
                'latest_start_credits':latest[k],'slack_credits':latest[k]-start[k]}
               for k in order]
    body = {'schema':1,'policy':'scientific_dag_topological_v1',
            'manifest_sha256':manifest['sha256'],'plan_sha256':manifest['plan_sha256'],
            'topological_order':order,'ordered_plan':ordered,'nodes':details,
            'edges':[{'from':p,'to':k} for k in order for p in sorted(parents[k])],
            'waves':[sorted(w) for w in waves],'dependency_depth':len(waves),
            'max_wave_width':max(map(len,waves)),'total_credits':manifest['credits'],
            'critical_path':list(critical_path),'critical_path_credits':critical,
            'critical_node_ids':[k for k in order if latest[k]==start[k]],
            'roots':sorted(k for k in order if not parents[k]),
            'leaves':sorted(k for k in order if not children[k])}
    return dict(body,graph_sha256=hashlib.sha256(canonical(body).encode('utf-8')).hexdigest(),
                execution_performed=False,hardware_verified=False,
                timing_estimated=False,parallel_execution_guaranteed=False,
                parameter_validation='signature_only',persisted=False)
