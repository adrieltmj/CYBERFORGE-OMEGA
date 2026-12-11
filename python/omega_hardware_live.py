"""Read bounded Linux/Android host sensors; missing measurements remain null."""
from pathlib import Path
import math
import time
from omega_energy import power_supply


def _read(path):
    try:
        with path.open(encoding='ascii',errors='replace') as stream:
            return stream.read(16384)
    except OSError:
        return ''


def _number(path, low, high, scale=1):
    try:
        n=float(_read(path).strip())/scale
        return n if math.isfinite(n) and low<=n<=high else None
    except ValueError:
        return None


class HardwareSampler:
    def __init__(self, root=Path('/'), clock=time.monotonic):
        self.root=Path(root)
        self.clock=clock
        self.previous=None
        self.cached=None
        self.cached_at=None

    def sample(self):
        now=self.clock()
        if self.cached is not None and self.cached_at is not None and 0<=now-self.cached_at<3:
            return dict(self.cached)
        proc=self.root/'proc'; sys=self.root/'sys'
        cpu=None
        try:
            line=_read(proc/'stat').splitlines()[0].split()
            if line[0]!='cpu': raise ValueError('invalid cpu record')
            fields=[int(v) for v in line[1:9]]
            if len(fields)<4 or min(fields)<0: raise ValueError('invalid cpu counters')
            total=sum(fields); idle=fields[3]+(fields[4] if len(fields)>4 else 0)
            if self.previous:
                dt=total-self.previous[0]; di=idle-self.previous[1]
                if dt>0 and 0<=di<=dt: cpu=round(100*(dt-di)/dt,2)
            self.previous=(total,idle)
        except (ValueError,IndexError):
            self.previous=None
        mem={}
        for line in _read(proc/'meminfo').splitlines():
            fields=line.split()
            if len(fields)==3 and fields[0] in ('MemTotal:','MemAvailable:') and fields[2]=='kB':
                try:
                    n=int(fields[1])*1024
                    if n>=0: mem[fields[0]]=n
                except ValueError: pass
        total_mem=mem.get('MemTotal:'); available=mem.get('MemAvailable:')
        if total_mem is None or available is None or available>total_mem:
            total_mem=available=None
        sensors=[]
        for path in sorted((sys/'class/thermal').glob('thermal_zone*'))[:32]:
            label=_read(path/'type').strip().lower()
            if not any(x in label for x in ('cpu','soc','package','x86_pkg')): continue
            value=_number(path/'temp',-20,150,1000)
            if value is not None: sensors.append(value)
        batteries=[]
        for path in sorted((sys/'class/power_supply').glob('*'))[:16]:
            if _read(path/'type').strip()!='Battery': continue
            v=_number(path/'capacity',0,100)
            if v is not None: batteries.append(v)
        gpu=None; gpu_source=None
        for path in sorted((sys/'class/drm').glob('card[0-9]*'))[:16]:
            if not path.name[4:].isdigit(): continue
            v=_number(path/'device/gpu_busy_percent',0,100)
            if v is not None:
                gpu=v; gpu_source=path.name+' / sysfs gpu_busy_percent'; break
        self.cached=dict(host_cpu_percent=cpu,host_memory_total_bytes=total_mem,
            host_memory_available_bytes=available,cpu_soc_temperature_c=max(sensors) if sensors else None,
            battery_percent=min(batteries) if batteries else None,gpu_percent=gpu,gpu_source=gpu_source)
        self.cached.update(power_supply(sys,_read,_number))
        self.cached_at=now
        return dict(self.cached)
