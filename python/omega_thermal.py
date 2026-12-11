"""Read-only application thermal policy; no system frequency or fan control."""
import math
from collections import deque

SAMPLE_INTERVAL=3
WINDOW_SECONDS=60
MAX_SAMPLES=16
FORECAST_SECONDS=20
CRITICAL_C=82
RECOVERY_C=70
RECOVERY_SAMPLES=3


class ThermalGovernor:
    def __init__(self):
        self.samples=deque(maxlen=MAX_SAMPLES)
        self.last_observation=None
        self.latched=False
        self.cool=0

    def observe(self,temperature,now):
        valid=type(temperature) in (int,float) and math.isfinite(temperature) and -20<=temperature<=150
        fresh=self.last_observation is None or now-self.last_observation>=SAMPLE_INTERVAL
        if self.last_observation is not None and now<self.last_observation:
            self.samples.clear()
            self.cool=0
            fresh=True
        if self.last_observation is not None and now-self.last_observation>WINDOW_SECONDS:
            self.samples.clear()
            self.cool=0
        if fresh:
            self.last_observation=now
            if valid:
                self.samples.append((now,float(temperature)))
                if self.latched:
                    self.cool=self.cool+1 if temperature<=RECOVERY_C else 0
                    if self.cool>=RECOVERY_SAMPLES:
                        self.latched=False
                        self.cool=0
            else:
                self.samples.clear()
                self.cool=0
        # Never ignore a critical current reading, even on a policy refresh.
        if valid and temperature>=CRITICAL_C:
            self.latched=True
            self.cool=0
        while self.samples and now-self.samples[0][0]>WINDOW_SECONDS:
            self.samples.popleft()
        slope=forecast=None
        if valid and len(self.samples)>=3 and self.samples[-1][0]-self.samples[0][0]>=6:
            origin=self.samples[0][0]
            xs=[t-origin for t,_ in self.samples];ys=[v for _,v in self.samples]
            xm=math.fsum(xs)/len(xs);ym=math.fsum(ys)/len(ys)
            denom=math.fsum((x-xm)**2 for x in xs)
            if denom>0:
                slope=math.fsum((x-xm)*(y-ym) for x,y in zip(xs,ys))/denom
                forecast=temperature+slope*FORECAST_SECONDS
        cap=3;reason='normal'
        if not valid:
            reason='sensor_unavailable'
            cap=1
        elif temperature>=78:
            cap=0;reason='hot'
        elif temperature>=72:
            cap=2;reason='warm'
        if valid and slope is not None and slope>=.1 and forecast>=78:
            cap=min(cap,1);reason='rising_temperature' if cap>0 else reason
        if self.latched:
            cap=0;reason='cooldown' if valid and temperature<CRITICAL_C else 'critical_latched'
        return dict(policy='thermal_trend_v1',temperature_c=temperature if valid else None,
                    trend_c_per_min=round(slope*60,3) if slope is not None else None,
                    projected_20s_c=round(forecast,3) if forecast is not None else None,
                    sample_count=len(self.samples),profile_cap=cap,reason=reason,
                    pause_long_work=self.latched,cooldown_samples=self.cool,
                    recovery_samples_required=RECOVERY_SAMPLES,
                    critical_c=CRITICAL_C,recovery_c=RECOVERY_C,
                    forecast_kind='linear_heuristic_not_sensor_measurement')
