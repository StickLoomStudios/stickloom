"""Cache lossless rendered pictures while encoding the final film as one timeline."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from . import raster
from .cache import quota
from .media import report_progress, run, sha256


def key(scene, composition, orientation, size, rate, count, renderer):
    artwork = scene["artwork"][orientation] if composition == "full_canvas" else scene
    payload = ["lossless-yuv420p-v1", composition, orientation, size, rate, count, artwork, renderer]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def restore(entry, destination, count, size):
    receipt = entry / "receipt.json"
    clip = entry / "picture.mkv"
    try:
        if any(path.is_symlink() or path.is_junction() for path in (entry, receipt, clip)):
            return False
        with receipt.open("rb") as stream:
            meta = json.loads(stream.read(1024))
        if (meta["frames"] != count or meta["size"] != list(size) or not clip.is_file()
                or clip.stat().st_size != meta["bytes"]):
            return False
        try:
            os.link(clip, destination)
        except OSError:
            shutil.copyfile(clip, destination)
        if sha256(destination) == meta["sha256"]:
            return True
    except (OSError, ValueError, TypeError, KeyError):
        pass
    destination.unlink(missing_ok=True)
    return False


def publish(cache, entry, source, count, size, max_mib):
    try:
        length = source.stat().st_size
        with quota(cache, max_mib, length + 1024) as allowed:
            if not allowed or entry.is_symlink() or entry.is_junction():
                return
            entry.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=entry, prefix="partial-") as temp:
                temp = Path(temp)
                pending = temp / "picture.mkv"
                shutil.copyfile(source, pending)
                (temp / "receipt.json").write_text(
                    json.dumps({"frames": count, "size": size, "bytes": length, "sha256": sha256(pending)}),
                    encoding="utf-8")
                os.replace(pending, entry / "picture.mkv")
                os.replace(temp / "receipt.json", entry / "receipt.json")
    except OSError:
        # A non-writable or busy cache does not prevent delivery.
        pass


def render(cache, max_mib, ffmpeg, work, movie, narration, scenes, counts, compose,
           composition, orientation, size, fps, threads, workers, renderer, native=None):
    """Rebuild missing pictures and encode once, using the current narration and exact frame counts."""
    work.mkdir()
    report_progress("picture")

    def build(task):
        index, (scene, count) = task
        target = work / f"scene-{index:03d}.mkv"
        entry = cache / "pictures" / key(scene, composition, orientation, size, fps, count, renderer)
        if restore(entry, target, count, size):
            return True

        frames = work / f"frames-{index:03d}"
        frames.mkdir()
        picture = compose(scene, orientation)
        for frame in range(count):
            (frames / f"frame_{frame:05}.svg").write_text(picture(frame / max(1, count - 1)), encoding="utf-8")
        output = ["-frames:v", str(count), "-an", "-c:v", "ffv1", "-threads", "1", "-pix_fmt", "yuv420p", target]
        if native is None:
            run(raster.svg_input(ffmpeg, frames, size, fps) + output, 900)
        else:
            raster.native_pipe(native, ffmpeg, frames, output, size, count, fps)
        publish(cache, entry, target, count, size, max_mib)
        return False

    with ThreadPoolExecutor(max_workers=workers if native is None else 1) as pool:
        hits = list(pool.map(build, enumerate(zip(scenes, counts, strict=True))))
    timeline = work / "pictures.ffconcat"
    timeline.write_text("ffconcat version 1.0\n" + "".join(
        f"file scene-{i:03d}.mkv\nduration {count / fps:.9f}\n" for i, count in enumerate(counts)),
        encoding="ascii")
    report_progress("encode")
    # Assign timestamps by decoded frame number rather than Matroska's millisecond timestamps.
    command = [ffmpeg, "-nostdin", "-v", "error", "-xerror", "-filter_threads", "1", "-f", "concat",
               "-safe", "1", "-threads", "1", "-i", timeline]
    command.extend(raster.x264_output(movie, narration, sum(counts), threads, fps=fps))
    run(command, 900)
    return hits
