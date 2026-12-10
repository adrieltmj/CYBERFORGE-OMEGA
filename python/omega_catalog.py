"""Discoverable, read-only catalogue of implemented local scientific capabilities."""
import copy
import inspect
from omega_workbench import OPERATIONS, VERSION, validate_plan

MODULES = {
    'CORE': 'Calcul statistique', 'TITAN': 'Calcul matriciel et benchmarks',
    'NEWTON': 'Mathématiques numériques', 'COSMOS': 'Simulation physique',
    'PROMETHEUS': 'Apprentissage et évaluation', 'ATHENA': 'Stockage des rapports',
    'ATLAS': 'File de tâches persistante', 'ORACLE': 'Contrôle de cohérence numérique',
    'DAEDALUS': 'Statistiques de texte', 'AEGIS': 'Contrôles HTTP locaux',
    'SPECTRE': 'Empreintes SHA-256', 'MIRAGE': 'Fréquence d’oscillateur',
    'STUDIO': 'Interface scientifique',
}
EXAMPLES = {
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
    'CORE': ['GET /api/status', 'POST /api/calculate (CORE)'],
    'TITAN': ['POST /api/benchmark', 'GET /api/benchmarks'],
    'NEWTON': ['POST /api/calculate (NEWTON)'],
    'COSMOS': ['POST /api/calculate (COSMOS)'],
    'PROMETHEUS': ['POST /api/calculate (PROMETHEUS)'],
    'ATHENA': ['GET /api/history', 'GET /api/plans', 'GET /api/benchmarks'],
    'ATLAS': ['GET /api/jobs', 'POST /api/jobs', 'POST /api/jobs/run', 'POST /api/jobs/cancel'],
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
        signature = inspect.signature(function)
        example = copy.deepcopy(EXAMPLES[name])
        signature.bind(**example)
        plan = validate_plan([dict(id='example', operation=name, parameters=example)])
        modules[module]['operations'].append(dict(name=name, parameters=[
            dict(name=p.name, required=p.default is inspect.Parameter.empty)
            for p in signature.parameters.values()], example=plan[0]))
    return dict(schema=1, workbench_version=VERSION, modules=list(modules.values()),
                operation_count=len(OPERATIONS))
