#![forbid(unsafe_code)]
use cyberforge_omega::{summarize, MAX_SAMPLES};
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
        _ => Err("usage: cyberforge-omega stats NUMBER ...".into()),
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
