"""Compare the experimental Rust interpolator with the frozen Python evaluator."""
import argparse
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import struct
import subprocess
from time import perf_counter

from stickloom.vector import Animation, compile_svg, validate_artwork


def bits(number):
    return struct.pack(">d", number).hex()


def row(track, time):
    keys = ",".join(f"{bits(key['at'])}:{bits(key['value'])}" for key in track["keyframes"])
    return "|".join((track["target"], track["property"], str(track["repeat"]),
                     track["easing"], bits(time), keys))


def rejection_cases(track, artwork):
    cases = {}
    for label, field, replacement in (
        ("target", "target", "missing"), ("property", "property", "filter"),
        ("repeat", "repeat", 21), ("easing", "easing", "step"),
    ):
        cases[label] = {**track, field: replacement}
    for label, keyframes in (
        ("duplicate_position", [track["keyframes"][0], *track["keyframes"]]),
        ("missing_start", [{**track["keyframes"][0], "at": 0.1}, track["keyframes"][-1]]),
        ("constant", [track["keyframes"][0], {"at": 1, "value": track["keyframes"][0]["value"]}]),
        ("nonfinite", [{"at": 0, "value": float("nan")}, track["keyframes"][-1]]),
        ("out_of_range", [track["keyframes"][0], {"at": 1, "value": 10001}]),
    ):
        cases[label] = {**track, "keyframes": keyframes}
    for label, candidate in cases.items():
        try:
            validate_artwork(artwork, [Animation.model_validate(candidate)], (1280, 720))
        except ValueError:
            continue
        raise RuntimeError(f"Python unexpectedly accepted invalid case {label}")
    return cases


def verify(args):
    with (args.witnesses / "keyframes.jsonl").open(encoding="utf-8") as stream:
        witnesses = [json.loads(line) for line in stream]
    test_track = deepcopy(witnesses[0]["track"])
    svg = '<svg viewBox="0 0 1280 720"><rect id="subject" width="8" height="8"/></svg>'
    validate_artwork(svg, [Animation.model_validate(test_track)], (1280, 720))
    invalid = rejection_cases(test_track, svg)
    input_rows = [row(item["track"], item["time"]) for item in witnesses]
    input_rows.extend(row(track, 0.5) for track in invalid.values())
    started = perf_counter()
    result = subprocess.run([str(args.native.resolve())], input="\n".join(input_rows) + "\n",
                            text=True, encoding="ascii", capture_output=True, check=True, timeout=30)
    elapsed = perf_counter() - started
    received = result.stdout.splitlines()
    if len(input_rows) != len(received):
        raise RuntimeError(f"Expected {len(input_rows)} responses, got {len(received)}")
    for index, (item, actual) in enumerate(zip(witnesses, received[:len(witnesses)], strict=True)):
        expected = item["mapped_time_bits"] + "|" + item["value_bits"]
        if actual != expected:
            raise RuntimeError(f"Observation {index} differs: {actual} != {expected}")
    for label, actual in zip(invalid, received[len(witnesses):], strict=True):
        if not actual.startswith("ERR|"):
            raise RuntimeError(f"Rust unexpectedly accepted invalid case {label}")
    serialized = {}
    for orientation in ("horizontal", "vertical"):
        witness = json.loads((args.witnesses / f"{orientation}.json").read_text(encoding="utf-8"))
        compiled = compile_svg(witness["scene"])
        for sample in witness["expected"]:
            if compiled(sample["at"]) != sample["svg"]:
                raise RuntimeError(f"Python SVG bytes changed for {orientation} at {sample['at']}")
        serialized[orientation] = len(witness["expected"])
    receipt = {
        "equal_numeric_observations": len(witnesses),
        "track_count": len({json.dumps(item["track"], sort_keys=True) for item in witnesses}),
        "rejected_by_both": list(invalid),
        "equal_production_python_svg_observations": serialized,
        "native_sha256": hashlib.sha256(args.native.read_bytes()).hexdigest(),
        "native_process_seconds": elapsed,
        "native_internal": json.loads(result.stderr),
    }
    with args.receipt.open("x", encoding="utf-8") as destination:
        json.dump(receipt, destination, indent=2)
        destination.write("\n")
    print(json.dumps(receipt))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("witnesses", type=Path)
    parser.add_argument("native", type=Path)
    parser.add_argument("receipt", type=Path)
    verify(parser.parse_args())
