"""Compare separately audited RC3 and hybrid primary runs."""
import argparse
import json
from pathlib import Path
from statistics import median

from audit_results import cases_from, describe, elapsed, verify_primary
from baseline import CASES, PROJECTS, save
from quality_pair import stream_digests
from resource_report import summarize


def comparable_media(before, after):
    if len(before["media"]) != len(after["media"]):
        raise ValueError("The render count changed.")
    checks = []
    for first, second in zip(before["media"], after["media"], strict=True):
        for key in ("frames", "resolution", "fps", "audio", "caption_cues", "captions_sha256"):
            if first[key] != second[key]:
                raise ValueError(f"Candidate changed {key}: {second['path']}")
        reference, candidate = stream_digests(first), stream_digests(second)
        if first["audio"] and reference[1:] != candidate[1:]:
            raise ValueError(f"Candidate changed decoded narration: {second['path']}")
        checks.append({"frames": second["frames"], "resolution": second["resolution"],
                       "exact_decoded_picture": reference[0] == candidate[0],
                       "exact_decoded_audio": True if first["audio"] else None,
                       "exact_caption_bytes": True, "full_decode": True})
    return checks


def compare(before_dir, after_dir):
    before, after = (cases_from(path) for path in (before_dir, after_dir))
    verify_primary(before)
    verify_primary(after)
    cases = {}
    for key in CASES:
        base = describe([elapsed(row) for row in before[key]])
        hybrid = describe([elapsed(row) for row in after[key]])
        observations = comparable_media(before[key][0], after[key][0])
        backend = sorted({row.get("receipt", {}).get("raster_backend") for row in after[key]
                          if row.get("receipt", {}).get("raster_backend")})
        cases[key] = {"before": base, "hybrid": hybrid, "speedup": base["median_s"] / hybrid["median_s"],
                      "reduction_percent": 100 * (1 - hybrid["median_s"] / base["median_s"]),
                      "media_checks": observations, "hybrid_raster_backends": backend,
                      "before_resources": summarize(before[key])["medians"],
                      "hybrid_resources": summarize(after[key])["medians"]}
    preview_before, preview_after = [median([row["invocations"][0]["listener_s"] for row in rows["I"]])
                                     for rows in (before, after)]
    cases["I"]["listener_before_s"] = preview_before
    cases["I"]["listener_hybrid_s"] = preview_after
    hosts = [json.loads((directory / "host-before.json").read_bytes()) for directory in (before_dir, after_dir)]
    return {"before_environment": hosts[0], "hybrid_environment": hosts[1], "workloads": cases}


def markdown(result):
    text = ["# Performance results", "",
            "Primary timings are three ordinary AC-powered Windows runs per workload on the same reference laptop. "
            "Each pair used the same authored input, 30 fps timebase and retained media settings. "
            "The after measurements use the installed 0.1.0rc4.dev5 hybrid. Screen recordings were separate.",
            "", "| Workload | RC3 median s | Hybrid median s | Speedup | Wall-time reduction |",
            "| --- | ---: | ---: | ---: | ---: |"]
    for key, item in result["workloads"].items():
        label = PROJECTS[key][0] if key in PROJECTS else {"I": "First usable Studio preview", "J": "Five-film batch"}[key]
        text.append(f"| {label} | {item['before']['median_s']:.3f} | {item['hybrid']['median_s']:.3f} | "
                    f"{item['speedup']:.2f}× | {item['reduction_percent']:+.1f}% |")
    studio = result["workloads"]["I"]
    text += ["", f"The loopback listener alone measured {studio['listener_before_s']:.3f} s for RC3 "
             f"and {studio['listener_hybrid_s']:.3f} s for the hybrid. The table times a usable local preview.",
             "", "The decoded frame count, dimensions, timeline and caption bytes agreed for the render pairs. "
             "Narrated projects preserved the exact decoded audio. Native SVG pixels can differ. "
             "The quality report records full-frame perceptual metrics and inspected contacts.",
             "", "The raw comparison JSON includes individual timings, ranges, sample variation, available native stages "
             "and sampled process-tree RSS, CPU time and VRAM. Peak tree RSS may count shared working sets more than once."]
    return "\n".join(text) + "\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("before", "after", "output"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    result = compare(args.before, args.after)
    args.output.mkdir()
    save(args.output / "hybrid-comparison.json", result)
    (args.output / "PERFORMANCE_RESULTS.md").write_text(markdown(result), encoding="utf-8")


if __name__ == "__main__":
    main()
