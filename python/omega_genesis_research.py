"""One-shot, bounded research campaigns over existing GENESIS engines."""
import json
import secrets
import time
import sqlite3
from collections import OrderedDict
from threading import RLock
from omega_genesis import _hash,_id
from omega_workbench import canonical
from omega_cpu_policy import AdmissionPaused,check_admission
from omega_genesis_counterexample import prepare_search,run_search
from omega_genesis_optimization import prepare_optimization,run_optimization
from omega_genesis_comparison import _conditions,_model_identity,compare_simulations
from omega_genesis_experiment import prepare_design

TTL=300
LIMIT=8
POLICY='genesis_research_campaign_v1'

def _prepare(server,request):
    if not isinstance(request,dict) or set(request)!={'protocol_id','peers','search','optimization'}:
        raise ValueError('invalid research campaign')
    if len(canonical(request).encode())>60000:raise ValueError('research request budget')
    p=server.genesis_experiments.get(_id(request['protocol_id']))
    model=p['design']['model'];hypothesis_id=p['design']['hypothesis_id']
    if hypothesis_id is not None:server.genesis.get(hypothesis_id)
    peers=request['peers']
    if not isinstance(peers,list) or len(peers)>3:raise ValueError('up to three peer records')
    peers=[_id(key) for key in peers]
    if len(set(peers))!=len(peers):raise ValueError('duplicate peer')
    identities={_model_identity(p)}
    for key in peers:
        r=server.genesis_simulations.get(key)
        other=prepare_design(r['protocol']['design'])
        if canonical(_conditions(other))!=canonical(_conditions(p)):
            raise ValueError('peer design not matched')
        identity=_model_identity(other)
        if identity in identities:raise ValueError('peer model not distinct')
        identities.add(identity)
    spec=dict(protocol_id=p['id'],peers=peers,search=None,optimization=None)
    stages=['simulation','reproduction']
    if peers:stages.append('comparison')
    budget=p['run_count']*2
    for key,prepare,hash_key,count_key in (
        ('search',prepare_search,'search_sha256','point_count'),
        ('optimization',prepare_optimization,'optimization_sha256','maximum_evaluations')):
        value=request[key]
        if value is not None:
            preview=prepare(value)
            if preview['model_sha256']!=p['model_sha256']:
                raise ValueError('optional stage must use identical registered model and hypothesis link')
            spec[key]=dict(spec=preview['spec'],sha256=preview[hash_key])
            stages.append(key)
            budget+=preview[count_key]
    body=dict(schema=1,policy=POLICY,protocol_id=p['id'],hypothesis_id=hypothesis_id,
              model_sha256=p['model_sha256'],specification=spec,stages=stages,
              maximum_model_point_evaluations=budget)
    return dict(**body,campaign_sha256=_hash(body),executed=False,model_called=False,
                empirical_validation=False,automatic_model_replacement=False)

class ResearchCampaigns:
    def __init__(self,clock=time.monotonic):
        self.clock=clock;self.pending=OrderedDict();self.lock=RLock()
    def _expire(self):
        now=self.clock()
        for ticket in list(self.pending):
            if self.pending[ticket][0]<=now:del self.pending[ticket]
    def prepare(self,server,request):
        preview=_prepare(server,request)
        ticket=secrets.token_hex(24)
        with self.lock:
            self._expire()
            while len(self.pending)>=LIMIT:self.pending.popitem(last=False)
            self.pending[ticket]=(self.clock()+TTL,canonical(request),preview['campaign_sha256'])
        return dict(**preview,ticket=ticket,expires_in_seconds=TTL)
    def consume(self,server,ticket,campaign_sha256,confirm):
        if confirm is not True or not isinstance(ticket,str) or len(ticket)!=48:
            raise ValueError('explicit campaign authorization required')
        with self.lock:
            self._expire();entry=self.pending.get(ticket)
            if entry is None or entry[2]!=campaign_sha256:raise ValueError('expired or mismatched campaign')
            del self.pending[ticket]
        p=_prepare(server,json.loads(entry[1]))
        if p['campaign_sha256']!=campaign_sha256:raise ValueError('campaign changed; prepare again')
        return p

def run_campaign(server,ticket,campaign_sha256,confirm):
    """Under the server operation lock; no network calls or implicit model changes."""
    p=server.genesis_campaigns.consume(server,ticket,campaign_sha256,confirm)
    spec=p['specification'];results={};steps=[];stopped=None
    gate=lambda:check_admission(server.autotune.snapshot())
    for stage in p['stages']:
        if stopped is not None:
            steps.append(dict(stage=stage,state='not_attempted'));continue
        state='completed'
        try:
            gate()
            if stage=='simulation':
                r=server.genesis_simulations.run(server.genesis_experiments,server.autotune,p['protocol_id'],True)
                record=r['record'];results[stage]=r
                if not r['saved']:stopped='simulation_archive_full'
                elif not record['summary']['all_runs_complete']:stopped='simulation_incomplete'
            elif stage=='reproduction':
                r=server.genesis_replays.run(server.genesis_simulations,server.autotune,
                                            results['simulation']['record']['sha256'],True)
                results[stage]=r
                if not r['saved']:stopped='reproduction_archive_full'
                elif r['report']['comparison']['conclusion']!='reproduced_exactly':
                    stopped='reproduction_not_exact'
            elif stage=='comparison':
                results[stage]=compare_simulations([results['simulation']['record']]+
                            [server.genesis_simulations.get(key) for key in spec['peers']])
            elif stage=='search':
                s=spec[stage];r=run_search(s['spec'],s['sha256'],True,admit=gate)
                results[stage]=r
                if r['resource_paused']:stopped='search_resource_paused'
            elif stage=='optimization':
                s=spec[stage];r=run_optimization(s['spec'],s['sha256'],True,admit=gate)
                results[stage]=r
                if r['resource_paused']:stopped='optimization_resource_paused'
            if stopped is not None:state='stopped'
        except AdmissionPaused:
            state='stopped';stopped=stage+'_resource_paused'
        except (ValueError,TypeError,ArithmeticError,RecursionError,sqlite3.Error):
            # Previous successful archives remain available. Do not expose raw exceptions.
            state='failed';stopped=stage+'_failed'
        steps.append(dict(stage=stage,state=state))
    result=dict(schema=1,policy=POLICY,campaign_sha256=campaign_sha256,
                protocol_id=p['protocol_id'],hypothesis_id=p['hypothesis_id'],
                maximum_model_point_evaluations=p['maximum_model_point_evaluations'],
                steps=steps,results=results,stopped_reason=stopped,
                state='completed' if stopped is None else 'partial',
                empirical_validation=False,scientific_validity_proven=False,
                model_called=False,automatic_model_replacement=False,automatic_retry=False,
                campaign_persisted=False,
                limitation='Completion means the requested bounded stages ran, not that an hypothesis is true. Simulation and replay may be archived individually; search, comparison, optimization and this campaign envelope are not persisted automatically. No autonomous physical discovery.')
    result['sha256']=_hash(result)
    return result
