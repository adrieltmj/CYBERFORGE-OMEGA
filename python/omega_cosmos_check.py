"""Explicit bounded CPU acceptance suite for COSMOS scientific solvers."""
import copy
import json
import math
from omega_newton_check import reference_errors


def references():
    """Independent analytic or invariant references, not catalogue examples."""
    z = (0,1e-12)
    one = (1,1e-12)
    half = (.5,1e-12)
    heat = [[0,0,0],[0,100,0],[0,0,0]]
    mechanics = {'mass':1,'stiffness':1,'position':1,'velocity':0,'dt':.01,'steps':100}
    # Fixed numerical constants from the documented SI conventions.
    R = 8.31446261815324
    K = 8.9875517923e9
    return (
        ('oscillator',mechanics,
         {'position_m':(math.cos(1),1e-8),'velocity_m_s':(-math.sin(1),1e-8),
          'relative_energy_drift':(0,1e-8)}),
        ('damped_oscillator',dict(mechanics,damping=2),
         {'position_m':(2/math.e,1e-8),'velocity_m_s':(-1/math.e,1e-8)}),
        ('heat_diffusion',{'initial':[0,0,100,0,0],'ratio':.25,'steps':1},
         {'temperature':[z,(25,1e-12),(50,1e-12),(25,1e-12),z]}),
        ('heat_grid',{'initial':heat,'ratio':.125,'steps':2},
         {'temperature_grid':[[z,z,z],[z,(25,1e-12),z],[z,z,z]]}),
        ('simulation_grid_plan',{'solver':'heat_grid','duration':1,'requested_dt':1,
                                  'spacing':1,'coefficient':1,'shape':[3,3],'safety_factor':1},
         {'step_count':(4,0),'dt_s':(.25,1e-12),'solver_parameters':{'ratio':(.25,1e-12),'steps':(4,0)},
          'simulation_performed':False}),
        ('simulation_capabilities',{},
         {'module':'COSMOS','operation_count':(24,0),'runtime_verified':False,
          'industrial_certification':False}),
        ('nonlinear_pendulum',{'length':1,'mass':1,'angle':0,'steps':20},
         {'angle_rad':z,'angular_velocity_rad_s':z,'max_absolute_energy_drift_j':z,
          'max_relative_energy_drift':None}),
        ('coupled_spring_chain',{'masses':[2],'stiffnesses':[0,0],
                                 'displacements':[1],'velocities':[3],'dt':.1,'steps':10},
         {'position':[(4,1e-12)],'velocity':[(3,1e-12)],'final_energy_j':(9,1e-12),
          'max_absolute_energy_drift_j':z}),
        ('advection_diffusion_1d',{'initial':[1,2,3,4],'speed':1,'dt':1,'steps':1},
         {'values':[(4,0),(1,0),(2,0),(3,0)],'max_absolute_integral_drift':z}),
        ('viscous_burgers_1d',{'initial':[-1,0,1,0],'viscosity':.1,'dt':.1,'steps':50},
         {'final_integral':z,'max_absolute_integral_drift':z,'max_initial_range_overshoot':z,
          'max_step_variation_increase':z,'max_step_quadratic_increase':z}),
        ('ideal_gas_process',{'moles':1,'temperature':300,'volume':.01,
                              'process':'isothermal','final_value':.02},
         {'work_by_gas_j':(300*R*math.log(2),1e-9),'delta_internal_energy_j':z,
          'delta_entropy_j_k':(R*math.log(2),1e-12),'first_law_residual_j':z}),
        ('carnot_cycle',{'moles':1,'hot_temperature':600,'cold_temperature':300,'initial_volume':.01},
         {'efficiency':half,'net_work_j':(300*R*math.log(2),1e-8),
          'net_gas_entropy_change_j_k':(0,1e-10),'first_law_residual_j':(0,1e-8),
          'relative_temperature_closure_error':z}),
        ('electrostatic_field',{'charges':[1e-6],'positions':[[0,0,0]],'points':[[2,0,0]]},
         {'potential_v':[(K*1e-6/2,1e-9)],'electric_field_v_m':[[(K*1e-6/4,1e-9),z,z]]}),
        ('charged_particle_uniform',{'charge':1,'mass':2,'position':[0,0,0],'velocity':[0,0,0],
                                      'electric_field':[2,0,0],'magnetic_field':[0,0,0],
                                      'dt':.1,'steps':10},
         {'position_m':[half,z,z],'velocity_m_s':[one,z,z],'electric_work_j':one,
          'max_absolute_work_energy_residual_j':z}),
        ('stationary_schrodinger_1d',{'potential':[0,0,0],'states':3},
         {'energies':[(1-math.cos(k*math.pi/4),1e-10) for k in range(1,4)],
          'max_normalization_error':(0,1e-10),'orthogonality_error_max':(0,1e-10)}),
        ('quantum_evolution_1d',{'potential':[0,0],'initial_real':[1,0],'steps':10,'dt':.1},
         {'probability_masses':[(math.cos(.5)**2,1e-10),(math.sin(.5)**2,1e-10)],
          'max_sampled_norm_error':(0,1e-10),'max_sampled_energy_drift':(0,1e-10)}),
        ('orbital_elements',{'relative_position':[1,0,0],'relative_velocity':[0,1,0]},
         {'eccentricity':z,'semimajor_axis':one,'period':(2*math.pi,1e-12),'orbit_type':'elliptic'}),
        ('gravity_nbody',{'masses':[1,1],'positions':[[-.5,0,0],[.5,0,0]],
                          'velocities':[[0,-math.sqrt(.5),0],[0,math.sqrt(.5),0]],'dt':.005,'steps':200},
         {'scaled_energy_drift':(0,1e-5),'max_momentum_drift':(0,1e-10),
          'max_angular_momentum_drift':(0,1e-10),'pair_force_evaluations':(201,0)}),
        ('thermomechanical_oscillator',dict(mechanics,damping=0,temperature=300,heat_capacity=10),
         {'stored_heat_j':z,'temperature_k':(300,0),'max_absolute_energy_balance_residual_j':(0,2e-5)}),
        ('coupled_thermal_transport',{'fluid_temperature':[400]*3,'solid_temperature':[300]*3,
                                      'speed':0,'fluid_diffusivity':0,'solid_diffusivity':0,
                                      'fluid_capacity':2,'solid_capacity':3,'conductance':1,'steps':10},
         {'fluid_temperature_k':[(340+60*math.exp(-5/6),1e-10)]*3,
          'solid_temperature_k':[(340-40*math.exp(-5/6),1e-10)]*3,
          'max_relative_energy_drift':z}),
        ('heat_batch_backend',{'initial_grids':[heat],'ratio':.125,'steps':2},
         {'temperature_grids':[[[z,z,z],[z,(25,1e-12),z],[z,z,z]]],
          'backend':'python_cpu','max_reference_error':z,'boundary_preserved':True,'timing_measured':False}),
        ('wave_line',{'initial':[0,0,1,0,0],'courant':.5,'steps':1},
         {'displacement':[z,(.125,1e-12),(.75,1e-12),(.125,1e-12),z],
          'absolute_energy_drift':z}),
        ('logistic_growth',{'initial':.5,'rate':1,'dt':.05,'steps':20,'sample_every':20},
         {'values':[half,(1/(1+math.exp(-1)),1e-7)],'max_sampled_abs_error':(0,1e-7)}),
        ('monte_carlo_integral',{'coefficients':[3],'samples':32,'seed':7},
         {'estimate':(3,0),'reference':(3,0),'standard_error':z,'absolute_error':z}),
    )


def rejection_cases():
    """Finite JSON inputs that violate explicit solver policy or physics."""
    return (
        ('heat_grid',{'initial':[[0]*3]*3,'ratio':.3}),
        ('simulation_grid_plan',{'solver':'heat_grid','duration':100,'requested_dt':1,
                                  'spacing':1,'coefficient':1,'shape':[3,3]}),
        ('nonlinear_pendulum',{'length':0,'mass':1,'angle':0}),
        ('advection_diffusion_1d',{'initial':[0,1,0],'speed':2,'dt':1}),
        ('carnot_cycle',{'moles':1,'hot_temperature':300,'cold_temperature':300,'initial_volume':.01}),
        ('electrostatic_field',{'charges':[1],'positions':[[0,0,0]],'points':[[0,0,0]]}),
        ('quantum_evolution_1d',{'potential':[0,0],'initial_real':[0,0]}),
        ('gravity_nbody',{'masses':[1,1],'positions':[[0,0,0]]*2,'velocities':[[0,0,0]]*2}),
    )


def _record(run_plan,verify_report,name,params,status):
    plan = [{'id':'reference','operation':name,'parameters':copy.deepcopy(params)}]
    envelope = run_plan(plan)
    if not verify_report(envelope):
        raise ValueError('report verification failed')
    report = envelope['report']
    rows = report['results']
    if (report['plan']!=plan or len(rows)!=1 or rows[0].get('id')!='reference'
            or rows[0].get('module')!='COSMOS' or rows[0].get('status')!=status):
        raise ValueError('unexpected operation routing or status')
    return envelope,rows[0]


def audit_cosmos(operations, run_plan, verify_report):
    """Explicit CPU-only acceptance. No optional backend or timing invoked."""
    fixtures = references()
    names = [name for name,_,_ in fixtures]
    inventory = {name for name,(module,_) in operations.items() if module=='COSMOS'}
    inventory_errors = []
    if set(names)!=inventory or len(names)!=len(set(names)):
        inventory_errors.append('COSMOS reference inventory mismatch')
    results = []
    for name,params,expected in fixtures:
        errors = []
        try:
            a,row = _record(run_plan,verify_report,name,params,'ok')
            b,row2 = _record(run_plan,verify_report,name,params,'ok')
            errors.extend(reference_errors(row['result'],expected))
            errors.extend(reference_errors(row2['result'],expected))
            if a!=b:
                errors.append('CPU repeat mismatch')
            if name=='simulation_capabilities':
                found = row['result']['operations']
                if {o['name'] for o in found}!=inventory or len(found)!=len(inventory):
                    errors.append('physical inventory mismatch')
                if any(o['physical_contract'] is None for o in found
                       if o['name'] not in ('simulation_capabilities','simulation_grid_plan')):
                    errors.append('missing physical solver contract')
        except (ValueError,TypeError,ArithmeticError,KeyError,IndexError,RuntimeError,OSError) as exc:
            errors.append('execution exception: '+type(exc).__name__)
        results.append({'operation':name,'passed':not errors,'errors':errors})
    rejected = []
    for name,params in rejection_cases():
        errors = []
        try:
            _record(run_plan,verify_report,name,params,'error')
        except (ValueError,TypeError,ArithmeticError,KeyError,IndexError,RuntimeError,OSError) as exc:
            errors.append('unexpected rejection contract: '+type(exc).__name__)
        rejected.append({'operation':name,'passed':not errors,'errors':errors})
    convergence = {'passed':False}
    try:
        params = {'mass':1,'stiffness':1,'position':1,'velocity':0}
        errors = []
        for dt,steps in ((.1,10),(.05,20)):
            _,row = _record(run_plan,verify_report,'oscillator',dict(params,dt=dt,steps=steps),'ok')
            r = row['result']
            errors.append(math.hypot(r['position_m']-math.cos(1),r['velocity_m_s']+math.sin(1)))
        ratio = errors[0]/errors[1] if errors[1]>0 else None
        convergence = {'coarse_error':errors[0],'fine_error':errors[1],'error_ratio':ratio,
                       'passed':ratio is not None and 14<=ratio<=18}
    except (ValueError,TypeError,ArithmeticError,KeyError,IndexError,RuntimeError,OSError) as exc:
        convergence['error'] = type(exc).__name__
    return {'schema':1,'scope':'bounded_cosmos_cpu_acceptance',
            'expected_operations':len(inventory),'reference_cases':len(results),
            'passed_cases':sum(r['passed'] for r in results),'inventory_errors':inventory_errors,
            'results':results,'rejection_cases':rejected,'rk4_convergence':convergence,
            'passed':not inventory_errors and all(r['passed'] for r in results+rejected) and convergence['passed'],
            'gpu_verified':False,'industrial_certification':False}


def main():
    from omega_operations import OPERATIONS
    from omega_workbench import run_plan, verify_report
    report = audit_cosmos(OPERATIONS,run_plan,verify_report)
    print(json.dumps(report,indent=2,allow_nan=False))
    return 0 if report['passed'] else 1


if __name__=='__main__':
    raise SystemExit(main())
