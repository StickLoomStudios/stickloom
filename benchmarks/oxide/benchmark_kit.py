"""Collect editable inputs and sanitized raw evidence for the local public benchmark kit."""
import argparse
import json
from pathlib import Path, PurePosixPath
import re
import shutil
from zipfile import ZIP_DEFLATED, ZipFile

from baseline import digest
from verify_freeze import read_sums


SAMPLE_FILES = {"gpu.json", "host-before.json", "invocation.json", "result.json",
                "results.json", "summary.json", "telemetry.jsonl"}
REPRODUCTION_FILES = ("audit_results.py", "baseline.py", "compare_hybrid.py", "resource_report.py",
                      "native_svg_experiment.py", "quality_pair.py", "verify_freeze.py", "record_baseline.py",
                      "capture.cjs", "screen_clock.cjs", "screen_alignment.py", "dashboard.html",
                      "README.md", "BENCHMARK_REPRODUCTION.md")
ABSOLUTE_WINDOWS = re.compile(r"(?i)\b[A-Z]:[\\/]")
LOCAL_ACCOUNT = re.compile(r"(?i)[\\/](?:users|appdata|documents)[\\/]")


def redact(value, operations):
    if isinstance(value, dict):
        return {key: redact(item, operations) for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item, operations) for item in value]
    if isinstance(value, str):
        value = operations.sub("${OXIDE}", value)
        if ABSOLUTE_WINDOWS.search(value) or LOCAL_ACCOUNT.search(value):
            raise ValueError("The evidence contains a path outside the approved measurement shelf.")
        return value
    return value


def copy_json(source, destination, scrub):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix == ".jsonl":
        with source.open(encoding="utf-8") as original, destination.open("w", encoding="utf-8") as target:
            for line in original:
                value = scrub(json.loads(line))
                target.write(json.dumps(value, ensure_ascii=False) + "\n")
    else:
        value = scrub(json.loads(source.read_bytes()))
        destination.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def copy_fixtures(source, destination):
    entries = read_sums(source)
    for member, checksum in entries.items():
        relative = PurePosixPath(member)
        if relative.is_absolute() or ".." in relative.parts or relative.suffix != ".json":
            raise ValueError(f"Unexpected benchmark fixture {member}.")
        fixture = (source / relative).resolve(strict=True)
        if not fixture.is_relative_to(source.resolve()) or digest(fixture) != checksum:
            raise ValueError(f"Benchmark fixture digest mismatch: {member}.")
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(fixture, target)
    shutil.copyfile(source / "SHA256SUMS", destination / "SHA256SUMS")


def build(media, output, archive):
    operations = media.parent
    slash, backslash = operations.as_posix(), str(operations)
    prefix = re.compile("|".join(re.escape(value) for value in {slash, backslash}), re.IGNORECASE)

    def scrub(data):
        return redact(data, prefix)

    raw = media / "04-raw-metrics"
    copy_fixtures(media / "05-project-fixtures", output / "05-project-fixtures")
    for name in ("python-primary-ac", "hybrid-primary-01"):
        source = raw / name
        for entry in source.rglob("*"):
            if entry.is_file() and entry.name in SAMPLE_FILES:
                copy_json(entry, output / "measurements" / name / entry.relative_to(source), scrub)
    selected = {
        media / "01-baseline/hardware.json": "hardware.json",
        raw / "verified-python-before.json": "verified-recordings-rc3.json",
        raw / "verified-hybrid-dev5.json": "verified-recordings-hybrid.json",
        raw / "hybrid-comparison-dev5/hybrid-comparison.json": "hybrid-comparison.json",
        raw / "python-resource-summary.json": "resources-rc3.json",
        raw / "hybrid-dev5-resource-summary.json": "resources-hybrid.json",
    }
    for source, name in selected.items():
        copy_json(source, output / "measurements" / name, scrub)
    for directory in ("svg-probe-01", "svg-probe-long-01"):
        for source in (raw / directory).rglob("quality.json"):
            name = "-".join(source.relative_to(raw / directory).parts[:-1])
            copy_json(source, output / "quality" / f"{directory}-{name}.json", scrub)
    repo = Path(__file__).resolve().parents[2]
    runner = output / "runner/benchmarks/oxide"
    runner.mkdir(parents=True)
    for name in REPRODUCTION_FILES:
        shutil.copyfile(Path(__file__).with_name(name), runner / name)
    (output / "runner/site").mkdir()
    shutil.copyfile(repo / "site/serve.py", output / "runner/site/serve.py")
    shutil.copyfile(repo / "LICENSES/Apache-2.0.txt", output / "APACHE-2.0.txt")
    for label in ("BASELINE_ENVIRONMENT", "BASELINE_BENCHMARK_RESULTS", "RECORDING_OVERHEAD", "RECORDING_METHODOLOGY"):
        shutil.copyfile(operations / f"{label}.md", output / f"{label}.md")
    shutil.copyfile(raw / "hybrid-comparison-dev5/PERFORMANCE_RESULTS.md", output / "PERFORMANCE_RESULTS.md")
    shutil.copyfile(media / "01-baseline/artifacts/SHA256SUMS", output / "BASELINE_ARTIFACT_SHA256SUMS")
    (output / "README.md").write_text(
        "# StickLoom Oxide benchmark kit\n\n"
        "The project fixtures are the same hashed inputs used on the reference Windows laptop. "
        "The measurements include complete original sample rows, verification receipts and condition metadata. "
        "Personal absolute paths are replaced with an OXIDE anchor. Captured footage and rendered movies "
        "are held as separate review artifacts. Reproduce with the pinned before and after distributions and "
        "the commands in runner/benchmarks/oxide/BENCHMARK_REPRODUCTION.md.\n", encoding="utf-8")
    paths = sorted(item for item in output.rglob("*") if item.is_file())
    manifest = output / "SHA256SUMS"
    manifest.write_text("".join(f"{digest(path)}  {path.relative_to(output).as_posix()}\n" for path in paths), encoding="ascii")
    with ZipFile(archive, "x", compression=ZIP_DEFLATED, compresslevel=6) as bundle:
        for entry in (*paths, manifest):
            bundle.write(entry, entry.relative_to(output).as_posix())
    with ZipFile(archive) as bundle:
        assert bundle.testzip() is None


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for label in ("media", "directory", "archive"):
        cli.add_argument(label, type=Path)
    args = cli.parse_args()
    args.directory.mkdir()
    build(args.media.resolve(strict=True), args.directory.resolve(), args.archive.resolve())


if __name__ == "__main__":
    main()
