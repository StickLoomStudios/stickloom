"""Studio narration diagnostics driven by the same local speech as rendering."""
import hashlib
import json
import math
import re
from unicodedata import name

from . import contracts, narration_guidance, voice
from .threed.engine import finishing


def estimate_seconds(text):
    # English planning only. Word counts are unreliable for e.g. unsegmented scripts.
    if any(char.isalpha() and "LATIN" not in name(char, "") for char in text):
        return None
    words = re.findall(r"[^\W_]+(?:['’][^\W_]+)*", text, flags=re.UNICODE)
    expanded = sum(
        max(2, len(word)) if word.isdecimal() or (len(word) > 1 and word.isupper())
        else 1.5 if len(word) >= 10 else 1
        for word in words
    )
    stops = len(re.findall(r"[,;:]+|[.!?…]+(?=\s+\S)", text))
    return expanded / narration_guidance.ENGLISH_WORDS_PER_SECOND + \
        narration_guidance.ENGLISH_PAUSE_RESERVE + .3 * stops


def document_key(text, profile):
    return hashlib.sha256(json.dumps([text, profile]).encode()).hexdigest()


def source_lines(engine, document):
    if engine == "2d":
        for index, scene in enumerate(document["scenes"]):
            yield ["scenes", index, "line"], scene["title"], scene["line"], scene.get("duration_frames")
    else:
        for index, cue in enumerate(document.get("audio", {}).get("cues", [])):
            yield ["audio", "cues", index, "text"], f"Cue {index + 1}", cue["text"], cue["end"] - cue["start"] + 1


def check(engine, document, profile, models, root, *, measure):
    diagram = engine == "2d" and document.get("composition") != "full_canvas"
    if engine == "3d" and (document.get("audio", {}).get("voice") != "puck"
                           or not document["profiles"][profile].get("narration", True)
                           or not document["audio"].get("cues")):
        return {"mode": "off", "rows": [], "message": "This profile has no active Puck narration cues."}
    fps = voice.FPS if engine == "2d" else document["timeline"]["fps"]
    margin = voice.NARRATION_MARGIN if engine == "2d" else finishing.CUE_MARGIN
    speech = None
    read = None
    unavailable = ""
    if measure:
        try:
            if models is None:
                raise ValueError("Kokoro is needed for measured narration. Install the optional local narration assets in StickLoom setup.")
            if engine == "2d":
                paths, versions = voice.check_model(models)
                speech, read = voice.speech_reader(paths, root / "svg-cache" / "speech", versions)
            else:
                speech, read = finishing.speech_reader(models, root / "svg-cache" / "speech-3d")
        except (ImportError, OSError, ValueError) as error:
            unavailable = str(error)
    mode = "measured" if read is not None else "estimate"
    rows = []
    for path, title, text, frames in source_lines(engine, document):
        window = None if frames is None else max(0, frames / fps - margin)
        seconds, speed, error = estimate_seconds(text), None, ""
        fits_cue = False
        if read is not None:
            try:
                if engine == "2d":
                    seconds = len(read(text)) / (2 * voice.RATE)
                else:
                    seconds, speed, samples, _ = read(text, frames / fps - margin)
                    fits_cue = samples is not None
            except Exception as failure:
                seconds, error = None, str(failure)
        required = None if seconds is None else (
            voice.minimum_frames(seconds) if engine == "2d" else math.ceil((seconds + margin) * fps - 1e-9)
        )
        if fits_cue:
            required = min(required, frames)
        over = None if required is None or frames is None else max(0, required - frames)
        status = ("error" if error else "unknown" if seconds is None else "over" if over else
                  "auto" if frames is None else "fits")
        rows.append({"path": path, "title": title, "text": text, "frames": frames, "speech_window": window,
                     "seconds": seconds, "required_frames": required, "over_frames": over, "speed": speed,
                     "status": status, "error": error})
    total = sum(row["frames"] if row["frames"] is not None else (row["required_frames"] or 0) for row in rows)
    total_over = max(0, total - contracts.MAX_STORY_FRAMES) if engine == "2d" else 0
    repairable = [] if diagram or mode != "measured" else [
        row["path"] for row in rows if row["frames"] is not None and row["status"] in {"over", "error"}
    ]
    return {"mode": mode, "rows": rows, "fps": fps, "margin": margin, "unavailable": unavailable,
            "repairable": repairable, "diagram": diagram, "total_over": total_over,
            "reused": speech.reused if speech is not None else 0}


def validate_repair(original, revised, paths):
    """Allow only the measured conflict fields, before any library write."""
    if not paths:
        raise ValueError("Run a measured narration check with repairable lines first.")
    if not isinstance(revised, str) or len(revised.encode("utf-8")) > contracts.MAX_BYTES:
        raise ValueError("Paste an edited project under 2 MB.")
    source, candidate = (json.loads(text.lstrip("\ufeff"), object_pairs_hook=contracts.unique_members)
                         for text in (original, revised))
    changed = False
    for path in paths:
        before, after = source, candidate
        try:
            for key in path[:-1]:
                before, after = before[key], after[key]
            key = path[-1]
            if not isinstance(after[key], str):
                raise TypeError
            changed |= before[key] != after[key]
            after[key] = before[key]
        except (KeyError, IndexError, TypeError):
            raise ValueError("Keep all original scenes and cues in their original order.") from None
    canonical = lambda value: json.dumps(value, sort_keys=True, ensure_ascii=False)
    if canonical(source) != canonical(candidate):
        raise ValueError("The revision changes fields outside the listed narration lines. Keep all artwork, animation, timing and unaffected narration.")
    if not changed:
        raise ValueError("The revision leaves the selected narration unchanged.")
