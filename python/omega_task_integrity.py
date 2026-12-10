"""Validate persisted scientific task metadata without executing tasks."""
import re


def validate_task_metadata(state, operations, priority, errors, report_sha):
    if type(operations) is not int or not 1 <= operations <= 16:
        raise ValueError('invalid operation count')
    if type(priority) is not int or not 0 <= priority <= 2:
        raise ValueError('invalid priority')
    if state in ('queued', 'failed', 'cancelled'):
        if errors is not None or report_sha is not None:
            raise ValueError('unexpected task result metadata')
    elif state in ('completed', 'partial'):
        if (type(errors) is not int or not 0 <= errors <= operations
                or (state == 'completed') != (errors == 0)):
            raise ValueError('inconsistent task error count')
        if not isinstance(report_sha, str) or not re.fullmatch('[0-9a-f]{64}', report_sha):
            raise ValueError('invalid task report fingerprint')
    else:
        raise ValueError('invalid task state')
