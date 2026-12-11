"""Explicit bounded COSMOS studio admission and reviewed trajectory projections."""
from omega_operations import OPERATIONS, bind_parameters
from omega_resources import MAX_CREDITS, enforce_budget
from omega_workbench import validate_plan, enforce_report_capacity, verify_report
from omega_simulation_contract import SOLVER_CONTRACTS


def prepare_simulation_plan(operation, parameters, *, budget=MAX_CREDITS):
    if (not isinstance(operation,str) or operation not in OPERATIONS
            or OPERATIONS[operation][0]!='COSMOS' or not isinstance(parameters,dict)):
        raise ValueError('invalid COSMOS operation or parameters')
    plan = validate_plan([{'id':'simulation-studio','operation':operation,'parameters':parameters}])
    bind_parameters(operation,plan[0]['parameters'])
    enforce_budget(plan,budget)
    enforce_report_capacity(plan)
    return plan


def _number(value):
    if type(value) not in (int,float) or not -1e100<=value<=1e100:
        raise ValueError('invalid trajectory numeric value')
    return value


def trajectory_view(envelope):
    """Extract only documented fields, with no interpolation or unit inference."""
    if not verify_report(envelope):
        raise ValueError('invalid simulation report')
    report = envelope['report']
    if len(report['plan'])!=1:
        raise ValueError('single simulation report required')
    name = report['plan'][0]['operation']
    row = report['results'][0]
    if row['module']!='COSMOS':
        raise ValueError('COSMOS report required')
    output = {'report_sha256':envelope['sha256'],'operation':name,
              'series':[],'time':[],'time_unit':None,'sampled_only':True,
              'accuracy_certified':False}
    if row['status']!='ok' or name not in ('nonlinear_pendulum','coupled_spring_chain','gravity_nbody'):
        return output
    value = row['result']
    samples = value.get('trajectory')
    limit = SOLVER_CONTRACTS[name]['max_samples']
    if not isinstance(samples,list) or not 1<=len(samples)<=limit:
        raise ValueError('invalid trajectory length')
    gravity = name=='gravity_nbody'
    tkey = 'time' if gravity else 'time_s'
    time = [_number(s[tkey]) for s in samples]
    if time[0]!=0 or any(a>=b for a,b in zip(time,time[1:])):
        raise ValueError('invalid trajectory time axis')
    series = []
    def add(label,unit,values):
        series.append({'label':label,'unit':unit,'values':[_number(v) for v in values]})
    if gravity:
        count = value['body_count']
        if type(count) is not int or not 2<=count<=8:
            raise ValueError('invalid trajectory body count')
        if any(not isinstance(s['positions'],list) or len(s['positions'])!=count
               or any(not isinstance(r,list) or len(r)!=3 for r in s['positions']) for s in samples):
            raise ValueError('invalid orbital sample shape')
        for i in range(count):
            for j,axis in enumerate(('x','y','z')):
                add('Corps '+str(i+1)+' / '+axis,'normalized_gravity_G_one',
                    [s['positions'][i][j] for s in samples])
        add('Énergie','normalized_gravity_G_one',[s['energy'] for s in samples])
    else:
        count = len(value['position'])
        if not 1<=count<=8 or (name=='nonlinear_pendulum' and count!=1):
            raise ValueError('invalid mechanical component count')
        if any(not isinstance(s[k],list) or len(s[k])!=count
               for s in samples for k in ('position','velocity')):
            raise ValueError('invalid mechanical sample shape')
        pendulum = name=='nonlinear_pendulum'
        for i in range(count):
            add('Angle' if pendulum else 'Déplacement '+str(i+1),'rad' if pendulum else 'm',
                [s['position'][i] for s in samples])
            add('Vitesse angulaire' if pendulum else 'Vitesse '+str(i+1),'rad/s' if pendulum else 'm/s',
                [s['velocity'][i] for s in samples])
        add('Énergie','J',[s['energy_j'] for s in samples])
    return dict(output,time=time,time_unit='normalized_gravity_G_one' if gravity else 's',series=series)
