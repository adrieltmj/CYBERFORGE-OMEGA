"""Explicit bounded Float64 batched heat diffusion on CPU or CUDA."""
import math
import statistics
import time
from omega_cosmos import heat_grid
from omega_simulation import _number, _integer
from omega_hpc_tensor import _torch, _cuda_available, _check_tensor
from omega_gpu_check import _cuda_snapshot

MAX_PAYLOAD = 1_048_576


def _validate(grids):
    if not isinstance(grids,list) or not 1<=len(grids)<=4:
        raise ValueError('invalid heat batch size')
    shape = None
    data = []
    for grid in grids:
        if not isinstance(grid,list) or not 3<=len(grid)<=16:
            raise ValueError('invalid heat grid height')
        if not isinstance(grid[0],list) or not 3<=len(grid[0])<=16:
            raise ValueError('invalid heat grid width')
        dims = (len(grid),len(grid[0]))
        if shape is not None and shape!=dims:
            raise ValueError('heat grids must share dimensions')
        shape = dims
        if any(not isinstance(row,list) or len(row)!=shape[1] for row in grid):
            raise ValueError('ragged heat grid')
        data.append([[_number(x,-1e6,1e6) for x in row] for row in grid])
    return data,(len(data),*shape)


def heat_batch_backend(initial_grids, ratio=.2, steps=40, backend='python_cpu',
                       repeats=1, measure=False, payload_limit=MAX_PAYLOAD):
    """Batched fixed-boundary 2D heat equation with explicit backend choice.

    Each grid follows the existing COSMOS heat_grid stencil. Torch batches
    are computed on the selected device, no silent fallback. CPU comparison
    is performed after each run; optional timings include transfers.
    Estimated numeric payload excludes allocator and runtime overhead.
    """
    data,shape = _validate(initial_grids)
    ratio = _number(ratio,1e-12,.25)
    steps = _integer(steps,1,256)
    repeats = _integer(repeats,1,3)
    payload_limit = _integer(payload_limit,1,MAX_PAYLOAD)
    if backend not in ('python_cpu','torch-cpu','cuda') or type(measure) is not bool:
        raise ValueError('invalid heat backend settings')
    batches,height,width = shape
    payload = 8*8*batches*height*width
    if payload>payload_limit:
        raise ValueError('heat simulation payload budget exceeded')
    scale = max(1.0,max(abs(x) for grid in data for row in grid for x in row))
    tolerance = 1e-10*scale
    snapshot = None
    device_name = 'cpu'

    def cpu():
        return [heat_grid(grid,ratio,steps)['temperature_grid'] for grid in data]

    try:
        if backend=='python_cpu':
            run = cpu
        else:
            torch = _torch()
            if torch is None or (backend=='cuda' and not _cuda_available(torch)):
                raise ValueError('requested heat backend unavailable')
            if backend=='cuda':
                snapshot = _cuda_snapshot(torch)
                if snapshot['free_device_bytes']<payload:
                    raise ValueError('insufficient available CUDA memory')
                device = torch.device('cuda',snapshot['device_index'])
            else:
                device = torch.device('cpu')
            device_name = str(device)
            def run():
                if snapshot and torch.cuda.current_device()!=snapshot['device_index']:
                    raise ValueError('CUDA device changed before simulation')
                with torch.no_grad():
                    u = torch.tensor(data,dtype=torch.float64,device=device)
                    _check_tensor(u,device,torch.float64,shape)
                    for _ in range(steps):
                        nxt = u.clone()
                        nxt[:,1:-1,1:-1] = ((1-4*ratio)*u[:,1:-1,1:-1]
                            +ratio*(u[:,:-2,1:-1]+u[:,2:,1:-1]
                                    +u[:,1:-1,:-2]+u[:,1:-1,2:]))
                        u = nxt
                    _check_tensor(u,device,torch.float64,shape)
                    values = u.cpu().tolist()
                if snapshot and torch.cuda.current_device()!=snapshot['device_index']:
                    raise ValueError('CUDA device changed during simulation')
                return values
        reference = cpu()
        max_error = 0.0
        max_overshoot = 0.0
        samples = []
        # One warmup only when timing; all runs are checked.
        for i in range(repeats+int(measure)):
            start = time.perf_counter_ns() if measure else None
            values = run()
            elapsed = (time.perf_counter_ns()-start)/1e6 if measure else None
            if measure and i>0:
                samples.append(elapsed)
            if (not isinstance(values,list) or len(values)!=batches
                    or any(not isinstance(g,list) or len(g)!=height
                           or any(not isinstance(row,list) or len(row)!=width
                                  or any(type(x) not in (int,float) or not math.isfinite(x)
                                         for x in row) for row in g) for g in values)):
                raise ValueError('invalid heat simulation result')
            for g,expected,original in zip(values,reference,data):
                low,high = min(map(min,original)),max(map(max,original))
                for j,row in enumerate(g):
                    for k,x in enumerate(row):
                        if (j in (0,height-1) or k in (0,width-1)) and x!=original[j][k]:
                            raise ValueError('heat boundary changed')
                        max_error = max(max_error,abs(x-expected[j][k]))
                        max_overshoot = max(max_overshoot,low-x,x-high)
            if max(max_error,max_overshoot)>tolerance:
                raise ValueError('heat numerical reference mismatch')
        median = statistics.median(samples) if measure else None
        updates = batches*(height-2)*(width-2)*steps
        return {'method':'batched_explicit_heat_2d','backend':backend,
                'device':device_name,'dtype':'float64','device_snapshot':snapshot,
                'temperature_grids':values,'batch_count':batches,'shape':[height,width],
                'steps':steps,'ratio':ratio,'boundary':'fixed_perimeter',
                'interior_updates_per_run':updates,'max_reference_error':max_error,
                'max_initial_range_overshoot':max_overshoot,
                'reference_tolerance':tolerance,'boundary_preserved':True,
                'median_ms':median,'updates_per_second':1000*updates/median if median else None,
                'timing_measured':measure,'timing_scope':'backend_call_including_transfers',
                'repeats':repeats,'warmup_runs':int(measure),
                'estimated_numeric_payload_bytes':payload,'payload_limit_bytes':payload_limit,
                'peak_memory_certified':False,'continuous_accuracy_certified':False}
    except (RuntimeError,TypeError,ArithmeticError,OSError) as exc:
        raise ValueError('requested heat backend failed') from exc
