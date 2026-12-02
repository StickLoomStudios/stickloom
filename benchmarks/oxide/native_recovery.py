"""Exercise Windows process-tree ownership and interrupted job recovery on an owned workspace."""
from contextlib import contextmanager
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter, sleep

from baseline import media_info, save
from studio_contract import job, post, send


@contextmanager
def launch(python, folder, workspace, env):
    folder.mkdir()
    log = folder / "launcher.log"
    with log.open("wb", buffering=0) as output:
        child = subprocess.Popen([python, "-I", "-B", "-m", "stickloom.cli", "studio",
                                  "--workspace", workspace, "--port", "0"], cwd=folder, env=env,
                                 stdin=subprocess.DEVNULL, stdout=output, stderr=subprocess.STDOUT,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        try:
            until = perf_counter() + 20
            while perf_counter() < until and child.poll() is None:
                line = re.search(r"^http://127\.0\.0\.1:\d+$", log.read_text(encoding="utf-8"), re.M)
                if line:
                    yield child, line[0]
                    return
                sleep(.04)
            raise ValueError(f"The isolated launcher did not listen. See {log}.")
        finally:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)


def rendering(base, identifier):
    until = perf_counter() + 15
    while perf_counter() < until:
        value = send(base, f"/api/jobs/{identifier}").json()
        if value["state"] == "rendering":
            return value
        if value["state"] in {"failed", "complete", "cancelled"}:
            raise ValueError(f"The job reached {value['state']} before interrupting it.")
        sleep(.03)
    raise TimeoutError("No active rendering state was reported.")


def verify(args):
    import psutil

    root = args.output.resolve()
    root.mkdir()
    workspace = root / "projects"
    env = {**os.environ, "STICKLOOM_STUDIO_NATIVE": str(args.studio.resolve(strict=True)),
           "STICKLOOM_FFMPEG": str(args.ffmpeg.resolve(strict=True)),
           "STICKLOOM_FFPROBE": str(args.ffprobe.resolve(strict=True)),
           "STICKLOOM_RASTER_MODE": "compatibility"}
    payload = {"document": args.fixture.read_text(encoding="utf-8"), "orientation": "horizontal",
               "resolution": "720p", "narration": False}
    with launch(args.python, root / "first", workspace, env) as (process, address):
        reply = post(address, "/api/render", payload)
        assert reply.code == 202, reply
        identifier = reply.json()["id"]
        active = rendering(address, identifier)
        owned = psutil.Process(process.pid).children(recursive=True)
        assert any(child.name().casefold() == "stickloom-studio.exe" for child in owned)
        process.kill()
        process.wait(timeout=6)
        _, surviving = psutil.wait_procs(owned, timeout=10)
        assert not surviving, f"Owned child processes survived: {[p.pid for p in surviving]}"

    with launch(args.python, root / "restart", workspace, env) as (_, address):
        resumed = send(address, f"/api/jobs/{identifier}").json()
        assert resumed["state"] == "interrupted", resumed
        response = post(address, f"/api/jobs/{identifier}/recover", {})
        assert response.code == 200, response
        finished = job(address, identifier, timeout=90)
        assert finished["state"] == "complete", finished
        for suffix, name in (("video", "film.mp4"), ("captions", "captions.vtt")):
            response = send(address, f"/api/jobs/{identifier}/{suffix}", timeout=20)
            assert response.code == 200, response
            (root / name).write_bytes(response.body)
    movie = media_info(args.ffmpeg, args.ffprobe, root / "film.mp4", 450, (1280, 720), False)
    save(root / "recovery.json", {"id": identifier, "interrupted_while": active["state"],
        "after_restart": resumed["state"], "after_recovery": finished["state"],
        "owned_children_stopped": len(owned), "media": movie})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for label in ("python", "studio", "ffmpeg", "ffprobe", "fixture", "output"):
        cli.add_argument(label, type=Path)
    cli.add_argument("--telemetry-deps", type=Path, required=True)
    args = cli.parse_args()
    sys.path.insert(0, str(args.telemetry_deps.resolve(strict=True)))
    verify(args)


if __name__ == "__main__":
    main()
