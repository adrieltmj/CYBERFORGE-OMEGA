#![forbid(unsafe_code)]
use cyberforge_omega::{matrix::{Matrix, MAX_DIMENSION}, summarize, MAX_SAMPLES};
use std::process::ExitCode;

fn run() -> Result<(), String> {
    let mut args = std::env::args().skip(1);
    match args.next().as_deref() {
        Some("--version") | Some("version") => {
            if args.next().is_some() { return Err("unexpected argument".into()); }
            println!("{}", env!("CARGO_PKG_VERSION"));
            Ok(())
        }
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
        Some("fft-stdin") => {
            use std::io::Read;
            use cyberforge_omega::signal::{fft_real, MAX_FFT};
            let n=args.next().ok_or("missing sample count")?.parse::<usize>().map_err(|_| "invalid sample count")?;
            if n==0 || n>MAX_FFT || !n.is_power_of_two() || args.next().is_some() {
                return Err("invalid FFT size".into());
            }
            let mut raw=String::new();
            const MAX_PIPE: usize=1_048_576;
            std::io::stdin().lock().take((MAX_PIPE+1) as u64).read_to_string(&mut raw).map_err(|_| "invalid input stream")?;
            if raw.len()>MAX_PIPE { return Err("input byte budget exceeded".into()); }
            let data=raw.split_whitespace().take(n+1).map(|v| v.parse::<f64>().map_err(|_| "invalid number"))
                .collect::<Result<Vec<_>,_>>()?;
            if data.len()!=n { return Err("wrong sample count".into()); }
            let spectrum=fft_real(&data).map_err(|e| e.to_string())?;
            let re=spectrum.iter().map(|v|v.re).collect::<Vec<_>>();
            let im=spectrum.iter().map(|v|v.im).collect::<Vec<_>>();
            println!("{{\"real\":{:?},\"imag\":{:?}}}",re,im);
            Ok(())
        }
        Some(command @ ("matmul-stdin" | "matmul-threaded-stdin")) => {
            // A bounded pipe avoids OS command-line length limits, including Windows.
            use std::io::Read;
            use cyberforge_omega::parallel;
            let dims = args.by_ref().take(4).map(|x| x.parse::<usize>().map_err(|_| "invalid dimension or worker count"))
                .collect::<Result<Vec<_>, _>>()?;
            if dims.len()!=4 || args.next().is_some() { return Err("expected rows inner cols workers".into()); }
            let (r,k,c,requested)=(dims[0],dims[1],dims[2],dims[3]);
            if [r,k,c].iter().any(|n| !(1..=MAX_DIMENSION).contains(n)) || !(1..=parallel::MAX_WORKERS).contains(&requested) {
                return Err("matrix or worker budget exceeded".into());
            }
            let count=r*k+k*c;
            const MAX_PIPE: usize=1_048_576;
            let mut raw=String::new();
            std::io::stdin().lock().take((MAX_PIPE+1) as u64).read_to_string(&mut raw).map_err(|_| "invalid input stream")?;
            if raw.len()>MAX_PIPE { return Err("input byte budget exceeded".into()); }
            let data=raw.split_whitespace().take(count+1).map(|v| v.parse::<f64>().map_err(|_| "invalid number"))
                .collect::<Result<Vec<_>,_>>()?;
            if data.len()!=count { return Err("wrong matrix data length".into()); }
            let (left,right)=data.split_at(r*k);
            let a=Matrix::new(r,k,left.to_vec()).map_err(|e| e.to_string())?;
            let b=Matrix::new(k,c,right.to_vec()).map_err(|e| e.to_string())?;
            let (result,used)=parallel::multiply_with_workers(&a,&b,requested).map_err(|e| e.to_string())?;
            if command=="matmul-threaded-stdin" {
                println!("{{\"rows\":{},\"cols\":{},\"workers_used\":{},\"values\":{:?}}}",r,c,used,result.values());
            } else {
                println!("{{\"rows\":{},\"cols\":{},\"values\":{:?}}}",r,c,result.values());
            }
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
        _ => Err("usage: cyberforge-omega stats NUMBER ... | matmul ROWS INNER COLS VALUES ... | matmul-stdin ROWS INNER COLS WORKERS (stdin) | fft-stdin COUNT (stdin)".into()),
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
