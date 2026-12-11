"""Transparent size estimates; never allocates model tensors or rents hardware."""
def estimate_scale(parameters,weight_bits,available_bytes,training_bytes_per_parameter=16):
    if type(parameters) is not int or not 1<=parameters<=10**12:
        raise ValueError('invalid parameter count')
    if type(weight_bits) is not int or weight_bits not in (4,8,16,32):
        raise ValueError('invalid weight precision')
    if type(available_bytes) is not int or not 0<=available_bytes<=10**16:
        raise ValueError('invalid available memory')
    if type(training_bytes_per_parameter) is not int or not 8<=training_bytes_per_parameter<=32:
        raise ValueError('invalid training estimate')
    weights=(parameters*weight_bits+7)//8
    training=parameters*training_bytes_per_parameter
    return dict(parameters=parameters,weight_bits=weight_bits,weights_only_bytes=weights,
                illustrative_full_training_bytes=training,
                training_bytes_per_parameter=training_bytes_per_parameter,
                available_bytes=available_bytes,
                weights_fit_by_size_only=weights<=available_bytes,
                training_estimate_fits_by_size_only=training<=available_bytes,
                inference_runtime_certified=False,training_runtime_certified=False,
                excludes=['activations','temporary tensors','KV cache','quantization metadata','allocator overhead'],
                recommendation='remote_or_sharded_training' if training>available_bytes else 'benchmark_required',
                executed=False)
