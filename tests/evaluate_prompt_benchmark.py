
"""Validate the unmodified first answers and render them with the active test runtime."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter


def run(args, log):
    started = perf_counter()
    try:
        result = subprocess.run(args, capture_output=True, encoding="utf-8", errors="replace", timeout=240)
    except subprocess.TimeoutExpired as error:
        log.write_text(f"Command timed out after {error.timeout}s\n", encoding="utf-8")
        return 124, perf_counter() - started
    log.write_text(result.stdout + result.stderr, encoding="utf-8")
    return result.returncode, perf_counter() - started


def evaluate(brief, root, render):
    folder = root / brief["slug"]
    attempt = folder / "attempt-1.json"
    if not attempt.is_file():
        return {"slug": brief["slug"], "state": "waiting for fresh AI response"}
    receipt = folder / "evaluation.json"
    if receipt.is_file():
        return json.loads(receipt.read_bytes())
    layouts = {"Landscape": ["horizontal"], "Portrait": ["vertical"], "Both": ["horizontal", "vertical"]}
    orientations = layouts[brief["orientation"]]
    cli = [sys.executable, "-B", "-m", "stickloom.cli"]
    validate = ["3d", "validate"] if brief["engine"] == "3d" else ["validate"]
    result = {"slug": brief["slug"], "state": "first answer captured", "validation": [], "renders": []}
    for orientation in orientations:
        option = ["--orientation", orientation] if brief["engine"] == "2d" else []
        code, seconds = run([*cli, *validate, str(attempt), *option], folder / f"validate-{orientation}.log")
        result["validation"].append({"orientation": orientation, "code": code, "seconds": round(seconds, 3)})
    first_valid = all(item["code"] == 0 for item in result["validation"])
    repaired = folder / "attempt-2.json"
    result["first_attempt_valid"] = first_valid
    result["repair_attempts"] = 0
    valid = first_valid
    if not first_valid and repaired.is_file():
        repairs = []
        result["repair_attempts"] = 1
        for orientation in orientations:
            option = ["--orientation", orientation] if brief["engine"] == "2d" else []
            code, seconds = run([*cli, *validate, str(repaired), *option],
                                folder / f"repair-validate-{orientation}.log")
            repairs.append({"orientation": orientation, "code": code, "seconds": round(seconds, 3)})
        result["repair_validation"] = repairs
        valid = all(item["code"] == 0 for item in repairs)
        if valid:
            attempt = repaired
    if valid:
        result["state"] = "first answer valid" if first_valid else "repaired answer valid"
        result["validated_source"] = attempt.name
        if render and brief["engine"] == "2d":
            for orientation in orientations:
                for resolution, label in (("360p", "preview"), ("720p", "delivery")):
                    target = folder / f"{label}-{orientation}"
                    code, seconds = run([*cli, "render", str(attempt), str(target), "--orientation", orientation,
                                         "--resolution", resolution, "--threads", "2", "--raster-workers", "2"],
                                        folder / f"{label}-{orientation}.log")
                    result["renders"].append({"type": label, "orientation": orientation,
                                              "seconds": round(seconds, 3), "code": code})
        if brief["narration"] == "Narrated if supported":
            result["narration"] = "voice not exercised in this base-runtime run"
        if brief["engine"] == "3d":
            result["mechanical"] = "source validation only in this base-runtime run"
    else:
        result["state"] = "first answer rejected"
    if render:
        receipt.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--render", action="store_true")
    options = parser.parse_args()
    briefs = json.loads(options.evidence.joinpath("briefs.json").read_bytes())
    results = [evaluate(brief, options.evidence, options.render) for brief in briefs]
    options.evidence.joinpath("evaluation.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    for result in results:
        print(result["slug"], "—", result["state"], "—", len(result.get("renders", [])), "render attempts")


if __name__ == "__main__":
    main()
