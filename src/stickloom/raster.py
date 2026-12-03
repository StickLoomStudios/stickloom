"""Interleave bounded librsvg decoders into a single deterministic x264 stream."""
from contextlib import ExitStack
import json
import os
import subprocess
from threading import Event, Timer
from time import perf_counter

from .media import job_cancel_file


def logical_cpus():
    if os.name == "nt":
        import ctypes
        from ctypes import wintypes

        kernel = ctypes.WinDLL("kernel32")
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        kernel.GetProcessAffinityMask.argtypes = (
            wintypes.HANDLE, ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_size_t)
        )
        process, system = ctypes.c_size_t(), ctypes.c_size_t()
        if kernel.GetProcessAffinityMask(kernel.GetCurrentProcess(), ctypes.byref(process), ctypes.byref(system)):
            return process.value.bit_count()
    elif hasattr(os, "sched_getaffinity"):
        return len(os.sched_getaffinity(0))
    return os.cpu_count() or 1


def available_bytes():
    if os.name != "nt":
        return None
    import ctypes

    class MemoryStatus(ctypes.Structure):
        _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                    ("total_phys", ctypes.c_uint64), ("avail_phys", ctypes.c_uint64),
                    ("total_page", ctypes.c_uint64), ("avail_page", ctypes.c_uint64),
                    ("total_virtual", ctypes.c_uint64), ("avail_virtual", ctypes.c_uint64),
                    ("avail_extended_virtual", ctypes.c_uint64)]

    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    return status.avail_phys if ctypes.WinDLL("kernel32").GlobalMemoryStatusEx(ctypes.byref(status)) else None


def native_workers(size, cpus, available):
    # Keep at least one lane, accounting for the live pixmap and queued frame.
    workers = min(4, max(1, cpus - 2))
    if available is not None:
        bytes_per_lane = 64 * 1024**2 + size[0] * size[1] * 12
        workers = min(workers, max(1, (available - 256 * 1024**2) // bytes_per_lane))
    return workers


class NativeRasterError(ValueError):
    """The configured SVG renderer or its consumer could not finish."""


def svg_input(ffmpeg, work, size, fps):
    width, height = size
    return [ffmpeg, "-nostdin", "-v", "error", "-filter_threads", "1",
            "-protocol_whitelist", "file,pipe", "-framerate", str(fps), "-c:v", "librsvg",
            "-width", str(width), "-height", str(height), "-i", work/"frame_%05d.svg"]


def x264_output(movie, narration, count, threads, fps=None):
    audio = (["-i", narration, "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "96k"]
             if narration else ["-an"])
    timeline = ["-vf", f"settb=AVTB,setpts=N/({fps}*TB)", "-r", str(fps)] if fps else []
    return audio + timeline + ["-frames:v", str(count), "-c:v", "libx264", "-threads", str(threads),
                    "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", movie]


def stop(proc):
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=10)


def native_pipe(native, ffmpeg, work, output_args, size, count, fps, workers=4, timeout=900):
    width, height = size
    start = perf_counter()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    marker = job_cancel_file()
    if marker is not None and marker.is_file():
        raise KeyboardInterrupt
    with ExitStack() as cleanup, (work / "native-pipe.log").open("w+b") as errors:
        try:
            producer = subprocess.Popen([native, work, str(width), str(height), str(count), str(workers)],
                                        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=errors,
                                        creationflags=flags)
            cleanup.callback(stop, producer)
            command = [ffmpeg, "-nostdin", "-v", "error", "-filter_threads", "1", "-f", "rawvideo",
                       "-pixel_format", "rgba", "-video_size", f"{width}x{height}",
                       "-framerate", str(fps), "-i", "pipe:0"] + output_args
            try:
                encoder = subprocess.Popen(command, stdin=producer.stdout, stdout=subprocess.DEVNULL,
                                           stderr=errors, creationflags=flags)
            finally:
                producer.stdout.close()
            cleanup.callback(stop, encoder)
            while encoder.poll() is None or producer.poll() is None:
                if marker is not None and marker.is_file():
                    raise KeyboardInterrupt
                if perf_counter() - start >= timeout:
                    raise NativeRasterError("The native SVG pipeline timed out.")
                waiting = encoder if encoder.poll() is None else producer
                try:
                    waiting.wait(timeout=.15)
                except subprocess.TimeoutExpired:
                    continue
            if encoder.returncode or producer.returncode:
                raise NativeRasterError("The native SVG renderer or encoder stopped early.")
        except (OSError, subprocess.SubprocessError, NativeRasterError) as error:
            errors.seek(0, os.SEEK_END)
            errors.seek(max(0, errors.tell() - 1400))
            detail = errors.read().decode(errors="replace").strip()
            raise NativeRasterError(detail or str(error)) from error
        errors.seek(0)
        lines = errors.read().decode(errors="replace").splitlines()
        try:
            timings = json.loads(lines[-1]) if lines else {}
        except ValueError:
            timings = {}
        return perf_counter() - start, timings


def stream_encode(ffmpeg, work, movie, narration, size, count, fps, threads, timeout=900):
    width, height = size
    frame_size = width * height * 3 // 2
    lanes = [work / f"lane-{i}" for i in range(2)]
    start = perf_counter()
    for lane, folder in enumerate(lanes):
        folder.mkdir()
        for index in range(lane, count, 2):
            os.link(work/f"frame_{index:05d}.svg", folder/f"frame_{index//2:05d}.svg")
    layout = perf_counter() - start
    processes = []
    expired = Event()

    def kill_if_late():
        expired.set()
        for process in processes:
            if process.poll() is None:
                process.kill()

    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    started = perf_counter()
    with ExitStack() as stack, (work / "raster.log").open("w+b") as errors:
        def launch(args, **kwargs):
            proc = subprocess.Popen(args, stderr=errors, creationflags=flags, **kwargs)
            processes.append(proc)
            stack.callback(stop, proc)
            return proc
        watchdog = Timer(timeout, kill_if_late)
        watchdog.daemon = True
        watchdog.start()
        stack.callback(watchdog.cancel)
        decoders = []
        try:
            encoder = launch([ffmpeg, "-nostdin", "-y", "-v", "error", "-filter_threads", "1",
                              "-f", "rawvideo", "-pixel_format", "yuv420p",
                              "-video_size", f"{width}x{height}", "-framerate", str(fps), "-i", "pipe:0"]
                             + x264_output(movie, narration, count, threads),
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
            for lane, folder in enumerate(lanes):
                length = len(range(lane, count, 2))
                proc = launch(svg_input(ffmpeg, folder, size, fps)
                              + ["-frames:v", str(length), "-an", "-threads", "1", "-c:v", "rawvideo",
                                 "-pix_fmt", "yuv420p", "-f", "rawvideo", "pipe:1"],
                              stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
                decoders.append(proc)
            with encoder.stdin:
                for index in range(count):
                    data = decoders[index % 2].stdout.read(frame_size)
                    if len(data) != frame_size:
                        raise ValueError(f"Raster worker stopped at frame {index + 1}.")
                    encoder.stdin.write(data)
            if any(proc.wait(timeout=30) for proc in (*decoders, encoder)) or expired.is_set():
                raise ValueError("Raster worker or encoder could not complete the film.")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            errors.seek(0, os.SEEK_END)
            errors.seek(max(0, errors.tell() - 1400))
            detail = errors.read().decode(errors="replace").strip()
            if expired.is_set():
                raise ValueError("The parallel render exceeded its time limit.") from error
            raise ValueError(detail or str(error)) from error
        finally:
            watchdog.cancel()
            for proc in decoders:
                proc.stdout.close()
    return perf_counter() - started, layout
