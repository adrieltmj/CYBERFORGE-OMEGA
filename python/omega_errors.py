"""Stable, non-sensitive scientific failure categories for local diagnostics."""

RECOVERABLE_STEP_ERRORS = (ValueError, TypeError, ArithmeticError, RecursionError)
LEGACY_STEP_MESSAGE = 'invalid parameters or numeric budget'
STAGES = ('reference', 'parameters', 'execution', 'result')
ERROR_CODES = frozenset({
    'REFERENCE_REJECTED', 'PARAMETERS_REJECTED', 'NUMERIC_ERROR',
    'EXECUTION_REJECTED', 'RESULT_REJECTED', 'DEPTH_LIMIT',
})


def classify_step_error(stage, error):
    """Classify observed stage/type, not the unverified root cause."""
    if stage not in STAGES or not isinstance(error, RECOVERABLE_STEP_ERRORS):
        raise ValueError('unsupported scientific error classification')
    if isinstance(error, RecursionError):
        return 'DEPTH_LIMIT'
    if stage == 'reference':
        return 'REFERENCE_REJECTED'
    if stage == 'parameters':
        return 'PARAMETERS_REJECTED'
    if stage == 'result':
        return 'RESULT_REJECTED'
    if isinstance(error, ArithmeticError):
        return 'NUMERIC_ERROR'
    return 'EXECUTION_REJECTED'
