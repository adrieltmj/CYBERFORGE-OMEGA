"""Learn from explicitly executed repetitions; no speculative duplicate calculations."""
import hashlib
import math
from collections import OrderedDict
from statistics import median
from omega_workbench import canonical

MAX_KEYS=64
MAX_SAMPLES=5


class PerformanceMemory:
    def __init__(self):
        self.entries=OrderedDict()

    def key(self,plan,profile,workers):
        return hashlib.sha256(canonical(plan).encode()+f'|{profile}|{workers}'.encode()).hexdigest()

    def choose(self,key):
        row=self.entries.get(key)
        if row is None: return 'serial_cpu','baseline'
        self.entries.move_to_end(key)
        serial=row['serial_cpu'];parallel=row['parallel_cpu']
        if len(serial)<2: return 'serial_cpu','baseline'
        if len(parallel)<2: return 'parallel_cpu','controlled_trial'
        # Require an appreciable measured advantage; noisy measurements are
        # not a reason to start extra processes.
        if median(parallel)<.85*median(serial): return 'parallel_cpu','observed_advantage'
        return 'serial_cpu','observed_cost'

    def record(self,key,route,elapsed):
        if route not in ('serial_cpu','parallel_cpu') or not math.isfinite(elapsed) or elapsed<=0: return
        row=self.entries.setdefault(key,{'serial_cpu':[],'parallel_cpu':[]})
        row[route].append(elapsed)
        del row[route][:-MAX_SAMPLES]
        self.entries.move_to_end(key)
        while len(self.entries)>MAX_KEYS: self.entries.popitem(last=False)

    def summary(self):
        return dict(scope='session_only_exact_plan_profile_workers',
                    learned_plans=len(self.entries),maximum_plans=MAX_KEYS,
                    samples_per_route=MAX_SAMPLES,
                    criterion='parallel_median_below_85_percent_of_serial')
