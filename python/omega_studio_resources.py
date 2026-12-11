"""Read-only resource planning through a fixed subset of ATLAS operations."""
from omega_operations import OPERATIONS, bind_parameters
from omega_resources import MAX_CREDITS, enforce_budget
from omega_workbench import validate_plan, enforce_report_capacity, run_plan, verify_report

PREVIEW_OPERATIONS = frozenset({
    'atlas_job_manifest','atlas_schedule_round','atlas_balance_round',
    'atlas_dag_plan','atlas_resource_plan','atlas_performance_compare'})


def resource_preview(operation, parameters, *, budget=MAX_CREDITS):
    if (not isinstance(operation,str) or operation not in PREVIEW_OPERATIONS
            or OPERATIONS[operation][0]!='ATLAS' or not isinstance(parameters,dict)):
        raise ValueError('invalid resource preview operation')
    plan = validate_plan([{'id':'resource-preview','operation':operation,'parameters':parameters}])
    bind_parameters(operation,plan[0]['parameters'])
    enforce_budget(plan,budget)
    enforce_report_capacity(plan)
    envelope = run_plan(plan,budget=budget)
    if not verify_report(envelope):
        raise ValueError('invalid resource preview report')
    return {'envelope':envelope,'persisted':False,'resources_reserved':False,
            'remote_execution_performed':False,'hardware_verified':False}
