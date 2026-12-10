"""Deterministic admission credits for bounded scientific plans, not CPU estimates."""
from types import MappingProxyType
from omega_operations import OPERATIONS

CREDITS = MappingProxyType({
    'describe': 1, 'dot': 1, 'polynomial': 2, 'metrics': 1,
    'exact_polynomial': 2, 'matrix_product': 3, 'linear_system': 4,
    'oscillator': 4, 'damped_oscillator': 4, 'batch_statistics': 4,
    'heat_diffusion': 5, 'heat_grid': 6, 'wave_line': 5,
    'bootstrap_mean': 6, 'linear_fit': 6, 'evaluate_linear': 7,
    'dense_evaluate': 8,
    'polynomial_derivatives': 2, 'polynomial_integral': 5, 'polynomial_root': 4,
    'least_squares': 8, 'linear_interpolate': 3, 'symmetric_eigen': 8, 'compact_svd': 8, 'pseudo_inverse': 8, 'matrix_diagnostics': 8, 'quadratic_minimize': 8, 'parallel_svd': 8, 'hpc_matmul': 8, 'blocked_matmul': 8, 'sparse_encode': 8, 'sparse_matvec': 8, 'tensor_permute': 4, 'tensor_contract': 8, 'multivariate_stats': 8, 'normal_probability': 2, 'wilson_interval': 2, 'logistic_growth': 8, 'monte_carlo_integral': 8, 'ridge_evaluate': 8, 'scaled_ridge_evaluate': 8, 'ridge_select': 32, 'adaptive_integral': 8, 'polynomial_minimize': 8, 'research_compare': 4, 'knowledge_search': 8, 'dataset_import': 8,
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
