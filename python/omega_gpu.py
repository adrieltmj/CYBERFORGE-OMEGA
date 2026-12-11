"""Explicit opt-in PyTorch GPU computing; CPU-only installs need no PyTorch."""
import math
import time
from omega_gpu_policy import (MAX_DEVICES,MAX_MEMORY_MIB,RESERVE_BYTES,settings,
                              matmul_estimate,memory_admission,choose_device,device_slot)
from omega_high_compute import _matrix,_reference_product

def _runtime():
    try:
        import torch
        if not torch.cuda.is_available(): return None,'no_compatible_device'
        return torch,None
    except (ImportError,OSError,RuntimeError):
        return None,'runtime_unavailable'


def gpu_capabilities():
    torch,reason=_runtime()
    if torch is None:
        return dict(available=False,reason=reason,devices=[],optional_runtime='PyTorch')
    try:
        devices=[]
        for i in range(min(MAX_DEVICES,torch.cuda.device_count())):
            props=torch.cuda.get_device_properties(i)
            free,total=torch.cuda.mem_get_info(i)
            devices.append(dict(index=i,name=str(props.name)[:160],total_bytes=int(total),
                                free_bytes=int(free),compute_capability=list(torch.cuda.get_device_capability(i))))
        return dict(available=bool(devices),devices=devices,
                    runtime='rocm' if getattr(torch.version,'hip',None) else 'cuda',
                    torch_version=str(torch.__version__)[:80],precision='float64')
    except (RuntimeError,OSError,ValueError):
        return dict(available=False,reason='device_probe_failed',devices=[])


def _settings(device,memory_mib):
    settings(device,memory_mib)


def _admit(torch,device,memory_mib,bytes_required):
    if device>=torch.cuda.device_count(): raise ValueError('GPU index unavailable')
    free,_=torch.cuda.mem_get_info(device)
    if not memory_admission(bytes_required,int(free),memory_mib)['admissible']:
        raise ValueError('GPU memory admission rejected')
    return torch.device('cuda',device)


def gpu_matmul_preview(rows,inner,cols,memory_mib=64):
    """Explicit diagnostic request: observe runtime, never execute a solver."""
    settings(0,memory_mib)
    requested=matmul_estimate(rows,inner,cols)
    caps=gpu_capabilities()
    policy=choose_device(caps['devices'],requested,memory_mib)
    return dict(tensor_bytes=requested,precision='float64',
                runtime_available=caps['available'],reason=caps.get('reason'),
                automatic_execution=False,**policy)


def gpu_matmul(left,right,backend='cpu',device=0,memory_mib=64):
    """Small report-compatible multiplication, full compensated CPU check."""
    a,b=_matrix(left,128,128),_matrix(right,128,128)
    r,k,c=len(a),len(a[0]),len(b[0])
    if k!=len(b) or r*k+k*c>2048 or r*c>1024:
        raise ValueError('matrix input or result budget exceeded')
    _settings(device,memory_mib)
    if backend not in ('cpu','gpu','auto'): raise ValueError('invalid backend')
    reference=_reference_product(a,b)
    if backend=='cpu':
        return dict(values=reference,backend='python_cpu',verification='compensated_sum')
    torch,reason=_runtime()
    if torch is None:
        if backend=='auto':
            return dict(values=reference,backend='python_cpu',verification='compensated_sum',fallback=reason)
        raise ValueError('GPU runtime unavailable')
    requested=matmul_estimate(r,k,c)
    try:
        with device_slot(device):
            target=_admit(torch,device,memory_mib,requested)
            with torch.inference_mode():
                ta=torch.tensor(a,dtype=torch.float64,device=target)
                tb=torch.tensor(b,dtype=torch.float64,device=target)
                result=(ta@tb).cpu().tolist()
                del ta,tb
        if len(result)!=r or any(len(row)!=c for row in result): raise ValueError('GPU shape mismatch')
        for i,row in enumerate(a):
            for j,col in enumerate(zip(*b)):
                v=result[i][j]
                if not math.isfinite(v) or abs(v-reference[i][j])>1e-12*max(1.,math.fsum(abs(x*y) for x,y in zip(row,col))):
                    raise ValueError('GPU numeric verification failed')
        return dict(values=result,backend='torch_gpu',device=device,precision='float64',
                    tensor_bytes=requested,verification='full_python_crosscheck')
    except (RuntimeError,OSError) as exc:
        raise ValueError('GPU computation failed') from exc


def gpu_benchmark(size=512,repeats=3,device=0,memory_mib=64):
    """Bounded synthetic GEMM; only synchronized matmul times are measured.

    Structured integer-valued operands permit independent closed-form exact
    verification of every cell. No random data or user data leaves the host.
    """
    _settings(device,memory_mib)
    if type(size) is not int or not 32<=size<=1024 or type(repeats) is not int or not 1<=repeats<=5:
        raise ValueError('invalid GPU benchmark size or repeat count')
    torch,_=_runtime()
    if torch is None: raise ValueError('GPU runtime unavailable')
    # Inputs, outputs, temporary previous output and expected comparison arrays.
    requested=8*(6*size*size+8*size)
    try:
        with device_slot(device), torch.inference_mode():
            target=_admit(torch,device,memory_mib,requested)
            t=torch.arange(size,device=target,dtype=torch.float64)
            a=(t.remainder(7)+1).reshape(-1,1)*(t.remainder(5)-2).reshape(1,-1)
            b=(t.remainder(3)-1).reshape(-1,1)*(t.remainder(11)+1).reshape(1,-1)
            warm=a@b;torch.cuda.synchronize(device);del warm
            times=[]
            for _ in range(repeats):
                torch.cuda.synchronize(device);start=time.perf_counter()
                out=a@b;torch.cuda.synchronize(device)
                elapsed=time.perf_counter()-start
                if not math.isfinite(elapsed) or elapsed<=0: raise ValueError('invalid benchmark timer')
                times.append(elapsed)
                # Full exact check on host, excluded from timed interval.
                factor=sum((i%5-2)*(i%3-1) for i in range(size))
                host=out.cpu()
                x=torch.arange(size,dtype=torch.int64,device='cpu')
                expected=((x.remainder(7)+1).reshape(-1,1)*(x.remainder(11)+1).reshape(1,-1))*factor
                if not torch.equal(host,expected.to(dtype=torch.float64)):
                    raise ValueError('GPU benchmark numeric mismatch')
                del out,host,x,expected
            del a,b,t
        median=sorted(times)[len(times)//2] if len(times)%2 else sum(sorted(times)[len(times)//2-1:len(times)//2+1])/2
        return dict(size=size,repeats=repeats,device=device,backend='torch_gpu',precision='float64',
                    seconds=times,median_seconds=median,nominal_gflops=2*size**3/median/1e9,
                    estimated_tensor_bytes=requested,verification='all_cells_closed_form',
                    scope='synchronized_gemm_only_no_transfer',synthetic=True)
    except (RuntimeError,OSError) as exc:
        raise ValueError('GPU benchmark failed') from exc
