"""Analytic reversible ideal-gas processes with explicit SI conventions."""
import math
from omega_simulation import _number

R = 8.31446261815324


def _gas(moles, cv):
    return _number(moles,.001,1000), _number(cv,R,10*R)


def _state(n,cv,t,v):
    t = _number(t,1,5000)
    v = _number(v,1e-6,1000)
    return {'temperature_k':t,'volume_m3':v,'pressure_pa':n*R*t/v,
            'internal_energy_j':n*cv*t}


def ideal_gas_process(moles, temperature, volume, process, final_value, cv=1.5*R):
    """Closed ideal gas, constant molar Cv, reversible quasistatic path.

    final_value is final volume (m3), except for isochoric (kelvin).
    Q positive into gas; W positive by gas. Delta U = Q - W.
    Entropy refers to gas, not surroundings. No real-gas effects.
    """
    n,cv = _gas(moles,cv)
    a = _state(n,cv,temperature,volume)
    t1,v1 = a['temperature_k'],a['volume_m3']
    if process == 'isochoric':
        t2,v2 = _number(final_value,1,5000),v1
    elif process in ('isothermal','isobaric','adiabatic'):
        v2 = _number(final_value,1e-6,1000)
        ratio = v2/v1
        t2 = (t1 if process=='isothermal' else t1*ratio if process=='isobaric'
              else t1*ratio**(-R/cv))
    else:
        raise ValueError('unsupported ideal gas process')
    b = _state(n,cv,t2,v2)
    delta_u = n*cv*(t2-t1)
    if process=='isothermal':
        work = n*R*t1*math.log(v2/v1)
        heat = work
    elif process=='isobaric':
        work = a['pressure_pa']*(v2-v1)
        heat = n*(cv+R)*(t2-t1)
    elif process=='isochoric':
        work = 0.0
        heat = delta_u
    else:
        work = -delta_u
        heat = 0.0
    entropy = n*(cv*math.log(t2/t1)+R*math.log(v2/v1))
    return {'method':'analytic_reversible_ideal_gas','process':process,
            'initial':a,'final':b,'moles':n,'cv_j_mol_k':cv,'cp_j_mol_k':cv+R,
            'gamma':1+R/cv,'heat_into_gas_j':heat,'work_by_gas_j':work,
            'delta_internal_energy_j':delta_u,'delta_entropy_j_k':entropy,
            'first_law_residual_j':math.fsum((heat,-work,-delta_u)),
            'sign_convention':'Q_into_gas_W_by_gas','reversible_assumed':True,
            'real_gas_model':False,'industrial_certification':False}


def carnot_cycle(moles, hot_temperature, cold_temperature, initial_volume,
                 expansion_ratio=2.0, cv=1.5*R):
    """Ideal reversible Carnot heat-engine cycle; all states must fit bounds."""
    n,cv = _gas(moles,cv)
    th = _number(hot_temperature,1,5000)
    tc = _number(cold_temperature,1,5000)
    v1 = _number(initial_volume,1e-6,1000)
    ratio = _number(expansion_ratio,1.001,100)
    if tc>=th:
        raise ValueError('hot reservoir must be hotter than cold reservoir')
    v2 = v1*ratio
    adiabatic_ratio = (th/tc)**(cv/R)
    v3,v4 = v2*adiabatic_ratio,v1*adiabatic_ratio
    legs = [
        ideal_gas_process(n,th,v1,'isothermal',v2,cv),
        ideal_gas_process(n,th,v2,'adiabatic',v3,cv),
        ideal_gas_process(n,tc,v3,'isothermal',v4,cv),
        ideal_gas_process(n,tc,v4,'adiabatic',v1,cv),
    ]
    states = [leg['initial'] for leg in legs]+[legs[-1]['final']]
    heat_in = legs[0]['heat_into_gas_j']
    heat_out = -legs[2]['heat_into_gas_j']
    net_heat = math.fsum(leg['heat_into_gas_j'] for leg in legs)
    net_work = math.fsum(leg['work_by_gas_j'] for leg in legs)
    delta_u = math.fsum(leg['delta_internal_energy_j'] for leg in legs)
    delta_s = math.fsum(leg['delta_entropy_j_k'] for leg in legs)
    efficiency = net_work/heat_in
    closure = max(abs(legs[i]['final']['temperature_k']-states[i+1]['temperature_k'])
                  /states[i+1]['temperature_k'] for i in range(3))
    closure = max(closure,abs(states[-1]['temperature_k']-th)/th)
    return {'method':'analytic_reversible_carnot','states':states,'legs':legs,
            'heat_absorbed_j':heat_in,'heat_rejected_j':heat_out,
            'net_heat_j':net_heat,'net_work_j':net_work,
            'net_internal_energy_change_j':delta_u,
            'net_gas_entropy_change_j_k':delta_s,
            'reservoir_entropy_change_j_k':heat_out/tc-heat_in/th,
            'first_law_residual_j':math.fsum((net_heat,-net_work,-delta_u)),
            'relative_temperature_closure_error':closure,
            'efficiency':efficiency,'carnot_reference_efficiency':1-tc/th,
            'efficiency_absolute_error':abs(efficiency-(1-tc/th)),
            'reversible_assumed':True,'actual_engine_performance':False,
            'industrial_certification':False}
