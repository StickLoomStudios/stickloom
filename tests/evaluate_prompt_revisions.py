
"""Validate revised projects, then check the specific requested change."""
import argparse
import json
from pathlib import Path


from stickloom.contracts import load_story


def read(path):
    return json.loads(path.read_bytes())


def evaluate(root, item):
    name, orientations = item
    folder = root / name
    original = read(folder / "attempt-1.json")
    answer = folder / "revision-attempt-1.json"
    if not answer.exists():
        return {"trial": name, "state": "waiting"}
    try:
        for orientation in orientations:
            load_story(answer, orientation)
        revision = read(answer)
        a, b = original["scenes"], revision["scenes"]
        if name == "explain-shadows":
            changed = b[0]["duration_frames"] - a[0]["duration_frames"] == 60
            unchanged = a[1:] == b[1:]
        elif name == "cinematic-kite":
            changed = a[-1]["artwork"] != b[-1]["artwork"]
            unchanged = a[:-1] == b[:-1]
        else:
            changed = all("vertical" in scene["artwork"] for scene in b)
            unchanged = (len(a) == len(b) and all(
                old["artwork"]["horizontal"] == new["artwork"]["horizontal"] for old, new in zip(a, b)
            ))
        return {"trial": name, "state": "valid", "requested_change_present": changed,
                "preserved_current_scope": unchanged, "success": changed and unchanged}
    except ValueError as error:
        return {"trial": name, "state": "invalid", "diagnostic": str(error), "success": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("benchmark", type=Path)
    requested = (
        ("explain-shadows", ("horizontal",)),
        ("cinematic-kite", ("vertical",)),
        ("zipper-mechanism", ("horizontal", "vertical")),
    )
    root = parser.parse_args().benchmark
    report = [evaluate(root, spec) for spec in requested]
    (root / "revision-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
