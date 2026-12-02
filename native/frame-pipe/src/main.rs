// SPDX-License-Identifier: Apache-2.0
use std::env;
use std::error::Error;
use std::fs;
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::process::{Child, ChildStdout, Command, Stdio};
use std::time::Instant;

type Result<T> = std::result::Result<T, Box<dyn Error>>;

struct Input {
    ffmpeg: PathBuf,
    source: PathBuf,
    lanes: PathBuf,
    width: usize,
    height: usize,
    count: usize,
    workers: usize,
}

impl Input {
    fn read() -> Result<Self> {
        let mut args = env::args_os().skip(1);
        let usage =
            "Usage: stickloom-frame-pipe FFMPEG SVG_DIR LANE_DIR WIDTH HEIGHT FRAMES WORKERS";
        let ffmpeg = PathBuf::from(args.next().ok_or(usage)?);
        let source = PathBuf::from(args.next().ok_or(usage)?);
        let lanes = PathBuf::from(args.next().ok_or(usage)?);
        let mut number =
            || -> Result<usize> { Ok(args.next().ok_or(usage)?.to_str().ok_or(usage)?.parse()?) };
        let (width, height, count, workers) = (number()?, number()?, number()?, number()?);
        if !ffmpeg.is_absolute()
            || !ffmpeg.is_file()
            || !source.is_dir()
            || !(2..=3840).contains(&width)
            || !(2..=3840).contains(&height)
            || width % 2 != 0
            || height % 2 != 0
            || !(1..=3600).contains(&count)
            || !(1..=6).contains(&workers)
            || workers > count
            || args.next().is_some()
        {
            return Err("Supply a native FFmpeg executable, fresh lane directory, even dimensions and valid frame counts.".into());
        }
        Ok(Self {
            ffmpeg,
            source,
            lanes,
            width,
            height,
            count,
            workers,
        })
    }

    fn arrange_lanes(&self) -> io::Result<Vec<PathBuf>> {
        fs::create_dir(&self.lanes)?;
        (0..self.workers)
            .map(|lane| {
                let directory = self.lanes.join(format!("lane-{lane}"));
                fs::create_dir(&directory)?;
                for (step, frame) in (lane..self.count).step_by(self.workers).enumerate() {
                    let original = self.source.join(format!("frame_{frame:05}.svg"));
                    let link = directory.join(format!("frame_{step:05}.svg"));
                    fs::hard_link(original, link)?;
                }
                Ok(directory)
            })
            .collect()
    }
}

struct Decoder {
    process: Child,
    output: ChildStdout,
}

impl Decoder {
    fn start(input: &Input, directory: &Path, lane: usize) -> Result<Self> {
        let count = (lane..input.count).step_by(input.workers).count();
        let mut command = Command::new(&input.ffmpeg);
        command
            .args([
                "-nostdin",
                "-v",
                "error",
                "-filter_threads",
                "1",
                "-protocol_whitelist",
                "file,pipe",
                "-framerate",
                "30",
                "-c:v",
                "librsvg",
                "-width",
            ])
            .arg(input.width.to_string())
            .arg("-height")
            .arg(input.height.to_string())
            .arg("-i")
            .arg(directory.join("frame_%05d.svg"))
            .arg("-frames:v")
            .arg(count.to_string())
            .args([
                "-an", "-threads", "1", "-c:v", "rawvideo", "-pix_fmt", "yuv420p", "-f",
                "rawvideo", "pipe:1",
            ])
            .stdin(Stdio::null())
            .stdout(Stdio::piped())
            .stderr(Stdio::inherit());
        #[cfg(windows)]
        {
            use std::os::windows::process::CommandExt;
            command.creation_flags(0x0800_0000);
        }
        let mut process = command.spawn()?;
        let output = process
            .stdout
            .take()
            .ok_or("A decoder has no frame pipe.")?;
        Ok(Self { process, output })
    }
}

impl Drop for Decoder {
    fn drop(&mut self) {
        if !matches!(self.process.try_wait(), Ok(Some(_))) {
            let _ = self.process.kill();
        }
        let _ = self.process.wait();
    }
}

fn main() -> Result<()> {
    let input = Input::read()?;
    let start = Instant::now();
    let lanes = input.arrange_lanes()?;
    let layout = start.elapsed();
    let mut decoders = lanes
        .iter()
        .enumerate()
        .map(|(lane, path)| Decoder::start(&input, path, lane))
        .collect::<Result<Vec<_>>>()?;
    let mut frame = vec![0; input.width * input.height * 3 / 2];
    let mut output = io::stdout().lock();
    let mut read_seconds = 0.0;
    let mut write_seconds = 0.0;
    for index in 0..input.count {
        let decoder = &mut decoders[index % input.workers];
        let stage = Instant::now();
        decoder.output.read_exact(&mut frame)?;
        read_seconds += stage.elapsed().as_secs_f64();
        let stage = Instant::now();
        output.write_all(&frame)?;
        write_seconds += stage.elapsed().as_secs_f64();
    }
    output.flush()?;
    for decoder in &mut decoders {
        if !decoder.process.wait()?.success() {
            return Err("An SVG decoder failed.".into());
        }
    }
    eprintln!(
        "{{\"lane_layout_seconds\":{:.6},\"read_frames_seconds\":{:.6},\"write_frames_seconds\":{:.6},\"workers\":{}}}",
        layout.as_secs_f64(),
        read_seconds,
        write_seconds,
        input.workers,
    );
    Ok(())
}
