"""One-use coordinated research missions over the five existing OMEGA architectures."""
import json
import secrets
import time
from collections import OrderedDict
from threading import RLock
from omega_genesis import _hash
from omega_workbench import canonical
from omega_athena_acquisition import _guard
from omega_athena_research import preview as research_preview,run as research_run
from omega_neural_missions import plan as neural_plan,run as neural_run
from omega_logos_tools import synthesis_prompt

POLICY='omega_unified_intelligence_v1'
TTL=180
LIMIT=8

def inventory():
    return dict(policy=POLICY,architectures=[
        dict(name='LOGOS',role='local evidence synthesis prompt',external_model_called=False),
        dict(name='GENESIS',role='registered falsifiable numerical hypothesis'),
        dict(name='PROMETHEUS EXTREME',role='optional local inference from saved weights or active lineage'),
        dict(name='TITAN INFINITY',role='resource-admitted scientific CPU execution'),
        dict(name='ATHENA CONTINUUM',role='evaluated skill selection and bibliographic context')],
        independent_verifier='ORACLE',mission='numerical_research',approval_ttl_seconds=TTL,
        automatic_training=False,automatic_network=False,full_application_certified=False)

def _normalize(spec):
    if not isinstance(spec,dict) or set(spec)!={'research','prediction'} or not isinstance(spec['research'],dict):
        raise ValueError('invalid unified mission')
    raw=canonical(spec)
    if len(raw.encode())>32000:raise ValueError('unified mission budget')
    q=json.loads(raw);p=q['prediction']
    if p is not None:
        if not isinstance(p,dict) or set(p)!={'source','key','rows'} or p['source'] not in ('weights','lineage'):
            raise ValueError('only explicit local neural inference is supported')
        if not isinstance(p['rows'],list) or not 1<=len(p['rows'])<=8:
            raise ValueError('unified prediction row budget')
    return q

def preview(server,spec):
    q=_normalize(spec);t=server.autotune;_guard(t)
    r=research_preview(server,q['research'])
    neural=None
    if q['prediction'] is not None:
        neural=neural_plan(server,dict(goal='predict',options=q['prediction']))
    _guard(t)
    reasons=list(r['reasons'])
    if neural is not None and not neural['admissible']:reasons.append('neural_inference_not_admitted')
    body=dict(policy=POLICY,spec_sha256=_hash(q),research_binding=r['approval_sha256'],
              hypothesis_id=r['hypothesis_id'],evaluation=r['evaluation'],
              prediction_binding=neural['mission_sha256'] if neural else None,
              prediction_route=neural['route'] if neural else None,
              compute_route=r['route'],workers=r['workers'],reasons=sorted(set(reasons)),
              admissible=r['admissible'] and (neural is None or neural['admissible']))
    return dict(**body,approval_sha256=_hash(body),research=r,neural=neural,
                executed=False,network_called=False,model_weights_changed=False,
                inference_is_independent_context=True,scientific_truth_proven=False)

class UnifiedMissions:
    def __init__(self,clock=time.monotonic):
        self.clock=clock;self.pending=OrderedDict();self.lock=RLock()
    def _expire(self):
        now=self.clock()
        for k in list(self.pending):
            if self.pending[k][0]<=now:del self.pending[k]
    def prepare(self,server,spec):
        q=_normalize(spec);p=preview(server,q);ticket=None
        if p['admissible']:
            with self.lock:
                self._expire()
                while len(self.pending)>=LIMIT:self.pending.popitem(last=False)
                ticket=secrets.token_hex(24)
                self.pending[ticket]=(self.clock()+TTL,canonical(q),p['approval_sha256'])
        return dict(**p,ticket=ticket,expires_in_seconds=TTL if ticket else 0)
    def run(self,server,ticket,approval_sha256,confirm):
        if confirm is not True or not isinstance(ticket,str) or len(ticket)!=48:
            raise ValueError('explicit unified authorization required')
        with self.lock:
            self._expire();entry=self.pending.get(ticket)
            if entry is None or entry[2]!=approval_sha256:raise ValueError('invalid or expired unified approval')
            del self.pending[ticket]
        q=json.loads(entry[1]);p=preview(server,q)
        if not p['admissible'] or p['approval_sha256']!=approval_sha256:
            raise ValueError('unified mission changed; prepare again')
        t=server.autotune;_guard(t)
        r=research_run(server,q['research'],p['research_binding'],True)
        # Keep the original report as the authoritative numerical result.
        sha=r['report_sha256'];steps=[dict(architecture='GENESIS',state='hypothesis_loaded'),
                                    dict(architecture='ATHENA CONTINUUM',state='research_assessed'),
                                    dict(architecture='TITAN INFINITY',state='report_saved')]
        prediction=None;reason=None;logos=None
        try:
            if q['prediction'] is None:
                steps.append(dict(architecture='PROMETHEUS EXTREME',state='not_requested'))
            elif r['assessment']['conclusion']=='inconclusive':
                steps.append(dict(architecture='PROMETHEUS EXTREME',state='not_attempted'))
                reason='research_inconclusive'
            else:
                _guard(t)
                child=server.neural_missions.prepare(server,dict(goal='predict',options=q['prediction']))
                if not child['admissible'] or child['mission_sha256']!=p['prediction_binding']:
                    raise ValueError('neural route changed')
                n=neural_run(server,child['ticket'],child['mission_sha256'],True)
                prediction=n['result']
                steps.append(dict(architecture='PROMETHEUS EXTREME',state='inference_returned'))
        except (ValueError,TypeError,ArithmeticError,KeyError):
            reason='neural_inference_stopped'
            steps.append(dict(architecture='PROMETHEUS EXTREME',state='stopped'))
        try:
            _guard(t)
            envelope=next((e for e in reversed(server.store.history('plan')) if e['sha256']==sha),None)
            if envelope is None:raise ValueError('original report missing')
            logos=synthesis_prompt(envelope)
            _guard(t)
            steps.append(dict(architecture='LOGOS',state='local_prompt_prepared'))
        except (ValueError,TypeError,ArithmeticError,KeyError):
            logos=None;reason=reason or 'synthesis_stopped'
            steps.append(dict(architecture='LOGOS',state='stopped'))
        # No generated text is sent to a provider; inference is never scientific evidence.
        body=dict(policy=POLICY,approval_sha256=approval_sha256,hypothesis_id=p['hypothesis_id'],
                  evaluation=p['evaluation'],report_sha256=sha,research=r,
                  neural_prediction=prediction,neural_prediction_is_evidence=False,
                  logos_synthesis=logos,steps=steps,stopped_reason=reason,
                  state='partial' if reason else 'completed',
                  original_report_saved=True,mission_persisted=False,network_called=False,
                  external_language_model_called=False,model_weights_changed=False,
                  automatic_retry=False,scientific_truth_proven=False,full_application_certified=False)
        return dict(**body,sha256=_hash(body))
