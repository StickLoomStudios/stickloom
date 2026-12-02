"""Write the baseline results and separate recording overhead reports from audited data."""
import argparse
import json
from pathlib import Path
from statistics import median

from audit_results import cases_from, verify_primary
from baseline import CASES, PROJECTS
from resource_report import summarize


NAMES = {key: item[0] for key, item in PROJECTS.items()}
NAMES.update(I="Studio listener and usable example preview", J="Five-film serial batch")


def format_values(values):
    return ", ".join(f"{value:.3f}" for value in values)


def write_report(path, sections):
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write("\n".join(sections) + "\n")


def results_text(rows, audited):
    text = [
        "# Baseline benchmark results",
        "",
        "StickLoom 0.1.0rc3 ran as a clean copy of the qualified exact wheel. Its Python, FFmpeg, "
        "Blender and Kokoro pins are recorded in the baseline environment. All primary repeats ran "
        "serially on AC with no active benchmark recorder. Media checks ran after the timed CLI runs.",
        "",
        "| Job | Runs | Individual wall seconds | Median s | Range s | Sample SD s |",
        "| --- | ---: | --- | ---: | --- | ---: |",
    ]
    for key in CASES:
        stat = audited[key]["primary"]
        points = stat["observations_s"]
        low, high = stat["range_s"]
        text.append(f"| {key} · {NAMES[key]} | {len(points)} | {format_values(points)} | "
                    f"{stat['median_s']:.3f} | {low:.3f}–{high:.3f} | {stat['sample_sd_s']:.3f} |")
    starts = [row["invocations"][0]["listener_s"] for row in rows["I"]]
    text.extend([
        "", f"The Studio listener alone reached readiness in {format_values(starts)} seconds "
        f"(median {median(starts):.3f}). Its row times the actual selected example preview.",
        "", "## Observed resources", "",
        "| Job | Median peak process-tree RSS MiB | Median observed tree CPU s | Median peak device VRAM MiB | Median output MiB |",
        "| --- | ---: | ---: | ---: | ---: |",
    ])
    for key in CASES:
        stats = summarize(rows[key])["medians"]
        rss = stats["peak_process_tree_rss_bytes"]
        cpu = stats["sum_process_tree_cpu_seconds_observed"]
        vram = stats["peak_device_vram_mib"]
        output = stats["output_bytes"] / 1048576
        mem_s = f"{rss/1048576:.1f}" if rss is not None else "Unavailable"
        cpu_s = f"{cpu:.3f}" if cpu is not None else "Unavailable"
        vram_s = f"{vram:.1f}" if vram is not None else "Unavailable"
        text.append(f"| {key} | {mem_s} | {cpu_s} | {vram_s} | {output:.2f} |")
    text.extend([
        "", "Peak RSS adds sampled process working sets, so shared pages may be counted for "
        "multiple processes. CPU time omits short-lived children that exit between samples. "
        "The usage counters and individual primary receipts remain in the raw evidence.", "",
        "All repeated original exports passed full decode, matched their per-workload decoded "
        "picture and audio signatures, and retained matching captions. The edited and unchanged "
        "Estuary exports also matched within each round. The Studio route returned an actual preview.", "",
        "Raw primary receipts are under `performance-media/04-raw-metrics/python-primary-ac`. "
        "The audit is `performance-media/04-raw-metrics/verified-python-before.json`.",
    ])
    return text


def overhead_text(audited):
    text = [
        "# Recording overhead",
        "",
        "This compares independently timed ordinary runs and additional demonstrations on the "
        "same AC-powered Windows laptop. The recorded process still measures actual start and "
        "end reads. Chrome, its encoder and the screen event collection can affect measurements. "
        "Performance claims should use primary runs.",
        "",
        "| Job | Primary median s | Recorded n | Recorded wall seconds | Recorded median s | Difference s | Difference % |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: |",
    ]
    for key in CASES:
        row = audited[key]
        ordinary, recorded = row["primary"], row["recorded"]
        points = recorded["observations_s"]
        text.append(f"| {key} · {NAMES[key]} | {ordinary['median_s']:.3f} | {len(points)} | "
                    f"{format_values(points)} | {recorded['median_s']:.3f} | "
                    f"{row['recording_delta_s']:+.3f} | {row['recording_delta_pct']:+.1f} |")
    text.extend([
        "", "Only A and B have repeated recordings. Other recorded rows have one observation. "
        "Timing differences from a single capture include run-to-run variation. A negative "
        "difference can occur without the recorder improving performance.",
        "", "Each recorded video is comparable to the corresponding primary output by its decoded "
        "stream hashes and captions. Original screen recordings are separate. The Studio first "
        "preview check also has a separate recording of the actual interface.",
    ])
    return text


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("primary", "audit", "destination"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    rows = cases_from(args.primary)
    verify_primary(rows)
    audited = json.loads(args.audit.read_bytes())
    for key in CASES:
        primary_times = [row.get("seconds", row["invocations"][0]["seconds"]) for row in rows[key]]
        if audited[key]["primary"]["observations_s"] != primary_times or not audited[key]["exact_media_parity"]:
            raise ValueError(f"The audit does not match the verified data for {key}.")
    reports = {
        args.destination / "BASELINE_BENCHMARK_RESULTS.md": results_text(rows, audited),
        args.destination / "RECORDING_OVERHEAD.md": overhead_text(audited),
    }
    if any(file.exists() for file in reports):
        raise FileExistsError("Choose a fresh report destination to preserve earlier evidence.")
    args.destination.mkdir(parents=True, exist_ok=True)
    for path, lines in reports.items():
        write_report(path, lines)


if __name__ == "__main__":
    main()
