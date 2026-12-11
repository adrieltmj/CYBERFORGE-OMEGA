"""Fixed, immutable scientific operation registry; no runtime plugins."""
import inspect
from types import MappingProxyType
from omega_primitives import describe, dot, polynomial, oscillator, metrics
from omega_matrix import matrix_product
from omega_numerics import linear_system, damped_oscillator
from prometheus_resume import linear_fit
from omega_science_plus import exact_polynomial, heat_diffusion, bootstrap_mean, evaluate_linear, batch_statistics

from omega_deep_eval import dense_evaluate
from omega_cosmos import heat_grid, wave_line
from omega_newton import polynomial_derivatives, polynomial_integral, polynomial_root

from omega_high_compute import matrix_product_parallel, least_squares_qr, tridiagonal_solve

from omega_sparse import sparse_matvec, sparse_cg

from omega_signal import signal_spectrum, signal_generate, signal_convolve, fir_lowpass

from omega_precision import rational_polynomial, rational_interpolate, rational_linear_system, decimal_sqrt

from omega_physics import gravity_nbody, heat_volume, coupled_oscillators

from omega_model_search import dense_model_search

from omega_optimization import box_least_squares, resource_allocate

from omega_gpu import gpu_matmul
from omega_certified_math import rational_definite_integral,rational_root_bracket,certified_sqrt
from omega_analytic_physics import oscillator_analytic

OPERATIONS = MappingProxyType({'describe': ('CORE',describe), 'dot': ('TITAN',dot),
              'polynomial': ('NEWTON',polynomial), 'oscillator': ('COSMOS',oscillator),
              'metrics': ('PROMETHEUS',metrics), 'matrix_product': ('TITAN',matrix_product),
              'linear_system': ('NEWTON',linear_system), 'damped_oscillator': ('COSMOS',damped_oscillator), 'linear_fit': ('PROMETHEUS',linear_fit),
              'exact_polynomial': ('NEWTON',exact_polynomial), 'heat_diffusion': ('COSMOS',heat_diffusion),
              'bootstrap_mean': ('ORACLE',bootstrap_mean), 'evaluate_linear': ('PROMETHEUS',evaluate_linear),
              'batch_statistics': ('TITAN',batch_statistics), 'dense_evaluate': ('PROMETHEUS',dense_evaluate),
              'heat_grid': ('COSMOS',heat_grid), 'wave_line': ('COSMOS',wave_line),
              'polynomial_derivatives': ('NEWTON',polynomial_derivatives),
              'polynomial_integral': ('NEWTON',polynomial_integral),
              'polynomial_root': ('NEWTON',polynomial_root),
              'matrix_product_parallel': ('TITAN',matrix_product_parallel),
              'least_squares_qr': ('NEWTON',least_squares_qr),
              'tridiagonal_solve': ('NEWTON',tridiagonal_solve),
              'sparse_matvec': ('TITAN',sparse_matvec),
              'sparse_cg': ('TITAN',sparse_cg),
              'signal_spectrum': ('MIRAGE',signal_spectrum),
              'signal_generate': ('MIRAGE',signal_generate),
              'signal_convolve': ('MIRAGE',signal_convolve),
              'fir_lowpass': ('MIRAGE',fir_lowpass),
              'rational_polynomial': ('NEWTON',rational_polynomial),
              'rational_interpolate': ('NEWTON',rational_interpolate),
              'rational_linear_system': ('NEWTON',rational_linear_system),
              'decimal_sqrt': ('NEWTON',decimal_sqrt),
              'gravity_nbody': ('COSMOS',gravity_nbody),
              'heat_volume': ('COSMOS',heat_volume),
              'coupled_oscillators': ('COSMOS',coupled_oscillators),
              'dense_model_search': ('PROMETHEUS',dense_model_search),
              'box_least_squares': ('NEWTON',box_least_squares),
              'resource_allocate': ('NEWTON',resource_allocate),
              'gpu_matmul': ('TITAN',gpu_matmul),
              'rational_definite_integral': ('NEWTON',rational_definite_integral),
              'rational_root_bracket': ('NEWTON',rational_root_bracket),
              'certified_sqrt': ('NEWTON',certified_sqrt),
              'oscillator_analytic': ('COSMOS',oscillator_analytic)} )

SIGNATURES = MappingProxyType({name: inspect.signature(fn) for name, (_, fn) in OPERATIONS.items()})

def bind_parameters(name, parameters):
    """Check a registered operation signature without invoking it."""
    return SIGNATURES[name].bind(**parameters)
