"""Fixed, immutable scientific operation registry; no runtime plugins."""
from omega_operation_registry import build_registry, MAX_CREDITS
from omega_primitives import describe, dot, polynomial, oscillator, metrics
from omega_matrix import matrix_product
from omega_numerics import linear_system, damped_oscillator
from omega_lu import linear_system_many
from omega_symbolic import polynomial_symbolic, polynomial_division
from omega_precision import decimal_polynomial
from omega_ode import affine_ode
from omega_pde import poisson_grid
from prometheus_resume import linear_fit
from omega_science_plus import exact_polynomial, heat_diffusion, bootstrap_mean, evaluate_linear, batch_statistics

from omega_deep_eval import dense_evaluate
from omega_dense_control import dense_train_controlled
from omega_training_backend import dense_train_backend
from omega_continual import dense_continual_update
from omega_model_compress import dense_compression_evaluate
from omega_inference import dense_inference
from omega_ai_evaluation import classification_report, dense_explain
from omega_transformer import multihead_attention, transformer_sequence
from omega_cosmos import heat_grid, wave_line
from omega_simulation_contract import simulation_grid_plan, simulation_capabilities
from omega_mechanics import nonlinear_pendulum, coupled_spring_chain
from omega_fluid import advection_diffusion_1d, viscous_burgers_1d
from omega_thermodynamics import ideal_gas_process, carnot_cycle
from omega_electromagnetism import electrostatic_field, charged_particle_uniform
from omega_quantum import stationary_schrodinger_1d, quantum_evolution_1d
from omega_astrophysics import orbital_elements, gravity_nbody
from omega_multiphysics import thermomechanical_oscillator, coupled_thermal_transport
from omega_simulation_backend import heat_batch_backend
from omega_newton import polynomial_derivatives, polynomial_integral, polynomial_root
from omega_qr import least_squares
from omega_interpolation import linear_interpolate
from omega_spline import natural_cubic_spline
from omega_spectral import symmetric_eigen
from omega_svd import compact_svd
from omega_inverse import pseudo_inverse, matrix_diagnostics
from omega_optimize import quadratic_minimize
from omega_box_optimize import box_quadratic_minimize
from omega_parallel import parallel_svd
from omega_hpc import hpc_matmul
from omega_hpc_memory import blocked_matmul
from omega_sparse import sparse_encode, sparse_matvec
from omega_tensor import tensor_permute, tensor_contract
from omega_statistics import multivariate_stats, normal_probability, wilson_interval
from omega_probability import binomial_probability, poisson_probability, normal_mean_interval
from omega_simulation import logistic_growth, monte_carlo_integral
from omega_ridge import ridge_evaluate
from omega_scaled_ridge import scaled_ridge_evaluate
from omega_model_selection import ridge_select
from omega_ai_contract import ai_dataset_audit
from omega_tree_ml import tree_classify, forest_classify
from omega_solver import adaptive_integral, polynomial_minimize
from omega_research import research_compare
from omega_knowledge_search import knowledge_search
from omega_dataset import dataset_import
from omega_table import table_create, table_profile
from omega_table_io import typed_table_import, typed_table_export
from omega_table_batch import table_batch_aggregate
from omega_table_statistics import table_robust_statistics, table_correlations
from omega_table_pipeline import table_pipeline, table_join
from omega_table_stream import stream_window_update
from omega_table_parallel import table_parallel_aggregate
from omega_atlas_contract import atlas_job_manifest
from omega_atlas_scheduler import atlas_schedule_round
from omega_atlas_balance import atlas_balance_round
from omega_atlas_dag import atlas_dag_plan
from omega_atlas_resources import atlas_resource_plan
from omega_atlas_performance import atlas_performance_compare

# Reviewed built-in declarations: a single source for ownership, signatures and credits.
_DECLARATIONS = (
    ('describe', 'CORE', describe, 1),
    ('dot', 'TITAN', dot, 1),
    ('polynomial', 'NEWTON', polynomial, 2),
    ('oscillator', 'COSMOS', oscillator, 4),
    ('metrics', 'PROMETHEUS', metrics, 1),
    ('ai_dataset_audit', 'PROMETHEUS', ai_dataset_audit, 4),
    ('tree_classify', 'PROMETHEUS', tree_classify, 8),
    ('forest_classify', 'PROMETHEUS', forest_classify, 24),
    ('matrix_product', 'TITAN', matrix_product, 3),
    ('linear_system', 'NEWTON', linear_system, 4),
    ('linear_system_many', 'NEWTON', linear_system_many, 8),
    ('damped_oscillator', 'COSMOS', damped_oscillator, 4),
    ('linear_fit', 'PROMETHEUS', linear_fit, 6),
    ('exact_polynomial', 'NEWTON', exact_polynomial, 2),
    ('polynomial_symbolic', 'NEWTON', polynomial_symbolic, 4),
    ('polynomial_division', 'NEWTON', polynomial_division, 8),
    ('decimal_polynomial', 'NEWTON', decimal_polynomial, 8),
    ('affine_ode', 'NEWTON', affine_ode, 16),
    ('poisson_grid', 'NEWTON', poisson_grid, 32),
    ('heat_diffusion', 'COSMOS', heat_diffusion, 5),
    ('bootstrap_mean', 'ORACLE', bootstrap_mean, 6),
    ('evaluate_linear', 'PROMETHEUS', evaluate_linear, 7),
    ('batch_statistics', 'TITAN', batch_statistics, 4),
    ('dense_evaluate', 'PROMETHEUS', dense_evaluate, 8),
    ('dense_train_controlled', 'PROMETHEUS', dense_train_controlled, 24),
    ('dense_train_backend', 'PROMETHEUS', dense_train_backend, 32),
    ('dense_continual_update', 'PROMETHEUS', dense_continual_update, 32),
    ('dense_compression_evaluate', 'PROMETHEUS', dense_compression_evaluate, 16),
    ('dense_inference', 'PROMETHEUS', dense_inference, 16),
    ('classification_report', 'PROMETHEUS', classification_report, 4),
    ('dense_explain', 'PROMETHEUS', dense_explain, 24),
    ('multihead_attention', 'PROMETHEUS', multihead_attention, 8),
    ('transformer_sequence', 'PROMETHEUS', transformer_sequence, 16),
    ('heat_grid', 'COSMOS', heat_grid, 6),
    ('simulation_grid_plan', 'COSMOS', simulation_grid_plan, 4),
    ('simulation_capabilities', 'COSMOS', simulation_capabilities, 2),
    ('nonlinear_pendulum', 'COSMOS', nonlinear_pendulum, 8),
    ('coupled_spring_chain', 'COSMOS', coupled_spring_chain, 16),
    ('advection_diffusion_1d', 'COSMOS', advection_diffusion_1d, 8),
    ('viscous_burgers_1d', 'COSMOS', viscous_burgers_1d, 16),
    ('ideal_gas_process', 'COSMOS', ideal_gas_process, 4),
    ('carnot_cycle', 'COSMOS', carnot_cycle, 8),
    ('electrostatic_field', 'COSMOS', electrostatic_field, 8),
    ('charged_particle_uniform', 'COSMOS', charged_particle_uniform, 16),
    ('stationary_schrodinger_1d', 'COSMOS', stationary_schrodinger_1d, 16),
    ('quantum_evolution_1d', 'COSMOS', quantum_evolution_1d, 24),
    ('orbital_elements', 'COSMOS', orbital_elements, 4),
    ('gravity_nbody', 'COSMOS', gravity_nbody, 24),
    ('thermomechanical_oscillator', 'COSMOS', thermomechanical_oscillator, 16),
    ('coupled_thermal_transport', 'COSMOS', coupled_thermal_transport, 24),
    ('heat_batch_backend', 'COSMOS', heat_batch_backend, 24),
    ('wave_line', 'COSMOS', wave_line, 5),
    ('polynomial_derivatives', 'NEWTON', polynomial_derivatives, 2),
    ('polynomial_integral', 'NEWTON', polynomial_integral, 5),
    ('polynomial_root', 'NEWTON', polynomial_root, 4),
    ('least_squares', 'NEWTON', least_squares, 8),
    ('linear_interpolate', 'NEWTON', linear_interpolate, 3),
    ('natural_cubic_spline', 'NEWTON', natural_cubic_spline, 8),
    ('symmetric_eigen', 'NEWTON', symmetric_eigen, 8),
    ('compact_svd', 'NEWTON', compact_svd, 8),
    ('pseudo_inverse', 'NEWTON', pseudo_inverse, 8),
    ('matrix_diagnostics', 'NEWTON', matrix_diagnostics, 8),
    ('quadratic_minimize', 'NEWTON', quadratic_minimize, 8),
    ('box_quadratic_minimize', 'NEWTON', box_quadratic_minimize, 16),
    ('parallel_svd', 'TITAN', parallel_svd, 8),
    ('hpc_matmul', 'TITAN', hpc_matmul, 8),
    ('blocked_matmul', 'TITAN', blocked_matmul, 8),
    ('sparse_encode', 'TITAN', sparse_encode, 8),
    ('sparse_matvec', 'TITAN', sparse_matvec, 8),
    ('tensor_permute', 'TITAN', tensor_permute, 4),
    ('tensor_contract', 'TITAN', tensor_contract, 8),
    ('multivariate_stats', 'CORE', multivariate_stats, 8),
    ('normal_probability', 'CORE', normal_probability, 2),
    ('binomial_probability', 'NEWTON', binomial_probability, 4),
    ('poisson_probability', 'NEWTON', poisson_probability, 8),
    ('normal_mean_interval', 'NEWTON', normal_mean_interval, 2),
    ('wilson_interval', 'ORACLE', wilson_interval, 2),
    ('logistic_growth', 'COSMOS', logistic_growth, 8),
    ('monte_carlo_integral', 'COSMOS', monte_carlo_integral, 8),
    ('ridge_evaluate', 'PROMETHEUS', ridge_evaluate, 8),
    ('scaled_ridge_evaluate', 'PROMETHEUS', scaled_ridge_evaluate, 8),
    ('ridge_select', 'PROMETHEUS', ridge_select, 32),
    ('adaptive_integral', 'NEWTON', adaptive_integral, 8),
    ('polynomial_minimize', 'NEWTON', polynomial_minimize, 8),
    ('research_compare', 'ATHENA', research_compare, 4),
    ('knowledge_search', 'ATHENA', knowledge_search, 8),
    ('dataset_import', 'ATHENA', dataset_import, 8),
    ('table_create', 'ATHENA', table_create, 4),
    ('table_profile', 'ATHENA', table_profile, 4),
    ('typed_table_import', 'ATHENA', typed_table_import, 8),
    ('typed_table_export', 'ATHENA', typed_table_export, 8),
    ('table_batch_aggregate', 'ATHENA', table_batch_aggregate, 16),
    ('table_robust_statistics', 'ATHENA', table_robust_statistics, 8),
    ('table_correlations', 'ATHENA', table_correlations, 16),
    ('table_pipeline', 'ATHENA', table_pipeline, 16),
    ('table_join', 'ATHENA', table_join, 16),
    ('stream_window_update', 'ATHENA', stream_window_update, 12),
    ('table_parallel_aggregate', 'ATHENA', table_parallel_aggregate, 32),
    ('atlas_job_manifest', 'ATLAS', atlas_job_manifest, 8),
    ('atlas_schedule_round', 'ATLAS', atlas_schedule_round, 16),
    ('atlas_balance_round', 'ATLAS', atlas_balance_round, 24),
    ('atlas_dag_plan', 'ATLAS', atlas_dag_plan, 16),
    ('atlas_resource_plan', 'ATLAS', atlas_resource_plan, 16),
    ('atlas_performance_compare', 'ATLAS', atlas_performance_compare, 24),
)

OPERATIONS, SIGNATURES, CREDITS = build_registry(_DECLARATIONS)

def bind_parameters(name, parameters):
    """Check a registered operation signature without invoking it."""
    return SIGNATURES[name].bind(**parameters)
