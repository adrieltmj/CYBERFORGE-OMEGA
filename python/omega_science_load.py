"""Bounded local scientific queue/load check on disposable synthetic data."""
import argparse
import json
import platform
import statistics
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from omega_backup import verify_database
from omega_control import ReportStore
from omega_persistent_tasks import PersistentTasks
from omega_registry import ModelRegistry
from omega_workbench import verify_report

BATCH_SIZE = 8
MAX_BATCHES = 9
MAX_WORKERS = 4


def fixture(index):
    return [dict(id='mean-' + str(index), operation='describe',
                 parameters={'values': [index, index + 2]}),
            dict(id='dot-' + str(index), operation='dot',
                 parameters={'left': [index, 2], 'right': [3, 4]})]


def run_load(batches=2, workers=2):
    if type(batches) is not int or not 1 <= batches <= MAX_BATCHES:
        raise ValueError('invalid batch count')
    if type(workers) is not int or not 1 <= workers <= MAX_WORKERS:
        raise ValueError('invalid worker count')
    latencies = []
    expected = {}
    completed = {}
    saturation_checks = 0
    started = time.perf_counter()
    with tempfile.TemporaryDirectory(prefix='omega-science-load-') as directory:
        path = Path(directory) / 'synthetic.sqlite3'
        store = ReportStore(path)
        queue = PersistentTasks(store)
        ModelRegistry(store)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            for batch in range(batches):
                for slot in range(BATCH_SIZE):
                    index = batch * BATCH_SIZE + slot + 1
                    task = queue.enqueue(fixture(index))
                    expected[task['id']] = index
                try:
                    queue.enqueue(fixture(0))
                except ValueError as exc:
                    if str(exc) != 'queue full':
                        raise
                    saturation_checks += 1
                else:
                    raise ValueError('queue capacity was not enforced')
                def calculate():
                    before = time.perf_counter()
                    task = queue.run_next(store)
                    return task, (time.perf_counter() - before) * 1000
                for task, latency in pool.map(lambda _: calculate(), range(BATCH_SIZE)):
                    key = task['id']
                    if key not in expected or key in completed or task['state'] != 'completed' or task.get('errors') != 0:
                        raise ValueError('unexpected task completion')
                    completed[key] = task['sha256']
                    latencies.append(latency)
                if queue.snapshot()['pending']:
                    raise ValueError('queue did not drain')
        # Check retained reports independently against known scalar answers.
        history = store.history('plan')
        expected_ids = sorted(expected)[-64:]
        if len(history) != len(expected_ids):
            raise ValueError('unexpected report retention')
        retained = {}
        for envelope in history:
            if not verify_report(envelope):
                raise ValueError('invalid report fingerprint')
            report = envelope['report']
            step = report['plan'][0]['id']
            index = int(step.split('-')[1])
            if index in retained or report['plan'] != fixture(index):
                raise ValueError('unexpected scientific report identity')
            a, b = report['results']
            if (a['status'] != 'ok' or b['status'] != 'ok'
                    or a['result']['mean'] != index + 1
                    or b['result']['dot'] != 3 * index + 8):
                raise ValueError('scientific reference mismatch')
            retained[index] = envelope['sha256']
        # Reports are committed in queue order under the existing transaction.
        if retained != {expected[key]: completed[key] for key in expected_ids}:
            raise ValueError('task/report correspondence mismatch')
        state = queue.snapshot()
        if [task['id'] for task in state['history']] != sorted(expected)[-32:]:
            raise ValueError('unexpected task retention')
        audit = verify_database(path)
        if (audit['reports']['plan'] != len(expected_ids) or audit['queued_tasks'] != 0
                or audit['finished_tasks'] != min(32, len(expected))):
            raise ValueError('database audit mismatch')
    elapsed = time.perf_counter() - started
    return {'schema': 1, 'scope': 'local_synthetic_scientific_queue',
            'batches': batches, 'workers': workers, 'tasks': len(completed),
            'scientific_operations': len(completed) * 2,
            'saturation_checks': saturation_checks,
            'retained_reports_verified': len(retained), 'database_audit': audit,
            'elapsed_ms': round(elapsed * 1000, 3),
            'median_task_ms': round(statistics.median(latencies), 3),
            'max_task_ms': round(max(latencies), 3),
            'environment': {'python': platform.python_version(), 'machine': platform.machine(),
                            'system': platform.system()},
            'passed': True, 'industrial_certification': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batches', type=int, default=2, choices=range(1, MAX_BATCHES + 1))
    parser.add_argument('--workers', type=int, default=2, choices=range(1, MAX_WORKERS + 1))
    args = parser.parse_args()
    report = run_load(args.batches, args.workers)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
