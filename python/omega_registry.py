"""Build immutable contracts for reviewed, built-in scientific operations only."""
import inspect
import re
from types import MappingProxyType

MAX_CREDITS = 128


def build_registry(declarations):
    """Validate explicit source declarations, never import or execute engines.

    Each entry is (name, module, function, admission_credits). No runtime
    registration, discovery, arbitrary import path or external plugin loader.
    """
    operations, signatures, credits = {}, {}, {}
    for name, module, function, cost in declarations:
        if not isinstance(name, str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,63}', name):
            raise ValueError('invalid scientific operation name')
        if name in operations:
            raise ValueError('duplicate scientific operation: ' + name)
        if not isinstance(module, str) or not re.fullmatch(r'[A-Z][A-Z0-9_]{0,63}', module):
            raise ValueError('invalid scientific module name')
        if type(cost) is not int or not 1 <= cost <= MAX_CREDITS:
            raise ValueError('invalid scientific operation credit: ' + name)
        if not inspect.isfunction(function):
            raise ValueError('operation must be an explicit Python function: ' + name)
        if inspect.iscoroutinefunction(function) or inspect.isgeneratorfunction(function) or inspect.isasyncgenfunction(function):
            raise ValueError('operation must return a synchronous result: ' + name)
        signature = inspect.signature(function)
        if any(p.kind not in (inspect.Parameter.POSITIONAL_OR_KEYWORD,
                              inspect.Parameter.KEYWORD_ONLY)
               for p in signature.parameters.values()):
            raise ValueError('operation requires explicit keyword-bindable parameters: ' + name)
        operations[name] = (module, function)
        signatures[name] = signature
        credits[name] = cost
    if not operations:
        raise ValueError('empty scientific operation registry')
    return tuple(MappingProxyType(mapping) for mapping in (operations, signatures, credits))
