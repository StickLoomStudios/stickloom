"""Find and invoke user-installed media tools."""
import hashlib
import os
from pathlib import Path
import subprocess
from time import monotonic


def executable(name, configured=None):
    override = configured or os.getenv(f"STICKLOOM_{name.upper()}")
    if override:
        path = Path(override).expanduser()
        if path.is_absolute() and path.is_file() and (os.name != "nt" or path.suffix.lower() == ".exe"):
            return path.resolve()
        raise ValueError(f"Set STICKLOOM_{name.upper()} to an absolute executable path.")
    binary = name + ".exe" if os.name == "nt" else name
    for folder in os.get_exec_path():
        directory = Path(folder.strip('"'))
        if directory.is_absolute() and directory.resolve() != Path.cwd():
            path = directory / binary
            if path.is_file() and os.access(path, os.X_OK):
                return path.resolve()
    raise ValueError(f"Install {name}, add it to PATH, or set STICKLOOM_{name.upper()}.")


def job_cancel_file():
    path = os.getenv("STICKLOOM_JOB_CANCEL_FILE")
    return Path(path) if path else None


def report_progress(phase):
    path = os.getenv("STICKLOOM_JOB_PROGRESS_FILE")
    if path:
        try:
            Path(path).write_text(phase, encoding="ascii")
        except OSError:
            pass


def collect_until_cancelled(command, timeout, marker):
    deadline = monotonic() + timeout
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, creationflags=flags) as process:
        try:
            while True:
                if marker.is_file():
                    raise KeyboardInterrupt
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(command, timeout)
                try:
                    stdout, stderr = process.communicate(timeout=min(.25, remaining))
                    return subprocess.CompletedProcess(command, process.returncode, stdout, stderr)
                except subprocess.TimeoutExpired:
                    pass
        except BaseException:
            if process.poll() is None:
                process.kill()
                process.wait(timeout=10)
            raise


def run(command, timeout=60):
    marker = job_cancel_file()
    result = collect_until_cancelled(command, timeout, marker) if marker else subprocess.run(
        command, capture_output=True, timeout=timeout, stdin=subprocess.DEVNULL,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if result.returncode:
        message = result.stderr.decode("utf-8", errors="replace").strip()[-1800:]
        raise ValueError(f"{Path(command[0]).name} failed ({result.returncode}). {message}")
    return result.stdout


def ffmpeg_capabilities(ffmpeg):
    decoders = run([ffmpeg, "-hide_banner", "-decoders"]).decode(errors="replace")
    encoders = run([ffmpeg, "-hide_banner", "-encoders"]).decode(errors="replace")
    return {"librsvg": "librsvg" in decoders, "libx264": "libx264" in encoders, "aac": " AAC " in encoders,
            "ffv1": " ffv1 " in decoders and " ffv1 " in encoders}


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
