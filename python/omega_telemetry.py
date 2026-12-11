"""Measured local process telemetry; unavailable values are explicitly null."""
import math
import os
import time
from threading import Lock
from pathlib import Path


def resident_bytes():
    try:
        with open('/proc/self/status', encoding='ascii', errors='replace') as f:
            for line in f:
                if line.startswith('VmRSS:'):
                    fields = line.split()
                    if len(fields) == 3 and fields[2] == 'kB':
                        n = int(fields[1])
                        return n * 1024 if n >= 0 else None
    except (OSError, ValueError):
        pass
    return None


class Telemetry:
    def __init__(self, wall=time.perf_counter, cpu=time.process_time):
        self.wall, self.cpu = wall, cpu
        self.last = None
        self._lock = Lock()

    def sample(self, db_path):
        # Serialize clock reads and the shared baseline across HTTP threads.
        with self._lock:
            now, used = self.wall(), self.cpu()
            percent = None
            if math.isfinite(now) and math.isfinite(used):
                if self.last is not None:
                    elapsed, delta = now-self.last[0], used-self.last[1]
                    if elapsed > 0 and delta >= 0:
                        value = 100*delta/elapsed
                        if math.isfinite(value):
                            percent = round(value, 2)
                    # Preserve accumulated CPU time at a repeated wall-clock tick.
                    if elapsed != 0 or delta < 0:
                        self.last = (now, used)
                else:
                    self.last = (now, used)
        try:
            db_bytes = Path(db_path).stat().st_size
        except OSError:
            db_bytes = None
        return {'logical_cpus': os.cpu_count(), 'process_cpu_percent': percent,
                'process_rss_bytes': resident_bytes(), 'db_file_bytes': db_bytes,
                'gpu_percent': None}
