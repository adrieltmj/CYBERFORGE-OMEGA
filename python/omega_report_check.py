"""Structural validation of local scientific reports, independent of execution."""


def valid_report_structure(report):
    if not isinstance(report, dict) or set(report) != {'version', 'plan', 'results'}:
        return False
    version, plan, results = report['version'], report['plan'], report['results']
    if not isinstance(version, str) or not 1 <= len(version) <= 64:
        return False
    if not isinstance(plan, list) or not isinstance(results, list) or not 1 <= len(plan) <= 16 or len(plan) != len(results):
        return False
    seen = set()
    for step, result in zip(plan, results):
        if not isinstance(step, dict) or set(step) != {'id', 'operation', 'parameters'}:
            return False
        key, operation = step['id'], step['operation']
        if not isinstance(key, str) or not 1 <= len(key) <= 64 or key in seen:
            return False
        if not isinstance(operation, str) or not 1 <= len(operation) <= 128 or not isinstance(step['parameters'], dict):
            return False
        seen.add(key)
        if not isinstance(result, dict) or result.get('id') != key:
            return False
        module = result.get('module')
        if not isinstance(module, str) or not 1 <= len(module) <= 64:
            return False
        if result.get('status') == 'ok':
            if set(result) != {'id', 'module', 'status', 'result'} or not isinstance(result['result'], dict):
                return False
        elif result.get('status') == 'error':
            if set(result) != {'id', 'module', 'status', 'error'} or not isinstance(result['error'], str) or not result['error']:
                return False
        else:
            return False
    return True
