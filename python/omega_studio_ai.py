"""Explicit local PROMETHEUS studio admission, with optional registered dense model."""
from omega_knowledge import export_model
from omega_operations import OPERATIONS, bind_parameters
from omega_resources import MAX_CREDITS, enforce_budget
from omega_workbench import validate_plan, enforce_report_capacity

MODEL_OPERATIONS = frozenset({'dense_inference','dense_explain'})


def prepare_ai_plan(operation, parameters, registry, model_id=None, *, budget=MAX_CREDITS):
    if (not isinstance(operation,str) or operation not in OPERATIONS
            or OPERATIONS[operation][0]!='PROMETHEUS' or not isinstance(parameters,dict)):
        raise ValueError('invalid scientific AI operation or parameters')
    params = dict(parameters)
    if model_id is not None:
        if operation not in MODEL_OPERATIONS or 'model' in params:
            raise ValueError('registered model incompatible or ambiguous')
        model = registry.load(model_id)
        params['model'] = export_model(model)
    plan = validate_plan([{'id':'ai-studio','operation':operation,'parameters':params}])
    bind_parameters(operation,plan[0]['parameters'])
    enforce_budget(plan,budget)
    enforce_report_capacity(plan)
    return plan
