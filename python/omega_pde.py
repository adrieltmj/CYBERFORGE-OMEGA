"""Bounded stationary scalar Poisson problems on a uniform rectangular grid."""
import math

MAX_GRID = 16
MAX_SWEEPS = 2048


def _number(value, lower, upper):
    if type(value) not in (int, float) or not lower <= value <= upper:
        raise ValueError('invalid PDE numeric parameter')
    return float(value)


def _grid(values):
    if not isinstance(values, list) or not 3 <= len(values) <= MAX_GRID:
        raise ValueError('invalid grid height')
    if not isinstance(values[0], list) or not 3 <= len(values[0]) <= MAX_GRID:
        raise ValueError('invalid grid width')
    width = len(values[0])
    if any(not isinstance(row, list) or len(row) != width for row in values):
        raise ValueError('ragged grid')
    return [[_number(v, -1e6, 1e6) for v in row] for row in values]


def poisson_grid(boundary, source, spacing=1.0, tolerance=1e-8, max_sweeps=1024):
    """Solve -Laplacian(u)=source by five-point differences and Gauss-Seidel.

    Dirichlet boundary is held fixed. Boundary grid interior and source grid
    perimeter must be zero, avoiding silently ignored input values.
    Convergence means the discrete absolute infinity residual meets tolerance,
    not a certified error bound for the continuous PDE.
    """
    u, rhs = _grid(boundary), _grid(source)
    rows, cols = len(u), len(u[0])
    if len(rhs) != rows or len(rhs[0]) != cols:
        raise ValueError('grid shape mismatch')
    dx = _number(spacing, 0.01, 1.0)
    tol = _number(tolerance, 1e-10, 0.1)
    if type(max_sweeps) is not int or not 1 <= max_sweeps <= MAX_SWEEPS:
        raise ValueError('invalid sweep budget')
    for i in range(rows):
        for j in range(cols):
            edge = i in (0, rows-1) or j in (0, cols-1)
            if (edge and rhs[i][j] != 0) or (not edge and u[i][j] != 0):
                raise ValueError('nonzero unused grid entry')
    dx2 = dx*dx

    def residual():
        largest = 0.0
        for i in range(1, rows-1):
            for j in range(1, cols-1):
                value = math.fsum((4*u[i][j], -u[i-1][j], -u[i+1][j],
                                   -u[i][j-1], -u[i][j+1], -dx2*rhs[i][j]))/dx2
                if not math.isfinite(value):
                    raise ValueError('nonfinite discrete residual')
                largest = max(largest, abs(value))
        return largest

    initial_residual = residual()
    current = initial_residual
    sweeps = 0
    while current > tol and sweeps < max_sweeps:
        for i in range(1, rows-1):
            for j in range(1, cols-1):
                value = math.fsum((u[i-1][j], u[i+1][j], u[i][j-1],
                                   u[i][j+1], dx2*rhs[i][j]))/4
                if not math.isfinite(value):
                    raise ValueError('nonfinite PDE solution')
                u[i][j] = value
        sweeps += 1
        current = residual()
    converged = current <= tol
    return {'method': 'five_point_gauss_seidel', 'equation': 'negative_laplacian',
            'boundary_condition': 'dirichlet', 'values': u, 'rows': rows,
            'columns': cols, 'spacing': dx, 'sweeps': sweeps,
            'interior_updates': sweeps*(rows-2)*(cols-2),
            'initial_residual_inf': initial_residual, 'residual_inf': current,
            'tolerance': tol, 'converged': converged,
            'reason': 'discrete_residual_tolerance' if converged else 'sweep_limit',
            'continuous_error_certified': False}
