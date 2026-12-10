"""Aggregate retained local scientific events; no solver execution or new collection."""
from collections import Counter
import math
import statistics


def summarize_events(snapshot):
    """Summarize a single coherent EventJournal snapshot.

    Durations are elapsed wall-clock intervals between matching retained
    start/finish events, not CPU usage or isolated kernel timings.
    """
    starts = {}
    modules = {}
    durations = []
    errors = Counter()
    outcomes = Counter()
    unmatched_finishes = 0
    for event in snapshot['events']:
        kind = event['kind']
        if kind in ('plan_computed', 'plan_failed'):
            outcomes[kind] += 1
        if kind not in ('operation_started', 'operation_finished'):
            continue
        key = (event['run'], event['index'], event['module'], event['operation'])
        if kind == 'operation_started':
            starts[key] = event['elapsed_ms']
            continue
        group = modules.setdefault(event['module'], {'finished': 0, 'ok': 0,
                                                      'error': 0, 'durations': []})
        group['finished'] += 1
        group[event['status']] += 1
        if event['status'] == 'error':
            errors[event.get('error_code', 'UNCLASSIFIED')] += 1
        start = starts.pop(key, None)
        elapsed = None if start is None else event['elapsed_ms'] - start
        if elapsed is None or not math.isfinite(elapsed) or elapsed < 0:
            unmatched_finishes += 1
            continue
        durations.append(elapsed)
        group['durations'].append(elapsed)

    def timing(values):
        return {'samples': len(values),
                'mean_ms': round(statistics.mean(values), 3) if values else None,
                'median_ms': round(statistics.median(values), 3) if values else None,
                'max_ms': round(max(values), 3) if values else None}

    counts = {key: sum(group[key] for group in modules.values())
              for key in ('finished', 'ok', 'error')}
    return {'schema': 1, 'scope': 'retained_local_scientific_events',
            'retained_events': len(snapshot['events']), 'dropped_events': snapshot['dropped'],
            'plan_computed_events': outcomes['plan_computed'],
            'plan_failed_events': outcomes['plan_failed'],
            **counts,
            'success_rate': round(counts['ok'] / counts['finished'], 6) if counts['finished'] else None,
            'timing': timing(durations),
            'unmatched_finishes': unmatched_finishes,
            'starts_without_retained_finish': len(starts),
            'error_counts': dict(sorted(errors.items())),
            'modules': {name: {**{key: group[key] for key in ('finished', 'ok', 'error')},
                               'timing': timing(group['durations'])}
                        for name, group in sorted(modules.items())}}
