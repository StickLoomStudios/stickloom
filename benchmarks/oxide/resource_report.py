"""Summarize observed resource data and renderer stages from saved Oxide receipts."""
import argparse
from pathlib import Path
from statistics import median
import json

from audit_results import cases_from, elapsed
from baseline import CASES, PROJECTS, save


def median_optional(values):
    available = [value for value in values if value is not None]
    return median(available) if available else None


def sum_optional(values):
    available = [value for value in values if value is not None]
    return sum(available) if available else None


def max_optional(values):
    available = [value for value in values if value is not None]
    return max(available) if available else None


def native_stages(row):
    receipt = row.get("receipt", {})
    if row["case"] == "H":
        names = ("validation_seconds", "build_and_render_seconds", "frame_validation_seconds",
                 "render_seconds", "audio_seconds", "encode_seconds", "verification_seconds",
                 "package_seconds")
        return {name: receipt[name] for name in names if name in receipt}
    return receipt.get("stages", {})


def sampled_utilization(reports):
    readings = [(row["mean_sampled_tree_cpu_pct_of_one_core"], row["sample_count"])
                for row in reports if row["mean_sampled_tree_cpu_pct_of_one_core"] is not None]
    count = sum(samples for _, samples in readings)
    return sum(value * samples for value, samples in readings) / count if count else None


def per_repeat(row):
    reports = [part["sampler"] for part in row["invocations"]]
    return {
        "elapsed_s":elapsed(row),
        "peak_process_tree_rss_bytes":max_optional([r["peak_sampled_tree_rss_bytes"] for r in reports]),
        "peak_device_vram_mib":max_optional([r["peak_sampled_device_vram_mib"] for r in reports]),
        "mean_sampled_render_cpu_pct_of_one_core":sampled_utilization(reports),
        "sum_process_tree_cpu_seconds_observed":sum_optional([r["tree_cpu_seconds_observed"] for r in reports]),
        "sum_tree_read_bytes_observed":sum_optional([r["tree_disk_read_bytes_observed"] for r in reports]),
        "sum_tree_write_bytes_observed":sum_optional([r["tree_disk_write_bytes_observed"] for r in reports]),
        "output_bytes":sum(item["bytes"] for item in row["media"]),
        "native_stage_seconds":native_stages(row),
    }


def summarize(rows):
    detail = [per_repeat(row) for row in rows]
    scalar = {key:median_optional([run[key] for run in detail]) for key in detail[0] if key != "native_stage_seconds"}
    stages = sorted({name for run in detail for name in run["native_stage_seconds"]})
    scalar["native_stage_seconds"] = {name:median_optional([run["native_stage_seconds"].get(name) for run in detail])
                                     for name in stages}
    return {"completed_repeats":len(rows),"medians":scalar,"repeats":detail}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("primary",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    rows = cases_from(args.primary)
    summary = {key:summarize(rows[key]) for key in CASES if rows[key]}
    save(args.output,summary)
    for key,row in summary.items():
        title = PROJECTS[key][0] if key in PROJECTS else ("Studio usable preview" if key=="I" else "Five-film batch")
        median_ = row["medians"]["elapsed_s"]
        print(f"{key}   {row['completed_repeats']}  {median_:7.3f} s  {title}")


if __name__ == "__main__":
    main()
