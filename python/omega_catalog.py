"""Discoverable, read-only catalogue of implemented local scientific capabilities."""
import copy
import inspect
from omega_operations import OPERATIONS, SIGNATURES, bind_parameters
from omega_version import PRODUCT_VERSION
from omega_workbench import VERSION, validate_plan

MODULES = {
    'CORE': 'Calcul statistique', 'TITAN': 'Calcul matriciel et benchmarks',
    'NEWTON': 'Mathématiques numériques', 'COSMOS': 'Simulation physique',
    'PROMETHEUS': 'Apprentissage et évaluation', 'ATHENA': 'Mémoire scientifique, modèles et preuves expérimentales',
    'ATLAS': 'File de tâches persistante', 'ORACLE': 'Contrôle de cohérence numérique',
    'DAEDALUS': 'Conception scientifique structurée et statistiques de texte', 'AEGIS': 'Contrôles HTTP locaux',
    'SPECTRE': 'Empreintes SHA-256', 'MIRAGE': 'Synthèse et traitement numérique des signaux',
    'STUDIO': 'Interface scientifique',
}
EXAMPLES = {
    'rational_definite_integral': {'coefficients':['1/3',0,1],'lower':0,'upper':1},
    'rational_root_bracket': {'coefficients':[-2,0,1],'lower':1,'upper':2},
    'certified_sqrt': {'value':'2','decimal_places':32},
    'oscillator_analytic': {'mass':1,'stiffness':4,'position':1,'velocity':0,'duration':1},
    'gpu_matmul': {'left':[[1,2],[3,4]],'right':[[2,0],[0,2]],'backend':'cpu'},
    'box_least_squares': {'matrix':[[1,0],[0,1]],'rhs':[4,2],'lower':[0,0],'upper':[3,3],'ridge':0},
    'resource_allocate': {'weights':[2,3,4,5],'values':[3,5,6,8],'capacity':7},
    'dense_model_search': {'candidates':[{'widths':[1,3,2],'rate':.03},{'widths':[1,4,2],'rate':.05}], 'train_rows':[[-3],[-2],[2],[3]],'train_labels':[0,0,1,1],'validation_rows':[[-1],[1]],'validation_labels':[0,1],'test_rows':[[-1.5],[1.5]],'test_labels':[0,1],'epochs':30,'patience':8},
    'gravity_nbody': {'masses':[1,1],'positions':[[-.5,0,0],[.5,0,0]],'velocities':[[0,-.6,0],[0,.6,0]],'dt':.01,'steps':128,'softening':.5,'sample_every':8},
    'heat_volume': {'initial':[0]*13+[100]+[0]*13,'shape':[3,3,3],'ratio':.1,'steps':5},
    'coupled_oscillators': {'masses':[1,1,1],'springs':[2,2],'positions':[0,1,0],'velocities':[0,0,0],'dt':.01,'steps':128,'sample_every':8},
    'rational_polynomial': {'left':['1/3','2','1'],'action':'derivative'},
    'rational_interpolate': {'points':[['0','1'],['1','3'],['2','7']]},
    'rational_linear_system': {'matrix':[['2','1'],['1','3']],'rhs':['1','1']},
    'decimal_sqrt': {'value':'2','precision':80},
    'signal_spectrum': {'samples':[0,1,0,-1,0,1,0,-1],'sample_rate':8},
    'signal_generate': {'frequencies':[4,8],'amplitudes':[1,.5],'sample_rate':64,'count':64},
    'signal_convolve': {'samples':[1,2,3],'kernel':[1,1]},
    'fir_lowpass': {'cutoff_hz':10,'sample_rate':100,'taps':31},
    'sparse_matvec': {'row_ptr':[0,2,4],'indices':[0,1,0,1],'values':[4,-1,-1,4],'vector':[1,2]},
    'sparse_cg': {'row_ptr':[0,2,4],'indices':[0,1,0,1],'values':[4,-1,-1,4],'rhs':[3,3]},
    'matrix_product_parallel': {'left':[[1,2],[3,4]],'right':[[2,0],[0,2]],'backend':'python'},
    'least_squares_qr': {'matrix':[[1,0],[1,1],[1,2]],'rhs':[1,3,5]},
    'tridiagonal_solve': {'lower':[-1,-1],'diagonal':[4,4,4],'upper':[-1,-1],'rhs':[3,2,3]},
    'polynomial_derivatives': {'coefficients':[1,2,3], 'x':2},
    'polynomial_integral': {'coefficients':[0,0,1], 'lower':0, 'upper':1},
    'polynomial_root': {'coefficients':[-2,0,1], 'lower':1, 'upper':2},
    'heat_grid': {'initial':[[0,0,0,0,0],[0,0,0,0,0],[0,0,100,0,0],[0,0,0,0,0],[0,0,0,0,0]],'steps':4},
    'wave_line': {'initial':[0,0,1,0,0], 'courant':.75,'steps':20},
    'dense_evaluate': {'widths':[2,4,4,3],'train_rows':[[-2,0],[-1,0],[0,1],[0,2],[1,0],[2,0]],'train_labels':[0,0,1,1,2,2],'test_rows':[[-1.5,0],[0,1.5],[1.5,0]],'test_labels':[0,1,2],'epochs':80},
    'exact_polynomial': {'coefficients':[1,2,3], 'numerator':1, 'denominator':2},
    'heat_diffusion': {'initial':[0,0,100,0,0], 'steps':20},
    'bootstrap_mean': {'values':[1,2,3,4,5]},
    'evaluate_linear': {'train_rows':[[-2],[-1],[0],[1],[2]],'train_targets':[-3,-1,1,3,5],'test_rows':[[-3],[3]],'test_targets':[-5,7]},
    'batch_statistics': {'samples':[[1,2,3],[4,5,6]]},
    'describe': {'values': [1, 2, 3]},
    'dot': {'left': [1, 2], 'right': [3, 4]},
    'matrix_product': {'left': [[1, 2]], 'right': [[3], [4]]},
    'polynomial': {'coefficients': [1, 3, 2], 'x': 2},
    'linear_system': {'matrix': [[0, 2], [3, 4]], 'rhs': [4, 11]},
    'oscillator': {'mass': 1, 'stiffness': 1, 'position': 1, 'velocity': 0, 'dt': .01, 'steps': 100},
    'damped_oscillator': {'mass': 1, 'stiffness': 1, 'damping': 2, 'position': 1, 'velocity': 0, 'dt': .01, 'steps': 100, 'sample_every': 10},
    'metrics': {'labels': [0, 1], 'probabilities': [.1, .9]},
    'linear_fit': {'rows': [[-2], [-1], [0], [1], [2]], 'targets': [-3, -1, 1, 3, 5], 'epochs': 100},
}
# Documented services are separate from runnable structured plan operations.
SERVICES = {
    'CORE': ['GET /api/status', 'POST /api/calculate (CORE)', 'GET /api/logos/capabilities', 'POST /api/logos/chat', 'POST /api/logos/preview', 'POST /api/logos/tools/prepare', 'POST /api/logos/tools/execute', 'POST /api/logos/tools/synthesis', 'POST /api/logos/critique/review', 'POST /api/logos/critique/correction', 'GET /api/logos/team/configuration', 'POST /api/logos/team/preview', 'POST /api/logos/team/run', 'POST /api/logos/memory/archive', 'POST /api/logos/memory/search', 'POST /api/logos/memory/recall', 'POST /api/logos/memory/context', 'POST /api/logos/memory/remove', 'POST /api/logos/strategy/preview', 'POST /api/logos/mission/prepare', 'POST /api/logos/mission/run', 'POST /api/logos/benchmark/preview', 'POST /api/logos/benchmark/run', 'POST /api/logos/benchmark/history', 'POST /api/logos/benchmark/remove', 'POST /api/logos/problem/prepare', 'POST /api/logos/problem/compare', 'POST /api/logos/problem/review', 'POST /api/scale/estimate'],
    'TITAN': ['POST /api/benchmark', 'GET /api/benchmarks', 'GET /api/hardware', 'POST /api/backend-comparison', 'GET /api/gpu', 'POST /api/gpu/benchmark', 'GET /api/autotune', 'GET /api/energy', 'POST /api/energy/mode', 'POST /api/titan/compute/prepare', 'POST /api/titan/compute/run', 'POST /api/titan/parallel/preview', 'POST /api/titan/parallel/run', 'POST /api/titan/acceleration/preview', 'POST /api/titan/acceleration/run', 'POST /api/titan/scalable/preview', 'POST /api/titan/scalable/start', 'POST /api/titan/scalable/history', 'POST /api/titan/scalable/run', 'POST /api/titan/scalable/remove', 'POST /api/titan/adaptive/preview', 'POST /api/titan/adaptive/benchmark', 'POST /api/titan/adaptive/run', 'POST /api/titan/adaptive/clear', 'POST /api/titan/resources/preview', 'POST /api/titan/resources/run', 'POST /api/titan/validation/preview', 'POST /api/titan/validation/run', 'POST /api/titan/industrial/inventory', 'POST /api/titan/industrial/prepare', 'POST /api/titan/industrial/run'],
    'NEWTON': ['POST /api/calculate (NEWTON)'],
    'COSMOS': ['POST /api/calculate (COSMOS)'],
    'PROMETHEUS': ['POST /api/calculate (PROMETHEUS)', 'POST /api/models/predict', 'POST /api/neural/preview', 'POST /api/neural/train', 'POST /api/neural/history', 'POST /api/neural/read', 'POST /api/neural/predict', 'POST /api/neural/remove', 'POST /api/neural/adaptive/preview', 'POST /api/neural/adaptive/run', 'POST /api/neural/dataset/preview', 'POST /api/neural/dataset/register', 'POST /api/neural/dataset/history', 'POST /api/neural/dataset/read', 'POST /api/neural/dataset/remove', 'POST /api/neural/dataset/training', 'POST /api/neural/dataset/test', 'POST /api/neural/transformer/preview', 'POST /api/neural/transformer/train', 'POST /api/neural/transformer/predict', 'POST /api/neural/language/preview', 'POST /api/neural/language/train', 'POST /api/neural/language/generate', 'POST /api/neural/language/test', 'POST /api/neural/checkpoint/preview', 'POST /api/neural/checkpoint/start', 'POST /api/neural/checkpoint/run', 'POST /api/neural/checkpoint/history', 'POST /api/neural/checkpoint/read', 'POST /api/neural/checkpoint/export', 'POST /api/neural/checkpoint/evaluate', 'POST /api/neural/checkpoint/remove', 'POST /api/neural/distributed/preview', 'POST /api/neural/distributed/run', 'POST /api/neural/external/inventory', 'POST /api/neural/external/preview', 'POST /api/neural/external/run', 'POST /api/neural/continual/start', 'POST /api/neural/continual/preview', 'POST /api/neural/continual/run', 'POST /api/neural/continual/history', 'POST /api/neural/continual/read', 'POST /api/neural/continual/activate', 'POST /api/neural/continual/predict', 'POST /api/neural/continual/remove', 'POST /api/neural/mission/prepare', 'POST /api/neural/mission/run'],
    'ATHENA': ['GET /api/history', 'GET /api/plans', 'GET /api/benchmarks', 'GET /api/audit', 'POST /api/knowledge/search', 'POST /api/knowledge/verified-search', 'GET /api/registry', 'POST /api/registry/pin', 'POST /api/registry/predict', 'POST /api/registry/compare', 'POST /api/registry/evaluate', 'POST /api/registry/promotion-preview', 'POST /api/registry/remove', 'POST /api/evidence/preview', 'POST /api/evidence/archive', 'POST /api/evidence/read', 'POST /api/evidence/search', 'POST /api/evidence/compare', 'POST /api/evidence/remove', 'POST /api/athena/learning/preview', 'POST /api/athena/learning/register', 'POST /api/athena/learning/history', 'POST /api/athena/learning/activate', 'POST /api/athena/learning/recall', 'POST /api/athena/acquisition/search', 'POST /api/athena/acquisition/register', 'POST /api/athena/acquisition/history', 'POST /api/athena/acquisition/read', 'POST /api/athena/sources/preview', 'POST /api/athena/sources/register', 'POST /api/athena/sources/history', 'POST /api/athena/sources/read', 'POST /api/athena/memory/preview', 'POST /api/athena/memory/register', 'POST /api/athena/memory/search', 'POST /api/athena/memory/read', 'POST /api/athena/errors/preview', 'POST /api/athena/errors/register', 'POST /api/athena/errors/history', 'POST /api/athena/errors/read', 'POST /api/athena/errors/preflight', 'POST /api/athena/evaluation/preview', 'POST /api/athena/evaluation/run', 'POST /api/athena/evaluation/history', 'POST /api/athena/evaluation/read', 'POST /api/athena/evaluation/compare', 'POST /api/athena/skills/preview', 'POST /api/athena/skills/run', 'POST /api/athena/research/preview', 'POST /api/athena/research/run', 'POST /api/athena/improvement/preview', 'POST /api/athena/improvement/register', 'POST /api/athena/improvement/history', 'POST /api/omega/unified/inventory', 'POST /api/omega/unified/prepare', 'POST /api/omega/unified/run'],
    'ATLAS': ['GET /api/jobs', 'POST /api/jobs', 'POST /api/jobs/run', 'POST /api/jobs/preview', 'POST /api/jobs/batch', 'POST /api/jobs/cancel', 'POST /api/jobs/priority', 'POST /api/plan/analyze', 'POST /api/plan/schedule', 'POST /api/plan/parallel', 'POST /api/plan/auto'],
    'ORACLE': ['POST /api/calculate (ORACLE)', 'POST /api/oracle/verify'],
    'DAEDALUS': ['POST /api/calculate (DAEDALUS)', 'POST /api/genesis/draft', 'POST /api/genesis/preview', 'POST /api/genesis/register', 'POST /api/genesis/search', 'POST /api/genesis/read', 'POST /api/genesis/remove', 'POST /api/genesis/model/preview', 'POST /api/genesis/model/evaluate', 'POST /api/genesis/dimensions/check', 'POST /api/genesis/dimensions/evaluate', 'POST /api/genesis/experiment/preview', 'POST /api/genesis/experiment/register', 'POST /api/genesis/experiment/history', 'POST /api/genesis/experiment/read', 'POST /api/genesis/experiment/remove', 'POST /api/genesis/simulation/run', 'POST /api/genesis/simulation/history', 'POST /api/genesis/simulation/read', 'POST /api/genesis/simulation/remove', 'POST /api/genesis/comparison/review', 'POST /api/genesis/counterexample/preview', 'POST /api/genesis/counterexample/run', 'POST /api/genesis/optimization/preview', 'POST /api/genesis/optimization/run', 'POST /api/genesis/reproducibility/run', 'POST /api/genesis/reproducibility/history', 'POST /api/genesis/reproducibility/read', 'POST /api/genesis/reproducibility/dossier', 'POST /api/genesis/reproducibility/remove', 'POST /api/genesis/research/prepare', 'POST /api/genesis/research/run', 'GET /api/creation/skills', 'POST /api/creation/design', 'POST /api/creation/diagnose', 'POST /api/creation/compare', 'POST /api/creation/review', 'POST /api/creation/observe', 'POST /api/creation/recall', 'POST /api/creation/memory/clear'],
    'AEGIS': ['Loopback and same-origin request checks (internal)'],
    'SPECTRE': ['POST /api/calculate (SPECTRE)'],
    'MIRAGE': ['POST /api/calculate (MIRAGE)'],
    'STUDIO': ['GET /', 'GET /workbench', 'GET /atelier', 'GET /api/integration', 'GET /api/diagnostics', 'POST /api/extensions/create', 'POST /api/extensions/preview', 'POST /api/projects/bundle-export', 'POST /api/projects/bundle-preview', 'POST /api/projects/bundle-import', 'POST /api/data/csv-preview'],
}


def editor_type(value):
    """Advisory UI hint only; the operation signature remains authoritative."""
    if type(value) in (int,float): return 'number'
    if isinstance(value,str): return 'text'
    if isinstance(value,list):
        if value and all(isinstance(row,list) and all(type(cell) in (int,float) for cell in row) for row in value): return 'matrix'
        if all(type(cell) in (int,float) for cell in value): return 'vector'
    return 'json'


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
            dict(name=p.name, required=p.default is inspect.Parameter.empty,
                 editor_type=editor_type(example.get(p.name,p.default)))
            for p in signature.parameters.values()], example=plan[0]))
    return dict(schema=1, workbench_version=PRODUCT_VERSION, report_format_version=VERSION, modules=list(modules.values()),
                operation_count=len(OPERATIONS))
