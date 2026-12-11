"""Non-executing compilation contract for the professional scientific editor."""
from omega_atlas_dag import atlas_dag_plan
from omega_resources import MAX_CREDITS, enforce_budget, validate_budget
from omega_workbench import report_capacity


def compile_experiment(nodes, *, budget=MAX_CREDITS):
    limit = validate_budget(budget)
    graph = atlas_dag_plan(nodes)
    plan = graph['ordered_plan']
    enforce_budget(plan, limit)
    return {'schema':1,'graph':graph,'credit_limit':limit,
            'report_capacity':report_capacity(plan),
            'parameter_validation':'signature_only',
            'execution_performed':False,'persisted':False}
