"""Kokoro playback timing and caption export for 2D stories."""
from importlib.metadata import version
import hashlib
import json
import math
import os
from tempfile import NamedTemporaryFile
from pathlib import Path
import wave

from .cache import quota
from .contracts import MAX_STORY_FRAMES
from .media import sha256

FPS = 30
RATE = 24_000
MODEL_FILES = ("kokoro-v1.0.fp16.onnx", "voices-v1.0.bin")
MODEL_HASHES = (
    "f3a290d384fbb27966d462905c71a46cef9e5fd00516b40df32a0b4afe77ac96",
    "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
)


def check_model(folder):
    paths = tuple(folder / name for name in MODEL_FILES)
    for path, expected in zip(paths, MODEL_HASHES):
        if not path.is_file() or sha256(path) != expected:
            raise ValueError(f"Expected the published Kokoro model-files-v1.1 asset {path.name} in {folder}.")
    try:
        versions = {name: version(name) for name in ("kokoro-onnx", "onnxruntime", "numpy", "espeakng-loader", "phonemizer")}
    except ImportError as error:
        raise ValueError("Install the stickloom[narration] extra to use Kokoro.") from error
    override = os.getenv("PHONEMIZER_ESPEAK_LIBRARY")
    if override:
        versions["espeak-library"] = sha256(Path(override))
    return paths, versions


def synthesizer(models):
    from kokoro_onnx import Kokoro
    import onnxruntime as ort

    ort.set_seed(937)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.log_severity_level = 3
    model, audio_voices = models
    session = ort.InferenceSession(str(model), options, providers=["CPUExecutionProvider"])
    return Kokoro.from_session(session, str(audio_voices))


def pcm_for_line(narrator, line):
    import numpy as np

    audio, rate = narrator.create(line, voice="am_puck", speed=.92, lang="en-us")
    samples = np.asarray(audio)
    if (rate != RATE or samples.ndim != 1 or not 0 < len(samples) <= 120 * RATE
            or not np.isfinite(samples).all()):
        raise ValueError("Kokoro returned invalid narration samples.")
    peak = np.max(np.abs(samples))
    if peak <= .001:
        raise ValueError("Kokoro returned silent narration.")
    return np.round(samples * (24000 / peak)).astype("<i2").tobytes()


def cached_pcm(file):
    try:
        with file.open("rb") as stream:
            digest = stream.read(32)
            audio = stream.read(2 * 120 * RATE + 1)
        if (0 < len(audio) <= 2 * 120 * RATE and len(audio) % 2 == 0
                and hashlib.sha256(audio).digest() == digest):
            return audio
    except OSError:
        pass
    return None


def save_pcm(file, audio):
    file.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=file.parent, prefix=".pcm-", delete=False) as stream:
        pending = Path(stream.name)
        stream.write(hashlib.sha256(audio).digest())
        stream.write(audio)
    try:
        os.replace(pending, file)
    finally:
        pending.unlink(missing_ok=True)


def schedule(story, work, models, cache=None, versions=None, cache_max_mib=1024):
    if models is None:
        silent = [scene.get("duration_frames") or max(66, round(len(scene["line"].split()) / 2.7 * FPS))
                  for scene in story["scenes"]]
        if sum(silent) > MAX_STORY_FRAMES:
            raise ValueError("Keep the production under two minutes.")
        return silent, None, 0

    frame_samples = RATE // FPS
    narrator = None
    rendered_lines = {}
    frames = []
    reused = 0
    target = work / "narration.wav"
    with wave.open(str(target), "wb") as stream:
        stream.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
        for index, scene in enumerate(story["scenes"], 1):
            line = scene["line"]
            file = None
            if cache is not None:
                inputs = json.dumps([MODEL_HASHES, versions, sha256(Path(__file__)), line], sort_keys=True)
                key = hashlib.sha256(inputs.encode()).hexdigest()
                file = cache / (key + ".pcm")
            audio = rendered_lines.get(line)
            if audio is None and file is not None:
                audio = cached_pcm(file)
            if audio is None:
                if narrator is None:
                    narrator = synthesizer(models)
                audio = pcm_for_line(narrator, line)
                if file is not None:
                    try:
                        with quota(cache.parent, cache_max_mib, len(audio) + 32) as allowed:
                            if allowed:
                                save_pcm(file, audio)
                    except OSError:
                        pass
            else:
                reused += 1
            rendered_lines[line] = audio
            minimum = math.ceil((len(audio) / (2 * RATE) + .42) * FPS)
            count = scene.get("duration_frames", minimum)
            if count < minimum:
                raise ValueError(f"Scene {index} needs at least {minimum} frames for its narration. "
                                 "Extend the scene or shorten its narration.")
            frames.append(count)
            if sum(frames) > MAX_STORY_FRAMES:
                raise ValueError("Keep the production under two minutes.")
            clip = b"\0" * (2 * round(.16 * RATE)) + audio
            stream.writeframes(clip.ljust(2 * count * frame_samples, b"\0"))
    return frames, target, reused


def timecode(frame):
    seconds, millis = divmod(round(frame * 1000 / FPS), 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}.{millis:03}"


def write_captions(folder, story, scene_frames):
    cues = ["WEBVTT", ""]
    start = 0
    for scene, duration in zip(story["scenes"], scene_frames, strict=True):
        cues.extend((f"{timecode(start)} --> {timecode(start + duration)}",
                     " ".join(scene["line"].replace("-->", "→").split()), ""))
        start += duration
    (folder / "captions.vtt").write_text("\n".join(cues) + "\n", encoding="utf-8")
