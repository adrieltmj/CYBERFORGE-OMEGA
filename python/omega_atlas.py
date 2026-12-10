"""Static analysis of bounded scientific plans, without executing operations."""
from omega_operations import OPERATIONS, bind_parameters
from omega_workbench import canonical, validate_plan


def analyze_plan(plan):
    plan = validate_plan(plan)
    levels = {}; stages = []; nodes = []
    for item in plan:
        key = item['id']; params = item['parameters']
        module, func = OPERATIONS[item['operation']]
        bind_parameters(item['operation'], params)
        deps = sorted({v['$ref'] for v in params.values() if isinstance(v,dict) and '$ref' in v})
        level = 1 + max((levels[d] for d in deps), default=0)
        levels[key] = level
        if len(stages) < level: stages.append([])
        stages[level-1].append(key)
        nodes.append(dict(id=key,module=module,operation=item['operation'],depends_on=deps,stage=level))
    return dict(nodes=nodes, stages=stages, operation_count=len(plan),
                dependency_depth=len(stages), max_independent_stage=max(map(len,stages)),
                input_bytes=len(canonical(plan).encode()), execution='sequential',
                parameter_validation='signature_only')
