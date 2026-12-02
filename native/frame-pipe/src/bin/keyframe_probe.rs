// SPDX-License-Identifier: Apache-2.0
use std::io::{self, BufRead, Read, Write};
use std::time::{Duration, Instant};

fn parse_float(text: &str) -> Result<f64, &'static str> {
    let bits = u64::from_str_radix(text, 16).map_err(|_| "invalid float bits")?;
    let value = f64::from_bits(bits);
    if value.is_finite() {
        Ok(value)
    } else {
        Err("non-finite value")
    }
}

fn observe(line: &str) -> Result<(f64, f64), &'static str> {
    let mut parts = line.trim_end().split('|');
    let target = parts.next().ok_or("missing target")?;
    if target != "subject" {
        return Err("unknown target");
    }
    let property = parts.next().ok_or("missing property")?;
    let (low, high) = match property {
        "scale" => (0.01, 10.0),
        "opacity" => (0.0, 1.0),
        "width" | "height" | "r" | "rx" | "ry" => (0.0, 10000.0),
        "translate_x" | "translate_y" | "rotate" | "x" | "y" | "cx" | "cy" | "x1" | "x2" | "y1"
        | "y2" | "stroke-dashoffset" => (-10000.0, 10000.0),
        _ => return Err("unsupported property"),
    };
    let repeat: u32 = parts
        .next()
        .ok_or("missing repeat")?
        .parse()
        .map_err(|_| "invalid repeat")?;
    let smooth = match parts.next() {
        Some("smooth") => true,
        Some("linear") => false,
        _ => return Err("unsupported easing"),
    };
    let time = parse_float(parts.next().ok_or("missing time")?)?;
    if !(1..=20).contains(&repeat) || !(0.0..=1.0).contains(&time) {
        return Err("invalid repeat or time");
    }
    let mut keys = Vec::with_capacity(30);
    for key in parts.next().ok_or("missing keyframes")?.split(',') {
        let (at, value) = key.split_once(':').ok_or("invalid keyframe")?;
        let (at, value) = (parse_float(at)?, parse_float(value)?);
        if keys.len() >= 30
            || !(low..=high).contains(&value)
            || !(0.0..=1.0).contains(&at)
            || keys.last().is_some_and(|(previous, _)| at <= *previous)
        {
            return Err("invalid keyframe range or order");
        }
        keys.push((at, value));
    }
    if keys.len() < 2
        || keys[0].0 != 0.0
        || keys.last().is_none_or(|key| key.0 != 1.0)
        || keys.iter().all(|key| key.1 == keys[0].1)
        || parts.next().is_some()
    {
        return Err("incomplete animation");
    }
    let mapped = if time < 1.0 {
        (time * f64::from(repeat)) % 1.0
    } else {
        1.0
    };
    let mapped = if mapped == 0.0 { 0.0 } else { mapped };
    Ok((mapped, evaluate(&keys, mapped, smooth)))
}

fn evaluate(keys: &[(f64, f64)], time: f64, smooth: bool) -> f64 {
    for pair in keys.windows(2) {
        let [(start, value), (end, next)] = pair else {
            unreachable!()
        };
        if time <= *end {
            let mut at = ((time - start) / (end - start)).max(0.0);
            if smooth {
                at = at * at * (3.0 - 2.0 * at);
            }
            return value + (next - value) * at;
        }
    }
    keys[keys.len() - 1].1
}

fn main() -> io::Result<()> {
    let stdin = io::stdin();
    let mut input = stdin.lock();
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut counted = 0;
    let mut elapsed = Duration::ZERO;
    let mut row = String::new();
    while (&mut input).take(4097).read_line(&mut row)? != 0 {
        if row.len() > 4096 || !row.ends_with('\n') {
            return Err(io::Error::new(
                io::ErrorKind::InvalidData,
                "oversize witness",
            ));
        }
        let start = Instant::now();
        let observation = observe(&row);
        elapsed += start.elapsed();
        counted += 1;
        match observation {
            Ok((time, value)) => {
                writeln!(output, "{:016x}|{:016x}", time.to_bits(), value.to_bits())?
            }
            Err(detail) => writeln!(output, "ERR|{detail}")?,
        }
        row.clear();
    }
    output.flush()?;
    eprintln!(
        "{{\"observations\":{counted},\"decode_validate_evaluate_seconds\":{:.9}}}",
        elapsed.as_secs_f64()
    );
    Ok(())
}
