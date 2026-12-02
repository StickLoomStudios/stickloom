"""Inspect and bound writes to a dedicated 2D cache."""
from contextlib import contextmanager
from pathlib import Path
import os
import re

KEY = re.compile("[0-9a-f]{64}")
MIB = 1024 * 1024


def info(root):
    report = {"movies": 0, "pictures": 0, "speech_clips": 0, "bytes": 0}
    for group, kind, filename in (("exports", "movies", "film.mp4"), ("pictures", "pictures", "picture.mkv")):
        for entry in (root / group).glob("*"):
            if not KEY.fullmatch(entry.name) or not entry.is_dir() or entry.is_symlink() or entry.is_junction():
                continue
            for name in (filename, "receipt.json"):
                path = entry / name
                try:
                    if path.is_file():
                        report["bytes"] += path.stat().st_size
                        report[kind] += int(name == filename)
                except FileNotFoundError:
                    pass
    for path in (root / "speech").glob("*.pcm"):
        if KEY.fullmatch(path.stem):
            try:
                if path.is_file():
                    report["bytes"] += path.stat().st_size
                    report["speech_clips"] += 1
            except FileNotFoundError:
                pass
    return report


@contextmanager
def quota(root, max_mib, new_bytes):
    """Serialize cooperating writers when checking a user-selected cache cap."""
    if new_bytes > max_mib * MIB:
        yield False
        return
    root.mkdir(parents=True, exist_ok=True)
    path = root / ".write.lock"
    with path.open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            msvcrt.locking(stream.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX)
        try:
            yield info(root)["bytes"] + new_bytes <= max_mib * MIB
        finally:
            if os.name == "nt":
                stream.seek(0)
                msvcrt.locking(stream.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(stream.fileno(), fcntl.LOCK_UN)
