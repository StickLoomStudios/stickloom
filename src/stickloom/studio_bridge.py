"""Send validated Studio work to the existing renderer over private standard I/O."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import sys
import subprocess

from . import authoring, contracts, voice
from .project_library import LibraryConflict, WorkspaceLibrary
from .studio import JOB_ID, MAX_REQUEST, Jobs, gallery, inspect_document, library, project_action


PROJECT_ACTIONS = {name: f"/api/{name}" for name in ("inspect", "preview", "render", "narration-check")}
MAX_LINE = 6 * MAX_REQUEST + 1024


def json_reply(status, body):
    return status, "application/json", body


def dispatch(message, jobs, examples, catalogue, workspace_library):
    action = message["action"]
    key = message.get("key")
    if action == "authoring-contract":
        return json_reply(200, authoring.contract())
    if action == "new-project":
        return json_reply(200, authoring.starter())
    if action == "examples":
        return json_reply(200, {"examples": catalogue})
    if action == "example":
        if key in examples:
            return 200, "application/json-source", examples[key].read_bytes().decode("utf-8")
        return json_reply(404, {"error": "Studio could not find that item."})
    if action == "capabilities":
        models = jobs.models
        return json_reply(200, {"narration": bool(models and all((models / name).is_file()
                                                                 for name in voice.MODEL_FILES)),
                                "windows_components": bool(os.getenv("STICKLOOM_WINDOWS_ROOT"))})
    if action in ("windows-components", "close-studio"):
        root = os.getenv("STICKLOOM_WINDOWS_ROOT")
        if not root:
            return json_reply(404, {"error": "This action is available in the managed Windows installation."})
        from .windows_app import CREATE_NO_WINDOW, managed, own

        root = Path(root)
        own(root)
        if action == "close-studio":
            with jobs.lock:
                if any(job["state"] in {"queued", "rendering", "stopping"} for job in jobs.jobs.values()):
                    raise ValueError("Finish or cancel active renders before closing Studio.")
                managed(root, "Data/config/studio-stop").touch()
        else:
            pythonw = Path(sys.executable).with_name("pythonw.exe")
            subprocess.Popen([str(pythonw), "-I", "-B", "-m", "stickloom.windows_app", "components", str(root)],
                             creationflags=CREATE_NO_WINDOW)
        return json_reply(200, {"ok": True})
    if action == "library":
        return json_reply(200, workspace_library.home())
    if action == "history":
        return json_reply(200, {"renders":jobs.history()})
    if action == "library-change":
        body = json.loads(message["payload"], object_pairs_hook=contracts.unique_members)
        return json_reply(200, workspace_library.change(body, {item["id"] for item in catalogue}))
    if action == "thumbnail":
        if isinstance(key, str) and JOB_ID.fullmatch(key) and (image := workspace_library.thumbnail(key)):
            return 200, "image/svg+xml", image
        return json_reply(404, {"error":"Studio could not find that item."})
    if action in PROJECT_ACTIONS:
        body = json.loads(message["payload"], object_pairs_hook=contracts.unique_members)
        return project_action(PROJECT_ACTIONS[action], body, jobs)
    if not isinstance(key, str) or not JOB_ID.fullmatch(key):
        return json_reply(404, {"error": "Studio could not find that item."})
    if action in ("status", "video", "captions", "poster", "project") and key not in jobs.jobs:
        return json_reply(404, {"error": "Studio could not find that item."})
    if action == "status":
        return json_reply(200, jobs.public(key))
    if action in ("cancel", "recover"):
        json.loads(message["payload"], object_pairs_hook=contracts.unique_members)
        operation = jobs.cancel if action == "cancel" else jobs.recover
        return json_reply(200, operation(key))
    if action == "project" and jobs.jobs[key]["state"] == "complete":
        return 200, "application/json-source", jobs.jobs[key]["document"]
    if action in ("video", "captions", "poster"):
        artifact = jobs.poster(key) if action == "poster" else jobs.media(key, captions=action == "captions")
        if artifact is not None:
            return 200, "file", artifact.relative_to(jobs.root.resolve()).as_posix()
    return json_reply(404, {"error": "Studio could not find that item."})


def serve(workspace, models, source, target):
    jobs = Jobs(workspace / "jobs", models)
    try:
        examples = library()
        catalogue = gallery()
        workspace_library = WorkspaceLibrary(workspace, inspect_document)
        while line := source.readline(MAX_LINE + 1):
            if len(line) > MAX_LINE or not line.endswith(b"\n"):
                raise ValueError("Studio worker received an invalid frame.")
            try:
                message = json.loads(line)
                status, kind, body = dispatch(message, jobs, examples, catalogue, workspace_library)
            except sqlite3.Error:
                status, kind, body = json_reply(503, {"error":"Studio could not access its local project library."})
            except LibraryConflict as error:
                status, kind, body = json_reply(409, {"error":str(error)})
            except contracts.ProjectValidationError as error:
                status, kind, body = json_reply(422, {"error": str(error), "issues": error.issues})
            except (KeyError, ValueError, OSError, RecursionError, TypeError, UnicodeError) as error:
                status, kind, body = json_reply(422, {"error": str(error)})
            reply = json.dumps({"status": status, "kind": kind, "body": body}, ensure_ascii=False)
            target.write(reply.encode("utf-8") + b"\n")
            target.flush()
    finally:
        jobs.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--models", type=Path)
    args = parser.parse_args()
    serve(args.workspace.resolve(), args.models.resolve() if args.models else None,
          sys.stdin.buffer, sys.stdout.buffer)


if __name__ == "__main__":
    main()
