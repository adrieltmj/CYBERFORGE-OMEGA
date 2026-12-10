"""Deterministic admission credits for bounded scientific plans, not CPU estimates."""
from omega_operations import CREDITS, MAX_CREDITS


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
