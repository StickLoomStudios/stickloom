"""Join verified local SVG and Blender shots without re-encoding their pictures."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import shutil
from tempfile import TemporaryDirectory
import wave

from . import contracts, twod, voice
from .media import run, sha256

FORMAT = "stickloom_montage_v1"
PROJECT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,80}[.]json")
WINDOWS_DEVICE = re.compile(r"(?:aux|con|nul|prn|[cl]om[1-9]|lpt[1-9])[.]json", re.IGNORECASE)
AUDIO_RATE = 48_000

RESOLUTIONS = ("360p", "720p", "1080p")
MIN_CLIPS, MAX_CLIPS = 2, 12

def manifest_schema():
    def clip(engine, settings):
        return {
            "type": "object", "additionalProperties": False,
            "required": ["engine", "project", *settings],
            "properties": {"engine": {"const": engine},
                           "project": {"type": "string", "pattern": "^" + PROJECT_NAME.pattern + "$"},
                           **settings},
        }
    two_d = clip("2d", {"narration": {"type": "boolean"}})
    three_d = clip("3d", {"composition": {"type": "string"}, "profile": {"type": "string"}})
    properties = {
        "format": {"const": FORMAT},
        "title": {"type": "string", "minLength": 3, "maxLength": 140},
        "orientation": {"enum": list(contracts.ORIENTATIONS)},
        "resolution": {"enum": list(RESOLUTIONS)},
        "clips": {"type": "array", "minItems": MIN_CLIPS, "maxItems": MAX_CLIPS,
                  "items": {"oneOf": [two_d, three_d]},
                  "allOf": [{"contains": two_d}, {"contains": three_d}]},
    }
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "object",
            "additionalProperties": False, "required": list(properties), "properties": properties}


def load_montage(path):
    try:
        from .threed.engine.contract import load_input, read_json
    except ModuleNotFoundError as error:
        raise ValueError("Install stickloom[three-d] to validate or render a montage.") from error

    path = path.resolve()
    source = read_json(path)
    if not isinstance(source, dict) or set(source) != {"format", "title", "orientation", "resolution", "clips"}:
        raise ValueError("Expected a montage with format, title, orientation, resolution and clips.")
    if source["format"] != FORMAT or not isinstance(source["title"], str) or not 3 <= len(source["title"]) <= 140:
        raise ValueError("Expected a titled stickloom_montage_v1 production.")
    orientation, resolution = source["orientation"], source["resolution"]
    if orientation not in contracts.ORIENTATIONS or resolution not in RESOLUTIONS:
        raise ValueError("Choose horizontal or vertical and 360p, 720p or 1080p.")
    clips = source["clips"]
    if not isinstance(clips, list) or not MIN_CLIPS <= len(clips) <= MAX_CLIPS:
        raise ValueError("Supply 2–12 clips in timeline order.")
    size = twod.size_for(orientation, resolution)
    expected = []
    for number, clip in enumerate(clips, 1):
        if not isinstance(clip, dict) or not isinstance(clip.get("project"), str) or not PROJECT_NAME.fullmatch(clip["project"]):
            raise ValueError(f"Clip {number} needs a simple sibling JSON filename.")
        name = path.parent / clip["project"]
        if WINDOWS_DEVICE.fullmatch(name.name) or name.is_symlink() or name.resolve().parent != path.parent or name == path:
            raise ValueError(f"Clip {number} must be a separate project in the montage folder.")
        if clip.get("engine") == "2d" and set(clip) == {"engine", "project", "narration"} and type(clip["narration"]) is bool:
            data = contracts.load_story(name, orientation)
            if clip["narration"]:
                explicit = [scene.get("duration_frames") for scene in data["scenes"]]
                count = sum(explicit) if all(explicit) else None
            else:
                schedule, _, _ = voice.schedule(data, None, None)
                count = sum(schedule)
        elif clip.get("engine") == "3d" and set(clip) == {"engine", "project", "composition", "profile"} and all(
                isinstance(clip[key], str) for key in ("composition", "profile")):
            data = load_input(name)["document"]
            layout = data["compositions"].get(clip["composition"])
            profile = data["profiles"].get(clip["profile"])
            if (layout is None or profile is None or profile["long_edge"] != max(size) or
                    layout["aspect"] != ("16:9" if orientation == "horizontal" else "9:16")
                    or data["timeline"]["fps"] != voice.FPS):
                raise ValueError(f"Clip {number} needs a Blender composition and profile matching the montage at 30 fps.")
            count = data["timeline"]["frames"]
        else:
            raise ValueError(f"Clip {number} has an unsupported engine or settings.")
        expected.append((name, clip, data, count))
    if {clip["engine"] for _, clip, _, _ in expected} != {"2d", "3d"}:
        raise ValueError("The montage needs a 2D and a Blender clip.")
    if sum(count or 0 for *_, count in expected) > contracts.MAX_STORY_FRAMES:
        raise ValueError("The montage exceeds two minutes.")
    return source, expected, size


def compose_3d(project, workspace, clip, models):
    from .threed.studio import main

    arguments = ["--output", str(workspace), "--composition", clip["composition"], "--profile", clip["profile"]]
    if models:
        arguments.extend(("--models", str(models)))
    with redirect_stdout(StringIO()) as output:
        code = main([*arguments, "run", str(project)])
    results = [json.loads(line) for line in output.getvalue().splitlines() if line.startswith("{")]
    if code == 130:
        raise KeyboardInterrupt
    if code or not results or results[-1]["state"] != "complete":
        raise ValueError("Blender clip failed. " + (results[-1].get("error", "") if results else "Check Blender installation."))
    result = results[-1]
    movie = workspace / result["movie"]
    audio = movie.parent / "mix.wav"
    return movie, audio if audio.is_file() else None, movie.parent / "captions.vtt", result["frames"]


def join_audio(ffmpeg, stage, audio_tracks):
    if not any(path for path, _ in audio_tracks):
        return None
    destination = stage / "audio.wav"
    with wave.open(str(destination), "wb") as track:
        track.setparams((2, 2, AUDIO_RATE, 0, "NONE", "not compressed"))
        for audio, frames in audio_tracks:
            samples = frames * AUDIO_RATE // voice.FPS
            if audio:
                pcm = run([ffmpeg, "-v", "error", "-nostdin", "-i", audio, "-af",
                           f"aresample={AUDIO_RATE},apad=whole_len={samples},atrim=end_sample={samples}",
                           "-f", "s16le", "-ac", "2", "-ar", str(AUDIO_RATE), "pipe:1"])
            else:
                pcm = bytes(samples * 4)
            if len(pcm) != samples * 4:
                raise ValueError("A montage clip has invalid audio timing.")
            track.writeframes(pcm)
    return destination


def join_captions(destination, tracks):
    captions = ["WEBVTT", ""]
    offset = 0
    for path, frames in tracks:
        if path.is_file():
            def shift(text):
                h, m, rest = text.split(":")
                s, ms = rest.split(".")
                elapsed_ms = (int(h)*3600 + int(m)*60 + int(s))*1000 + int(ms)
                return voice.timecode(offset + round(elapsed_ms*voice.FPS/1000))
            content = path.read_text(encoding="utf-8").removeprefix("WEBVTT").strip()
            if content:
                for line in content.splitlines():
                    if " --> " in line:
                        left, right = line.split(" --> ")
                        line = shift(left) + " --> " + shift(right)
                    captions.append(line)
                captions.append("")
        offset += frames
    destination.write_text("\n".join(captions) + "\n", encoding="utf-8")


def render_montage(project, output, ffmpeg, ffprobe, models=None, cache=None):
    source, clips, size = load_montage(project)
    output = output.resolve()
    if output.exists():
        raise ValueError("Choose a new output directory.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".stickloom-mix-", dir=output.parent) as temporary:
        stage = Path(temporary)
        prepared = stage / "export"
        prepared.mkdir()
        storage = cache.resolve() if cache else stage / "workspace"
        storage.mkdir(parents=True, exist_ok=True)
        audio_tracks, caption_tracks, listed = [], [], []
        total = 0
        for number, (name, clip, data, planned) in enumerate(clips, 1):
            if clip["engine"] == "2d":
                target = stage / f"svg-{number}"
                model_folder = models if clip["narration"] else None
                if clip["narration"] and models is None:
                    raise ValueError("Choose --models to narrate the 2D clip.")
                result = twod.render(data, target, source["orientation"], source["resolution"], ffmpeg, ffprobe,
                                     model_folder, storage / "svg", preserve_narration=True)
                video, frames = target / "film.mp4", result["frames"]
                audio = target / "narration.wav" if model_folder else None
                caption = target / "captions.vtt"
            else:
                video, audio, caption, frames = compose_3d(name, storage/"blender", clip, models)
            total += frames
            if (planned is not None and frames != planned) or total > contracts.MAX_STORY_FRAMES:
                raise ValueError("Rendered clip durations differ from the montage contract.")
            # Give all H.264 inputs the same MP4 timebase. Stripping audio
            # avoids AAC priming or silence introducing jumps at edit points.
            filename = f"clip-{number:02}.mp4"
            run([ffmpeg, "-v", "error", "-nostdin", "-i", video, "-map", "0:v:0", "-c", "copy",
                 "-video_track_timescale", "15360", stage / filename], 120)
            listed.append(f"file '{filename}'\nduration {frames / voice.FPS:.9f}\n")
            audio_tracks.append((audio, frames))
            caption_tracks.append((caption, frames))
        sequence = stage / "clips.txt"
        sequence.write_text("".join(listed), encoding="utf-8")
        audio = join_audio(ffmpeg, stage, audio_tracks)
        join_captions(prepared / "captions.vtt", caption_tracks)
        movie = prepared / "film.mp4"
        command = [ffmpeg, "-v", "error", "-nostdin", "-f", "concat", "-safe", "1", "-i", sequence]
        if audio:
            command += ["-i", audio, "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "160k"]
        run(command + ["-c:v", "copy", "-movflags", "+faststart", movie], 120)
        twod.verify_movie(ffmpeg, ffprobe, movie, bool(audio), size, total)
        receipt = {"title": source["title"], "clips": len(clips), "frames": total, "fps": voice.FPS,
                   "width": size[0], "height": size[1], "audio": bool(audio), "sha256": sha256(movie)}
        (prepared / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
        prepared.rename(output)
    return receipt
