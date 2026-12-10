"""Read-only consistency gate for the bounded scientific operation contracts."""
import inspect
import json
from collections import Counter


def audit_contracts(catalogue, operations, signatures, credits, modules, limit):
    """Inspect internal contract metadata without executing scientific operations."""
    errors = []
    expected = set(operations)
    if set(signatures) != expected:
        errors.append('signature registry differs from operations')
    if set(credits) != expected:
        errors.append('credit registry differs from operations')
    if type(limit) is not int or limit < 1:
        errors.append('invalid credit limit')
    elif any(type(v) is not int or not 1 <= v <= limit for v in credits.values()):
        errors.append('invalid operation credit')
    declared = catalogue['modules']
    ids = [m['id'] for m in declared]
    if len(ids) != len(set(ids)) or set(ids) != set(modules):
        errors.append('module inventory mismatch')
    seen = Counter()
    counts = Counter()
    for module in declared:
        key = module['id']
        if not isinstance(module['services'], list) or any(
                not isinstance(s, str) or not s for s in module['services']):
            errors.append('invalid service metadata: ' + key)
        for item in module['operations']:
            name = item['name']
            seen[name] += 1
            counts[key] += 1
            if name not in operations or operations[name][0] != key:
                errors.append('operation ownership mismatch: ' + name)
                continue
            if name not in signatures:
                continue
            signature = signatures[name]
            expected_parameters = [
                dict(name=p.name, required=p.default is inspect.Parameter.empty)
                for p in signature.parameters.values()]
            if item['parameters'] != expected_parameters:
                errors.append('parameter metadata mismatch: ' + name)
            example = item['example']
            if example['operation'] != name:
                errors.append('example operation mismatch: ' + name)
            try:
                signature.bind(**example['parameters'])
            except TypeError:
                errors.append('example signature mismatch: ' + name)
    if set(seen) != expected or any(n != 1 for n in seen.values()):
        errors.append('catalogue operation coverage mismatch')
    if type(catalogue['operation_count']) is not int or catalogue['operation_count'] != len(expected):
        errors.append('declared operation count mismatch')
    return {'schema': 1, 'scope': 'scientific_contract_metadata',
            'operation_count': len(expected), 'module_count': len(modules),
            'operations_by_module': {key: counts[key] for key in sorted(modules)},
            'errors': errors, 'passed': not errors,
            'solvers_executed': False, 'industrial_certification': False}


def main():
    from omega_catalog import catalog, MODULES
    from omega_operations import OPERATIONS, SIGNATURES
    from omega_resources import CREDITS, MAX_CREDITS
    report = audit_contracts(catalog(), OPERATIONS, SIGNATURES, CREDITS,
                             MODULES, MAX_CREDITS)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
