"""Verify independent Oxide runs and report timing distributions without combining modes."""
import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median, stdev
import json

from baseline import CASES, digest, save


def cases_from(source):
    data = defaultdict(list)
    for row in json.loads((source/"results.json").read_bytes()):
        data[row["case"]].append(row)
    return data


def signatures(row):
    return [(media["frames"],media["resolution"],media["fps"],media["audio"],
             media["decoded_hashes"],media["captions_sha256"]) for media in row["media"]]


def check_batch_receipts(row):
    if row["case"] != "J":
        return
    assert len(row["media"]) == 5
    for movie in row["media"]:
        receipt = Path(movie["path"]).parent / "receipt.json"
        native = json.loads(receipt.read_bytes())
        assert movie["frames"] == native["frames"] and native["fps"] == 30
        assert list(movie["resolution"]) == [native["width"],native["height"]]


def elapsed(row):
    return row.get("seconds",row["invocations"][0]["seconds"])


def describe(array):
    return {"median_s":median(array),"range_s":[min(array),max(array)],"observations_s":array,
            "sample_sd_s":stdev(array) if len(array) > 1 else None}


def verify_primary(groups):
    for key in CASES:
        rows = groups[key]
        assert len(rows) >= 3, f"{key} requires at least three primary runs"
        for row in rows:
            assert row["status"] == "verified"
            check_batch_receipts(row)
            for process in row["invocations"]:
                counts = process["sampler"]["power_samples"]
                assert counts.get("True",0) > 0 and not counts.get("False",0), key
        assert all(signatures(row) == signatures(rows[0]) for row in rows), f"{key} primary output varied"
    for edit,repeat in zip(groups["F"],groups["G"],strict=True):
        assert signatures(edit) == signatures(repeat), "Cached export differs from the measured edit"


def verify_recorded(groups, sources, primary):
    unverified = {key: list(groups[key]) for key in CASES}
    for source in sources:
        for folder in sorted(source.glob("recorded-*")):
            movie = folder/"capture/original.webm"
            verified = movie.parent/"verification.json"
            if not verified.is_file():
                continue
            row = json.loads((folder/"result.json").read_bytes())
            key = row["case"]
            check_batch_receipts(row)
            receipt = json.loads(verified.read_bytes())
            assert receipt["full_decode"] and receipt["sha256"] == digest(movie), str(movie)
            assert receipt["alignment"]["render_seconds"] == elapsed(row), str(movie)
            assert all(inv["sampler"]["power_samples"].get("True",0) > 0 and
                       not inv["sampler"]["power_samples"].get("False",0) for inv in row["invocations"]), key
            assert signatures(row) == signatures(primary[key][0]), f"{key} recording changed the output"
            assert row in unverified[key], f"{folder} has no matching row in the capture manifest"
            unverified[key].remove(row)
    for key in CASES:
        assert groups[key] and not unverified[key], f"{key} screen capture missing"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("recording",type=Path,nargs="+")
    args = parser.parse_args()
    primary = cases_from(args.primary)
    recorded = defaultdict(list)
    for directory in args.recording:
        for key,rows in cases_from(directory).items():
            recorded[key].extend(rows)
    verify_primary(primary)
    verify_recorded(recorded,args.recording,primary)
    summary = {}
    for key in CASES:
        before = describe([elapsed(row) for row in primary[key]])
        record = describe([elapsed(row) for row in recorded[key]])
        difference = record["median_s"]-before["median_s"]
        summary[key] = {"primary":before,"recorded":record,"recording_delta_s":difference,
                        "recording_delta_pct":100*difference/before["median_s"],"exact_media_parity":True}
    save(args.output,summary)


if __name__ == "__main__":
    main()
