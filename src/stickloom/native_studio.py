"""Run the packaged Windows Studio and own its subprocess tree."""
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
from queue import Empty, Queue
import socket
import subprocess
import sys
from threading import Thread

from .media import executable


class BasicJobLimits(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                ("flags", wintypes.DWORD), ("minimum_working_set", ctypes.c_size_t),
                ("maximum_working_set", ctypes.c_size_t), ("active_processes", wintypes.DWORD),
                ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
                ("scheduling", wintypes.DWORD)]


class JobLimits(ctypes.Structure):
    _fields_ = [("basic", BasicJobLimits), ("io_counters", ctypes.c_uint64 * 6),
                ("process_memory", ctypes.c_size_t), ("job_memory", ctypes.c_size_t),
                ("peak_process_memory", ctypes.c_size_t), ("peak_job_memory", ctypes.c_size_t)]


class WindowsJob:
    def __init__(self):
        self.kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        self.kernel.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        self.kernel.CreateJobObjectW.restype = wintypes.HANDLE
        self.kernel.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        self.kernel.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        self.kernel.OpenProcess.restype = wintypes.HANDLE
        self.kernel.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self.kernel.CloseHandle.argtypes = [wintypes.HANDLE]

        self.handle = self.kernel.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = JobLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.kernel.SetInformationJobObject(self.handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def assign(self, pid):
        process = self.kernel.OpenProcess(0x0101, False, pid)  # PROCESS_SET_QUOTA | PROCESS_TERMINATE
        if not process:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            if not self.kernel.AssignProcessToJobObject(self.handle, process):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            self.kernel.CloseHandle(process)

    def close(self):
        self.kernel.CloseHandle(self.handle)


def selected_port(port):
    if port:
        if not 1 <= port <= 65535:
            raise ValueError("Choose a local TCP port between 1 and 65535.")
        return port
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def wait_for_listener(server, origin):
    events = Queue()

    def watch():
        for line in server.stderr:
            if f"Server running at `{origin}`." in line:
                events.put(True)
            else:
                print(line.rstrip(), file=sys.stderr)
        events.put(False)

    Thread(target=watch, name="StickLoom native startup", daemon=True).start()
    try:
        if not events.get(timeout=20):
            raise ValueError("Native Studio exited before listening. Check the local workspace and port.")
    except Empty as error:
        raise ValueError("Native Studio did not start within 20 seconds.") from error


def launch(configured, workspace, port, models, open_browser, stop_file=None):
    if os.name != "nt":
        raise ValueError("The packaged native Studio currently targets Windows.")
    binary = executable("studio_native", configured)
    port = selected_port(port)
    origin = f"http://127.0.0.1:{port}"
    env = {**os.environ, "STICKLOOM_STUDIO_PORT": str(port), "STICKLOOM_STUDIO_PYTHON": sys.executable,
           "STICKLOOM_STUDIO_WORKSPACE": str(Path(workspace).resolve())}
    env.pop("STICKLOOM_STUDIO_MODELS", None)
    if models is not None:
        env["STICKLOOM_STUDIO_MODELS"] = str(models.resolve())
    job = WindowsJob()
    server = None
    try:
        server = subprocess.Popen([binary], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8", errors="replace", env=env)
        job.assign(server.pid)
        wait_for_listener(server, origin)
        print(origin, flush=True)
        if callable(open_browser):
            open_browser(origin)
        elif open_browser:
            import webbrowser
            webbrowser.open(origin)
        if stop_file:
            while not stop_file.exists():
                try:
                    return server.wait(timeout=.5)
                except subprocess.TimeoutExpired:
                    continue
            return 0
        return server.wait()
    except KeyboardInterrupt:
        if server is not None:
            try:
                return server.wait(timeout=20)
            except subprocess.TimeoutExpired:
                return 130
        return 130
    finally:
        job.close()
        if server is not None and server.poll() is None:
            try:
                server.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait(timeout=5)
