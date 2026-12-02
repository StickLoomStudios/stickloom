"""Edit two verified, independently captured runs on a common 30 fps timeline."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from baseline import digest, save


@dataclass(frozen=True)
class Capture:
    movie: Path
    proof: dict
    lead_in: int
    remaining_frames: int

    @classmethod
    def load(cls, directory):
        movie = directory / "original.webm"
        proof = json.loads((directory / "verification.json").read_bytes())
        if not proof["full_decode"] or proof["sha256"] != digest(movie):
            raise ValueError(f"{movie} does not match a verified original recording.")
        stream = proof["streams"][0]
        sync = proof["alignment"]
        fps, lead_in = sync["source_fps"], sync["lead_in_frames"]
        remaining = int(stream["nb_read_frames"]) - lead_in
        if (fps != 30 or stream["avg_frame_rate"] != "30/1" or lead_in < 0
                or remaining < fps * sync["render_seconds"]):
            raise ValueError(f"{movie} does not contain the complete measured run.")
        return cls(movie, proof, lead_in, remaining)


def text_layer(name, x, y, size, color):
    return (f"drawtext=fontfile=face.ttf:textfile={name}.txt:expansion=none:"
            f"x={x}:y={y}:fontsize={size}:fontcolor={color}")


def edit_filter(before, after, frames):
    panels = []
    for index, capture in enumerate((before, after)):
        padding = frames - capture.remaining_frames
        panels.append(f"[{index}:v]trim=start_frame={capture.lead_in},setpts=PTS-STARTPTS,"
                      "scale=940:528:flags=lanczos,setsar=1,"
                      f"tpad=stop={padding}:stop_mode=clone[p{index}]")
    labels = [
        text_layer("title", 34, 75, 62, "0xf0ecdd"),
        text_layer("before", 34, 211, 36, "0xf0ecdd"),
        text_layer("after", 986, 211, 36, "0xd9eca6"),
        text_layer("conditions", 34, 818, 28, "0xb9c9cf"),
        text_layer("method", 34, 867, 26, "0xb9c9cf"),
    ]
    for name, capture, x in (("left_hold", before, 38), ("right_hold", after, 990)):
        if capture.remaining_frames < frames:
            labels.append(text_layer(name, x, 967, 25, "0xefb38f")
                          + f":enable='gte(n,{capture.remaining_frames})'")
    board = ("[p0][p1]xstack=inputs=2:layout=0_0|952_0:fill=0x111a2a,"
             "pad=1920:1080:14:266:color=0x111a2a," + ",".join(labels) + "[out]")
    return ";".join([*panels, board])


def render(args):
    before, after = (Capture.load(p) for p in (args.before, args.after))
    frames = max(before.remaining_frames, after.remaining_frames)
    output = args.output.resolve()
    provenance = output.with_suffix(".json")
    if output.suffix.lower() != ".mp4" or output.exists() or provenance.exists():
        raise ValueError("Choose a new .mp4 output with no existing provenance file.")
    movie = output.with_suffix(".encoding.mp4")
    with TemporaryDirectory(prefix="stickloom-oxide-edit-") as temp:
        folder = Path(temp)
        texts = {
            "title": args.title,
            "before": "StickLoom 0.1.0rc3 · Before",
            "after": args.after_label,
            "conditions": args.conditions,
            "method": "Captured separately on the same machine. Aligned to render start · real time.",
            "left_hold": "Before capture has ended. Last frame held.",
            "right_hold": "After capture has ended. Last frame held.",
        }
        for key, line in texts.items():
            if not line or len(line) > 108 or "\n" in line or "\r" in line:
                raise ValueError(f"Keep the {key} overlay to one line, up to 108 characters.")
            (folder / f"{key}.txt").write_text(line, encoding="utf-8")
        (folder / "face.ttf").write_bytes(args.font.read_bytes())
        command = [args.ffmpeg, "-nostdin", "-v", "error", "-n", "-i", before.movie.resolve(),
                   "-i", after.movie.resolve(), "-filter_complex", edit_filter(before, after, frames),
                   "-map", "[out]", "-frames:v", str(frames), "-c:v", "libx264", "-crf", "18",
                   "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", movie]
        subprocess.run(command, cwd=folder, check=True)
    probe = json.loads(subprocess.check_output([args.ffprobe, "-v", "error", "-count_frames",
        "-show_entries", "stream=nb_read_frames,avg_frame_rate,width,height", "-of", "json", movie]))
    stream = probe["streams"][0]
    if (int(stream["nb_read_frames"]), stream["avg_frame_rate"], stream["width"], stream["height"]) != (
            frames, "30/1", 1920, 1080):
        raise ValueError("The encoded edit does not match the verified real-time frame plan.")
    subprocess.run([args.ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", movie, "-f", "null", "-"],
                   check=True)
    movie.rename(output)
    save(provenance, {"title": args.title, "conditions": args.conditions, "output": output.name,
        "output_sha256": digest(output), "full_decode": True, "frames": frames, "fps": 30,
        "speed": 1, "sources": [{"label": texts[label], "sha256": item.proof["sha256"],
            "alignment": item.proof["alignment"], "held_frames": frames - item.remaining_frames}
            for label, item in (("before", before), ("after", after))]})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for name in ("before", "after", "output"):
        cli.add_argument(name, type=Path)
    for name in ("ffmpeg", "ffprobe", "font"):
        cli.add_argument(f"--{name}", type=Path, required=True)
    for name in ("title", "after-label", "conditions"):
        cli.add_argument(f"--{name}", required=True)
    args = cli.parse_args()
    for name in ("ffmpeg", "ffprobe"):
        setattr(args, name, getattr(args, name).resolve(strict=True))
    render(args)


if __name__ == "__main__":
    main()
