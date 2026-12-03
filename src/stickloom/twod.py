"""Compose Factories diagram and full-canvas stories with matched media settings."""
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import textwrap
from time import perf_counter
from xml.sax.saxutils import escape

from . import contracts, picture, raster, vector, voice
from .cache import quota
from .media import executable, ffmpeg_capabilities, report_progress, run, sha256

FPS = voice.FPS
INK = "#162c3b"
SLATE = "#405b69"


def caption(x, y, words, columns, size, color, weight):
    lines = textwrap.wrap(words, columns)
    return "".join(
        f'<text x="{x}" y="{y + i * round(size * 1.22)}" fill="{color}" '
        f'font-family="Segoe UI" font-weight="{weight}" font-size="{size}" '
        f'letter-spacing="0">{escape(line)}</text>'
        for i, line in enumerate(lines)
    )


def diagram_composer(scene, orientation):
    if orientation == "horizontal":
        width, height = 960, 540
        stage = (442, 31, 486, 478)
        title = caption(38, 125, scene["title"], 20, 35, INK, 750)
        spoken = caption(39, 310, scene["line"], 27, 23, SLATE, 600)
    else:
        width, height = 540, 960
        stage = (32, 331, 476, 509)
        title = caption(31, 101, scene["title"], 25, 35, INK, 750)
        spoken = caption(32, 226, scene["line"], 43, 21, SLATE, 600)
    attrs = {key: str(value) for key, value in zip(("x", "y", "width", "height"), stage, strict=True)}
    attrs["preserveAspectRatio"] = "xMidYMid meet"
    diagram = vector.compile_svg(scene, attrs)
    x, y, w, h = stage
    background = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'
                  '<defs><linearGradient id="factoriesPaper" x2="1" y2="1"><stop stop-color="#f8f8f1"/>'
                  '<stop offset="1" stop-color="#dbe8e8"/></linearGradient></defs>'
                  f'<rect width="{width}" height="{height}" fill="url(#factoriesPaper)"/>'
                  f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#122c3d" rx="14"/>')
    captions = title + spoken + "</svg>"
    return lambda at: background + diagram(at) + captions


def full_canvas_composer(scene, orientation):
    return vector.compile_svg(scene["artwork"][orientation],
                              {"xmlns": "http://www.w3.org/2000/svg", "preserveAspectRatio": "xMidYMid meet"})


def diagram_frame(scene, at, orientation):
    return diagram_composer(scene, orientation)(at)


def full_canvas_frame(scene, at, orientation):
    return full_canvas_composer(scene, orientation)(at)


def size_for(orientation, resolution):
    w, h = {"720p": (1280, 720), "1080p": (1920, 1080), "360p": (640, 360)}[resolution]
    return (w, h) if orientation == "horizontal" else (h, w)


def renderer_signature(ffmpeg):
    fonts = []
    for folder in (Path(os.getenv("WINDIR", "C:/Windows")) / "Fonts",
                   Path(os.getenv("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts"):
        if folder.is_dir():
            for path in sorted(folder.iterdir()):
                if path.is_file():
                    stat = path.stat()
                    fonts.append((str(path), stat.st_size, stat.st_mtime_ns))
    substitutes = []
    if os.name == "nt":
        import winreg

        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            for name in ("Fonts", "FontSubstitutes"):
                try:
                    with winreg.OpenKey(hive, rf"Software\Microsoft\Windows NT\CurrentVersion\{name}") as registry:
                        values = winreg.QueryInfoKey(registry)[1]
                        substitutes.append(sorted((k,str(v)) for k,v,_ in
                                                  (winreg.EnumValue(registry, i) for i in range(values))))
                except FileNotFoundError:
                    continue
    source = [sha256(Path(module.__file__)) for module in (contracts, picture, raster, vector, voice)]
    binaries = [(p.name, p.stat().st_size, p.stat().st_mtime_ns)
                for p in sorted([ffmpeg, *ffmpeg.parent.glob("*.dll")])]
    payload = [str(ffmpeg), sha256(ffmpeg), binaries, fonts, substitutes, source, sha256(Path(__file__))]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def settings_key(story, orientation, size, ffmpeg, voice_info, threads, raster_workers=None, renderer=None):
    payload = (story, orientation, size, voice_info, threads, raster_workers, renderer or renderer_signature(ffmpeg))
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def read_cached(entry, destination, scene_count):
    try:
        with (entry / "receipt.json").open("rb") as stream:
            meta = json.loads(stream.read(16_384))
        durations = meta["scene_frames"]
        if (len(durations) != scene_count or any(type(n) is not int or n < 1 for n in durations)
                or sum(durations) > 120 * FPS):
            return None
        shutil.copyfile(entry / "film.mp4", destination)
        if sha256(destination) != meta["sha256"]:
            destination.unlink()
            return None
        return durations
    except (OSError, ValueError, TypeError, KeyError):
        return None


def write_cached(entry, source, durations, digest):
    entry.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="entry-", dir=entry) as stage:
        temp = Path(stage)
        shutil.copyfile(source, temp / "film.mp4")
        (temp / "receipt.json").write_text(json.dumps({"sha256": digest, "scene_frames": durations}),
                                           encoding="utf-8")
        os.replace(temp / "film.mp4", entry / "film.mp4")
        os.replace(temp / "receipt.json", entry / "receipt.json")


def encode(ffmpeg, ffprobe, work, movie, narration, size, count, threads):
    settings = raster.svg_input(ffmpeg, work, size, FPS) + raster.x264_output(movie, narration, count, threads)
    start = perf_counter()
    run(settings[:1] + ["-y"] + settings[1:], 900)
    encoding = perf_counter() - start
    verify_movie(ffmpeg, ffprobe, movie, bool(narration), size, count)
    return encoding


def verify_movie(ffmpeg, ffprobe, movie, narration, size, count):
    report_progress("verify")
    width, height = size
    probe = json.loads(run([ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", movie]))
    video, *audio = probe["streams"]
    if ((video["codec_name"], video["width"], video["height"], int(video["nb_frames"]), Fraction(video["avg_frame_rate"]))
            != ("h264", width, height, count, FPS)
            or bool(audio) != bool(narration) or (audio and (len(audio) != 1 or audio[0]["codec_name"] != "aac"))
            or abs(float(probe["format"]["duration"]) - count / FPS) > .04):
        raise ValueError("Encoded media did not match the requested canvas, audio or timing.")
    # A complete, fatal-on-error decode complements MP4 header frame counts.
    progress = run([ffmpeg, "-v", "error", "-xerror", "-nostdin", "-threads", "1", "-i", movie,
                    "-map", "0:v:0", "-map", "0:a:0?", "-progress", "pipe:1", "-f", "null", "-"], 120)
    decoded = [line for line in progress.splitlines() if line.startswith(b"frame=")]
    if not decoded or int(decoded[-1].split(b"=", 1)[1]) != count:
        raise ValueError("The complete decode produced an unexpected number of frames.")


def select_native(story, artworks, size, mode):
    if mode not in {"auto", "native", "compatibility"}:
        raise ValueError("Choose automatic, native or compatibility SVG rendering.")
    if mode == "compatibility":
        return None, "Compatibility renderer selected explicitly."
    configured = os.getenv("STICKLOOM_RASTER_NATIVE")
    if mode == "native":
        if not configured:
            raise ValueError("Set STICKLOOM_RASTER_NATIVE to the installed native SVG renderer.")
        return executable("raster_native", configured), "Native renderer selected explicitly."
    if not configured or os.name != "nt":
        return None, "A packaged Windows native renderer is unavailable."
    if min(size) < 720 or story.get("composition") != "full_canvas" or sum(map(len, artworks)) < 6000 * len(artworks):
        return None, "Compatibility is the default for small or diagram renders."
    if any("<mask" in artwork for artwork in artworks) or os.getenv("FONTCONFIG_FILE") or os.getenv("FONTCONFIG_PATH"):
        return None, "Project masks or a custom font configuration need the compatibility renderer."
    try:
        return executable("raster_native", configured), "Eligible SVG workload and an installed native renderer."
    except ValueError as error:
        return None, str(error)


def render(story, output, orientation, resolution, ffmpeg, ffprobe, models=None, cache=None, threads=2,
           cache_max_mib=1024, preserve_narration=False, raster_workers=None, raster_mode=None):
    start = perf_counter()
    report_progress("prepare")
    if output.exists():
        raise ValueError("Choose a new output directory.")
    size = size_for(orientation, resolution)
    artworks = [scene.get("artwork", {}).get(orientation, scene)["svg"] for scene in story["scenes"]]
    raster_mode = raster_mode or os.getenv("STICKLOOM_RASTER_MODE", "auto")
    if raster_workers is not None and raster_mode == "native":
        raise ValueError("Use --raster-workers with the compatibility renderer.")
    selected_mode = "compatibility" if raster_workers is not None and raster_mode == "auto" else raster_mode
    native, selection_reason = select_native(story, artworks, size, selected_mode)
    cpus = raster.logical_cpus()
    available = raster.available_bytes() if native is not None else None
    native_workers = raster.native_workers(size, cpus, available) if native is not None else 0
    model_paths, voice_versions = voice.check_model(models) if models is not None else (None, None)
    renderer = None
    if cache is not None and os.name == "nt" and not (os.getenv("FONTCONFIG_FILE") or os.getenv("FONTCONFIG_PATH")):
        try:
            renderer = renderer_signature(ffmpeg)
            if native is not None:
                renderer = f"{renderer}:native-rgba-{native_workers}:{sha256(native)}"
        except OSError:
            renderer = None
    entry = cache / "exports" / settings_key(story, orientation, size, ffmpeg, voice_versions, threads,
                                             raster_workers, renderer) if renderer and not (preserve_narration and model_paths) else None
    output.parent.mkdir(exist_ok=True, parents=True)
    workers, fallback, native_fallback = 0, False, False
    fallback_reason = None
    native_stages = None
    picture_hits = []
    with TemporaryDirectory(prefix=".stickloom-", dir=output.parent) as temp:
        stage = Path(temp) / "export"
        stage.mkdir()
        movie = stage / "film.mp4"
        scene_frames = read_cached(entry, movie, len(story["scenes"])) if entry is not None else None
        hit = scene_frames is not None
        timings = {"setup_and_lookup_seconds": perf_counter() - start}
        narration_reused = len(story["scenes"]) if hit and models is not None else 0
        if not hit:
            work = Path(temp) / "frames"
            work.mkdir()
            capabilities = ffmpeg_capabilities(ffmpeg)
            if not capabilities["librsvg"] or not capabilities["libx264"] or (model_paths and not capabilities["aac"]):
                raise ValueError("Choose FFmpeg with librsvg decoding and libx264 encoding plus AAC for narration.")
            begin = perf_counter()
            if model_paths:
                report_progress("speech")
            audio_cache = cache / "speech" if cache is not None else None
            scene_frames, narration, narration_reused = voice.schedule(
                story, work, model_paths, audio_cache, voice_versions, cache_max_mib)
            if preserve_narration and narration:
                shutil.copyfile(narration, stage / "narration.wav")
            timings["schedule_and_narration_seconds"] = perf_counter() - begin
            prepare = full_canvas_composer if story.get("composition") == "full_canvas" else diagram_composer
            count = sum(scene_frames)
            heavy = count >= 180 and min(size) >= 720 and sum(map(len, artworks)) >= 6000 * len(artworks)
            legacy_workers = raster_workers or (2 if heavy and cpus >= 6 else 1)
            workers = native_workers if native is not None else legacy_workers
            if renderer and capabilities.get("ffv1") and min(size) >= 720 and count >= 180 and len(scene_frames) >= 3:
                picture_start = perf_counter()
                try:
                    picture_hits = picture.render(
                        cache, cache_max_mib, ffmpeg, Path(temp) / "picture", movie, narration,
                        story["scenes"], scene_frames, prepare, story.get("composition"), orientation,
                        size, FPS, threads, workers, renderer, native=native)
                    verify_movie(ffmpeg, ffprobe, movie, bool(narration), size, count)
                    timings["picture_cache_and_encode_seconds"] = perf_counter() - picture_start
                except (OSError, ValueError, subprocess.SubprocessError):
                    picture_hits = []
                    timings["picture_cache_failed_seconds"] = perf_counter() - picture_start
                    movie.unlink(missing_ok=True)
        if not hit and not picture_hits:
            start_frames = perf_counter()
            report_progress("picture")
            index = 0
            for scene, count in zip(story["scenes"], scene_frames, strict=True):
                compose = prepare(scene, orientation)
                for frame in range(count):
                    (work / f"frame_{index:05}.svg").write_text(compose(frame / max(1, count - 1)),
                                                               encoding="utf-8")
                    index += 1
            timings["compose_seconds"] = perf_counter() - start_frames
            if native is not None:
                attempt = perf_counter()
                try:
                    output_args = raster.x264_output(movie, narration, index, threads)
                    timings["encode_seconds"], native_stages = raster.native_pipe(
                        native, ffmpeg, work, output_args, size, index, FPS, workers)
                    verification = perf_counter()
                    verify_movie(ffmpeg, ffprobe, movie, bool(narration), size, index)
                    timings["verify_seconds"] = perf_counter() - verification
                except (OSError, ValueError, subprocess.SubprocessError) as error:
                    if raster_mode == "native":
                        raise
                    native, entry, native_stages = None, None, None
                    native_fallback, workers = True, legacy_workers
                    fallback_reason = str(error)
                    timings["native_failed_seconds"] = perf_counter() - attempt
                    movie.unlink(missing_ok=True)
            if native is None and workers == 2:
                attempt = perf_counter()
                try:
                    timings["encode_seconds"], timings["lane_layout_seconds"] = raster.stream_encode(
                        ffmpeg, work, movie, narration, size, index, FPS, threads)
                    verification = perf_counter()
                    verify_movie(ffmpeg, ffprobe, movie, bool(narration), size, index)
                    timings["verify_seconds"] = perf_counter() - verification
                except (OSError, ValueError, subprocess.SubprocessError):
                    workers, fallback = 1, True
                    timings["parallel_failed_seconds"] = perf_counter() - attempt
                    movie.unlink(missing_ok=True)
            if native is None and workers == 1:
                encoding_start = perf_counter()
                timings["encode_seconds"] = encode(ffmpeg, ffprobe, work, movie, narration, size, index, threads)
                timings["verify_seconds"] = perf_counter() - encoding_start - timings["encode_seconds"]
        voice.write_captions(stage, story, scene_frames)
        digest = sha256(movie)
        if not hit and entry is not None:
            try:
                with quota(cache, cache_max_mib, movie.stat().st_size + 1000) as allowed:
                    if allowed:
                        write_cached(entry, movie, scene_frames, digest)
            except OSError:
                pass
        reused_picture = sum(n for n, reused in zip(scene_frames, picture_hits) if reused)
        result = {"width": size[0], "height": size[1], "fps": FPS, "frames": sum(scene_frames),
                  "scene_frames": scene_frames, "narration": models is not None, "sha256": digest,
                  "cache_hit": hit, "reused_narration_scenes": narration_reused,
                  "reused_picture_scenes": sum(picture_hits), "reused_picture_frames": reused_picture,
                  "rendered_frames": 0 if hit else sum(scene_frames) - reused_picture,
                  "raster_workers": workers, "serial_fallback": fallback,
                  "raster_backend": "resvg" if native is not None else "librsvg", "native_fallback": native_fallback,
                  "renderer_selection": selection_reason, "native_fallback_reason": fallback_reason,
                  "logical_cpus_available": cpus, "native_worker_limit": native_workers,
                  "available_memory_bytes_at_start": available,
                  "wall_seconds": perf_counter() - start, "stages": timings}
        if native_stages is not None:
            result["native_raster_stages"] = native_stages
        (stage / "receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        stage.rename(output)
    return result
