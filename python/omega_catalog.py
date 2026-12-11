"""Discoverable, read-only catalogue of implemented local scientific capabilities."""
import copy
import inspect
from omega_operations import OPERATIONS, SIGNATURES, bind_parameters
from omega_workbench import VERSION, validate_plan

MODULES = {
    'CORE': 'Calcul statistique', 'TITAN': 'Calcul matriciel et benchmarks',
    'NEWTON': 'Mathématiques numériques', 'COSMOS': 'Simulation physique',
    'PROMETHEUS': 'Apprentissage et évaluation', 'ATHENA': 'Données scientifiques et stockage',
    'ATLAS': 'File de tâches persistante', 'ORACLE': 'Contrôle de cohérence numérique',
    'DAEDALUS': 'Statistiques de texte', 'AEGIS': 'Contrôles HTTP locaux',
    'SPECTRE': 'Empreintes SHA-256', 'MIRAGE': 'Fréquence d’oscillateur',
    'STUDIO': 'Interface scientifique',
}
EXAMPLES = {
    'atlas_job_manifest': {'plan':[{'id':'sample','operation':'dot','parameters':{'left':[1,2],'right':[3,4]}}],'workers':[{'id':'local-candidate','protocol_version':1,'operations':['dot'],'credit_limit':8,'plan_bytes_limit':1024}]},
    'table_parallel_aggregate': {'tables':[{'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'}],'value_column':'id','workers':1},
    'stream_window_update': {'events': [[0,0,10],[1,500,None],[2,1000,20]],'window_ms':1000,'finish':True},
    'table_pipeline': {'table':{'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'},'steps':[{'op':'deduplicate','columns':['id']}]},
    'table_join': {'left':{'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'},'right':{'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'},'left_keys':['id'],'right_keys':['id']},
    'table_robust_statistics': {'table':{'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'},'columns':['id']},
    'table_correlations': {'table':{'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'},'columns':['id']},
    'table_batch_aggregate': {'tables':[{'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'}],'value_column':'id'},
    'typed_table_import': {'text':'id\n1\n2\n','format':'csv','columns':[{'name':'id','type':'integer','nullable':False}]},
    'typed_table_export': {'table':{'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'},'format':'csv'},
    'table_create': {'columns': [{'name':'id','type':'integer','nullable':False}], 'rows': [[1],[2],[2]]},
    'table_profile': {'table': {'schema':1,'format':'athena_typed_table','columns':[{'name':'id','type':'integer','nullable':False}],'rows':[[1],[2],[2]],'sha256':'99613404ec7ddc20ec94cd36f41c162581c7b13713da1a89a8a8306f89920493'}},
    'heat_batch_backend': {'initial_grids': [[[0,0,0],[0,100,0],[0,0,0]],[[1,1,1],[1,1,1],[1,1,1]]], 'ratio': .125, 'steps': 2},
    'thermomechanical_oscillator': {'mass': 1, 'stiffness': 1, 'damping': .5, 'position': 1, 'velocity': 0, 'temperature': 300, 'heat_capacity': 10, 'steps': 100},
    'coupled_thermal_transport': {'fluid_temperature': [300,400,300], 'solid_temperature': [350,350,350], 'speed': .5, 'fluid_diffusivity': .1, 'solid_diffusivity': .1, 'fluid_capacity': 2, 'solid_capacity': 3, 'conductance': 1, 'steps': 40},
    'orbital_elements': {'relative_position': [1,0,0], 'relative_velocity': [0,1,0]},
    'gravity_nbody': {'masses': [1,1], 'positions': [[-.5,0,0],[.5,0,0]], 'velocities': [[0,-.7071067811865476,0],[0,.7071067811865476,0]], 'steps': 100},
    'stationary_schrodinger_1d': {'potential': [0,0,0,0,0], 'states': 3},
    'quantum_evolution_1d': {'potential': [0,0,0,0,0], 'initial_real': [0,0,1,0,0], 'steps': 40},
    'electrostatic_field': {'charges': [1e-6], 'positions': [[0,0,0]], 'points': [[1,0,0],[2,0,0]]},
    'charged_particle_uniform': {'charge': 1, 'mass': 1, 'position': [0,0,0], 'velocity': [1,0,0], 'electric_field': [0,0,0], 'magnetic_field': [0,0,1], 'steps': 100},
    'ideal_gas_process': {'moles': 1, 'temperature': 300, 'volume': .01, 'process': 'isothermal', 'final_value': .02},
    'carnot_cycle': {'moles': 1, 'hot_temperature': 600, 'cold_temperature': 300, 'initial_volume': .01},
    'advection_diffusion_1d': {'initial': [0,0,1,1,0,0], 'speed': 1, 'diffusivity': .1, 'steps': 40},
    'viscous_burgers_1d': {'initial': [-1,-.5,0,.5,1,0], 'viscosity': .1, 'steps': 40},
    'nonlinear_pendulum': {'length': 1, 'mass': 1, 'angle': .7, 'dt': .01, 'steps': 100},
    'coupled_spring_chain': {'masses': [1,1], 'stiffnesses': [1,1,1], 'displacements': [1,-1], 'velocities': [0,0], 'steps': 100},
    'simulation_grid_plan': {'solver': 'heat_grid', 'duration': 1, 'requested_dt': .2, 'spacing': 1, 'coefficient': 1, 'shape': [5,5]},
    'simulation_capabilities': {},
    'classification_report': {'labels': [0,1], 'probabilities': [[.8,.2],[.3,.7]]},
    'dense_explain': {'model': {'schema': 1, 'architecture': [1,2], 'parameters': [0,0,0,0], 'sha256': '21830e935a022071e72e01af13251dedd2c4f7e80cfa7e63adfd7508fb0da834'}, 'row': [1], 'baseline': [0]},
    'dense_inference': {'model': {'schema': 1, 'architecture': [1,2], 'parameters': [0,0,0,0], 'sha256': '21830e935a022071e72e01af13251dedd2c4f7e80cfa7e63adfd7508fb0da834'}, 'rows': [[-1],[1]], 'batch_size': 2},
    'dense_compression_evaluate': {'model': {'schema': 1, 'architecture': [1,2], 'parameters': [0,0,0,0], 'sha256': '21830e935a022071e72e01af13251dedd2c4f7e80cfa7e63adfd7508fb0da834'}, 'validation_rows': [[-2],[2]], 'validation_labels': [0,1]},
    'dense_continual_update': {'model': {'schema': 1, 'architecture': [1,2], 'parameters': [0,0,0,0], 'sha256': '21830e935a022071e72e01af13251dedd2c4f7e80cfa7e63adfd7508fb0da834'}, 'new_rows': [[-2],[2]], 'new_labels': [0,1], 'replay_rows': [[-1],[1]], 'replay_labels': [0,1], 'retention_rows': [[-1.5],[1.5]], 'retention_labels': [0,1], 'adaptation_rows': [[-2.5],[2.5]], 'adaptation_labels': [0,1], 'epochs': 5},
    'dense_train_backend': {'widths': [1,3,2], 'train_rows': [[-2],[-1],[1],[2]], 'train_labels': [0,0,1,1], 'validation_rows': [[-1.5],[1.5]], 'validation_labels': [0,1], 'test_rows': [[-2.5],[2.5]], 'test_labels': [0,1], 'backend': 'python_cpu', 'epochs': 3},
    'multihead_attention': {'query': [[0,0]], 'key': [[1,2],[3,4]], 'value': [[2,8],[4,12]], 'heads': 2},
    'transformer_sequence': {'rows': [[1,2,3,4],[2,3,4,5]], 'heads': 2, 'layers': 2},
    'dense_train_controlled': {'widths': [1,3,2], 'train_rows': [[-2],[-1],[1],[2]], 'train_labels': [0,0,1,1], 'validation_rows': [[-1.5],[1.5]], 'validation_labels': [0,1], 'test_rows': [[-2.5],[2.5]], 'test_labels': [0,1], 'epochs': 10},
    'tree_classify': {'train_rows': [[-2],[-1],[1],[2]], 'train_labels': [0,0,1,1], 'test_rows': [[-1.5],[1.5]], 'test_labels': [0,1]},
    'forest_classify': {'train_rows': [[-2],[-1],[1],[2]], 'train_labels': [0,0,1,1], 'test_rows': [[-1.5],[1.5]], 'test_labels': [0,1], 'trees': 8},
    'ai_dataset_audit': {'train_rows': [[1],[2]], 'train_targets': [1,2], 'test_rows': [[3]], 'test_targets': [3]},
    'binomial_probability': {'trials': 10, 'successes': 5, 'probability': 0.5},
    'poisson_probability': {'rate': 2, 'count': 0},
    'normal_mean_interval': {'values': [8,10,12,10], 'known_sigma': 2},
    'natural_cubic_spline': {'x': [0,1,2], 'y': [0,1,0], 'points': [.5,1,1.5]},
    'dataset_import': {'csv_text': 'temperature,pression\n1,10\n3,30\n1,10\n'},
    'scaled_ridge_evaluate': {'train_rows': [[1,100],[2,200],[3,400]], 'train_targets': [2,4,6], 'test_rows': [[4,500]], 'test_targets': [8], 'alpha': 0.1},
    'knowledge_search': {'documents': [{'id': 'note-1', 'title': 'Diffusion thermique', 'text': 'Mesure de température', 'source': 'Exemple local'}], 'query': 'temperature'},
    'research_compare': {'baseline': [10,20,30], 'candidate': [8,20,32]},
    'adaptive_integral': {'coefficients': [0,0,0,0,1], 'lower': 0, 'upper': 1},
    'polynomial_minimize': {'coefficients': [1,-2,1], 'lower': -2, 'upper': 2},
    'ridge_select': {'train_rows': [[-2],[-1],[0],[1],[2]], 'train_targets': [-3,-1,1,3,5], 'test_rows': [[-3],[3]], 'test_targets': [-5,7], 'alphas': [0.01,0.1,1,10]},
    'ridge_evaluate': {'train_rows': [[-2],[-1],[0],[1],[2]], 'train_targets': [-3,-1,1,3,5], 'test_rows': [[-3],[3]], 'test_targets': [-5,7], 'alpha': 0.1},
    'logistic_growth': {'initial': 0.1},
    'monte_carlo_integral': {'coefficients': [0,0,1], 'samples': 4096, 'seed': 74},
    'multivariate_stats': {'rows': [[1,2],[2,4],[3,6]]},
    'normal_probability': {'x': 1.96},
    'wilson_interval': {'successes': 50, 'trials': 100},
    'tensor_permute': {'shape': [2,3], 'values': [1,2,3,4,5,6], 'axes': [1,0]},
    'tensor_contract': {'left_shape': [2,3], 'left_values': [1,2,3,4,5,6], 'right_shape': [3,2], 'right_values': [7,8,9,10,11,12], 'left_axis': 1, 'right_axis': 0},
    'sparse_encode': {'matrix': [[0,3,0],[2,0,-1]]},
    'sparse_matvec': {'rows': 2, 'cols': 3, 'values': [3,2,-1], 'indices': [1,0,2], 'indptr': [0,1,3], 'vector': [2,4,1]},
    'blocked_matmul': {'left': [[1,2]], 'right': [[3,4],[5,6]], 'workspace_bytes': 16},
    'hpc_matmul': {'left': [[1,2]], 'right': [[3],[4]], 'backend': 'python'},
    'parallel_svd': {'matrices': [[[3,1],[1,3]], [[1,2,3]]], 'workers': 1},
    'pseudo_inverse': {'matrix': [[1,2],[2,4]]},
    'matrix_diagnostics': {'matrix': [[4,0],[0,2]]},
    'quadratic_minimize': {'matrix': [[4,1],[1,3]], 'rhs': [1,2]},
    'box_quadratic_minimize': {'matrix': [[4,1],[1,3]], 'rhs': [3,2], 'lower': [0,0], 'upper': [0.5,2]},
    'compact_svd': {'matrix': [[1,2],[2,4],[3,6]]},
    'symmetric_eigen': {'matrix': [[2,1],[1,2]]},
    'least_squares': {'matrix': [[1,0],[1,1],[1,2]], 'rhs': [2,5,8]},
    'linear_interpolate': {'x': [0,1,2], 'y': [0,2,4], 'points': [.5,1.5]},
    'polynomial_derivatives': {'coefficients':[1,2,3], 'x':2},
    'polynomial_integral': {'coefficients':[0,0,1], 'lower':0, 'upper':1},
    'polynomial_root': {'coefficients':[-2,0,1], 'lower':1, 'upper':2},
    'heat_grid': {'initial':[[0,0,0,0,0],[0,0,0,0,0],[0,0,100,0,0],[0,0,0,0,0],[0,0,0,0,0]],'steps':4},
    'wave_line': {'initial':[0,0,1,0,0], 'courant':.75,'steps':20},
    'dense_evaluate': {'widths':[2,4,4,3],'train_rows':[[-2,0],[-1,0],[0,1],[0,2],[1,0],[2,0]],'train_labels':[0,0,1,1,2,2],'test_rows':[[-1.5,0],[0,1.5],[1.5,0]],'test_labels':[0,1,2],'epochs':80},
    'exact_polynomial': {'coefficients':[1,2,3], 'numerator':1, 'denominator':2},
    'polynomial_symbolic': {'coefficients':[1,-2,3,1]},
    'polynomial_division': {'dividend':[1,0,1], 'divisor':[1,2]},
    'decimal_polynomial': {'coefficients':['0.1','0.2','0.3'], 'x':'0.5', 'precision':64},
    'affine_ode': {'initial': 1, 'rate': -1, 'forcing': 2, 'duration': 2},
    'poisson_grid': {'boundary': [[0,0,0],[0,0,0],[0,0,0]], 'source': [[0,0,0],[0,4,0],[0,0,0]]},
    'heat_diffusion': {'initial':[0,0,100,0,0], 'steps':20},
    'bootstrap_mean': {'values':[1,2,3,4,5]},
    'evaluate_linear': {'train_rows':[[-2],[-1],[0],[1],[2]],'train_targets':[-3,-1,1,3,5],'test_rows':[[-3],[3]],'test_targets':[-5,7]},
    'batch_statistics': {'samples':[[1,2,3],[4,5,6]]},
    'describe': {'values': [1, 2, 3]},
    'dot': {'left': [1, 2], 'right': [3, 4]},
    'matrix_product': {'left': [[1, 2]], 'right': [[3], [4]]},
    'polynomial': {'coefficients': [1, 3, 2], 'x': 2},
    'linear_system': {'matrix': [[0, 2], [3, 4]], 'rhs': [4, 11]},
    'linear_system_many': {'matrix': [[0, 2], [3, 4]], 'right_sides': [[4, 11], [2, 10]]},
    'oscillator': {'mass': 1, 'stiffness': 1, 'position': 1, 'velocity': 0, 'dt': .01, 'steps': 100},
    'damped_oscillator': {'mass': 1, 'stiffness': 1, 'damping': 2, 'position': 1, 'velocity': 0, 'dt': .01, 'steps': 100, 'sample_every': 10},
    'metrics': {'labels': [0, 1], 'probabilities': [.1, .9]},
    'linear_fit': {'rows': [[-2], [-1], [0], [1], [2]], 'targets': [-3, -1, 1, 3, 5], 'epochs': 100},
}
# Documented services are separate from runnable structured plan operations.
SERVICES = {
    'CORE': ['GET /api/status', 'POST /api/calculate (CORE)'],
    'TITAN': ['POST /api/benchmark', 'GET /api/benchmarks', 'GET /api/hardware', 'POST /api/backend-comparison'],
    'NEWTON': ['POST /api/calculate (NEWTON)'],
    'COSMOS': ['POST /api/calculate (COSMOS)'],
    'PROMETHEUS': ['POST /api/calculate (PROMETHEUS)', 'POST /api/models/predict', 'GET /api/ai/capabilities'],
    'ATHENA': ['GET /api/history', 'GET /api/plans', 'GET /api/benchmarks', 'GET /api/audit', 'POST /api/knowledge/search', 'GET /api/registry', 'POST /api/registry/pin', 'POST /api/registry/predict', 'POST /api/registry/compare', 'POST /api/registry/remove', 'GET /api/tables', 'POST /api/tables/pin', 'POST /api/tables/load', 'POST /api/tables/search', 'POST /api/tables/remove', 'GET /api/datasets', 'POST /api/datasets/publish', 'POST /api/datasets/history'],
    'ATLAS': ['GET /api/jobs', 'POST /api/jobs', 'POST /api/jobs/run', 'POST /api/jobs/cancel', 'POST /api/jobs/priority', 'POST /api/plan/analyze'],
    'ORACLE': ['POST /api/calculate (ORACLE)'],
    'DAEDALUS': ['POST /api/calculate (DAEDALUS)'],
    'AEGIS': ['Loopback and same-origin request checks (internal)'],
    'SPECTRE': ['POST /api/calculate (SPECTRE)'],
    'MIRAGE': ['POST /api/calculate (MIRAGE)'],
    'STUDIO': ['GET /', 'GET /workbench'],
}


def catalog():
    if set(EXAMPLES) != set(OPERATIONS) or set(SERVICES) != set(MODULES):
        raise ValueError('catalogue out of sync')
    modules = {key: dict(id=key, title=title, operations=[], services=SERVICES[key][:])
               for key, title in MODULES.items()}
    for name, (module, function) in sorted(OPERATIONS.items()):
        signature = SIGNATURES[name]
        example = copy.deepcopy(EXAMPLES[name])
        bind_parameters(name, example)
        plan = validate_plan([dict(id='example', operation=name, parameters=example)])
        modules[module]['operations'].append(dict(name=name, parameters=[
            dict(name=p.name, required=p.default is inspect.Parameter.empty)
            for p in signature.parameters.values()], example=plan[0]))
    return dict(schema=1, workbench_version=VERSION, modules=list(modules.values()),
                operation_count=len(OPERATIONS))
