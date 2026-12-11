"""Explicit bounded dense training on Python CPU or optional PyTorch CPU/CUDA."""
import math
import random
from omega_hpc_tensor import _torch, _cuda_available, _check_tensor
from omega_gpu_check import _cuda_snapshot
from omega_ai_contract import _split, _fingerprint
from omega_dense_control import dense_train_controlled, _integer, _number, _evaluate
from prometheus_deep import DenseNetwork
from omega_knowledge import export_model, restore_model

MAX_WORK = 150_000
MAX_PAYLOAD = 1_048_576


def dense_train_backend(widths, train_rows, train_labels,
                        validation_rows, validation_labels, test_rows, test_labels,
                        backend='python_cpu', epochs=20, rate=.03, batch_size=4,
                        seed=42, l2=.001, clip_norm=1.0, patience=8,
                        min_delta=1e-5, payload_limit=MAX_PAYLOAD):
    """Train bounded numeric dense network, explicitly select device.

    Tensor payload estimate is an admission policy, not a peak memory bound.
    PyTorch is optional; explicit requests never silently fall back.
    """
    if backend not in ('python_cpu','torch-cpu','cuda'):
        raise ValueError('unknown training backend')
    payload_limit = _integer(payload_limit,1,MAX_PAYLOAD)
    if not isinstance(widths,list) or not 3<=len(widths)<=5:
        raise ValueError('expected at least one hidden layer')
    model = DenseNetwork(widths,seed=seed)
    epochs = _integer(epochs,1,100)
    batch_size = _integer(batch_size,1,64)
    patience = _integer(patience,1,100)
    rate = _number(rate,1e-6,1)
    l2 = _number(l2,0,1)
    clip_norm = _number(clip_norm,1e-6,100)
    min_delta = _number(min_delta,0,1)
    a,y = _split(train_rows,train_labels,'classification',widths[0])
    v,z = _split(validation_rows,validation_labels,'classification',widths[0])
    b,t = _split(test_rows,test_labels,'classification',widths[0])
    for rows,labels in ((a,y),(v,z),(b,t)):
        for row,label in zip(rows,labels):
            model._row(row)
            if label >= widths[-1]:
                raise ValueError('invalid model class')
    if set(y) != set(range(widths[-1])):
        raise ValueError('training must cover every output class')
    if set(a)&set(v) or set(a)&set(b) or set(v)&set(b):
        raise ValueError('overlapping feature rows between splits')
    size = len(model.parameters)
    work = size*((epochs+2)*len(a)+(epochs+1)*len(v)+len(b))
    if work > MAX_WORK:
        raise ValueError('experiment budget exceeded')
    # Account for datasets, parameter/optimizer/gradient buffers and
    # representative batch intermediates. Allocator/workspace overhead excluded.
    payload = 8*(sum(map(len,(a,v,b)))*(widths[0]+1)
                 + 12*size + 8*max(batch_size,len(v))*sum(widths))
    if payload > payload_limit:
        raise ValueError('training payload budget exceeded')
    if backend == 'python_cpu':
        result = dense_train_controlled(widths,train_rows,train_labels,
                    validation_rows,validation_labels,test_rows,test_labels,
                    epochs=epochs,rate=rate,batch_size=batch_size,seed=seed,l2=l2,
                    clip_norm=clip_norm,patience=patience,min_delta=min_delta)
        return dict(result,requested_backend=backend,device='cpu',dtype='float64',
                    estimated_payload_bytes=payload,payload_limit_bytes=payload_limit,
                    device_snapshot=None,peak_memory_certified=False)
    torch = _torch()
    if torch is None or (backend == 'cuda' and not _cuda_available(torch)):
        raise ValueError('requested training backend unavailable')
    snapshot = None
    try:
        if backend == 'cuda':
            snapshot = _cuda_snapshot(torch)
            if snapshot['free_device_bytes'] < payload:
                raise ValueError('insufficient available device memory')
        device = (torch.device('cuda',snapshot['device_index'])
                  if snapshot else torch.device('cpu'))
        dtype = torch.float64
        p = torch.tensor(model.parameters,device=device,dtype=dtype,requires_grad=True)
        _check_tensor(p,device,dtype,(size,))
        def dataset(rows,labels):
            x = torch.tensor(rows,device=device,dtype=dtype)
            target = torch.tensor(labels,device=device,dtype=torch.long)
            _check_tensor(x,device,dtype,(len(rows),widths[0]))
            _check_tensor(target,device,torch.long,(len(rows),))
            return x,target
        xa,ya = dataset(a,y)
        xv,yv = dataset(v,z)
        mask = []
        for n,m in zip(widths,widths[1:]):
            mask.extend([1.0]*(n*m)+[0.0]*m)
        mask = torch.tensor(mask,device=device,dtype=dtype)
        def forward(x):
            offset = 0
            for i,(n,m) in enumerate(zip(widths,widths[1:])):
                w = p[offset:offset+n*m].reshape(n,m)
                offset += n*m
                bias = p[offset:offset+m]
                offset += m
                x = x@w+bias
                if i < len(widths)-2:
                    x = torch.tanh(x)
            _check_tensor(x,device,dtype,(x.shape[0],widths[-1]))
            return x
        def ce(x,target):
            return torch.nn.functional.cross_entropy(forward(x),target)
        def validation_loss():
            with torch.no_grad():
                loss = float(ce(xv,yv).item())
            if not math.isfinite(loss):
                raise ValueError('nonfinite validation loss')
            return loss
        initial = _evaluate(model,a,y)
        best = anchor = validation_loss()
        best_state = p.detach().clone()
        best_epoch = stale = steps = clipped = 0
        max_norm = 0.0
        history = [{'epoch':0,'validation_cross_entropy':best}]
        optimizer = torch.optim.Adam([p],lr=rate,foreach=False)
        rng = random.Random(seed)
        order = list(range(len(a)))
        reason = 'epoch_limit'
        for epoch in range(1,epochs+1):
            rng.shuffle(order)
            for start in range(0,len(order),batch_size):
                indices = torch.tensor(order[start:start+batch_size],device=device,dtype=torch.long)
                optimizer.zero_grad(set_to_none=True)
                loss = ce(xa[indices],ya[indices]) + .5*l2*(p.square()*mask).sum()
                loss.backward()
                norm = float(torch.nn.utils.clip_grad_norm_([p],clip_norm,error_if_nonfinite=True).item())
                if not math.isfinite(norm):
                    raise ValueError('nonfinite gradient')
                max_norm = max(max_norm,norm)
                clipped += int(norm>clip_norm)
                optimizer.step()
                steps += 1
            loss = validation_loss()
            history.append({'epoch':epoch,'validation_cross_entropy':loss})
            if loss < best:
                best,best_epoch,best_state = loss,epoch,p.detach().clone()
            if loss < anchor and anchor-loss >= min_delta:
                anchor,stale = loss,0
            else:
                stale += 1
            if stale >= patience:
                reason = 'validation_patience'
                break
        _check_tensor(best_state,device,dtype,(size,))
        if snapshot and torch.cuda.current_device() != snapshot['device_index']:
            raise ValueError('CUDA device changed during training')
        model.parameters = best_state.cpu().tolist()
        state = export_model(model)
        selected = restore_model(state)
        return {'method':'torch_dense_adam_validation_selected','architecture':widths[:],
                'parameter_count':size,'seed':seed,'epochs_requested':epochs,
                'epochs_completed':epoch,'best_epoch':best_epoch,'reason':reason,
                'training_before':initial,'training_after':_evaluate(selected,a,y),
                'validation':_evaluate(selected,v,z),'test':_evaluate(selected,b,t),
                'validation_history':history,'optimizer_steps':steps,
                'clipped_steps':clipped,'max_preclip_gradient_norm':max_norm,
                'train_sha256':_fingerprint(a,y,'classification'),
                'validation_sha256':_fingerprint(v,z,'classification'),
                'test_sha256':_fingerprint(b,t,'classification'),
                'model':state,'backend':backend,'requested_backend':backend,
                'device':str(device),'dtype':'float64','device_snapshot':snapshot,
                'evaluation_backend':'python_cpu','independence_verified':False,
                'l2':l2,'clip_norm':clip_norm,'patience':patience,'min_delta':min_delta,
                'estimated_payload_bytes':payload,'payload_limit_bytes':payload_limit,
                'peak_memory_certified':False,'work_budget_units':work}
    except (RuntimeError, TypeError, ArithmeticError, OSError) as exc:
        raise ValueError('requested training backend failed') from exc
