"""Resolve the capture's wall-clock frame zero against the actual renderer start."""
from datetime import datetime
from math import isfinite


def timestamp(utc):
    value = datetime.fromisoformat(utc.replace("Z", "+00:00"))
    if value.tzinfo is None:
        raise ValueError("A synchronized timestamp must include a time zone.")
    return value.timestamp()


def alignment(clock, started_utc, measured_seconds, decoded_frames, fps=30):
    first = clock.get("first_frame_epoch_s")
    last = clock.get("last_frame_epoch_s")
    if (first is None or last is None or not isfinite(first) or not isfinite(last)
            or clock["timestamped_browser_frames"] < 2 or last <= first):
        raise ValueError("The recording lacks browser frame clock anchors.")
    elapsed = timestamp(started_utc) - first
    duration = decoded_frames / fps
    start_frame = round(elapsed * fps)
    if elapsed < 0 or elapsed + measured_seconds > min(duration, last - first) + 1 / fps:
        raise ValueError("The captured screen does not bracket the measured render in real time.")
    return {
        "source_fps": fps,
        "lead_in_frames": start_frame,
        "render_started_utc": started_utc,
        "render_seconds": measured_seconds,
        "frame_zero_epoch_s": first,
        "start_rounding_error_s": start_frame / fps - elapsed,
        "source_duration_s": duration,
        "timing_source": "Chromium frame-swap timestamp and measured process start",
    }
