"""Bounded prepared dense inference with explicit backends and optional timing."""
import math
import statistics
import time
from omega_knowledge import restore_model
from omega_model_compress import restore_quantized_model
from omega_hpc_tensor import _torch, _cuda_available, _check_tensor
from omega_gpu_check import _cuda_snapshot
from omega_dense_control import _integer

MAX_ROWS = 64
MAX_PAYLOAD = 1_048_576


def _prepare_python(model):
    layers = []
    offset = 0
    for n,m in zip(model.widths,model.widths[1:]):
        weights = tuple(tuple(model.parameters[offset+i*m+j] for i in range(n))
                        for j in range(m))
        offset += n*m
        bias = tuple(model.parameters[offset:offset+m])
        offset += m
        layers.append((weights,bias))
    def predict(rows):
        output = []
        for row in rows:
            x = row
            for i,(weights,bias) in enumerate(layers):
                x = [math.fsum(a*b for a,b in zip(x,w))+b0
                     for w,b0 in zip(weights,bias)]
                if i != len(layers)-1:
                    x = [math.tanh(v) for v in x]
            top = max(x)
            e = [math.exp(v-top) for v in x]
            total = math.fsum(e)
            output.append([v/total for v in e])
        return output
    return predict


def _prepare_torch(model, backend, payload):
    torch = _torch()
    if torch is None or (backend=='cuda' and not _cuda_available(torch)):
        raise ValueError('requested inference backend unavailable')
    snapshot = _cuda_snapshot(torch) if backend=='cuda' else None
    if snapshot and snapshot['free_device_bytes'] < payload:
        raise ValueError('insufficient available device memory')
    device = torch.device('cuda',snapshot['device_index']) if snapshot else torch.device('cpu')
    dtype = torch.float64
    layers = []
    offset = 0
    for n,m in zip(model.widths,model.widths[1:]):
        w = torch.tensor(model.parameters[offset:offset+n*m],device=device,dtype=dtype).reshape(n,m)
        offset += n*m
        b = torch.tensor(model.parameters[offset:offset+m],device=device,dtype=dtype)
        offset += m
        _check_tensor(w,device,dtype,(n,m))
        _check_tensor(b,device,dtype,(m,))
        layers.append((w,b))
    def predict(rows):
        with torch.no_grad():
            x = torch.tensor(rows,device=device,dtype=dtype)
            _check_tensor(x,device,dtype,(len(rows),model.widths[0]))
            for i,(w,b) in enumerate(layers):
                x = x@w+b
                if i != len(layers)-1:
                    x = torch.tanh(x)
            x = torch.softmax(x,dim=1)
            _check_tensor(x,device,dtype,(len(rows),model.widths[-1]))
            values = x.cpu().tolist()
        if snapshot and torch.cuda.current_device()!=snapshot['device_index']:
            raise ValueError('CUDA device changed during inference')
        return values
    return predict,str(device),snapshot


def _validate_output(values, count, classes):
    if (not isinstance(values,list) or len(values)!=count
            or any(not isinstance(r,list) or len(r)!=classes
                   or any(type(p) not in (int,float) or not 0<=p<=1 for p in r)
                   or abs(math.fsum(r)-1)>1e-10 for r in values)):
        raise ValueError('invalid inference probabilities')


def dense_inference(model, rows, backend='python_cpu', batch_size=16,
                    repeats=1, measure=False, payload_limit=MAX_PAYLOAD):
    """Prepare once, infer in batches and compare to the existing CPU model.

    INT8 artifacts are verified then reconstructed to Float64. Timing is
    opt-in and includes input conversion, computation and output transfer.
    No persistent cache, device fallback or native integer kernel.
    """
    if backend not in ('python_cpu','torch-cpu','cuda') or type(measure) is not bool:
        raise ValueError('invalid inference settings')
    batch_size = _integer(batch_size,1,MAX_ROWS)
    repeats = _integer(repeats,1,5)
    payload_limit = _integer(payload_limit,1,MAX_PAYLOAD)
    if not isinstance(rows,list) or not 1<=len(rows)<=MAX_ROWS:
        raise ValueError('invalid inference row count')
    start = time.perf_counter_ns() if measure else None
    quantized = isinstance(model,dict) and model.get('format')=='dense_symmetric_int8'
    restored = restore_quantized_model(model) if quantized else restore_model(model)
    data = [list(restored._row(row)) for row in rows]
    payload = 8*(len(restored.parameters)+4*min(batch_size,len(data))*sum(restored.widths))
    if payload>payload_limit:
        raise ValueError('inference payload budget exceeded')
    try:
        if backend=='python_cpu':
            predict,device,snapshot = _prepare_python(restored),'cpu',None
        else:
            predict,device,snapshot = _prepare_torch(restored,backend,payload)
        preparation_ms = (time.perf_counter_ns()-start)/1e6 if measure else None
        def run():
            out = []
            for i in range(0,len(data),batch_size):
                batch = data[i:i+batch_size]
                values = predict(batch)
                _validate_output(values,len(batch),restored.widths[-1])
                out.extend(values)
            return out
        reference = [restored.predict(row) for row in data]
        _validate_output(reference,len(data),restored.widths[-1])
        warm = run()
        errors = []
        samples = []
        values = warm
        for _ in range(repeats):
            begin = time.perf_counter_ns() if measure else None
            values = run()
            if measure:
                samples.append((time.perf_counter_ns()-begin)/1e6)
            errors.append(max(abs(p-q) for a,b in zip(values,reference) for p,q in zip(a,b)))
        errors.append(max(abs(p-q) for a,b in zip(warm,reference) for p,q in zip(a,b)))
        maximum = max(errors)
        if maximum>1e-9:
            raise ValueError('inference reference mismatch')
        median = statistics.median(samples) if measure else None
        return {'method':'prepared_dense_batch_float64','model_sha256':model['sha256'],
                'model_format':'dense_symmetric_int8' if quantized else 'dense_float64',
                'backend':backend,'device':device,'dtype':'float64','device_snapshot':snapshot,
                'predictions':[max(range(len(p)),key=p.__getitem__) for p in values],
                'probabilities':values,'count':len(data),'batch_size':batch_size,
                'batch_count':(len(data)+batch_size-1)//batch_size,
                'parameter_count':len(restored.parameters),'max_reference_error':maximum,
                'reference_tolerance':1e-9,'reference_scope':'same_reconstructed_model',
                'preparation_ms':preparation_ms,'median_inference_ms':median,
                'throughput_rows_per_second':1000*len(data)/median if median else None,
                'timing_measured':measure,'repeats':repeats,'warmup_runs':1,
                'estimated_payload_bytes':payload,'payload_limit_bytes':payload_limit,
                'peak_memory_certified':False,'integer_inference':False,
                'persistent_cache':False}
    except (RuntimeError,TypeError,ArithmeticError,OSError) as exc:
        raise ValueError('requested inference backend failed') from exc
