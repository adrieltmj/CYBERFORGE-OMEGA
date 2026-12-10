"""Training-only feature standardization for bounded scientific ridge regression."""
import statistics
from omega_ridge import _dataset, ridge_evaluate


def scaled_ridge_evaluate(train_rows, train_targets, test_rows, test_targets, alpha=1):
    """Fit population mean/std on training rows only; ignore constant features."""
    a, y = _dataset(train_rows, train_targets, 112)
    if len(a) < 2:
        raise ValueError('at least two training observations required')
    b, z = _dataset(test_rows, test_targets, 128, len(a[0]))
    columns = list(zip(*a))
    means = [statistics.mean(c) for c in columns]
    scales = [statistics.pstdev(c) for c in columns]
    def transform(rows):
        return [[(x-m)/s if s else 0.0 for x,m,s in zip(row,means,scales)] for row in rows]
    result = ridge_evaluate(transform(a), y, transform(b), z, alpha)
    result.update(method='standardized-ridge-householder-qr',
                  feature_means=means, feature_scales=scales,
                  constant_features=[i for i,s in enumerate(scales) if not s],
                  weight_space='standardized')
    return result
