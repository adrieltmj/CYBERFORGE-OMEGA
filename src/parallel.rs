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

/// Parallel row blocks, preserving the compensated dot-product order.
pub fn multiply(a: &Matrix, b: &Matrix, requested: usize) -> Result<Matrix, ComputeError> {
    let (rows, inner) = a.shape();
    let (other, cols) = b.shape();
    let count = workers(requested, rows)?;
    if inner != other { return Err(ComputeError::LengthMismatch); }
    if count == 1 { return a.multiply(b); }
    let bt = b.transpose();
    let columns = bt.values();
    let data = thread::scope(|scope| {
        let mut handles = Vec::new();
        for chunk in a.values().chunks(rows.div_ceil(count) * inner) {
            handles.push(scope.spawn(move || {
                let mut output = Vec::with_capacity(chunk.len()/inner*cols);
                for row in chunk.chunks_exact(inner) {
                    for col in columns.chunks_exact(inner) {
                        output.push(dot_prevalidated(row,col)?);
                    }
                }
                Ok::<_, ComputeError>(output)
            }));
        }
        let mut output = Vec::with_capacity(rows*cols);
        for handle in handles {
            output.extend(handle.join().map_err(|_| ComputeError::WorkerFailed)??);
        }
        Ok::<_, ComputeError>(output)
    })?;
    Matrix::new(rows,cols,data)
}
