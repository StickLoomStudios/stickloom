"""Verify the pinned Laravel Rust executable on an actual Windows loopback listener."""
from __future__ import annotations

import argparse
import ctypes
from pathlib import Path
import os
import socket
import subprocess
import sys
from time import perf_counter, sleep

from baseline import digest, save
from studio_contract import check, post, send


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def send_console_interrupt(pid):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.FreeConsole()
    if not kernel.AttachConsole(pid):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if not kernel.SetConsoleCtrlHandler(None, True):
            raise ctypes.WinError(ctypes.get_last_error())
        if not kernel.GenerateConsoleCtrlEvent(0, 0):
            raise ctypes.WinError(ctypes.get_last_error())
        sleep(.2)
    finally:
        kernel.FreeConsole()


def interrupt_console_process(pid):
    subprocess.run([sys.executable, "-B", __file__, "--interrupt-owned-process", str(pid)],
                   stdin=subprocess.DEVNULL, check=True, timeout=10,
                   creationflags=subprocess.CREATE_NO_WINDOW)


def wait_ready(base, child, start):
    for _ in range(200):
        if child.poll() is not None:
            raise RuntimeError(f"Native Studio stopped before startup, exit {child.returncode}.")
        try:
            reply = send(base, "/health", timeout=.25)
        except OSError:
            sleep(.012)
            continue
        if reply.code == 200 and reply.json() == {"status": "ready", "framework": "laravel-rust"}:
            return perf_counter() - start
        raise ValueError("The listener did not identify the pinned Studio prototype.")
    raise TimeoutError("The owned Windows process did not start its Laravel HTTP server.")


def validate(base, source):
    front = send(base, "/")
    assert front.code == 200 and front.body == (source / "index.html").read_bytes()
    headers = {key.lower(): value for key, value in front.headers.items()}
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["cache-control"] == "no-store"

    for name in ("studio.css", "studio.mjs", "lantern-hero.webp"):
        asset = send(base, "/" + name)
        assert asset.code == 200 and asset.body == (source / name).read_bytes(), name
    assert send(base, "/", headers={"Host": "example.test"}).code == 403
    assert send(base, "/health", headers={"Host": "localhost"}).code == 403
    route = "/api/compatibility"
    text = {"title": "Twilight over the estuary"}
    assert post(base, route, text, Origin="http://example.test").code == 403
    assert post(base, route, text, **{"Content-Type": "text/plain"}).code == 403
    accepted = post(base, route, text, Accept="application/json")
    assert accepted.code == 200 and accepted.json() == text, accepted
    missing = post(base, route, {"title": ""}, Accept="application/json")
    assert missing.code == 422 and "title" in missing.json()["errors"], missing
    large = post(base, route, {"title": "a" * 121}, Accept="application/json")
    assert large.code == 422 and "title" in large.json()["errors"], large


def run(executable, output, source, fixture):
    import psutil

    port = free_port()
    base = f"http://127.0.0.1:{port}"
    output.mkdir()
    with (output / "stdout.log").open("wb") as stdout, (output / "stderr.log").open("wb") as stderr:
        info = subprocess.STARTUPINFO()
        info.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        info.wShowWindow = subprocess.SW_HIDE
        env = {**os.environ, "STICKLOOM_STUDIO_PORT": str(port), "SERVER_HOST": "203.0.113.1"}
        if fixture is not None:
            env["STICKLOOM_STUDIO_WORKSPACE"] = str(output / "workspace")
        started = perf_counter()
        child = subprocess.Popen([executable], cwd=output, stdin=subprocess.DEVNULL,
            stdout=stdout, stderr=stderr, creationflags=subprocess.CREATE_NEW_CONSOLE,
            startupinfo=info, env=env)
        try:
            ready = wait_ready(base, child, started)
            listeners = [list(conn.laddr) for conn in psutil.Process(child.pid).net_connections(kind="tcp")
                         if conn.status == psutil.CONN_LISTEN]
            assert listeners == [["127.0.0.1", port]], listeners
            validate(base, source)
            if fixture is not None:
                contract = check(base, fixture.read_text(encoding="utf-8"))
                save(output / "studio-contract.json", contract)
            before_shutdown = perf_counter()
            interrupt_console_process(child.pid)
            status = child.wait(timeout=10)
            shutdown_seconds = perf_counter() - before_shutdown
            assert status == 0, status
            with socket.socket() as probe:
                assert probe.connect_ex(("127.0.0.1", port)) != 0
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=5)
    save(output / "native-windows.json", {
        "binary_sha256": digest(executable), "binary_bytes": executable.stat().st_size,
        "listener": listeners[0], "startup_to_health_seconds": ready,
        "shutdown_seconds_including_interrupt_dispatch": shutdown_seconds,
        "exit_after_ctrl_c": status, "frontend_files_byte_identical": 4,
        "typed_validation": True, "local_origin_and_host_checks": True,
    })


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--interrupt-owned-process":
        send_console_interrupt(int(sys.argv[2]))
        return
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("executable", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--telemetry-deps", type=Path, required=True)
    cli.add_argument("--fixture", type=Path, help="Run the complete render contract through the configured worker.")
    args = cli.parse_args()
    sys.path.insert(0, str(args.telemetry_deps.resolve(strict=True)))
    source = Path(__file__).resolve().parents[2] / "src/stickloom/studio_assets"
    run(args.executable.resolve(strict=True), args.output.resolve(), source, args.fixture)


if __name__ == "__main__":
    main()
