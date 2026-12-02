"""Verify that an actual interrupted Blender render resumes from verified frames."""
from http.client import HTTPConnection
from importlib.resources import files
import json
from pathlib import Path
import sys
import subprocess
from threading import Thread
from time import monotonic, sleep

from stickloom.media import executable, run
from stickloom.studio import StudioServer


def request(server, route, payload=None):
    connection = HTTPConnection("127.0.0.1", server.server_port, timeout=10)
    try:
        options = {"Content-Type": "application/json", "Origin": server.origin}
        connection.request("GET" if payload is None else "POST", route,
                           None if payload is None else json.dumps(payload), options)
        response = connection.getresponse()
        result = json.loads(response.read())
        if response.status >= 400:
            raise ValueError(result)
        return result
    finally:
        connection.close()


def until(action, max_seconds=90):
    expires = monotonic() + max_seconds
    while monotonic() < expires:
        result = action()
        if result:
            return result
        sleep(.12)
    raise TimeoutError("Expected Blender job state was not reached.")


def main():
    root = Path(sys.argv[1]).resolve()
    root.mkdir()
    project = json.loads(files("stickloom").joinpath("examples", "cam-and-follower.json").read_bytes())
    project["timeline"]["frames"] = 90
    with StudioServer(0, root, None) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            job = request(server, "/api/render", {"document": json.dumps(project), "composition": "landscape",
                                                  "profile": "preview"})
            id_ = job["id"]
            jobs = root / "jobs" / id_
            endpoint = f"/api/jobs/{id_}"
            before = until(lambda: list(jobs.rglob("frame-0005.png")) if server.jobs.process is not None
                           and server.jobs.process.poll() is None else None)
            request(server, f"{endpoint}/cancel", {})
            until(lambda: request(server, endpoint)["state"] == "cancelled")
            receipt = next(jobs.rglob("frames-receipt.json"))
            saved = len(json.loads(receipt.read_text())["sha256"])
            assert 5 <= saved < 90, (saved,before)
            request(server, f"{endpoint}/recover", {})
            job = until(lambda: value if (value := request(server, endpoint))["state"] in ("complete","failed") else None)
            assert job["state"] == "complete", job
            result=json.loads(next(jobs.rglob("latest.json")).read_text())
            assert result["reused_frames"] == saved
            assert result["rendered_frames"] + result["reused_frames"] == 90
            control_project = root / "control.json"
            control_project.write_text(json.dumps(project), encoding="utf-8")
            control = root / "control"
            cold = subprocess.check_output([sys.executable, "-B", "-m", "stickloom.cli", "3d", "--output",
                                            control, "run", control_project], timeout=90, text=True)
            baseline = [json.loads(line) for line in cold.splitlines() if line.startswith("{")][-1]
            ffmpeg = executable("ffmpeg")
            def decoded(movie):
                return run([ffmpeg, "-v", "error", "-xerror", "-threads", "1", "-i", movie,
                            "-an", "-pix_fmt", "yuv420p", "-f", "hash", "-"],120).decode().strip()
            checksum = decoded(jobs/"blender"/result["movie"])
            assert checksum == decoded(control/baseline["movie"])
            evidence = {"frames":90,"reused":saved,"rendered_after_resume":result["rendered_frames"],
                        "state":job["state"],"artifact":result["movie"],"decoded_video":checksum,
                        "matches_uninterrupted":True}
            (root/"recovery.json").write_text(json.dumps(evidence,indent=2)+"\n")
            print(json.dumps(evidence),flush=True)
        finally:
            server.shutdown()
            server.jobs.close()
            worker.join(timeout=10)


if __name__ == "__main__":
    main()
