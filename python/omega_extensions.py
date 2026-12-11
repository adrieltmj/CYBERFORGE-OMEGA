"""Portable declarative scientific recipes: no code loading or implicit execution."""
import hashlib
import re
from omega_workbench import canonical,validate_plan
from omega_operations import bind_parameters
from omega_resources import MAX_CREDITS,enforce_budget,estimate_validated

def _hash(body):
    return hashlib.sha256(canonical(body).encode()).hexdigest()

def _body(name,version,plan):
    if not isinstance(name,str) or not re.fullmatch(r'[a-z][a-z0-9_-]{0,63}',name):
        raise ValueError('invalid recipe name')
    if not isinstance(version,str) or not re.fullmatch(r'[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}',version):
        raise ValueError('invalid recipe version')
    plan=validate_plan(plan)
    for b in plan: bind_parameters(b['operation'],b['parameters'])
    enforce_budget(plan,MAX_CREDITS)
    return dict(schema=1,kind='omega_scientific_recipe',name=name,version=version,plan=plan)

def create_recipe(name,version,plan):
    body=_body(name,version,plan)
    result=dict(body=body,sha256=_hash(body))
    canonical(result)
    return result

def preview_recipe(recipe,budget=MAX_CREDITS):
    if not isinstance(recipe,dict) or set(recipe)!={'body','sha256'}:
        raise ValueError('invalid recipe envelope')
    body=recipe['body']
    if not isinstance(body,dict) or set(body)!={'schema','kind','name','version','plan'} or type(body['schema']) is not int or body['schema']!=1 or body['kind']!='omega_scientific_recipe':
        raise ValueError('unsupported recipe schema')
    rebuilt=_body(body['name'],body['version'],body['plan'])
    if recipe['sha256']!=_hash(rebuilt) or canonical(rebuilt)!=canonical(body):
        raise ValueError('recipe integrity mismatch')
    enforce_budget(rebuilt['plan'],budget)
    return dict(name=body['name'],version=body['version'],sha256=recipe['sha256'],
                plan=rebuilt['plan'],resources=estimate_validated(rebuilt['plan'],budget),
                executed=False,installed=False,scope='registered_operations_only')
