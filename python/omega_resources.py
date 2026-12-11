"""Deterministic admission credits for bounded scientific plans, not CPU estimates."""
from types import MappingProxyType
from omega_operations import OPERATIONS

CREDITS = MappingProxyType({
    'describe': 1, 'dot': 1, 'polynomial': 2, 'metrics': 1,
    'exact_polynomial': 2, 'matrix_product': 3, 'linear_system': 4,
    'oscillator': 4, 'damped_oscillator': 4, 'batch_statistics': 4,
    'heat_diffusion': 5, 'heat_grid': 6, 'wave_line': 5,
    'bootstrap_mean': 6, 'linear_fit': 6, 'evaluate_linear': 7,
    'gpu_matmul': 8,
    'rational_definite_integral': 6, 'rational_root_bracket': 8,
    'certified_sqrt': 4, 'oscillator_analytic': 2,
    'box_least_squares': 8, 'resource_allocate': 7,
    'dense_evaluate': 8, 'dense_model_search': 8,
    'gravity_nbody': 8, 'heat_volume': 8, 'coupled_oscillators': 8,
    'rational_polynomial': 6, 'rational_interpolate': 7, 'rational_linear_system': 8, 'decimal_sqrt': 3,
    'signal_spectrum': 6, 'signal_generate': 4, 'signal_convolve': 7, 'fir_lowpass': 3,
    'sparse_matvec': 5, 'sparse_cg': 8,
    'matrix_product_parallel': 8, 'least_squares_qr': 8, 'tridiagonal_solve': 6,
    'polynomial_derivatives': 2, 'polynomial_integral': 5, 'polynomial_root': 4,
})
MAX_CREDITS = 128
if set(CREDITS) != set(OPERATIONS):
    raise RuntimeError('resource policy out of sync')


class PlanBudgetError(ValueError):
    """A valid plan exceeds the configured admission budget."""


def validate_budget(limit):
    if type(limit) is not int or not 1 <= limit <= MAX_CREDITS:
        raise ValueError('invalid plan credit budget')
    return limit


def estimate_validated(plan, limit=MAX_CREDITS):
    """Input must already pass structural plan validation. Never call a solver."""
    validate_budget(limit)
    operations = [dict(id=b['id'], operation=b['operation'], credits=CREDITS[b['operation']]) for b in plan]
    total = sum(b['credits'] for b in operations)
    return dict(schema=1, policy='fixed_operation_credits_v1', credits=total,
                limit=limit, admissible=total<=limit, operations=operations)


def enforce_budget(plan, limit):
    if not estimate_validated(plan, limit)['admissible']:
        raise PlanBudgetError('plan exceeds configured credits')
