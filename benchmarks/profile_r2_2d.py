"""Controlled 2D pipeline experiments. Run with one process tree at a time."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
from time import perf_counter

from stickloom import contracts, twod, voice
from stickloom.media import executable, run

MODES = ("serial", "interleaved")

FIXTURE = Path(__file__).resolve().parents[1] / "src/stickloom/examples/lantern-current.json"


def timed(task):
    start = perf_counter()
    result = task()
    return perf_counter() - start, result


def video_input(ffmpeg, width, height, work, start=0):
    return [ffmpeg, "-v", "error", "-nostdin", "-y", "-filter_threads", "1",
            "-protocol_whitelist", "file,pipe", "-framerate", "30", "-c:v", "librsvg",
            "-width", str(width), "-height", str(height), "-start_number", str(start),
            "-i", work/"frame_%05d.svg"]


def compare(ffmpeg, ffprobe, work, output, size, count, repeat, mode):
    width, height = size
    movie = output/f"{mode}-{repeat}.mp4"
    if mode == "serial":
        encoding = twod.encode(ffmpeg, ffprobe, work, movie, None, size, count, 2)
        return movie, encoding

    # Each decoder receives every other frame and can work concurrently.
    # The encoder receives exactly one full YUV frame at a time in order.
    started = perf_counter()
    with ExitStack() as cleanup, (output/f"{mode}-{repeat}.log").open("w+b") as errors:
        target = subprocess.Popen(
            [ffmpeg, "-v", "error", "-nostdin", "-y", "-filter_threads", "1",
             "-f", "rawvideo", "-pixel_format", "yuv420p", "-video_size", f"{width}x{height}", "-framerate", "30",
             "-i", "pipe:0", "-frames:v", str(count), "-an", "-c:v", "libx264",
             "-threads", "2", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", movie],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors,
        )
        cleanup.callback(terminate, target)
        assert target.stdin is not None
        with target.stdin:
            decoders = []
            for lane in range(2):
                length = len(range(lane, count, 2))
                decode = subprocess.Popen(
                    video_input(ffmpeg, width, height, work/f"lane-{lane}")
                    + ["-frames:v", str(length), "-an", "-threads", "1", "-c:v", "rawvideo",
                       "-pix_fmt", "yuv420p", "-f", "rawvideo", "pipe:1"],
                    stdout=subprocess.PIPE, stderr=errors,
                )
                cleanup.callback(terminate, decode)
                assert decode.stdout is not None
                decoders.append((decode, cleanup.enter_context(decode.stdout)))
            frame_size = width * height * 3 // 2
            for frame in range(count):
                _, stream = decoders[frame % 2]
                data = stream.read(frame_size)
                if len(data) != frame_size:
                    errors.seek(0)
                    raise ValueError(f"Incomplete frame {frame}: {errors.read().decode(errors='replace')}")
                target.stdin.write(data)
            for decode, _ in decoders:
                if decode.wait(timeout=30):
                    errors.seek(0)
                    raise ValueError(errors.read().decode(errors="replace"))
        if target.wait(timeout=30):
            errors.seek(0)
            raise ValueError(errors.read().decode(errors="replace"))
        encoding = perf_counter() - started
        meta = json.loads(run([ffprobe, "-v", "error", "-show_streams", "-of", "json", movie]))
        video, = meta["streams"]
        assert (video["width"], video["height"], video["avg_frame_rate"], int(video["nb_frames"])) == (
            width, height, "30/1", count)
        decoded = run([ffmpeg, "-v", "error", "-xerror", "-nostdin", "-threads", "1", "-i", movie,
                       "-map", "0:v:0", "-progress", "pipe:1", "-f", "null", "-"], 120)
        assert int([line for line in decoded.splitlines() if line.startswith(b"frame=")][-1].split(b"=",1)[1]) == count
        return movie, encoding


def terminate(proc):
    if proc.poll() is None:
        proc.kill()
        proc.wait(timeout=10)


def main():
    output=Path(sys.argv[1]).resolve()
    output.mkdir()
    width,height=1280,720
    work=output/"svg"
    work.mkdir()
    ffmpeg,ffprobe=(executable(n) for n in ("ffmpeg","ffprobe"))
    story=contracts.load_story(FIXTURE, "horizontal")
    def compose():
        first=0
        durations, _, _ = voice.schedule(story, work, None)
        for scene, duration in zip(story["scenes"], durations, strict=True):
            render = twod.full_canvas_composer(scene, "horizontal")
            for frame in range(duration):
                image=render(frame/max(1,duration-1))
                (work/f"frame_{first+frame:05}.svg").write_text(image,encoding="utf-8")
            first += duration
        return first

    compose_s,count=timed(compose)
    def layout_lanes():
        for lane in range(2):
            folder = work/f"lane-{lane}"
            folder.mkdir()
            for index in range(lane, count, 2):
                os.link(work/f"frame_{index:05d}.svg", folder/f"frame_{index//2:05d}.svg")

    lanes_s,_=timed(layout_lanes)
    input_command=video_input(ffmpeg,width,height,work)
    raster_s,_=timed(lambda: run(input_command+["-an","-vf","format=yuv420p","-f","null","-"],120))
    results={"compose_seconds":compose_s,"raster_to_null_seconds":raster_s,"lane_layout_seconds":lanes_s,"frames":count,
             "version":run([ffmpeg,"-version"]).decode().splitlines()[0],"runs":[]}
    (output/"profile.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    runs = int(sys.argv[2]) if len(sys.argv)>2 else 3
    for i in range(runs):
        order = MODES if i%2==0 else tuple(reversed(MODES))
        row={}
        for mode in order:
            seconds,(movie,encoding)=timed(lambda: compare(ffmpeg,ffprobe,work,output,(width,height),count,i,mode))
            proof=run([ffmpeg,"-v","error","-xerror","-threads","1","-i",movie,"-map","0:v:0","-f","hash","-"],120)
            row[mode]={"wall_seconds":seconds,"encode_seconds":encoding,"decoded":proof.decode().strip()}
        row["exact"]=row["serial"]["decoded"]==row["interleaved"]["decoded"]
        results["runs"].append(row)
        print(i,row,flush=True)
        (output/"profile.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")
    print("medians", {key:statistics.median(row[key]["wall_seconds"] for row in results["runs"])
                      for key in MODES},flush=True)


if __name__=="__main__":
    main()
