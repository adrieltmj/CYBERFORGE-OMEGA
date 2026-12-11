"""Local Python adapter for the Rust statistics CLI."""
import json
import math
import os
from pathlib import Path
import subprocess
from itertools import islice

MAX_CLI_SAMPLES = 256


def native_executable_name(os_name=None):
    """Return the fixed Rust binary filename for the requested OS family."""
    return 'cyberforge-omega.exe' if (os.name if os_name is None else os_name) == 'nt' else 'cyberforge-omega'


def native_path():
    return Path(__file__).resolve().parents[1] / 'target' / 'release' / native_executable_name()


def summarize(values, executable=None):
    """Return population statistics; accepts at most 256 finite samples."""
    data = list(islice(iter(values), MAX_CLI_SAMPLES + 1))
    if not 1 <= len(data) <= MAX_CLI_SAMPLES:
        raise ValueError("expected 1 to 256 samples")
    data = [float(value) for value in data]
    if not all(math.isfinite(value) for value in data):
        raise ValueError("samples must be finite")
    if executable is None:
        executable = native_path()
    completed = subprocess.run(
        [str(Path(executable).resolve()), "stats", *(repr(v) for v in data)],
        check=True, capture_output=True, text=True, encoding='utf-8', timeout=10,
    )
    result = json.loads(completed.stdout)
    if (not isinstance(result, dict)
            or set(result) != {"count", "mean", "variance", "min", "max"}
            or result["count"] != len(data)
            or not all(isinstance(v, (int, float)) and math.isfinite(v)
                       for v in result.values())):
        raise ValueError("invalid kernel response")
    return result

def matmul(left, right, executable=None):
    """Multiply two small rectangular matrices through the local Rust CLI."""
    def matrix(rows):
        rows = list(islice(iter(rows), 129))
        if not 1 <= len(rows) <= 128:
            raise ValueError("invalid row count")
        rows = [list(islice(iter(row), 129)) for row in rows]
        width = len(rows[0])
        if not 1 <= width <= 128 or any(len(row) != width for row in rows):
            raise ValueError("invalid or ragged matrix")
        data = [float(value) for row in rows for value in row]
        if not all(math.isfinite(value) for value in data):
            raise ValueError("nonfinite matrix")
        return len(rows), width, data

    r, k, a = matrix(left)
    k2, c, b = matrix(right)
    if k != k2 or len(a) + len(b) > MAX_CLI_SAMPLES:
        raise ValueError("incompatible dimensions or CLI sample limit exceeded")
    if executable is None:
        executable = native_path()
    completed = subprocess.run(
        [str(Path(executable).resolve()), "matmul", str(r), str(k), str(c),
         *(repr(v) for v in a + b)],
        check=True, capture_output=True, text=True, encoding='utf-8', timeout=10,
    )
    result = json.loads(completed.stdout)
    if (not isinstance(result, dict)
            or result.get("rows") != r or result.get("cols") != c
            or not isinstance(result.get("values"), list)
            or len(result["values"]) != r*c
            or not all(type(v) in (float, int) and math.isfinite(v) for v in result["values"])):
        raise ValueError("invalid kernel response")
    return [result["values"][i*c:(i+1)*c] for i in range(r)]
