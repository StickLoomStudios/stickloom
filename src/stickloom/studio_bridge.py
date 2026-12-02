"""Send validated Studio work to the existing renderer over private standard I/O."""
import argparse
import json
from pathlib import Path
import sys

from . import contracts, voice
from .studio import JOB_ID, MAX_REQUEST, Jobs, gallery, library, project_action


PROJECT_ACTIONS = {name: f"/api/{name}" for name in ("inspect", "preview", "render")}
MAX_LINE = 6 * MAX_REQUEST + 1024


def json_reply(status, body):
    return status, "application/json", body


def dispatch(message, jobs, examples, catalogue):
    action = message["action"]
    key = message.get("key")
    if action == "examples":
        return json_reply(200, {"examples": catalogue})
    if action == "example":
        if key in examples:
            return 200, "application/json-source", examples[key].read_bytes().decode("utf-8")
        return json_reply(404, {"error": "Studio could not find that item."})
    if action == "capabilities":
        models = jobs.models
        return json_reply(200, {"narration": bool(models and all((models / name).is_file()
                                                                 for name in voice.MODEL_FILES))})
    if action in PROJECT_ACTIONS:
        body = json.loads(message["payload"], object_pairs_hook=contracts.unique_members)
        return project_action(PROJECT_ACTIONS[action], body, jobs)
    if not isinstance(key, str) or not JOB_ID.fullmatch(key):
        return json_reply(404, {"error": "Studio could not find that item."})
    if action in ("status", "video", "captions") and key not in jobs.jobs:
        return json_reply(404, {"error": "Studio could not find that item."})
    if action == "status":
        return json_reply(200, jobs.public(key))
    if action in ("cancel", "recover"):
        json.loads(message["payload"], object_pairs_hook=contracts.unique_members)
        operation = jobs.cancel if action == "cancel" else jobs.recover
        return json_reply(200, operation(key))
    if action in ("video", "captions"):
        artifact = jobs.media(key, captions=action == "captions")
        if artifact is not None:
            return 200, "file", artifact.relative_to(jobs.root.resolve()).as_posix()
    return json_reply(404, {"error": "Studio could not find that item."})


def serve(workspace, models, source, target):
    jobs = Jobs(workspace / "jobs", models)
    try:
        examples = library()
        catalogue = gallery()
        while line := source.readline(MAX_LINE + 1):
            if len(line) > MAX_LINE or not line.endswith(b"\n"):
                raise ValueError("Studio worker received an invalid frame.")
            try:
                message = json.loads(line)
                status, kind, body = dispatch(message, jobs, examples, catalogue)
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
