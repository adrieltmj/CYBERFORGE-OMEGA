"""Internal scientific operation boundary; report wire schema remains unchanged."""
import copy
import json


def snapshot_parameters(parameters):
    """Give a registered engine an independent copy of its resolved arguments."""
    if not isinstance(parameters, dict):
        raise ValueError('invalid operation arguments')
    return copy.deepcopy(parameters)


def snapshot_result(value, canonical):
    """Accept only a JSON object result and detach it from engine-owned state.

    The caller supplies the existing bounded canonical JSON encoder. The
    resulting object has the same JSON representation used by stored reports.
    """
    if not isinstance(value, dict):
        raise ValueError('operation must return an object')
    return json.loads(canonical(value))
