// SPDX-License-Identifier: Apache-2.0
use std::env;
use std::error::Error;
use std::fs::File;
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::sync::mpsc;
use std::thread;
use std::time::{Duration, Instant};

use resvg::tiny_skia::{Pixmap, Transform};
use resvg::usvg::{Options, Tree};

const SVG_LIMIT: u64 = 4 * 1024 * 1024;
type Failure = Box<dyn Error + Send + Sync>;

struct Inputs {
    source: PathBuf,
    width: u32,
    height: u32,
    frames: usize,
    workers: usize,
}

impl Inputs {
    fn read() -> Result<Self, Failure> {
        let mut args = env::args_os().skip(1);
        let source = PathBuf::from(
            args.next()
                .ok_or("Usage: stickloom-svg-probe SVG_DIR WIDTH HEIGHT FRAMES WORKERS")?,
        );
        let mut number = || -> Result<u32, Failure> {
            Ok(args
                .next()
                .ok_or("Missing numeric argument.")?
                .to_str()
                .ok_or("Invalid numeric argument.")?
                .parse()?)
        };
        let (width, height, frames, workers) =
            (number()?, number()?, number()? as usize, number()? as usize);
        if args.next().is_some()
            || !source.is_dir()
            || !(2..=3840).contains(&width)
            || !(2..=3840).contains(&height)
            || !(1..=3600).contains(&frames)
            || !(1..=8).contains(&workers)
        {
            return Err("Choose a frame directory, canvas up to 3840 × 3840, 1–3600 frames and 1–8 workers.".into());
        }
        Ok(Self {
            source,
            width,
            height,
            frames,
            workers,
        })
    }
}

#[derive(Default)]
struct Times {
    read: Duration,
    parse: Duration,
    raster: Duration,
    pipe: Duration,
}

struct Frame {
    rgba: Vec<u8>,
    times: Times,
}

fn main() -> Result<(), Failure> {
    let inputs = Inputs::read()?;
    let start = Instant::now();
    let mut options = Options {
        font_family: "Arial".into(),
        ..Options::default()
    };
    options.image_href_resolver.resolve_string = Box::new(|_, _| None);
    let fonts = options.fontdb_mut();
    fonts.load_system_fonts();
    fonts.set_sans_serif_family("Arial");
    fonts.set_serif_family("Times New Roman");
    fonts.set_monospace_family("Courier New");
    let font_seconds = start.elapsed().as_secs_f64();

    let stdout = io::stdout();
    let transfer_start = Instant::now();
    let times = pipe_frames(&inputs, &options, stdout.lock())?;
    eprintln!(
        "{{\"frames\":{},\"workers\":{},\"font_setup_seconds\":{:.6},\"render_and_pipe_wall_seconds\":{:.6},\"read_worker_seconds\":{:.6},\"parse_worker_seconds\":{:.6},\"raster_worker_seconds\":{:.6},\"pipe_write_seconds\":{:.6}}}",
        inputs.frames,
        inputs.workers,
        font_seconds,
        transfer_start.elapsed().as_secs_f64(),
        times.read.as_secs_f64(),
        times.parse.as_secs_f64(),
        times.raster.as_secs_f64(),
        times.pipe.as_secs_f64(),
    );
    Ok(())
}

fn pipe_frames(
    inputs: &Inputs,
    options: &Options<'_>,
    mut output: impl Write,
) -> Result<Times, Failure> {
    thread::scope(|scope| {
        let lanes: Vec<_> = (0..inputs.workers)
            .map(|lane| {
                let (send, receive) = mpsc::sync_channel(1);
                scope.spawn(move || {
                    for frame in (lane..inputs.frames).step_by(inputs.workers) {
                        let path = inputs.source.join(format!("frame_{frame:05}.svg"));
                        let output = render_frame(&path, inputs.width, inputs.height, options);
                        let failed = output.is_err();
                        if send.send(output).is_err() || failed {
                            break;
                        }
                    }
                });
                receive
            })
            .collect();

        let mut total = Times::default();
        for frame in 0..inputs.frames {
            let item = lanes[frame % inputs.workers].recv()??;
            let start = Instant::now();
            output.write_all(&item.rgba)?;
            total.pipe += start.elapsed();
            total.read += item.times.read;
            total.parse += item.times.parse;
            total.raster += item.times.raster;
        }
        output.flush()?;
        Ok(total)
    })
}

fn render_frame(
    path: &Path,
    width: u32,
    height: u32,
    options: &Options<'_>,
) -> Result<Frame, Failure> {
    let read_start = Instant::now();
    let mut text = String::new();
    File::open(path)?
        .take(SVG_LIMIT + 1)
        .read_to_string(&mut text)?;
    if text.len() as u64 > SVG_LIMIT {
        return Err("A source SVG exceeds the raster probe input limit.".into());
    }
    let read = read_start.elapsed();
    let parse_start = Instant::now();
    let tree = Tree::from_str(&text, options)?;
    let parse = parse_start.elapsed();
    let raster_start = Instant::now();
    let pixmap = rasterize(&tree, width, height)?;
    let raster = raster_start.elapsed();
    Ok(Frame {
        rgba: pixmap.take(),
        times: Times {
            read,
            parse,
            raster,
            ..Times::default()
        },
    })
}

fn rasterize(tree: &Tree, width: u32, height: u32) -> Result<Pixmap, Failure> {
    let size = tree.size();
    let transform =
        Transform::from_scale(width as f32 / size.width(), height as f32 / size.height());
    let mut pixmap =
        Pixmap::new(width, height).ok_or("The requested picture cannot be allocated.")?;
    resvg::render(tree, transform, &mut pixmap.as_mut());
    Ok(pixmap)
}

#[cfg(test)]
mod tests {
    use super::{Options, Tree, rasterize};

    #[test]
    fn preserves_size_order_and_premultiplied_alpha() {
        let fixture = "<svg xmlns='http://www.w3.org/2000/svg' width='2' height='2'><rect width='1' height='2' fill='red' opacity='.5'/></svg>";
        let tree = Tree::from_str(fixture, &Options::default()).unwrap();
        let pixmap = rasterize(&tree, 4, 2).unwrap();
        assert_eq!((pixmap.width(), pixmap.height()), (4, 2));
        assert_eq!(&pixmap.data()[..4], &[128, 0, 0, 128]);
        assert_eq!(&pixmap.data()[12..16], &[0, 0, 0, 0]);
    }
}
