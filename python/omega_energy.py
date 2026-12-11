"""Local read-only power telemetry and conservative energy admission policy.

No hardware settings, driver commands, power limits or frequency controls.
Missing sensors are never replaced with estimated wattage.
"""
import math

MODES=('auto','eco','balanced','performance')
POWER_TYPES=frozenset({'Mains','USB','USB_C','USB_PD','Wireless'})
VALID_STATUS=frozenset({'Charging','Discharging','Full','Not charging','Unknown'})


def _valid(v,lo,hi):
    return type(v) in (int,float) and math.isfinite(v) and lo<=v<=hi


def power_supply(root,read,number):
    batteries=[];external=[]
    for path in sorted((root/'class/power_supply').glob('*'))[:16]:
        kind=read(path/'type').strip()
        if kind=='Battery':
            status=read(path/'status').strip()
            watts=number(path/'power_now',0,500,1e6)
            energy=number(path/'energy_now',0,1000,1e6)
            batteries.append(dict(status=status if status in VALID_STATUS else None,
                                  reported_power_w=watts,reported_energy_wh=energy))
        elif kind in POWER_TYPES:
            value=read(path/'online').strip()
            if value in ('0','1'): external.append(value=='1')
    online=any(external) if external else None
    states=[b['status'] for b in batteries]
    if 'Discharging' in states: source='battery'
    elif online is True: source='external'
    elif states and all(s in ('Charging','Full') for s in states) and 'Charging' in states: source='external'
    else: source='unknown'
    # Sum only when every discovered battery provides a matching reading.
    power=sum(b['reported_power_w'] for b in batteries) if batteries and all(b['reported_power_w'] is not None for b in batteries) else None
    energy=sum(b['reported_energy_wh'] for b in batteries) if batteries and all(b['reported_energy_wh'] is not None for b in batteries) else None
    return dict(power_source=source,external_power_online=online,battery_devices=len(batteries),
                battery_reported_power_w=power,battery_reported_energy_wh=energy,
                battery_power_scope='battery_sysfs_reading_not_application_power' if power is not None else None)


def energy_policy(sensors,mode='auto'):
    if mode not in MODES: raise ValueError('invalid energy preference')
    cap={'auto':3,'eco':0,'balanced':1,'performance':3}[mode]
    reasons=[];pause=[]
    if mode in ('eco','balanced'): reasons.append('user_energy_cap')
    source=sensors.get('power_source','unknown')
    battery=sensors.get('battery_percent')
    temp=sensors.get('cpu_soc_temperature_c')
    if source=='battery':
        cap=min(cap,2);reasons.append('battery_power')
        if _valid(battery,0,100) and battery<=40:
            cap=min(cap,1);reasons.append('battery_reserve')
    if _valid(battery,0,100) and battery<=20:
        cap=0;reasons.append('battery_low')
        if battery<=10 and source!='external': pause.append('battery_critical')
    if _valid(temp,-20,150) and temp>=82:
        cap=0;pause.append('thermal_critical')
    return dict(mode=mode,profile_cap=cap,reasons=reasons,pause_long_work=bool(pause),
                pause_reasons=pause,power_source=source,
                batch_plan_limit=(1,4,8,16)[cap],automatic_gpu=False,
                policy='energy_admission_v1')
