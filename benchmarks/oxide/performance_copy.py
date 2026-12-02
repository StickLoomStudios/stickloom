"""Draft review-only performance copy from the verified benchmark summary."""
import argparse
import json
from pathlib import Path


def build(data, directory):
    workload = data["workloads"]
    lantern, long, scene = (workload[key] for key in ("B", "D", "F"))
    studio = workload["I"]
    mechanical = workload["H"]
    small = workload["A"]

    def pair(item):
        return f"{item['before']['median_s']:.2f} s to {item['hybrid']['median_s']:.2f} s"

    def factor(item):
        return f"{item['speedup']:.2f}×"

    qualifiers = (
        "Windows 11, Ryzen 5 6600H, 16 GB RAM, RTX 3050 Ti 4 GB, plugged in. "
        "Three independent unrecorded runs per workload, followed by separate recordings."
    )
    limits = (
        f"Mechanical render median changed from {pair(mechanical)}. "
        f"The small rail task changed from {pair(small)}. "
        f"First usable Studio preview changed from {pair(studio)}."
    )
    quality = (
        "The matched projects retained 30 fps, resolution and caption bytes. The narrated workloads kept "
        "exact decoded PCM. Native SVG output can differ slightly from librsvg. "
        "The compatibility renderer is available for projects requiring the prior pixels."
    )
    source_line = "See the paired visual evidence, complete timing ranges and raw reproducible benchmark kit."
    drafts = {
        "X": [f"Same scene, same laptop. The Lantern current export went from {pair(lantern)} in the StickLoom hybrid trial.",
              f"{factor(lantern)} median speedup across three unrecorded runs. 30 fps, same resolution. "
              "See the real-time comparison and full benchmark."],
        "LinkedIn": ["We rebuilt a costly part of StickLoom's animation pipeline and measured it through complete film export.",
                     f"The two-minute illustration went from {pair(long)}. The one-scene narrated revision went from {pair(scene)}.",
                     quality, limits, qualifiers],
        "Reddit": ["We measured before and after using the same editable animation files and laptop.",
                   f"Lantern current measured {pair(lantern)} and the two-minute illustration {pair(long)}.",
                   "We can share original projects, complete measurements and candidate output comparisons.",
                   limits, quality, qualifiers],
        "Hacker News": ["Show HN draft · StickLoom, an offline animation tool with a Rust SVG pipeline",
                        f"Lantern current measured {pair(lantern)}. The model is a local Laravel frontend server, a private "
                        "Python worker, native SVG pixels, FFmpeg encoding and the existing Blender process.",
                        limits, quality, source_line],
        "GitHub": ["StickLoom Oxide Windows candidate",
                   "The guided package includes the local Laravel Rust Studio and native SVG renderer. "
                   "The Python CLI, authored project formats, Blender adapter and Puck voice remain supported.",
                   f"Lantern current: {pair(lantern)}. Two-minute illustration: {pair(long)}. "
                   f"One-scene revision: {pair(scene)}.", quality, limits, qualifiers],
        "YouTube": ["StickLoom Oxide · Actual before and after",
                    "Two independently recorded runs from the same laptop are aligned to their actual renderer starts. "
                    "The real-time cut keeps both clocks visible. Short editions identify their cuts.",
                    f"Lantern current median through complete export: {pair(lantern)}.", qualifiers, quality],
        "Laravel community": [
            "We qualified Laravel Rust 0.1.4 as an actual native Windows loopback Studio. The UI can open an example, "
            "validate and render through a private Python worker, recover a cancelled job and stream the MP4.",
            "Our rendering clock is independent of HTTP timing. The media speedup comes from the eligible native SVG path.",
            f"First usable Studio preview on the reference machine: {pair(studio)}.", qualifiers],
        "Rust community": ["We compared librsvg through FFmpeg with a bounded resvg pipeline for complete StickLoom SVG exports.",
                           f"Lantern current measured {pair(lantern)} and the two-minute illustration {pair(long)}.",
                           quality, limits, "Raw timing, memory, samples, and editable project fixtures are included in the benchmark kit."],
    }
    claims = ["# Public performance claims", "",
              "Draft for founder review. Figures are from the measured Windows 0.1.0rc4.dev5 comparison.", "",
              f"- Lantern current complete export changed from {pair(lantern)}, a {factor(lantern)} median speedup.",
              f"- The two-minute illustration changed from {pair(long)}, a {factor(long)} median speedup.",
              f"- The one-scene narration revision changed from {pair(scene)}, a {factor(scene)} median speedup.",
              f"- {limits}", "", quality, "", qualifiers,
              "", "These deliverables attribute Studio routing and SVG rendering independently. "
              "The screen captures are evidence of separate runs. The timing table uses the unrecorded series."]
    (directory / "PUBLIC_PERFORMANCE_CLAIMS.md").write_text("\n".join(claims) + "\n", encoding="utf-8")
    text = ["# Unpublished platform drafts", "", "Review copy for the measured benchmark build."]
    for platform, paragraphs in drafts.items():
        text += ["", "## " + platform, "", "\n\n".join(paragraphs)]
    (directory / "PLATFORM_DRAFTS.md").write_text("\n".join(text) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comparison", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    build(json.loads(args.comparison.read_bytes()), args.output)


if __name__ == "__main__":
    main()
