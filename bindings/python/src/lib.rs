//! Optional native Python bindings for the bounded numerical kernel.
use cyberforge_omega::{
    dot as core_dot, linear, matrix::{Matrix, MAX_DIMENSION},
    signal, summarize as core_summary, trapezoid as core_integral, ComputeError, MAX_SAMPLES,
};
use pyo3::{exceptions::PyValueError, prelude::*, types::{PyDict, PyList}};

fn invalid(error: ComputeError) -> PyErr {
    PyValueError::new_err(error.to_string())
}

fn samples(values: &Bound<'_, PyList>, limit: usize) -> PyResult<Vec<f64>> {
    if values.len() > limit {
        return Err(invalid(ComputeError::TooLarge));
    }
    values.iter().map(|value| value.extract::<f64>()).collect()
}

fn matrix(rows: &Bound<'_, PyList>) -> PyResult<Matrix> {
    let n = rows.len();
    if n == 0 || n > MAX_DIMENSION {
        return Err(PyValueError::new_err("invalid matrix row count"));
    }
    let mut width = None;
    let mut data = Vec::new();
    for row in rows.iter() {
        let row = row.downcast::<PyList>()?;
        let values = samples(row, MAX_DIMENSION)?;
        if values.is_empty() || width.is_some_and(|w| w != values.len()) {
            return Err(PyValueError::new_err("empty or ragged matrix"));
        }
        width = Some(values.len());
        data.extend(values);
    }
    Matrix::new(n, width.unwrap_or(0), data).map_err(invalid)
}

#[pyfunction]
fn summarize<'py>(py: Python<'py>, values: &Bound<'py, PyList>) -> PyResult<Bound<'py, PyDict>> {
    let s = core_summary(&samples(values, MAX_SAMPLES)?).map_err(invalid)?;
    let out = PyDict::new(py);
    out.set_item("count", s.count)?;
    out.set_item("mean", s.mean)?;
    out.set_item("variance", s.variance)?;
    out.set_item("min", s.min)?;
    out.set_item("max", s.max)?;
    Ok(out)
}

#[pyfunction]
fn dot(left: &Bound<'_, PyList>, right: &Bound<'_, PyList>) -> PyResult<f64> {
    core_dot(&samples(left, MAX_SAMPLES)?, &samples(right, MAX_SAMPLES)?).map_err(invalid)
}

#[pyfunction]
fn trapezoid(values: &Bound<'_, PyList>, step: f64) -> PyResult<f64> {
    core_integral(&samples(values, MAX_SAMPLES)?, step).map_err(invalid)
}

#[pyfunction]
fn matmul(left: &Bound<'_, PyList>, right: &Bound<'_, PyList>) -> PyResult<Vec<Vec<f64>>> {
    let output = matrix(left)?.multiply(&matrix(right)?).map_err(invalid)?;
    Ok(output.values().chunks_exact(output.shape().1).map(|r| r.to_vec()).collect())
}

#[pyfunction]
fn matmul_lanes(left: &Bound<'_, PyList>, right: &Bound<'_, PyList>) -> PyResult<Vec<Vec<f64>>> {
    let output = matrix(left)?.multiply_lanes(&matrix(right)?).map_err(invalid)?;
    Ok(output.values().chunks_exact(output.shape().1).map(|r| r.to_vec()).collect())
}

#[pyfunction]
fn matmul_compact(left: &Bound<'_, PyList>, right: &Bound<'_, PyList>) -> PyResult<Vec<Vec<f64>>> {
    let output = matrix(left)?.multiply_compact(&matrix(right)?).map_err(invalid)?;
    Ok(output.values().chunks_exact(output.shape().1).map(|r| r.to_vec()).collect())
}

#[pyfunction]
fn solve(a: &Bound<'_, PyList>, b: &Bound<'_, PyList>) -> PyResult<Vec<f64>> {
    linear::solve(&matrix(a)?, &samples(b, MAX_DIMENSION)?).map_err(invalid)
}

#[pyfunction]
fn fft_real(values: &Bound<'_, PyList>) -> PyResult<Vec<(f64, f64)>> {
    Ok(signal::fft_real(&samples(values, signal::MAX_FFT)?).map_err(invalid)?
        .into_iter().map(|z| (z.re, z.im)).collect())
}

#[pymodule]
fn omega_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add_function(wrap_pyfunction!(summarize, m)?)?;
    m.add_function(wrap_pyfunction!(dot, m)?)?;
    m.add_function(wrap_pyfunction!(trapezoid, m)?)?;
    m.add_function(wrap_pyfunction!(matmul, m)?)?;
    m.add_function(wrap_pyfunction!(matmul_lanes, m)?)?;
    m.add_function(wrap_pyfunction!(matmul_compact, m)?)?;
    m.add_function(wrap_pyfunction!(solve, m)?)?;
    m.add_function(wrap_pyfunction!(fft_real, m)?)?;
    Ok(())
}
