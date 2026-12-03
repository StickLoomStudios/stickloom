"""Loopback-only Studio routes, adapted from Factories' render workflow."""
from datetime import datetime, timezone
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
import json
import os
from pathlib import Path
from queue import Queue
import re
import secrets
import shutil
import signal
import sqlite3
import subprocess
import sys
from tempfile import mkdtemp, NamedTemporaryFile, TemporaryDirectory
from threading import Lock, Thread
from time import monotonic
from urllib.parse import urlsplit

from . import authoring, contracts, narration_check, twod, voice
from .project_library import LibraryConflict, WorkspaceLibrary, now

STATIC = {"/": ("index.html", "text/html"), "/studio.css": ("studio.css", "text/css"),
          "/studio.mjs": ("studio.mjs", "text/javascript"),
          "/library.mjs": ("library.mjs", "text/javascript"),
          "/authoring.mjs": ("authoring.mjs", "text/javascript"),
          "/apple-icon.svg": ("apple-icon.svg", "image/svg+xml"),
          "/brand-v1/stickloom.svg": ("apple-icon.svg", "image/svg+xml"),
          "/brand-v1/mark.svg": ("stickloom-mark.svg", "image/svg+xml"),
          "/brand-v1/favicon-16.png": ("favicon-16.png", "image/png"),
          "/brand-v1/favicon-32.png": ("favicon-32.png", "image/png"),
          "/brand-v1/apple-touch-icon.png": ("apple-touch-icon.png", "image/png"),
          "/brand-v1/stickloom.ico": ("stickloom-brand.ico", "image/x-icon"),
          "/lantern-hero.webp": ("lantern-hero.webp", "image/webp")}
JOB_ID = re.compile(r"[0-9a-f]{24}")
MAX_REQUEST = 4_100_000
EXAMPLE_DETAILS = {
    "lantern-current": ("2D", "Illustrated storytelling", "Follow a lantern through the moonlit estuary."),
    "the-last-ferry": ("2D", "Illustrated storytelling", "Follow a small ferry across the water before dawn."),
    "moon-phases": ("2D", "Science explainer", "Compare the Moon in its orbit with the view from Earth."),
    "planetary-gearbox": ("3D", "Mechanical assembly", "Assemble a gearbox and see how its carrier turns."),
    "transfer-loop": ("3D", "Physical systems", "Follow the water from a supply tank to a receiver."),
    "cutaway-drive": ("3D", "Mechanical cutaway", "See the moving parts inside a compact drive."),
    "full-canvas-reference": ("2D", "Motion design", "Track a sliding guide in a clean technical diagram."),
    "cam-and-follower": ("3D", "Mechanical motion", "Watch a turning cam lift its follower."),
    "native-reference": ("2D", "Narrated explainer", "Explain how a float follows changing water levels."),
}
PROGRESS = {
    "prepare": "Preparing your project",
    "speech": "Generating and aligning narration",
    "picture": "Rendering picture frames",
    "encode": "Encoding the finished film",
    "verify": "Checking the finished video",
}


def library():
    return {item.name[:-5]: item for item in files("stickloom").joinpath("examples").iterdir()
            if item.name.endswith(".json")}


def gallery():
    examples = library()
    return [{"id": key, "title": json.loads(examples[key].read_bytes())["title"],
             "engine": engine, "category": category, "summary": summary}
            for key, (engine, category, summary) in EXAMPLE_DETAILS.items() if key in examples]


def read_project(path, orientation):
    with path.open("rb") as stream:
        raw = stream.read(contracts.MAX_BYTES + 1)
    if len(raw) > contracts.MAX_BYTES:
        raise ValueError("Choose a project up to 2 MB.")
    document = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=contracts.unique_members)
    if isinstance(document, dict) and document.get("format") == "stickloom_montage_v1":
        raise ValueError("An ordered montage uses separate project files and renders through the StickLoom CLI. Open an individual clip in Studio.")
    if isinstance(document, dict) and document.get("format") == "stickloom_3d_v1":
        try:
            from .threed.engine.contract import load_input
        except ModuleNotFoundError as error:
            raise ValueError("Install stickloom[three-d] to open Blender projects.") from error
        data = load_input(path)["document"]
        return "3d", data
    return "2d", contracts.load_story(path, orientation)


def storyboard(engine, document):
    if engine == "2d":
        return [dict(title=s["title"], detail=s["line"]) for s in document["scenes"]]
    composition, = list(document["compositions"].values())[:1]
    return [dict(title=shot.get("title", shot["camera"]), detail=f"Frame {shot['start']}")
            for shot in composition["shots"]]


def inspect_document(text, orientation=None):
    if not isinstance(text, str) or len(text.encode("utf-8")) > contracts.MAX_BYTES:
        raise ValueError("Choose a UTF-8 project under 2 MB.")
    with TemporaryDirectory(prefix="stickloom-studio-check-") as folder:
        document = Path(folder) / "project.json"
        document.write_text(text, encoding="utf-8", newline="\n")
        return read_project(document, orientation)


def source_key(document):
    return sha256(document.encode("utf-8")).hexdigest()


def render_context(job):
    blender = job.get("engine") == "3d"
    return {
        "source_key": job["source_key"], "library_version": job.get("library_version"),
        "orientation": job.get("composition" if blender else "orientation"),
        "profile": job.get("profile" if blender else "resolution"),
        "narration": bool(job.get("narration")), "elapsed_seconds": job.get("elapsed_seconds"),
    }


def project_action(path, payload, jobs):
    if path == "/api/narration-check" and "check_id" in payload:
        return 200, "application/json", jobs.narration_status(payload["check_id"])
    text = payload["document"]
    orientation = payload.get("orientation", "horizontal")
    if orientation not in contracts.ORIENTATIONS:
        raise ValueError("Choose a supported orientation.")
    engine, data = inspect_document(text, None if path == "/api/inspect" else orientation)
    if path == "/api/inspect":
        if engine == "3d":
            controls = {"compositions": list(data["compositions"]), "profiles": list(data["profiles"]),
                        "narrated_profiles": [
                            name for name, profile in data["profiles"].items()
                            if profile.get("narration", True) and data.get("audio", {}).get("voice") == "puck"
                            and data["audio"].get("cues")
                        ]}
        else:
            artwork = data["scenes"][0].get("artwork", contracts.ORIENTATIONS)
            controls = {"orientations": [name for name in contracts.ORIENTATIONS if name in artwork]}
        return 200, "application/json", {"engine": engine, "title": data["title"], "source_key": source_key(text),
                                          "scenes": storyboard(engine, data), **controls}
    if path == "/api/preview":
        index, frame = payload.get("scene"), payload.get("at", .5)
        if (engine != "2d" or type(index) is not int or not 0 <= index < len(data["scenes"])
                or type(frame) not in (float, int) or not 0 <= frame <= 1):
            raise ValueError("Choose a scene and timeline position for the SVG preview.")
        render = twod.full_canvas_composer if data.get("composition") == "full_canvas" else twod.diagram_composer
        return 200, "image/svg+xml", render(data["scenes"][index], orientation)(frame)
    resolution = payload.get("resolution", "720p")
    narration = payload.get("narration", False)
    if resolution not in ("360p", "720p", "1080p") or type(narration) is not bool:
        raise ValueError("Choose resolution and narration before rendering.")
    settings = {"title": data["title"], "engine": engine, "document": text, "orientation": orientation,
                "resolution": resolution, "narration": narration}
    if engine == "3d":
        for name in ("composition", "profile"):
            requested = payload.get(name, "")
            if not isinstance(requested, str) or requested not in data[name + "s"]:
                raise ValueError(f"Choose an authored Blender {name}.")
            settings[name] = requested
    if path == "/api/narration-check":
        profile = settings.get("profile")
        mode = payload.get("mode", "estimate")
        if mode == "estimate":
            return 200, "application/json", narration_check.check(
                engine, data, profile, jobs.models, jobs.root, measure=False)
        if mode != "measure":
            raise ValueError("Choose an estimate or a local audio measurement.")
        key = narration_check.document_key(text, profile)
        if "repair_of" in payload:
            check = jobs.narration_status(payload["repair_of"], include_source=True)
            original = check["source"]
            if check["document_key"] != narration_check.document_key(original, profile):
                raise ValueError("Check the current project again before applying a narration repair.")
            narration_check.validate_repair(original, text, check.get("repairable"))
        return 202, "application/json", jobs.measure_narration(engine, data, profile, key, text)
    version = payload.get("library_version")
    if isinstance(version, str) and JOB_ID.fullmatch(version):
        settings["library_version"] = version
    return 202, "application/json", jobs.enqueue(settings)


def write_json(path, payload):
    with NamedTemporaryFile("w", dir=path.parent, encoding="utf-8", delete=False) as stream:
        pending = Path(stream.name)
        json.dump(payload, stream, ensure_ascii=False)
    try:
        os.replace(pending, path)
    finally:
        pending.unlink(missing_ok=True)

def explorer_path(path):
    text = str(path)
    namespace = "\\\\?\\"
    if text.startswith(namespace + "UNC\\"):
        return "\\\\" + text.removeprefix(namespace + "UNC\\")
    return text.removeprefix(namespace)


def publish_export(source, destination):
    # Prefer a second name for the same file so saving a film does not double its disk usage.
    try:
        os.link(source, destination)
        return
    except FileExistsError:
        raise
    except OSError:
        if os.name != "nt":
            raise
    # Windows Downloads can be on a different drive. Rename fails if the final name already exists.
    with source.open("rb") as original, NamedTemporaryFile(dir=destination.parent, suffix=".partial", delete=False) as stream:
        pending = Path(stream.name)
        try:
            shutil.copyfileobj(original, stream)
            stream.close()
            pending.rename(destination)
        finally:
            stream.close()
            pending.unlink(missing_ok=True)


class Jobs:
    def __init__(self, root, models):
        self.root = root
        self.models = models
        workspace = root.parent
        windows_root = os.getenv("STICKLOOM_WINDOWS_ROOT")
        downloads = os.getenv("STICKLOOM_WINDOWS_EXPORTS")
        self.exports = workspace / "exports"
        if windows_root and downloads:
            try:
                if workspace.samefile(Path(windows_root) / "Data/projects"):
                    from .windows_app import extended_file_path

                    self.exports = extended_file_path(Path(downloads))
            except OSError:
                pass
        root.mkdir(parents=True, exist_ok=True)
        self.queue = Queue()
        self.lock = Lock()
        self.process = None
        self.cancel_file = None
        self.active = None
        self.started = None
        self.closing = False
        self.narration_checks = {}
        self.jobs = {}
        for path in root.glob("*/state.json"):
            if (JOB_ID.fullmatch(path.parent.name) and not path.parent.is_symlink()
                    and not path.parent.is_junction() and not path.is_symlink()):
                try:
                    state = json.loads(path.read_text(encoding="utf-8"))
                    if state.get("id") != path.parent.name or not all(
                            isinstance(state.get(key), str) for key in ("title", "document", "state")):
                        continue
                    if state["state"] in {"queued", "rendering", "stopping"}:
                        state = dict(state, state="interrupted", detail="Studio closed mid-render. Resume to recover available work.")
                    state["source_key"] = source_key(state["document"])
                    self.jobs[path.parent.name] = state
                except (OSError, ValueError, KeyError, TypeError):
                    pass
        self.thread = Thread(target=self.run, daemon=True, name="StickLoom Studio queue")
        self.thread.start()

    def narration_status(self, check_id, *, include_source=False):
        with self.lock:
            if not isinstance(check_id, str) or check_id not in self.narration_checks:
                raise ValueError("This narration check has expired. Check the project again.")
            result = dict(self.narration_checks[check_id])
            if not include_source:
                del result["source"]
            return result

    def measure_narration(self, engine, document, profile, key, text):
        def measure():
            try:
                result = narration_check.check(engine, document, profile, self.models, self.root, measure=True)
            except Exception as error:
                result = {"unavailable": str(error), "rows": [], "mode": "estimate"}
            with self.lock:
                self.narration_checks[check_id].update(result, pending=False)

        with self.lock:
            for check in self.narration_checks.values():
                if check["pending"]:
                    if check["document_key"] == key:
                        return {"check_id": check["check_id"], "pending": True}
                    raise ValueError("A local narration check is still running. Try again when it finishes.")
            if len(self.narration_checks) >= 8:
                del self.narration_checks[next(iter(self.narration_checks))]
            check_id = secrets.token_hex(12)
            check = {"check_id": check_id, "pending": True, "document_key": key, "source": text}
            self.narration_checks[check_id] = check
            Thread(target=measure, daemon=True, name="StickLoom narration check").start()
            return {"check_id": check_id, "pending": True}

    def set(self, id_, **changes):
        self.jobs[id_] = {**self.jobs.get(id_, {}), "id": id_, **changes}
        write_json(self.root / id_ / "state.json", self.jobs[id_])

    def enqueue(self, payload):
        with self.lock:
            if sum(job["state"] in {"queued", "rendering"} for job in self.jobs.values()) >= 8:
                raise ValueError("The local render queue is full.")
            id_ = secrets.token_hex(12)
            folder = self.root / id_
            folder.mkdir()
            self.set(id_, state="queued", detail="Waiting for the renderer.", source_key=source_key(payload["document"]), **payload)
            self.queue.put(id_)
            return self.public(id_)

    def public(self, id_):
        job = self.jobs[id_]
        result = {k: job[k] for k in ("id", "title", "state", "detail")}
        result.update(render_context(job))
        started = self.started
        if job["state"] in {"rendering", "stopping"} and self.active == id_ and started is not None:
            result["elapsed_seconds"] = monotonic() - started
        video = self.media(id_)
        result["available"] = video is not None
        if video is not None:
            result["output"] = self.output(id_, video)
        result["captions"] = job.get("captions", False)
        attempt = job.get("attempt")
        if attempt and re.fullmatch(r"attempt-[a-z0-9_]+", attempt) and job["state"] == "rendering":
            try:
                with (self.root / id_ / attempt / "progress").open("r", encoding="ascii") as stream:
                    result["detail"] = PROGRESS.get(stream.read(32), job["detail"])
            except (OSError, UnicodeError):
                pass
        return result

    def media(self, id_, captions=False):
        job = self.jobs[id_]
        jobs = self.root.resolve()
        video = job.get("video")
        if job["state"] != "complete" or not isinstance(video, str):
            return None
        try:
            root = (jobs / id_).resolve()
            if root != jobs / id_:
                return None
            selected = (root / video).resolve()
            if not selected.is_relative_to(root) or not selected.is_file():
                return None
            if captions:
                selected = (selected.parent / "captions.vtt").resolve()
                if not selected.is_relative_to(root) or not selected.is_file():
                    return None
            return selected
        except (OSError, RuntimeError, ValueError):
            return None

    def poster(self, id_):
        video = self.media(id_)
        if video is None:
            return None
        expected = video.parent / "poster.png"
        try:
            return expected if expected.resolve() == expected and expected.is_file() else None
        except (OSError, RuntimeError):
            return None

    def export_path(self, job, suffix):
        context = render_context(job)
        orientation = {"horizontal": "landscape", "vertical": "portrait"}.get(context["orientation"], context["orientation"])
        parts = ((job["title"], 46), (orientation, 18), (context["profile"], 18))
        labels = [re.sub(r"[^a-z0-9]+", "-", value.lower())[:limit].strip("-")
                  for value, limit in parts if isinstance(value, str)]
        stem = "-".join(filter(None, labels)) or "stickloom"
        return self.exports / f"{stem}-{job['id']}{suffix}"

    def save_export(self, job, video):
        try:
            if self.exports.is_symlink() or self.exports.is_junction():
                return None
            self.exports.mkdir(exist_ok=True)
            export = self.export_path(job, ".mp4")
            publish_export(video, export)
        except OSError:
            # The project still owns a playable copy when a visible export cannot be created.
            return None
        captions = video.with_name("captions.vtt")
        try:
            if captions.is_file() and captions.resolve().is_relative_to(video.parent.resolve()):
                publish_export(captions, self.export_path(job, ".vtt"))
        except OSError:
            pass
        return explorer_path(export)

    def output(self, id_, video):
        if video is None:
            return None
        job = self.jobs[id_]
        export = self.export_path(job, ".mp4")
        try:
            if (not self.exports.is_symlink() and not self.exports.is_junction()
                    and not export.is_symlink() and export.is_file()):
                path = explorer_path(export)
                if export.samefile(video) or (job.get("saved_output") == path and export.stat().st_size == video.stat().st_size):
                    return path
        except OSError:
            pass
        return explorer_path(video)

    def history(self):
        with self.lock:
            completed = [job for job in self.jobs.values() if job.get("state") == "complete"]
        history = []
        for job in completed:
            id_ = job["id"]
            finished = job.get("finished")
            if not finished:
                try:
                    timestamp = (self.root / id_ / "state.json").stat().st_mtime
                    finished = datetime.fromtimestamp(timestamp, timezone.utc).isoformat(timespec="milliseconds")
                except (OSError, ValueError):
                    finished = None
            video = self.media(id_)
            history.append({
                "id": id_, "title": job["title"], "finished":finished,
                **render_context(job), "available":video is not None,
                "poster": self.poster(id_) is not None,
                "captions": self.media(id_, captions=True) is not None,
                "output": self.output(id_, video),
            })
        return sorted(history, key=lambda row: (row["finished"] or "", row["id"]), reverse=True)

    def cancel(self, id_):
        stop = None
        accepted = False
        with self.lock:
            job = self.jobs[id_]
            if job["state"] in {"queued", "rendering"}:
                if self.active == id_ and self.process and self.process.poll() is None:
                    stop = self.process
                    self.set(id_, state="stopping", detail="Stopping the local renderer.")
                    if self.cancel_file is not None:
                        try:
                            self.cancel_file.touch()
                            accepted = True
                        except OSError:
                            pass
                else:
                    elapsed = monotonic() - self.started if self.active == id_ and self.started is not None else None
                    self.set(id_, state="cancelled", detail="Stopped by the operator.", elapsed_seconds=elapsed)
        if stop:
            Thread(target=self.stop_owned_process, args=(stop, accepted), daemon=True).start()
        return self.public(id_)

    @staticmethod
    def stop_owned_process(process, cooperative):
        if cooperative:
            try:
                process.wait(timeout=8)
                return
            except subprocess.TimeoutExpired:
                pass
        if process.poll() is not None:
            return
        try:
            if os.name == "nt":
                process.send_signal(signal.CTRL_BREAK_EVENT)
            else:
                os.killpg(process.pid, signal.SIGINT)
            process.wait(timeout=.75)
            return
        except (subprocess.TimeoutExpired, OSError):
            pass
        if process.poll() is not None:
            return
        if os.name == "nt":
            taskkill = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32" / "taskkill.exe"
            subprocess.run([taskkill, "/PID", str(process.pid), "/T", "/F"],
                           capture_output=True, timeout=5, creationflags=subprocess.CREATE_NO_WINDOW)
        else:
            os.killpg(process.pid, signal.SIGKILL)

    def recover(self, id_):
        with self.lock:
            if self.jobs[id_]["state"] not in {"interrupted", "failed", "cancelled"} or self.active == id_:
                raise ValueError("Wait for the current attempt to finish before trying again.")
            self.set(id_, state="queued", detail="Waiting to resume.", elapsed_seconds=None)
            self.queue.put(id_)
            return self.public(id_)

    def run(self):
        while (id_ := self.queue.get()) is not None:
            with self.lock:
                if self.closing:
                    return
                job = self.jobs[id_]
                if job["state"] != "queued":
                    continue
                self.active = id_
                started = self.started = monotonic()
                self.set(id_, state="rendering", detail="Rendering locally.")
            folder = self.root / id_
            video = None
            detail = "Render completed."
            try:
                attempt = Path(mkdtemp(prefix="attempt-", dir=folder))
                project = attempt / "project.json"
                project.write_text(job["document"], encoding="utf-8", newline="\n")
                if job["engine"] == "2d":
                    args = ["render", project, attempt / "film", "--orientation", job["orientation"],
                            "--resolution", job["resolution"], "--cache", self.root / "svg-cache"]
                    if job["narration"]:
                        if self.models is None:
                            raise ValueError("Restart Studio with --models pointing to the two Kokoro files.")
                        args += ["--models", self.models]
                else:
                    if (folder / "blender" / ".queue.lock").exists():
                        from .threed.studio import unlock
                        unlock(folder / "blender")
                    args = ["3d", "--output", folder / "blender", "--composition", job["composition"],
                            "--profile", job["profile"]]
                    if self.models:
                        args += ["--models", self.models]
                    args += ["run", project]
                with (attempt / "stdout.log").open("w", encoding="utf-8") as logs, \
                     (attempt / "error.log").open("w", encoding="utf-8") as errors:
                    with self.lock:
                        if self.jobs[id_]["state"] != "rendering":
                            continue
                        self.cancel_file = attempt / "cancel"
                        self.set(id_, attempt=attempt.name)
                        worker_env = {**os.environ, "STICKLOOM_JOB_CANCEL_FILE": str(self.cancel_file),
                                      "STICKLOOM_JOB_PROGRESS_FILE": str(attempt / "progress"),
                                      "STICKLOOM_JOB_SPEECH_CACHE": str(self.root / "svg-cache" / "speech-3d")}
                        self.process = subprocess.Popen(
                            [sys.executable, "-B", "-m", "stickloom.studio_worker", *map(str, args)],
                            stdin=subprocess.DEVNULL, stdout=logs, stderr=errors,
                            creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0),
                            start_new_session=os.name != "nt", env=worker_env,
                        )
                    exit_code = self.process.wait()
                if job["engine"] == "2d" and exit_code == 0:
                    video = attempt / "film" / "film.mp4"
                elif job["engine"] == "3d":
                    records = [json.loads(line) for line in (attempt/"stdout.log").read_text(encoding="utf-8").splitlines()
                               if line.startswith("{")]
                    if exit_code == 0 and records and records[-1]["state"] == "complete":
                        video = folder / "blender" / records[-1]["movie"]
                    elif records:
                        detail = records[-1].get("error", "Blender could not complete the render.")
                if video is None:
                    detail = (attempt / "error.log").read_text(encoding="utf-8", errors="replace").strip()[-1600:] or detail
                    if detail == "Render completed.":
                        detail = "Local renderer stopped. Check the dependencies or try again."
            except (OSError, ValueError, KeyError) as error:
                detail = str(error)
            finally:
                with self.lock:
                    elapsed = monotonic() - started
                    if self.jobs[id_]["state"] == "stopping":
                        self.set(id_, state="cancelled", detail="Stopped by the operator.", elapsed_seconds=elapsed)
                    elif self.jobs[id_]["state"] == "rendering":
                        ready = video is not None and video.resolve().is_relative_to(folder.resolve()) and video.is_file()
                        output = self.save_export(job, video) if ready else None
                        self.set(id_, state="complete" if ready else "failed", detail=detail, elapsed_seconds=elapsed,
                                 finished=now() if ready else None, video=str(video.relative_to(folder)) if ready else None,
                                 captions=bool(ready and (video.parent / "captions.vtt").is_file()), saved_output=output)
                    self.active, self.process, self.cancel_file, self.started = None, None, None, None

    def close(self):
        with self.lock:
            self.closing = True
            id_ = self.active
        if id_ is not None:
            self.cancel(id_)
        self.queue.put(None)
        self.thread.join(timeout=15)
        self.queue.put(None)


class StudioServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, port, workspace, models):
        super().__init__(("127.0.0.1", port), StudioRequest)
        self.host = f"127.0.0.1:{self.server_port}"
        self.origin = f"http://{self.host}"
        self.jobs = Jobs(workspace / "jobs", models)
        self.project_library = WorkspaceLibrary(workspace, inspect_document)


class StudioRequest(BaseHTTPRequestHandler):
    timeout = 20

    def log_message(self, format, *args):
        pass

    def host_allowed(self):
        return self.headers.get("Host") == self.server.host

    def send_bytes(self, code, kind, payload):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' blob:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        try:
            self.end_headers()
            self.wfile.write(payload)
        except ConnectionError:
            # Scrubbing can replace an in-flight preview request.
            pass

    def reply(self, code, data):
        self.send_bytes(code, "application/json", json.dumps(data).encode())

    def do_GET(self):
        if not self.host_allowed():
            return self.reply(403, {"error": "Studio accepts its local address only."})
        path = urlsplit(self.path).path
        if path in STATIC:
            file, kind = STATIC[path]
            return self.send_bytes(200, kind, files("stickloom").joinpath("studio_assets", file).read_bytes())
        if path == "/api/authoring-contract":
            return self.reply(200, authoring.contract())
        if path == "/api/new-project":
            return self.reply(200, authoring.starter())
        if path == "/api/examples":
            return self.reply(200, {"examples": gallery()})
        if path == "/api/library":
            return self.reply(200, self.server.project_library.home())
        if path == "/api/history":
            return self.reply(200, {"renders":self.server.jobs.history()})
        thumbnail = re.fullmatch(r"/api/library/thumbnails/([0-9a-f]{24})", path)
        if thumbnail and (image := self.server.project_library.thumbnail(thumbnail[1])):
            return self.send_bytes(200, "image/svg+xml", image.encode())
        cover = re.fullmatch(r"/api/covers/([a-z-]+)", path)
        if cover and cover[1] in EXAMPLE_DETAILS:
            return self.send_bytes(200, "image/webp",
                                   files("stickloom").joinpath("studio_assets", cover[1] + ".webp").read_bytes())
        if path == "/api/capabilities":
            models = self.server.jobs.models
            return self.reply(200, {"narration": bool(models and all((models / name).is_file()
                                                                     for name in voice.MODEL_FILES))})
        if path.startswith("/api/examples/") and path.rsplit("/", 1)[-1] in library():
            return self.send_bytes(200, "application/json", library()[path.rsplit("/", 1)[-1]].read_bytes())
        match = re.fullmatch(r"/api/jobs/([0-9a-f]{24})(/video|/captions|/project|/poster)?", path)
        if match:
            id_, media = match.groups()
            jobs = self.server.jobs
            try:
                if media == "/project" and jobs.jobs[id_]["state"] == "complete":
                    return self.send_bytes(200, "application/json", jobs.jobs[id_]["document"].encode())
                if media == "/poster":
                    poster = jobs.poster(id_)
                    if poster:
                        return self.send_bytes(200, "image/png", poster.read_bytes())
                if media in ("/video", "/captions"):
                    selected = jobs.media(id_, captions=media == "/captions")
                    if selected is not None:
                        if media == "/captions":
                            return self.send_bytes(200, "text/vtt", selected.read_bytes())
                        return self.send_video(selected)
                    if media == "/captions" and jobs.media(id_) is not None:
                        return self.reply(404, {"error": "This video has no caption file."})
                if media is None:
                    return self.reply(200, jobs.public(id_))
            except (KeyError, OSError, ValueError, TypeError):
                pass
        self.reply(404, {"error": "Studio could not find that item."})

    def send_video(self, path):
        length = path.stat().st_size
        start, end = 0, length - 1
        range_header = self.headers.get("Range")
        if range_header:
            match = re.fullmatch(r"bytes=(\d+)-(\d*)", range_header)
            if not match or len(range_header) > 80:
                return self.reply(416, {"error": "Unsupported byte range."})
            start = int(match[1])
            end = min(int(match[2]), end) if match[2] else end
            if start > end:
                return self.reply(416, {"error": "The movie has no bytes in that range."})
        self.send_response(206 if range_header else 200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if range_header:
            self.send_header("Content-Range", f"bytes {start}-{end}/{length}")
        self.end_headers()
        with path.open("rb") as stream:
            stream.seek(start)
            while start <= end:
                data = stream.read(min(1 << 18, end - start + 1))
                if not data:
                    break
                self.wfile.write(data)
                start += len(data)

    def do_POST(self):
        if (not self.host_allowed() or self.headers.get("Origin") != self.server.origin
                or self.headers.get_content_type() != "application/json"):
            return self.reply(403, {"error": "Open Studio at its own local address."})
        path = urlsplit(self.path).path
        try:
            size = int(self.headers.get("Content-Length", -1))
            if not 0 <= size <= MAX_REQUEST:
                return self.reply(413, {"error": "Choose a project under 2 MB."})
            payload = json.loads(self.rfile.read(size), object_pairs_hook=contracts.unique_members)
            action = re.fullmatch(r"/api/jobs/([0-9a-f]{24})/(cancel|recover)", path)
            if action:
                operation = self.server.jobs.cancel if action[2] == "cancel" else self.server.jobs.recover
                return self.reply(200, operation(action[1]))
            if path == "/api/library":
                return self.reply(200, self.server.project_library.change(payload, EXAMPLE_DETAILS))
            if path not in {"/api/inspect", "/api/preview", "/api/render", "/api/narration-check"}:
                return self.reply(404, {"error": "Studio could not find that action."})
            status, kind, body = project_action(path, payload, self.server.jobs)
            if kind == "application/json":
                return self.reply(status, body)
            return self.send_bytes(status, kind, body.encode())
        except sqlite3.Error:
            self.reply(503, {"error": "Studio could not write its local project library. Check that its workspace is writable."})
        except LibraryConflict as error:
            self.reply(409, {"error": str(error)})
        except contracts.ProjectValidationError as error:
            self.reply(422, {"error": str(error), "issues": error.issues})
        except (OSError, ValueError, RecursionError, TypeError, KeyError, UnicodeError) as error:
            self.reply(422, {"error": str(error)})

def launch(workspace, port, models, open_browser=False):
    with StudioServer(port, workspace.resolve(), models.resolve() if models else None) as server:
        print(server.origin, flush=True)
        try:
            if open_browser:
                import webbrowser
                webbrowser.open(server.origin)
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.jobs.close()
    return 0
