"""Strict like-for-like comparison of retained simulated models, not empirical ranking."""
from fractions import Fraction
from itertools import combinations
from omega_genesis import _hash,_id
from omega_genesis_experiment import prepare_design
from omega_genesis_simulation import validate_simulation
from omega_workbench import canonical

MAX_MODELS=4
MAX_COMPARISON_BYTES=524288

def _protocol(record):
    return prepare_design(record['protocol']['design'])

def _conditions(p):
    d=p['design'];m=d['model']
    # Require literal coherent SI labels as well as matching domains.
    # Do not infer semantic equivalence merely from dimensional equality.
    return dict(variables=sorted(m['variables'],key=lambda v:v['name']),
                factors=d['factors'],fixed=d['fixed'],outputs=d['outputs'],
                output_units=p['output_units'],conditions=p['conditions'],
                schedule=p['schedule'],repetitions=d['repetitions'],
                criteria=d['criteria'])

def _model_identity(p):
    model=dict(p['design']['model'])
    model.pop('title')
    return _hash(model)

def compare_simulations(records):
    if not isinstance(records,list) or not 2<=len(records)<=MAX_MODELS:
        raise ValueError('two to four retained simulations required')
    for r in records:validate_simulation(r)
    ids=[r['sha256'] for r in records]
    if len(set(ids))!=len(ids):raise ValueError('duplicate simulation')
    protocols=[_protocol(r) for r in records]
    common=_conditions(protocols[0])
    if any(canonical(_conditions(p))!=canonical(common) for p in protocols[1:]):
        raise ValueError('comparison requires identical variables, units, conditions, schedule and criteria')
    identities=[_model_identity(p) for p in protocols]
    if len(set(identities))!=len(identities):
        raise ValueError('distinct model definitions required, not renamed copies')
    models=[]
    for record,p,identity in zip(records,protocols,identities):
        summary=record['summary'];checks=summary['criteria']
        models.append(dict(simulation_sha256=record['sha256'],protocol_id=p['id'],
                           hypothesis_id=p['design']['hypothesis_id'],
                           model_title=p['design']['model']['title'],model_definition_sha256=identity,
                           assessment=summary['assessment'],
                           complete=summary['all_runs_complete'],
                           successful_runs=summary['successful_runs'],planned_runs=summary['planned_runs'],
                           criteria=[dict(index=i,status=c['status'],simulated_value=c['simulated_value'],
                                          interval=c['declared_uncertainty_interval'])
                                     for i,c in enumerate(checks)]))
    pairs=[]
    for i,j in combinations(range(len(models)),2):
        a,b=models[i],models[j];comparisons=[]
        for x,y in zip(a['criteria'],b['criteria']):
            delta=None;relation='unavailable'
            if a['complete'] and b['complete'] and x['simulated_value'] is not None and y['simulated_value'] is not None:
                delta=str(Fraction(y['simulated_value'])-Fraction(x['simulated_value']))
                al,ah=map(Fraction,x['interval']);bl,bh=map(Fraction,y['interval'])
                relation='disjoint' if ah<bl or bh<al else 'overlap'
            comparisons.append(dict(index=x['index'],delta_second_minus_first=delta,
                                    declared_intervals=relation,
                                    first_status=x['status'],second_status=y['status']))
        pairs.append(dict(first=a['simulation_sha256'],second=b['simulation_sha256'],
                          criteria=comparisons))
    result=dict(schema=1,comparison_scope='matched_deterministic_simulations',
                common_design_sha256=_hash(common),criteria=common['criteria'],
                output_units=common['output_units'],models=models,pairs=pairs,
                all_complete=all(m['complete'] for m in models),
                selected_model=None,ranking_performed=False,
                model_equivalence_proven=False,independent_verification_performed=False,
                empirical_validation=False,scientific_validity_proven=False,
                executed=False,persisted=False,
                limitation='Recorded simulated values only. Same criteria and design do not establish semantic comparability, model truth, novelty or empirical superiority. Different interval outcomes are not statistical significance.')
    result['sha256']=_hash(result)
    if len(canonical(result).encode())>MAX_COMPARISON_BYTES:
        raise ValueError('comparison byte budget exceeded')
    return result

def compare_retained(store,keys):
    if not isinstance(keys,list) or not 2<=len(keys)<=MAX_MODELS:
        raise ValueError('two to four simulation identifiers required')
    keys=[_id(key) for key in keys]
    if len(set(keys))!=len(keys):raise ValueError('duplicate simulation identifier')
    return compare_simulations([store.get(key) for key in keys])
