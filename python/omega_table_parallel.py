"""Bounded local process aggregation with deterministic exact reduction."""
import multiprocessing as mp
import os
import threading
import time
from concurrent.futures import ProcessPoolExecutor
from omega_table import restore_table
from omega_table_batch import table_batch_aggregate, _empty, _add, _merge, _summary, MAX_GROUPS

_PROCESS_SLOT = threading.BoundedSemaphore(1)


def _partition(args):
    table,vi,gi = args
    body = restore_table(table)
    partial = {}
    for row in body['rows']:
        key = row[gi] if gi is not None else None
        if key not in partial:
            if len(partial)>=MAX_GROUPS:
                raise ValueError('partition group budget exceeded')
            partial[key] = _empty()
        _add(partial[key],row[vi])
    return partial


def _cpu_limit():
    count = getattr(os,'process_cpu_count',os.cpu_count)() or 1
    try:
        count = min(count,len(os.sched_getaffinity(0)))
    except (AttributeError,OSError,NotImplementedError):
        pass
    return max(1,count)


def table_parallel_aggregate(tables,value_column,group_column=None,workers=1,measure=False):
    """Compare ordered partition reduction against the established serial engine.

    At most four local spawned worker processes, explicitly requested.
    Reference validation enforces all existing table, byte and group
    budgets before spawning. No silent fallback; one active process pool
    per parent process. Times are optional wall-clock measurements, not
    a promise of speedup or an independent mathematical validation.
    """
    if type(workers) is not int or not 1<=workers<=4 or type(measure) is not bool:
        raise ValueError('invalid parallel aggregation settings')
    start = time.perf_counter_ns() if measure else None
    reference = table_batch_aggregate(tables,value_column,group_column)
    reference_ms = (time.perf_counter_ns()-start)/1e6 if measure else None
    count = min(workers,len(tables))
    if workers>1 and (count<2 or count>_cpu_limit()):
        raise ValueError('requested process aggregation unavailable')
    start = time.perf_counter_ns() if measure else None
    schema = restore_table(tables[0])['columns']
    names = [c['name'] for c in schema]
    vi = names.index(value_column)
    gi = names.index(group_column) if group_column is not None else None
    jobs = [(t,vi,gi) for t in tables]
    if count==1:
        partials = list(map(_partition,jobs))
        backend = 'serial'
    else:
        if not _PROCESS_SLOT.acquire(blocking=False):
            raise ValueError('local aggregation process pool busy')
        try:
            with ProcessPoolExecutor(max_workers=count,mp_context=mp.get_context('spawn')) as pool:
                partials = list(pool.map(_partition,jobs))
        except (OSError,RuntimeError,ImportError,EOFError) as exc:
            raise ValueError('local aggregation process backend unavailable') from exc
        finally:
            _PROCESS_SLOT.release()
        backend = 'process'
    groups = {} if gi is not None else {None:_empty()}
    # map preserves partition order, including first occurrence of each group.
    for partial in partials:
        for key,acc in partial.items():
            if key not in groups:
                if len(groups)>=MAX_GROUPS:
                    raise ValueError('aggregation group budget exceeded')
                groups[key] = _empty()
            _merge(groups[key],acc)
    result_groups = [_summary(k,a,schema[vi]['type']=='integer') for k,a in groups.items()]
    elapsed_ms = (time.perf_counter_ns()-start)/1e6 if measure else None
    if result_groups!=reference['groups']:
        raise ValueError('parallel aggregation reference mismatch')
    return dict(reference,method='verified_parallel_partition_moments',groups=result_groups,
                backend=backend,requested_workers=workers,worker_limit=count,
                parallel_execution=backend=='process',reference_match=True,
                timing_measured=measure,serial_reference_ms=reference_ms,
                partition_backend_ms=elapsed_ms,
                total_measured_ms=reference_ms+elapsed_ms if measure else None,
                timing_scope='serial_validation_and_reference_then_partition_backend',
                speedup_certified=False,peak_memory_certified=False)
