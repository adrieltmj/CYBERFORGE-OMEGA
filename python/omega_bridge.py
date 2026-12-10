"""Local Python adapter for the Rust statistics CLI."""
import json
import math
import os
from pathlib import Path
import subprocess
from itertools import islice

MAX_CLI_SAMPLES = 256

def summarize(values, executable=None):
    """Return population statistics; accepts at most 256 finite samples."""
    data = list(islice(iter(values), MAX_CLI_SAMPLES + 1))
    if not 1 <= len(data) <= MAX_CLI_SAMPLES:
        raise ValueError("expected 1 to 256 samples")
    data = [float(value) for value in data]
    if not all(math.isfinite(value) for value in data):
        raise ValueError("samples must be finite")
    if executable is None:
        suffix = ".exe" if os.name == "nt" else ""
        executable = Path(__file__).resolve().parents[1] / "target" / "release" / ("cyberforge-omega" + suffix)
    completed = subprocess.run(
        [str(Path(executable).resolve()), "stats", *(repr(v) for v in data)],
        check=True, capture_output=True, text=True, timeout=10,
    )
    result = json.loads(completed.stdout)
    if (not isinstance(result, dict)
            or set(result) != {"count", "mean", "variance", "min", "max"}
            or result["count"] != len(data)
            or not all(isinstance(v, (int, float)) and math.isfinite(v)
                       for v in result.values())):
        raise ValueError("invalid kernel response")
    return result
