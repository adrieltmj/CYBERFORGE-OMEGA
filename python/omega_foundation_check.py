"""Static acceptance check of critical built-in scientific source interfaces."""
import argparse
import ast
import json
from pathlib import Path

# This is an independent, deliberately small compatibility contract.
REQUIRED = {
    'omega_registry.py': {'ModelRegistry': 'class'},
    'omega_operation_registry.py': {'build_registry': 'function', 'MAX_CREDITS': 'assignment'},
    'omega_operations.py': {'OPERATIONS': 'assignment', 'SIGNATURES': 'assignment',
                            'CREDITS': 'assignment', 'bind_parameters': 'function'},
    'omega_resources.py': {'CREDITS': 'import', 'MAX_CREDITS': 'import',
                           'PlanBudgetError': 'class', 'validate_budget': 'function',
                           'enforce_budget': 'function'},
    'omega_config.py': {'StudioConfig': 'class', 'read_config': 'function',
                        'resolve_config': 'function'},
    'omega_workbench.py': {'run_plan': 'function', 'verify_report': 'function',
                           'report_capacity': 'function', 'VERSION': 'assignment'},
    'omega_contract.py': {'snapshot_parameters': 'function', 'snapshot_result': 'function'},
    'omega_errors.py': {'classify_step_error': 'function', 'ERROR_CODES': 'assignment'},
    'omega_events.py': {'EventJournal': 'class'},
    'omega_observability.py': {'summarize_events': 'function'},
    'omega_task_integrity.py': {'validate_task_metadata': 'function', 'validate_queued_plan': 'function'},
    'omega_persistent_tasks.py': {'PersistentTasks': 'class'},
    'omega_backup.py': {'verify_database': 'function', 'snapshot': 'function'},
    'omega_control.py': {'ReportStore': 'class', 'create_server': 'function',
                         'open_server': 'function', 'RELEASE': 'assignment'},
    'omega_science_load.py': {'run_load': 'function'},
    'omega_architecture_check.py': {'audit_contracts': 'function'},
    'omega_hpc_contract.py': {'matrix_workload': 'function', 'MAX_DIMENSION': 'assignment'},
    'omega_hpc.py': {'hpc_matmul': 'function', 'preview_matmul': 'function', 'compare_cpu': 'function'},
    'omega_hpc_tensor.py': {'tensor_matmul': 'function', 'tensor_capabilities': 'function'},
    'omega_gpu_check.py': {'check_gpu': 'function'},
    'omega_math_contract.py': {'residual_vector': 'function', 'linear_residual_diagnostics': 'function'},
    'omega_lu.py': {'linear_system_many': 'function'},
    'omega_symbolic.py': {'polynomial_symbolic': 'function', 'polynomial_division': 'function'},
    'omega_precision.py': {'decimal_polynomial': 'function'},
    'omega_ode.py': {'affine_ode': 'function'},
    'omega_pde.py': {'poisson_grid': 'function'},
    'omega_box_optimize.py': {'box_quadratic_minimize': 'function'},
    'omega_spline.py': {'natural_cubic_spline': 'function'},
    'omega_newton_check.py': {'audit_newton': 'function', 'reference_errors': 'function'},
    'omega_ai_contract.py': {'ai_dataset_audit': 'function', 'ai_capabilities': 'function'},
    'omega_tree_ml.py': {'tree_classify': 'function', 'forest_classify': 'function'},
    'omega_dense_control.py': {'dense_train_controlled': 'function'},
    'omega_training_backend.py': {'dense_train_backend': 'function'},
    'omega_continual.py': {'dense_continual_update': 'function'},
    'omega_model_compress.py': {'dense_compression_evaluate': 'function', 'restore_quantized_model': 'function'},
    'omega_inference.py': {'dense_inference': 'function'},
    'omega_ai_evaluation.py': {'classification_report': 'function', 'dense_explain': 'function'},
    'omega_prometheus_check.py': {'audit_prometheus': 'function', 'gradient_check': 'function'},
    'omega_simulation_contract.py': {'simulation_grid_plan': 'function', 'simulation_capabilities': 'function'},
    'omega_mechanics.py': {'nonlinear_pendulum': 'function', 'coupled_spring_chain': 'function'},
    'omega_fluid.py': {'advection_diffusion_1d': 'function', 'viscous_burgers_1d': 'function'},
    'omega_thermodynamics.py': {'ideal_gas_process': 'function', 'carnot_cycle': 'function'},
    'omega_electromagnetism.py': {'electrostatic_field': 'function', 'charged_particle_uniform': 'function'},
    'omega_quantum.py': {'stationary_schrodinger_1d': 'function', 'quantum_evolution_1d': 'function'},
    'omega_astrophysics.py': {'orbital_elements': 'function', 'gravity_nbody': 'function'},
    'omega_multiphysics.py': {'thermomechanical_oscillator': 'function', 'coupled_thermal_transport': 'function'},
    'omega_simulation_backend.py': {'heat_batch_backend': 'function'},
    'omega_cosmos_check.py': {'audit_cosmos': 'function', 'references': 'function'},
    'omega_table.py': {'table_create': 'function', 'table_profile': 'function', 'restore_table': 'function'},
    'omega_table_io.py': {'typed_table_import': 'function', 'typed_table_export': 'function'},
    'omega_table_batch.py': {'table_batch_aggregate': 'function'},
    'omega_table_statistics.py': {'table_robust_statistics': 'function', 'table_correlations': 'function'},
    'omega_table_pipeline.py': {'table_pipeline': 'function', 'table_join': 'function'},
    'omega_table_registry.py': {'TableRegistry': 'class', 'verify_table_registry': 'function'},
    'omega_table_governance.py': {'DatasetGovernance': 'class', 'verify_governance': 'function'},
    'omega_table_stream.py': {'stream_window_update': 'function'},
    'omega_table_parallel.py': {'table_parallel_aggregate': 'function'},
    'omega_athena_check.py': {'audit_athena': 'function', 'references': 'function'},
    'omega_atlas_contract.py': {'atlas_job_manifest': 'function'},
    'omega_atlas_scheduler.py': {'atlas_schedule_round': 'function'},
    'omega_atlas_workers.py': {'WorkerRegistry': 'class', 'verify_worker_registry': 'function'},
    'omega_atlas_balance.py': {'atlas_balance_round': 'function', 'balance_registered': 'function'},
    'omega_atlas_dag.py': {'atlas_dag_plan': 'function'},
    'omega_atlas_recovery.py': {'RecoveryRegistry': 'class', 'verify_recovery_registry': 'function'},
    'omega_atlas_receipts.py': {'ReceiptVerifier': 'class', 'sign_receipt': 'function', 'verify_receipt_ledger': 'function'},
    'omega_atlas_resources.py': {'atlas_resource_plan': 'function'},
    'omega_atlas_performance.py': {'atlas_performance_compare': 'function'},
    'omega_atlas_check.py': {'audit_atlas': 'function', 'references': 'function'},
    'omega_studio_projects.py': {'ProjectRegistry': 'class', 'verify_projects': 'function'},
    'omega_studio_editor.py': {'compile_experiment': 'function'},
    'omega_studio_visualization.py': {'visualization_catalog': 'function', 'visualization_data': 'function'},
    'omega_studio_ai.py': {'prepare_ai_plan': 'function'},
    'omega_studio_simulation.py': {'prepare_simulation_plan': 'function', 'trajectory_view': 'function'},
    'omega_studio_resources.py': {'resource_preview': 'function'},
    'omega_studio_preferences.py': {'render_professional_page': 'function'},
    'omega_studio_exports.py': {'export_experiment': 'function', 'verify_bundle': 'function'},
    'omega_studio_check.py': {'audit_studio': 'function', 'check_page': 'function'},
    'omega_industrial_architecture.py': {'audit_source': 'function', 'dependency_inventory': 'function', 'route_inventory': 'function'},
    'omega_http_input.py': {'allowed_origin': 'function', 'body_length': 'function', 'decode_request': 'function'},
    'omega_industrial_math.py': {'audit_industrial_math': 'function'},
    'omega_industrial_ai.py': {'audit_industrial_ai': 'function'},
    'omega_transformer.py': {'multihead_attention': 'function', 'transformer_sequence': 'function'},
    'omega_probability.py': {'binomial_probability': 'function', 'poisson_probability': 'function',
                             'normal_mean_interval': 'function'},
}
MAX_SOURCE_BYTES = 256 * 1024


def _targets(node):
    if isinstance(node, ast.Name):
        yield node.id
    elif isinstance(node, (ast.Tuple, ast.List)):
        for item in node.elts:
            yield from _targets(item)


def _bindings(tree):
    """Recognize direct module-scope declarations, not conditional/dynamic exports."""
    found = {}
    def add(name, kind):
        found.setdefault(name, []).append(kind)
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            add(node.name, 'function')
        elif isinstance(node, ast.AsyncFunctionDef):
            add(node.name, 'async_function')
        elif isinstance(node, ast.ClassDef):
            add(node.name, 'class')
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for target in targets:
                for name in _targets(target):
                    add(name, 'assignment')
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                add(alias.asname or alias.name.split('.')[0], 'import')
    return found


def check_interfaces(root):
    errors = []
    checked = 0
    for filename, required in sorted(REQUIRED.items()):
        path = Path(root) / 'python' / filename
        try:
            with path.open('rb') as stream:
                raw = stream.read(MAX_SOURCE_BYTES + 1)
            if len(raw) > MAX_SOURCE_BYTES:
                raise ValueError('source limit exceeded')
            found = _bindings(ast.parse(raw.decode('utf-8'), filename=filename))
        except (OSError, ValueError, SyntaxError, RecursionError) as exc:
            errors.append({'file': filename, 'issue': type(exc).__name__})
            continue
        for name, kind in sorted(required.items()):
            checked += 1
            observed = found.get(name, [])
            if observed != [kind]:
                errors.append({'file': filename, 'symbol': name, 'expected': kind,
                               'observed': observed})
    return {'schema': 1, 'scope': 'critical_static_scientific_interfaces',
            'files_expected': len(REQUIRED), 'symbols_expected': sum(map(len, REQUIRED.values())),
            'symbols_checked': checked, 'errors': errors, 'passed': not errors,
            'runtime_verified': False, 'industrial_certification': False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args = parser.parse_args()
    report = check_interfaces(args.root)
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0 if report['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
