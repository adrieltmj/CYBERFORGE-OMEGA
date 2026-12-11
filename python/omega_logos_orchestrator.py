"""Unified bounded LOGOS missions; one explicit approval, one selected action."""
import hashlib
import json
import re
import secrets
import time
import threading
from collections import OrderedDict
from omega_workbench import canonical
from omega_logos import ask
from omega_logos_agents import run_team
from omega_logos_strategy import choose_strategy
from omega_logos_tools import ToolApprovals,execute_approved,synthesis_prompt
from omega_cpu_policy import check_admission

ACTIONS=('local_calculation','recall_evidence','single_model','multi_role_review')
LIMIT=8
TTL=300
FIELDS={'objective','domain','complexity','mode','provider','model','allow_model','total_tokens','memory_query','plan'}

def _hash(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()

class Missions:
    """Ephemeral mission previews, not authentication against local processes."""
    def __init__(self,clock=time.monotonic):
        self.clock=clock;self.rows=OrderedDict();self.lock=threading.RLock()
    def _expire(self):
        now=self.clock()
        for key in list(self.rows):
            if self.rows[key][0]<=now:del self.rows[key]
    def prepare(self,memory,bench,state,budget,request):
        if not isinstance(request,dict) or set(request)!=FIELDS:
            raise ValueError('invalid mission request')
        request=json.loads(canonical(request))
        route=choose_strategy(memory,state,budget=budget,**request)
        feedback=[]
        if route['strategy'] in ('single_model','multi_role_review'):
            for group in bench.compare()['groups']:
                if group['provider']==request['provider'] and group['model']==request['model']:
                    feedback.append(group)
        # Benchmarks are advisory, never treated as generalized competence.
        spec=dict(request=request,route=route)
        raw=canonical(spec);sha=_hash(spec);ticket=None
        if route['strategy'] in ACTIONS:
            ticket=secrets.token_hex(24)
            with self.lock:
                self._expire()
                while len(self.rows)>=LIMIT:self.rows.popitem(last=False)
                self.rows[ticket]=(self.clock()+TTL,raw,sha)
        return dict(schema=1,mission_sha256=sha,ticket=ticket,expires_in_seconds=TTL if ticket else None,
                    strategy=route,benchmark_feedback=feedback[:4],benchmark_feedback_used_to_route=False,
                    executed=False,model_called=False,confirmation_required=ticket is not None)
    def _find(self,ticket,sha):
        if not isinstance(ticket,str) or not re.fullmatch('[0-9a-f]{48}',ticket):
            raise ValueError('invalid mission approval')
        self._expire()
        row=self.rows.get(ticket)
        if row is None or row[2]!=sha:raise ValueError('expired or mismatched mission')
        return json.loads(row[1])
    def action(self,ticket,sha,confirm):
        if confirm is not True:raise ValueError('explicit mission approval required')
        with self.lock:return self._find(ticket,sha)['route']['strategy']
    def consume(self,ticket,sha,confirm):
        if confirm is not True:raise ValueError('explicit mission approval required')
        with self.lock:
            spec=self._find(ticket,sha);del self.rows[ticket]
            return spec

def run_mission(missions,server,ticket,mission_sha256,confirm,*,caller=None,team_runner=None):
    """Caller must hold the appropriate local science or model lock."""
    if confirm is not True:raise ValueError('explicit mission approval required')
    state=server.autotune.snapshot()
    check_admission(state)
    spec=missions.consume(ticket,mission_sha256,confirm)
    request=spec['request'];route=spec['route'];action=route['strategy']
    # Never silently substitute an action or budget after approval.
    current=choose_strategy(server.logos_memory,state,budget=server.plan_budget,**request)
    for key in ('strategy','model_preview','local_plan','memory_candidates'):
        if current[key]!=route[key]:raise ValueError('mission changed; prepare again')
    result=dict(schema=1,mission_sha256=mission_sha256,strategy=action,
                state='completed',model_called=False,tools_executed=False,
                scientific_validity_proven=False,automatic_retry=False,
                next_confirmation_required=False)
    if action=='local_calculation':
        approvals=ToolApprovals()
        p=approvals.prepare(canonical(route['local_plan']['plan']),server.plan_budget)
        calculation=execute_approved(approvals,server.store,server.autotune,p['ticket'],
                        p['plan_sha256'],True,server.plan_budget,events=server.events)
        result.update(tools_executed=True,calculation=calculation,
                      next_confirmation_required=True)
    elif action=='recall_evidence':
        keys=[r['id'] for r in route['memory_candidates'][:1]]
        result.update(context=server.logos_memory.context(keys,request['objective']),
                      state='context_prepared',next_confirmation_required=True)
    elif action=='single_model':
        p=route['model_preview'];call=ask if caller is None else caller
        result.update(model_called=True,answer=call(p['provider'],p['model'],p['question'],
                            confirm=True,max_tokens=p['max_tokens']))
    elif action=='multi_role_review':
        p=route['model_preview'];s=p['spec'];call=run_team if team_runner is None else team_runner
        answer=call(s['provider'],s['model'],s['question'],s['roles'],s['total_tokens'],
                    p['team_sha256'],True)
        result.update(model_called=answer['attempted_calls']>0,team=answer,
                      state=answer['state'])
    else:raise ValueError('mission action unavailable')
    result['sha256']=_hash(result)
    return result
