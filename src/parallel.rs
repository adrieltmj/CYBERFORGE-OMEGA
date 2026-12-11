//! Bounded parallel scientific workloads. No external commands or network access.
use crate::{dot_prevalidated, matrix::Matrix, summarize, ComputeError, Summary, MAX_SAMPLES};
use std::thread;

pub const MAX_WORKERS: usize = 8;
pub const MAX_BATCH: usize = 64;
pub const MAX_BATCH_SAMPLES: usize = 400_000;

fn workers(requested: usize, jobs: usize) -> Result<usize, ComputeError> {
    if !(1..=MAX_WORKERS).contains(&requested) {
        return Err(ComputeError::InvalidWorkers);
    }
    let available = thread::available_parallelism().map_or(1, |n| n.get());
    Ok(requested.min(available).min(jobs.max(1)))
}

/// Ordered descriptive statistics for independent sample sets.
/// Each set reports its own numeric error without stopping the others.
pub fn summarize_batch(
    sets: &[Vec<f64>],
    requested: usize,
) -> Result<Vec<Result<Summary, ComputeError>>, ComputeError> {
    let count = workers(requested, sets.len())?;
    if sets.len() > MAX_BATCH ||
        sets.iter().any(|s| s.len() > MAX_SAMPLES) ||
        sets.iter().try_fold(0usize, |sum, s| sum.checked_add(s.len()))
            .is_none_or(|n| n > MAX_BATCH_SAMPLES) {
        return Err(ComputeError::TooLarge);
    }
    if sets.is_empty() { return Ok(Vec::new()); }
    if count == 1 {
        return Ok(sets.iter().map(|s| summarize(s)).collect());
    }
    thread::scope(|scope| {
        let mut handles = Vec::new();
        for chunk in sets.chunks(sets.len().div_ceil(count)) {
            handles.push(scope.spawn(move || chunk.iter().map(|s| summarize(s)).collect::<Vec<_>>()));
        }
        let mut out = Vec::with_capacity(sets.len());
        for handle in handles {
            out.extend(handle.join().map_err(|_| ComputeError::WorkerFailed)?);
        }
        Ok(out)
    })
}

/// Conservative initial heuristic, not a measured performance crossover.
pub const MIN_PRODUCTS_PER_WORKER: usize = 32_768;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct ParallelPlan {
    pub requested_limit: usize,
    pub available_cpu_hint: usize,
    pub workers: usize,
    pub scalar_products: usize,
}

/// Plan a bounded local matrix workload without spawning threads.
/// An unavailable CPU hint is represented by one, not unlimited capacity.
pub fn plan_matrix(a: &Matrix, b: &Matrix, requested: usize) -> Result<ParallelPlan, ComputeError> {
    let available = thread::available_parallelism().map_or(1, |n| n.get());
    plan_with_hint(a, b, requested, available)
}

fn plan_with_hint(a: &Matrix, b: &Matrix, requested: usize, available: usize) -> Result<ParallelPlan, ComputeError> {
    if !(1..=MAX_WORKERS).contains(&requested) {
        return Err(ComputeError::InvalidWorkers);
    }
    let (rows, inner) = a.shape();
    let (other, cols) = b.shape();
    if inner != other {
        return Err(ComputeError::LengthMismatch);
    }
    let scalar_products = rows * inner * cols;
    let available_cpu_hint = available.max(1);
    let workload_limit = (scalar_products / MIN_PRODUCTS_PER_WORKER).max(1);
    Ok(ParallelPlan {
        requested_limit: requested,
        available_cpu_hint,
        workers: requested.min(available_cpu_hint).min(rows).min(workload_limit),
        scalar_products,
    })
}

/// Exactly count nonempty contiguous row blocks, with at most one row of imbalance.
fn row_blocks(rows: usize, count: usize) -> impl Iterator<Item = (usize, usize)> {
    (0..count).map(move |index| {
        let base = rows / count;
        let extra = rows % count;
        let start = index * base + index.min(extra);
        let length = base + usize::from(index < extra);
        (start, start + length)
    })
}

/// Opt-in adaptive scientific multiplication, returning the selected plan.
/// No automatic changes to the legacy explicit worker interface.
pub fn multiply_adaptive(a: &Matrix, b: &Matrix, requested: usize) -> Result<(Matrix, ParallelPlan), ComputeError> {
    let plan = plan_matrix(a, b, requested)?;
    let result = multiply_count(a, b, plan.workers)?;
    Ok((result, plan))
}

/// Parallel row blocks, preserving the compensated dot-product order.
pub fn multiply(a: &Matrix, b: &Matrix, requested: usize) -> Result<Matrix, ComputeError> {
    let count = workers(requested, a.shape().0)?;
    multiply_count(a, b, count)
}

fn multiply_count(a: &Matrix, b: &Matrix, count: usize) -> Result<Matrix, ComputeError> {
    let (rows, inner) = a.shape();
    let (other, cols) = b.shape();
    if inner != other { return Err(ComputeError::LengthMismatch); }
    if count == 1 { return a.multiply(b); }
    let bt = b.transpose();
    let columns = bt.values();
    // Allocate the final output once. Scoped workers receive disjoint mutable slices.
    // No per-worker output buffers or final concatenation are required.
    let mut data = vec![0.0; rows * cols];
    thread::scope(|scope| {
        let mut handles = Vec::with_capacity(count);
        let mut remaining = data.as_mut_slice();
        for (start, end) in row_blocks(rows, count) {
            let chunk = &a.values()[start * inner..end * inner];
            let (output, tail) = remaining.split_at_mut((end - start) * cols);
            remaining = tail;
            handles.push(scope.spawn(move || {
                for (row, out_row) in chunk.chunks_exact(inner).zip(output.chunks_exact_mut(cols)) {
                    for (slot, col) in out_row.iter_mut().zip(columns.chunks_exact(inner)) {
                        *slot = dot_prevalidated(row, col)?;
                    }
                }
                Ok::<_, ComputeError>(())
            }));
        }
        // Join every worker, even after an error, before exposing any result.
        let mut failure = None;
        for handle in handles {
            let result = handle.join().map_err(|_| ComputeError::WorkerFailed).and_then(|result| result);
            if let Err(error) = result {
                if failure.is_none() {
                    failure = Some(error);
                }
            }
        }
        failure.map_or(Ok(()), Err)
    })?;
    Matrix::new(rows,cols,data)
}

#[cfg(test)]
mod adaptive_tests {
    use super::*;

    #[test]
    fn workload_and_cpu_caps() {
        let small = Matrix::identity(8).unwrap();
        let medium = Matrix::identity(64).unwrap();
        let large = Matrix::identity(128).unwrap();
        assert_eq!(plan_with_hint(&small, &small, 8, 8).unwrap().workers, 1);
        assert_eq!(plan_with_hint(&medium, &medium, 8, 8).unwrap().workers, 8);
        assert_eq!(plan_with_hint(&large, &large, 8, 2).unwrap().workers, 2);
        assert_eq!(plan_with_hint(&large, &large, 3, 64).unwrap().workers, 3);
        assert_eq!(plan_with_hint(&large, &large, 8, 0).unwrap().workers, 1);
        assert_eq!(plan_with_hint(&large, &large, 8, 8).unwrap().scalar_products, 2_097_152);
    }

    #[test]
    fn balanced_blocks_cover_every_row_exactly_once() {
        for rows in 1..=128 {
            for count in 1..=rows.min(MAX_WORKERS) {
                let blocks: Vec<_> = row_blocks(rows, count).collect();
                assert_eq!(blocks.len(), count);
                assert_eq!(blocks[0].0, 0);
                assert_eq!(blocks[count - 1].1, rows);
                assert!(blocks.windows(2).all(|pair| pair[0].1 == pair[1].0));
                let lengths: Vec<_> = blocks.iter().map(|(start, end)| end - start).collect();
                assert!(lengths.iter().all(|&n| n > 0));
                assert!(lengths.iter().max().unwrap() - lengths.iter().min().unwrap() <= 1);
            }
        }
    }

    #[test]
    fn rejects_incompatible_and_invalid_worker_requests() {
        let a = Matrix::identity(8).unwrap();
        let b = Matrix::identity(9).unwrap();
        assert_eq!(plan_matrix(&a, &b, 2), Err(ComputeError::LengthMismatch));
        assert_eq!(plan_matrix(&a, &a, 0), Err(ComputeError::InvalidWorkers));
        assert_eq!(multiply_adaptive(&a, &a, 9), Err(ComputeError::InvalidWorkers));
    }

    #[test]
    fn adaptive_matches_independent_integer_reference() {
        let a = Matrix::new(67, 65, vec![2.0; 67 * 65]).unwrap();
        let b = Matrix::new(65, 63, vec![3.0; 65 * 63]).unwrap();
        let (result, plan) = multiply_adaptive(&a, &b, 8).unwrap();
        assert_eq!(result.shape(), (67, 63));
        assert!(result.values().iter().all(|&v| v == 390.0));
        assert!(plan.workers >= 1 && plan.workers <= 8);
        assert_eq!(result, a.multiply(&b).unwrap());
    }

    #[test]
    fn direct_output_disjoint_blocks_and_order() {
        let a = Matrix::new(11, 3, (1..=33).map(|i| i as f64).collect()).unwrap();
        let b = Matrix::new(3, 2, vec![1., 0., 0., 1., 1., 1.]).unwrap();
        let expected: Vec<f64> = (0..11).flat_map(|row| {
            let start = (row * 3 + 1) as f64;
            [2.0 * start + 2.0, 2.0 * start + 3.0]
        }).collect();
        for count in 1..=8 {
            assert_eq!(multiply_count(&a, &b, count).unwrap().values(), expected.as_slice());
        }
    }

    #[test]
    fn explicit_balanced_path_preserves_cancellation_and_errors() {
        let a = Matrix::new(5, 3, [1e16, 1.0, -1e16].repeat(5)).unwrap();
        let b = Matrix::new(3, 1, vec![1.0; 3]).unwrap();
        assert_eq!(multiply_count(&a, &b, 3).unwrap().values(), &[1.0; 5]);
        let a = Matrix::new(5, 1, vec![f64::MAX; 5]).unwrap();
        let b = Matrix::new(1, 1, vec![2.0]).unwrap();
        assert_eq!(multiply_count(&a, &b, 3), Err(ComputeError::NonFinite));
    }
}
