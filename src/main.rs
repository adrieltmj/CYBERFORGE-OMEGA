#![forbid(unsafe_code)]
use cyberforge_omega::{matrix::{Matrix, MAX_DIMENSION}, summarize, MAX_SAMPLES};
use std::process::ExitCode;

fn run() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    match args.next().as_deref() {
        Some("stats") => {
            let mut data = Vec::new();
            for arg in args {
                if data.len() == MAX_SAMPLES {
                    return Err("sample limit exceeded".into());
                }
                data.push(arg.parse::<f64>().map_err(|_| "invalid number")?);
            }
            let s = summarize(&data).map_err(|e| e.to_string())?;
            println!(
                "{{\"count\":{},\"mean\":{},\"variance\":{},\"min\":{},\"max\":{}}}",
                s.count, s.mean, s.variance, s.min, s.max
            );
            Ok(())
        }
        Some("matmul") => {
            let mut dim = || -> Result<usize, String> {
                let n = args.next().ok_or("missing dimension")?
                    .parse::<usize>().map_err(|_| "invalid dimension")?;
                if !(1..=MAX_DIMENSION).contains(&n) {
                    return Err("dimension outside supported range".into());
                }
                Ok(n)
            };
            let rows = dim()?;
            let inner = dim()?;
            let cols = dim()?;
            let count = rows * inner + inner * cols;
            if count > 256 { return Err("CLI sample limit exceeded".into()); }
            let data = args.take(count + 1)
                .map(|arg| arg.parse::<f64>().map_err(|_| "invalid number"))
                .collect::<Result<Vec<_>, _>>()?;
            if data.len() != count { return Err("wrong matrix data length".into()); }
            let (left, right) = data.split_at(rows * inner);
            let a = Matrix::new(rows, inner, left.to_vec()).map_err(|e| e.to_string())?;
            let b = Matrix::new(inner, cols, right.to_vec()).map_err(|e| e.to_string())?;
            let result = a.multiply(&b).map_err(|e| e.to_string())?;
            println!("{{\"rows\":{},\"cols\":{},\"values\":{:?}}}", rows, cols, result.values());
            Ok(())
        }
        _ => Err("usage: cyberforge-omega stats NUMBER ... | matmul ROWS INNER COLS VALUES ...".into()),
    }
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(e) => {
            eprintln!("{e}");
            ExitCode::FAILURE
        }
    }
}
