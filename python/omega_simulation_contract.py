"""Physical simulation planning and explicit solver contracts (no execution)."""
import copy
import math

# Source-level descriptions of the existing solvers, not hardware probes.
SOLVER_CONTRACTS = {
    'heat_batch_backend': {'method':'batched_explicit_heat_2d','units':'consistent_temperature','max_steps':256,'max_batch':4,'shape_limits':[3,16],'boundary':'fixed_perimeter','diagnostic':'max_reference_error','step_rule':'alpha*dt/dx^2<=0.25','backends':['python_cpu','torch-cpu','cuda']},
    'thermomechanical_oscillator': {'method':'split_damping_verlet_thermal_storage','units':'SI','max_steps':4096,'max_samples':64,'diagnostic':'max_absolute_energy_balance_residual_j','step_rule':'dt*sqrt(k/m)<=0.1'},
    'coupled_thermal_transport': {'method':'split_exact_exchange_upwind_diffusion','units':'SI','max_steps':2048,'max_samples':64,'shape_limits':[3,128],'boundary':'periodic','diagnostic':'max_absolute_energy_drift_j','step_rule':'abs(v)*dt/dx+2*af*dt/dx^2<=1;2*as*dt/dx^2<=1'},
    'orbital_elements': {'method':'two_body_osculating_invariants','units':'normalized_gravity_G_one','diagnostic':'specific_energy','step_rule':'not_time_dependent'},
    'gravity_nbody': {'method':'direct_pairwise_velocity_verlet','units':'normalized_gravity_G_one','max_bodies':8,'max_steps':4096,'max_samples':48,'diagnostic':'scaled_energy_drift','step_rule':'dt*max(pair_frequency,relative_speed/distance)<=0.05'},
    'stationary_schrodinger_1d': {'method':'finite_difference_symmetric_eigensystem','units':'dimensionless_hbar_one','shape_limits':[2,16],'boundary':'zero_dirichlet','diagnostic':'scaled_residual_max','step_rule':'not_time_dependent'},
    'quantum_evolution_1d': {'method':'discrete_spectral_propagation','units':'dimensionless_hbar_one','shape_limits':[2,16],'max_steps':512,'max_samples':64,'boundary':'zero_dirichlet','diagnostic':'max_sampled_norm_error','step_rule':'max(abs(energy))*duration<=1e6'},
    'electrostatic_field': {'method':'coulomb_superposition','units':'SI','max_sources':16,'max_points':64,'diagnostic':'minimum_source_distance_m','step_rule':'not_time_dependent'},
    'charged_particle_uniform': {'method':'boris_uniform_fields','units':'SI','max_steps':4096,'max_samples':96,'diagnostic':'max_absolute_work_energy_residual_j','step_rule':'dt*abs(q/m)*norm(B)<=0.1'},
    'ideal_gas_process': {'method':'analytic_reversible_ideal_gas','units':'SI','diagnostic':'first_law_residual_j','step_rule':'not_time_dependent'},
    'carnot_cycle': {'method':'analytic_reversible_carnot','units':'SI','diagnostic':'efficiency_absolute_error','step_rule':'not_time_dependent'},
    'advection_diffusion_1d': {'method':'finite_volume_upwind_diffusion','units':'SI_transport','max_steps':2048,'max_samples':64,'shape_limits':[3,128],'boundary':'periodic','diagnostic':'max_absolute_integral_drift','step_rule':'abs(speed)*dt/dx+2*nu*dt/dx^2<=1'},
    'viscous_burgers_1d': {'method':'finite_volume_godunov_diffusion','units':'SI','max_steps':2048,'max_samples':64,'shape_limits':[3,128],'boundary':'periodic','diagnostic':'max_absolute_integral_drift','step_rule':'max(abs(u))*dt/dx+2*nu*dt/dx^2<=1'},
    'nonlinear_pendulum': {'method':'velocity_verlet','units':'SI_radians','max_steps':4096,'max_samples':96,
                           'diagnostic':'max_absolute_energy_drift_j','step_rule':'dt*sqrt(g/L)<=0.1'},
    'coupled_spring_chain': {'method':'velocity_verlet','units':'SI','max_steps':4096,'max_samples':96,'max_masses':8,
                             'boundary':'fixed_ends','diagnostic':'max_absolute_energy_drift_j','step_rule':'dt*frequency_bound<=0.1'},
    'oscillator': {'method':'rk4','units':'SI','max_steps':4096,
                   'diagnostic':'relative_energy_drift','step_rule':'dt*sqrt(k/m)<=0.2'},
    'damped_oscillator': {'method':'rk4','units':'SI','max_steps':4096,
                          'diagnostic':'initial_and_final_energy','step_rule':'dt*(sqrt(k/m)+c/m)<=0.1'},
    'heat_diffusion': {'method':'explicit_1d_diffusion','units':'consistent_temperature',
                       'max_steps':512,'shape_limits':[3,128],'boundary':'fixed_endpoints',
                       'diagnostic':'minimum_and_maximum','step_rule':'alpha*dt/dx^2<=0.5'},
    'heat_grid': {'method':'explicit_2d_diffusion','units':'consistent_temperature',
                  'max_steps':256,'shape_limits':[3,16],'boundary':'fixed_perimeter',
                  'diagnostic':'initial_and_final_extrema','step_rule':'alpha*dt/dx^2<=0.25'},
    'wave_line': {'method':'explicit_1d_wave','units':'dimensionless_discrete_energy',
                  'max_steps':512,'shape_limits':[3,128],'boundary':'zero_endpoints',
                  'diagnostic':'absolute_discrete_energy_drift','step_rule':'c*dt/dx<=1'},
    'logistic_growth': {'method':'rk4','units':'normalized_population','max_steps':4096,
                        'diagnostic':'max_sampled_abs_error','step_rule':'rate*dt<=0.25'},
    'monte_carlo_integral': {'method':'uniform_monte_carlo','units':'user_defined',
                             'max_samples':16384,'diagnostic':'standard_error_and_reference',
                             'step_rule':'not_time_dependent'},
}


def _positive(value):
    if type(value) not in (float,int) or not 1e-9<=value<=1e9:
        raise ValueError('invalid positive physical quantity')
    return float(value)


def simulation_grid_plan(solver, duration, requested_dt, spacing, coefficient, shape,
                         safety_factor=.9):
    """Plan uniform explicit heat/wave grid time steps, without solving.

    duration and dt in seconds, spacing in metres, coefficient in m^2/s
    for diffusion or m/s for waves. Shape counts nodes, including boundaries.
    Returns the compatible existing solver's dimensionless ratio/Courant
    and step count. Stability condition is not an accuracy certificate.
    """
    if solver not in ('heat_diffusion','heat_grid','wave_line'):
        raise ValueError('unsupported grid solver')
    duration,requested_dt,spacing,coefficient = map(_positive,
                                                    (duration,requested_dt,spacing,coefficient))
    if type(safety_factor) not in (int,float) or not .1<=safety_factor<=1:
        raise ValueError('invalid stability safety factor')
    ndim = 2 if solver=='heat_grid' else 1
    max_nodes = 16 if ndim==2 else 128
    max_steps = 256 if ndim==2 else 512
    if (not isinstance(shape,list) or len(shape)!=ndim
            or any(type(n) is not int or not 3<=n<=max_nodes for n in shape)):
        raise ValueError('invalid grid shape')
    wave = solver=='wave_line'
    cap = 1.0 if wave else (.25 if ndim==2 else .5)
    factor = coefficient/spacing if wave else coefficient/(spacing*spacing)
    stability_dt = cap*safety_factor/factor
    allowed_dt = min(requested_dt,stability_dt)
    steps = max(1,math.ceil(duration/allowed_dt))
    # Recheck actual floating point division and stability before admitting.
    while steps<=max_steps:
        dt = duration/steps
        ratio = factor*dt
        if dt<=requested_dt and ratio<=cap*safety_factor:
            break
        steps += 1
    if steps>max_steps:
        raise ValueError('requested duration exceeds stable step budget')
    key = 'courant' if wave else 'ratio'
    interior = math.prod(n-2 for n in shape)
    return {'schema':1,'solver':solver,'method':SOLVER_CONTRACTS[solver]['method'],
            'shape':shape[:],'dimension':ndim,'duration_s':duration,'requested_dt_s':requested_dt,
            'dt_s':dt,'spacing_m':spacing,'coefficient':coefficient,
            'coefficient_unit':'m/s' if wave else 'm^2/s',
            'stability_limit_dt_s':cap/factor,'safety_factor':float(safety_factor),
            'dimensionless_number':ratio,'dimensionless_limit':cap,
            'step_count':steps,'max_steps':max_steps,'interior_nodes':interior,
            'interior_update_budget':interior*steps,'solver_parameters':{key:ratio,'steps':steps},
            'boundary':SOLVER_CONTRACTS[solver]['boundary'],
            'domain_lengths_m':[(n-1)*spacing for n in shape],
            'stability_rule_satisfied':True,'initial_conditions_validated':False,
            'simulation_performed':False,'accuracy_certified':False}


def simulation_capabilities():
    """Discover registered COSMOS operations and documented physical contracts."""
    from omega_operations import OPERATIONS, SIGNATURES, CREDITS
    contracts = copy.deepcopy(SOLVER_CONTRACTS)
    operations = [{'name':name,'parameters':list(SIGNATURES[name].parameters),
                   'credits':CREDITS[name],'physical_contract':contracts.get(name)}
                  for name,(module,_) in sorted(OPERATIONS.items()) if module=='COSMOS']
    return {'schema':1,'module':'COSMOS','operation_count':len(operations),
            'operations':operations,'runtime_verified':False,
            'gpu_simulation_verified':False,'industrial_certification':False}
