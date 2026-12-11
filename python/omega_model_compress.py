"""Bounded post-training dense compression; no integer inference speed claim."""
import base64
import binascii
import copy
import math
import struct
from omega_knowledge import restore_model, export_model, _digest
from prometheus_deep import DenseNetwork
from omega_ai_contract import _split, _fingerprint
from omega_dense_control import _number, _evaluate


def _segments(widths):
    """Weight and bias segments in the existing flattened dense layout."""
    offset = 0
    for n,m in zip(widths,widths[1:]):
        end = offset+n*m
        yield offset,end,True
        yield end,end+m,False
        offset = end+m


def _pack(model):
    scales, codes = [], []
    for start,end,_ in _segments(model.widths):
        values = model.parameters[start:end]
        maximum = max(map(abs,values))
        # Smallest positive binary64 prevents division by zero for subnormals.
        scale = max(maximum/127,math.ulp(0.0)) if maximum else 1.0
        scales.append(scale)
        codes.extend(max(-127,min(127,round(v/scale))) for v in values)
    raw = struct.pack(f'{len(codes)}b',*codes)
    body = {'schema':1,'format':'dense_symmetric_int8',
            'architecture':list(model.widths),'scales':scales,
            'codes_b64':base64.b64encode(raw).decode('ascii')}
    return dict(body,sha256=_digest(body))


def restore_quantized_model(state):
    """Validate bounded JSON artifact; decode signed bytes and restore Float64."""
    if (not isinstance(state,dict)
            or set(state) != {'schema','format','architecture','scales','codes_b64','sha256'}
            or type(state['schema']) is not int or state['schema'] != 1
            or state['format'] != 'dense_symmetric_int8'
            or not isinstance(state['architecture'],list)):
        raise ValueError('invalid quantized schema')
    model = DenseNetwork(state['architecture'])
    size = len(model.parameters)
    segments = list(_segments(model.widths))
    scales = state['scales']
    if (not isinstance(scales,list) or len(scales)!=len(segments)
            or any(type(s) not in (int,float) or not 0<s<=1e6 for s in scales)):
        raise ValueError('invalid quantized scales')
    encoded = state['codes_b64']
    if not isinstance(encoded,str) or len(encoded)!=4*((size+2)//3):
        raise ValueError('invalid quantized payload length')
    try:
        raw = base64.b64decode(encoded,validate=True)
    except (ValueError,binascii.Error) as exc:
        raise ValueError('invalid quantized encoding') from exc
    if len(raw)!=size or base64.b64encode(raw).decode('ascii')!=encoded:
        raise ValueError('invalid quantized payload')
    if _digest({k:v for k,v in state.items() if k!='sha256'})!=state['sha256']:
        raise ValueError('quantized checksum mismatch')
    codes = struct.unpack(f'{size}b',raw)
    if -128 in codes:
        raise ValueError('invalid symmetric int8 code')
    model.parameters = [codes[i]*scale for (start,end,_),scale in zip(segments,scales)
                        for i in range(start,end)]
    return restore_model(export_model(model))


def dense_compression_evaluate(model, validation_rows, validation_labels,
                               prune_fraction=0.0, max_accuracy_drop=0.0,
                               max_loss_increase=.02, max_probability_error=.05):
    """Evaluate a pruned/quantized candidate on user-supplied validation data.

    Prune the smallest nonzero weights globally; biases are not pruned.
    Quantize weights and biases per segment with symmetric signed INT8.
    Reconstruct to Float64 for inference. No automatic model promotion.
    """
    parent = restore_model(model)
    fraction = _number(prune_fraction,0,.9)
    acc_limit = _number(max_accuracy_drop,0,1)
    loss_limit = _number(max_loss_increase,0,10)
    probability_limit = _number(max_probability_error,0,1)
    rows,labels = _split(validation_rows,validation_labels,'classification',parent.widths[0])
    for row,label in zip(rows,labels):
        parent._row(row)
        if label >= parent.widths[-1]:
            raise ValueError('invalid model class')
    if set(labels)!=set(range(parent.widths[-1])):
        raise ValueError('validation must cover every output class')
    candidate = restore_model(model)
    weight_indices = [i for start,end,is_weight in _segments(candidate.widths)
                      if is_weight for i in range(start,end)]
    nonzero = sorted((i for i in weight_indices if candidate.parameters[i]!=0),
                     key=lambda i:(abs(candidate.parameters[i]),i))
    count = math.floor(len(nonzero)*fraction)
    for i in nonzero[:count]:
        candidate.parameters[i] = 0.0
    compressed = _pack(candidate)
    reconstructed = restore_quantized_model(compressed)
    before,after = _evaluate(parent,rows,labels),_evaluate(reconstructed,rows,labels)
    accuracy_drop = before['accuracy']-after['accuracy']
    loss_increase = after['cross_entropy']-before['cross_entropy']
    probability_error = max(abs(x-y) for row in rows
                            for x,y in zip(parent.predict(row),reconstructed.predict(row)))
    failures = []
    if accuracy_drop > acc_limit:
        failures.append('accuracy_regression')
    if loss_increase > loss_limit:
        failures.append('loss_regression')
    if probability_error > probability_limit:
        failures.append('probability_error')
    accepted = not failures
    size = len(parent.parameters)
    # Raw numeric payload only; excludes JSON, architecture, hashes and Base64.
    raw_before = 8*size
    raw_after = size+8*len(compressed['scales'])
    selected = export_model(reconstructed) if accepted else copy.deepcopy(model)
    return {'method':'magnitude_pruning_symmetric_int8',
            'accepted':accepted,'decision':'recommend_candidate' if accepted else 'retain_parent',
            'gate_failures':failures,'parent_sha256':model['sha256'],
            'selected_sha256':selected['sha256'],'model':selected,
            'quantized_candidate':compressed,'candidate_sha256':compressed['sha256'],
            'parameter_count':size,'weight_count':len(weight_indices),
            'pruned_nonzero_weights':count,'prune_fraction':fraction,
            'zero_weights_before':len(weight_indices)-len(nonzero),
            'zero_weights_after':sum(reconstructed.parameters[i]==0 for i in weight_indices),
            'raw_float64_bytes':raw_before,'raw_quantized_bytes':raw_after,
            'raw_payload_ratio':raw_before/raw_after,
            'base64_code_bytes':len(compressed['codes_b64']),
            'before':before,'candidate':after,'accuracy_drop':accuracy_drop,
            'loss_increase':loss_increase,'max_probability_error':probability_error,
            'max_parameter_error':max(abs(x-y) for x,y in zip(parent.parameters,reconstructed.parameters)),
            'thresholds':{'max_accuracy_drop':acc_limit,'max_loss_increase':loss_limit,
                          'max_probability_error':probability_limit},
            'validation_sha256':_fingerprint(rows,labels,'classification'),
            'validation_count':len(rows),'inference_backend':'python_cpu_float64',
            'integer_inference':False,'speedup_measured':False,
            'peak_memory_certified':False,'independent_final_test_performed':False,
            'registry_modified':False}
