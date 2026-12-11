"""Explicitly selected model gateway. No autonomous tools, execution or hidden requests."""
import argparse
import json
import os
import re
import sys
from urllib.request import Request,build_opener,ProxyHandler,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from omega_creation import SKILLS
from omega_workbench import validate_plan,canonical
from omega_operations import bind_parameters
from omega_resources import enforce_budget,MAX_CREDITS,estimate_validated

LIMIT=262144
ENDPOINTS={'openai':'https://api.openai.com/v1/responses','ollama':'http://127.0.0.1:11434/api/chat'}
SYSTEM=('You are an OMEGA scientific assistant. Answer in the user language. '
        'Distinguish facts, assumptions and hypotheses. Do not claim that calculations '
        'or experiments were executed. State uncertainty and limitations. '
        'If proposing experiments, request explicit verification. Never invent citations.')

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None

def _question(value):
    if not isinstance(value,str) or not 1<=len(value.encode('utf-8'))<=16384 or not value.strip():
        raise ValueError('question byte limit')
    return value

def _model(value):
    if not isinstance(value,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}',value):
        raise ValueError('invalid model name')
    return value

def validate_history(history):
    """Accept only complete user/assistant turns, never client system instructions."""
    if history is None: return []
    if not isinstance(history,list) or len(history)>12 or len(history)%2:
        raise ValueError('invalid conversation length')
    total=0;result=[]
    for index,item in enumerate(history):
        if not isinstance(item,dict) or set(item)!={'role','content'}:
            raise ValueError('invalid conversation message')
        role='user' if index%2==0 else 'assistant'
        if item['role']!=role: raise ValueError('invalid conversation role')
        content=_question(item['content'])
        total+=len(content.encode('utf-8'))
        if total>24576: raise ValueError('conversation byte limit')
        result.append(dict(role=role,content=content))
    return result

def _request(provider,model,question,max_tokens,history=None):
    if not isinstance(provider,str) or provider not in ENDPOINTS: raise ValueError('unknown provider')
    _model(model);_question(question)
    if type(max_tokens) is not int or not 128<=max_tokens<=4096:
        raise ValueError('invalid output budget')
    history=validate_history(history)
    messages=history+[dict(role='user',content=question)]
    if provider=='openai':
        body=dict(model=model,instructions=SYSTEM,input=messages if history else question,max_output_tokens=max_tokens,store=False)
    else:
        body=dict(model=model,messages=[dict(role='system',content=SYSTEM),
                    *messages],stream=False,
                    options=dict(num_predict=max_tokens),keep_alive=0)
    return body

def capabilities():
    return dict(schema=1,providers=['openai','ollama'],external_calls_require_opt_in=True,
                automatic_execution=False,model_weights_included=False,
                question_bytes=16384,max_output_tokens=4096,history_messages=12,history_bytes=24576,
                openai_key_configured=bool(os.environ.get('OPENAI_API_KEY')),
                local_provider_verified=False,network_verified=False)

def _extract(provider,reply):
    if not isinstance(reply,dict): raise ValueError('invalid model response')
    if provider=='openai':
        if reply.get('status')!='completed': raise ValueError('incomplete model response')
        parts=[]
        for item in reply.get('output',[]):
            if isinstance(item,dict) and item.get('type')=='message':
                for part in item.get('content',[]):
                    if isinstance(part,dict) and part.get('type')=='output_text':
                        if not isinstance(part.get('text'),str): raise ValueError('invalid output text')
                        parts.append(part['text'])
        answer='\n'.join(parts)
    else:
        if reply.get('done') is not True or reply.get('done_reason')=='length':
            raise ValueError('incomplete model response')
        message=reply.get('message')
        answer=message.get('content') if isinstance(message,dict) else None
    if not isinstance(answer,str) or not answer.strip() or len(answer.encode())>65536:
        raise ValueError('empty or oversized response')
    return answer

def ask(provider,model,question,*,confirm=False,max_tokens=1024,history=None,opener=None):
    body=_request(provider,model,question,max_tokens,history)
    if confirm is not True: raise ValueError('explicit provider consent required')
    headers={'Content-Type':'application/json','Accept':'application/json'}
    if provider=='openai':
        key=os.environ.get('OPENAI_API_KEY','')
        if not key or len(key)>4096 or any(ord(c)<33 or ord(c)>126 for c in key):
            raise ValueError('OPENAI_API_KEY not configured')
        headers['Authorization']='Bearer '+key
    request=Request(ENDPOINTS[provider],data=json.dumps(body,ensure_ascii=False).encode(),headers=headers,method='POST')
    # No environment proxy, redirect, tool invocation or automatic retry.
    client=opener if opener is not None else build_opener(ProxyHandler({}),NoRedirect())
    try:
        with client.open(request,timeout=60) as response:
            raw=response.read(LIMIT+1)
    except (HTTPError,URLError,OSError) as exc:
        raise ValueError('model provider unavailable or rejected request') from None
    if len(raw)>LIMIT: raise ValueError('response byte limit')
    answer=_extract(provider,json.loads(raw.decode('utf-8')))
    return dict(provider=provider,requested_model=model,answer=answer,
                independently_verified=False,tools_executed=False,stored_locally=False,
                history_messages=len(history or []))

def preview_proposal(plan,budget=MAX_CREDITS):
    """Validate untrusted model-proposed registered operations; never execute them."""
    plan=validate_plan(plan)
    for block in plan: bind_parameters(block['operation'],block['parameters'])
    enforce_budget(plan,budget)
    return dict(plan=plan,resources=estimate_validated(plan,budget),executed=False,
                independently_verified=False,scientific_validity_proven=False)

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--provider',choices=tuple(ENDPOINTS),required=True)
    parser.add_argument('--model',required=True)
    parser.add_argument('--max-tokens',type=int,default=1024)
    parser.add_argument('--confirm',action='store_true',help='Consent to send the question to the chosen provider; OpenAI may bill usage')
    args=parser.parse_args(argv)
    if not args.confirm: parser.error('explicit --confirm required')
    print('Question (one line):',file=sys.stderr)
    question=sys.stdin.readline(16385).rstrip('\r\n')
    try:
        print(json.dumps(ask(args.provider,args.model,question,confirm=True,max_tokens=args.max_tokens),ensure_ascii=False))
    except (ValueError,TypeError,RecursionError,UnicodeError):
        parser.exit(1,'LOGOS: request failed; check configuration, availability or limits\n')
    return 0

if __name__=='__main__': raise SystemExit(main())
