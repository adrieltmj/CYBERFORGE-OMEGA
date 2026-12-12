"""Android OS signals are additional conservative limits, not hardware control."""
import json
import math

MIB=1024**2
FIELDS={'available_bytes','total_bytes','threshold_bytes','low_memory','thermal_status',
        'power_save','battery_percent','plugged'}
def normalize(raw):
    if isinstance(raw,str):
        if len(raw)>4096:raise ValueError('mobile telemetry too large')
        raw=json.loads(raw)
    if not isinstance(raw,dict) or set(raw)-FIELDS:raise ValueError('invalid mobile telemetry')
    out={}
    for k in ('available_bytes','total_bytes','threshold_bytes'):
        v=raw.get(k)
        out[k]=v if type(v) is int and 0<=v<=2**50 else None
    if out['total_bytes']==0:out['total_bytes']=None
    if out['total_bytes'] is not None and out['available_bytes'] is not None and out['available_bytes']>out['total_bytes']:
        out['available_bytes']=None
    for k in ('low_memory','power_save','plugged'):
        v=raw.get(k);out[k]=v if type(v) is bool else None
    v=raw.get('thermal_status')
    out['thermal_status']=v if type(v) is int and 0<=v<=6 else None
    v=raw.get('battery_percent')
    out['battery_percent']=float(v) if type(v) in (int,float) and math.isfinite(v) and 0<=v<=100 else None
    return out

def evaluate(provider):
    try:
        data=normalize(provider()) if provider is not None else normalize({})
        available=any(v is not None for v in data.values())
    except Exception:
        data=normalize({});available=False
    cap=3;reasons=[];pause=[]
    if not available:cap=1;reasons.append('android_telemetry_unavailable')
    free=data['available_bytes'];threshold=data['threshold_bytes']
    if free is None:cap=min(cap,1);reasons.append('android_memory_unknown')
    elif free<512*MIB or (threshold is not None and free<=threshold):
        cap=0;pause.append('android_memory_critical')
    elif free<1536*MIB:cap=min(cap,1);reasons.append('android_memory_reserve')
    if data['low_memory'] is True:cap=0;pause.append('android_low_memory')
    thermal=data['thermal_status']
    if thermal is None:cap=min(cap,1);reasons.append('android_thermal_unknown')
    elif thermal>=4:cap=0;pause.append('android_thermal_critical')
    elif thermal==3:cap=0;reasons.append('android_thermal_severe')
    elif thermal==2:cap=min(cap,1);reasons.append('android_thermal_moderate')
    if data['power_save'] is True:cap=0;reasons.append('android_power_saver')
    battery=data['battery_percent']
    if data['plugged'] is not True:
        if battery is not None and battery<=10:cap=0;pause.append('android_battery_critical')
        elif battery is not None and battery<=20:cap=0;reasons.append('android_battery_low')
        elif data['plugged'] is False:cap=min(cap,2)
    return {'policy':'hypercore_mobile_v1','source':'Android OS APIs' if available else 'unavailable',
            'signals':data,'profile_cap':cap,'pause_reasons':pause,'reasons':reasons+pause,
            'worker_ceiling':1,'batch_credit_ceiling':(24,24,32,48)[cap],
            'hardware_control':False,'gpu_automatic':False}

def constrain_hardware(hardware,signals):
    h=dict(hardware)
    for dest,src in (('total_bytes','total_bytes'),('available_bytes','available_bytes')):
        value=signals[src];old=h.get(dest)
        if value is not None:h[dest]=min(old,value) if old is not None else value
    if h.get('available_bytes') is not None and h.get('total_bytes') is not None:
        h['available_bytes']=min(h['available_bytes'],h['total_bytes'])
    return h
