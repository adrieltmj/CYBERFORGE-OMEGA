"""Explicit local scientific catalogue smoke check (not full release certification)."""
import copy
import json


def check_examples(catalogue, execute, verify):
    cases = []
    for module in catalogue['modules']:
        for operation in module['operations']:
            name = operation['name']
            try:
                expected = [copy.deepcopy(operation['example'])]
                if expected[0]['operation'] != name:
                    raise ValueError('catalogue operation mismatch')
                report = execute(copy.deepcopy(expected))
                results = report['report']['results']
                if (not verify(report) or report['report']['plan'] != expected
                        or len(results) != 1 or results[0]['status'] != 'ok'
                        or results[0]['id'] != expected[0]['id']
                        or results[0]['module'] != module['id']):
                    raise ValueError('unsuccessful report')
                cases.append({'operation': name, 'module': module['id'], 'status': 'verified',
                              'report_sha256': report['sha256']})
            except (ValueError, TypeError, ArithmeticError, RuntimeError, OSError, KeyError, IndexError, ImportError) as exc:
                cases.append({'operation': name, 'module': module['id'], 'status': 'failed',
                              'error': type(exc).__name__})
    verified = sum(c['status'] == 'verified' for c in cases)
    coverage = len(cases) == catalogue['operation_count'] == len({c['operation'] for c in cases})
    return {'schema': 1, 'scope': 'catalogue_examples_only', 'expected': catalogue['operation_count'],
            'executed': len(cases), 'verified': verified, 'failed': len(cases)-verified,
            'coverage_complete': coverage, 'passed': bool(cases) and coverage and verified == len(cases),
            'cases': cases}


def main():
    from omega_catalog import catalog
    from omega_workbench import run_plan, verify_report
    report = check_examples(catalog(), run_plan, verify_report)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
