"""Render review-ready benchmark graphics from the audited primary comparison."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


SIZE = (1500, 900)
INK, EDGE, CREAM, MUTED = "#111a2a", "#405166", "#f0ecdd", "#b9c9cf"
BEFORE, AFTER = "#efb38f", "#d9eca6"
HARDWARE = "Ryzen 5 6600H · 16 GB RAM · RTX 3050 Ti 4 GB · Windows 11 · AC power"
WORKLOAD_LABELS = {"A": "Rail marker", "B": "Lantern current", "D": "Two-minute illustration",
                   "E": "Narrated education", "F": "One-scene revision", "G": "Unchanged export",
                   "H": "Mechanical 3D", "J": "Five-film serial batch", "K": "1080p storytelling"}


def time_rows(workloads, keys):
    return [(WORKLOAD_LABELS[key], workloads[key]["before"]["median_s"], workloads[key]["hybrid"]["median_s"])
            for key in keys]


def resource_rows(workloads, key, divisor=1):
    return [(WORKLOAD_LABELS[workload], workloads[workload]["before_resources"][key] / divisor,
             workloads[workload]["hybrid_resources"][key] / divisor)
            for workload in ("B", "D", "E", "H")]


def draw_card(directory, fonts, name, title, detail, rows, unit, digits):
    def font(size, bold=False):
        return ImageFont.truetype(str(fonts / ("segoeuib.ttf" if bold else "segoeui.ttf")), size)

    image = Image.new("RGB", SIZE, INK)
    draw = ImageDraw.Draw(image)
    draw.text((58, 39), "STICKLOOM  /  PERFORMANCE LAB", fill=AFTER, font=font(24, True))
    draw.text((58, 87), title, fill=CREAM, font=font(59, True))
    draw.text((60, 171), detail, fill=MUTED, font=font(28))
    draw.line((60, 228, 1440, 228), fill=EDGE, width=2)
    for x, hue, wording in ((60, BEFORE, "RC3"), (276, AFTER, "Hybrid RC4 dev5")):
        draw.rounded_rectangle((x, 254, x + 26, 278), radius=5, fill=hue)
        draw.text((x + 42, 244), wording, fill=CREAM, font=font(27, True))
    maximum = max(max(old, new) for _, old, new in rows)
    gap = 111
    initial = 323 + max(0, 3 - len(rows)) * 37
    for index, (label, old, new) in enumerate(rows):
        y = initial + index * gap
        draw.text((60, y + 20), label, fill=CREAM, font=font(28, True))
        for offset, value, hue in ((0, old, BEFORE), (38, new, AFTER)):
            end = 440 + max(2, round(810 * value / maximum))
            draw.rounded_rectangle((440, y + offset, end, y + offset + 24), radius=5, fill=hue)
            draw.text((1438, y + offset + 11), f"{value:,.{digits}f} {unit}", anchor="rm",
                      fill=CREAM, font=font(24))
    draw.line((60, 787, 1440, 787), fill=EDGE, width=2)
    draw.text((60, 813), HARDWARE, fill=MUTED, font=font(22))
    draw.text((60, 847), "Medians of three separate, unrecorded runs per workload on the same laptop.",
              fill=MUTED, font=font(21))
    image.save(directory / f"{name}.png")


def technical_cards(output, fonts):
    repo = Path(__file__).resolve().parents[2]
    bold = lambda size: ImageFont.truetype(str(fonts / "segoeuib.ttf"), size)
    normal = lambda size: ImageFont.truetype(str(fonts / "segoeui.ttf"), size)
    mono = ImageFont.truetype(str(fonts / "consola.ttf"), 24)
    image = Image.new("RGB", SIZE, INK)
    draw = ImageDraw.Draw(image)
    draw.text((62, 55), "Inside the hybrid renderer", fill=CREAM, font=bold(58))
    flows = [
        ("RC3", ("Python validates and composes each scene.", "FFmpeg decodes SVG with librsvg and encodes H.264."), BEFORE),
        ("Oxide · Studio and 2D", ("Laravel Rust serves Studio on loopback.",
         "Python composes the same frames. resvg supplies eligible SVG pictures to the same encoder."), AFTER),
        ("Preserved", ("Blender remains the mechanical renderer. Puck narration follows the original timeline.",), MUTED),
    ]
    for index, (label, lines, color) in enumerate(flows):
        y = 185 + index * 218
        draw.rounded_rectangle((62, y, 1438, y + 175), radius=20, outline=EDGE, width=2, fill="#1c2b3e")
        draw.text((91, y + 18), label, fill=color, font=bold(33))
        for line_number, line in enumerate(lines):
            draw.text((92, y + 69 + 38 * line_number), line, fill=CREAM, font=normal(27))
    draw.text((66, 854), "Studio request handling and render costs are measured separately.", fill=MUTED, font=normal(22))
    image.save(output / "technical-architecture.png")

    image = Image.new("RGB", SIZE, INK)
    draw = ImageDraw.Draw(image)
    draw.text((62, 55), "The Windows implementation", fill=CREAM, font=bold(58))
    studio = (repo / "native/studio-server/src/main.rs").read_text(encoding="utf-8").splitlines()
    renderer = (repo / "native/svg-probe/src/main.rs").read_text(encoding="utf-8").splitlines()
    serve = next(i for i, line in enumerate(studio) if "match app" in line)
    raster = next(i for i, line in enumerate(renderer) if line.startswith("fn rasterize("))
    for y, label, lines in ((171, "Laravel loopback listener", studio[serve:serve + 5]),
                            (473, "Ordered pixel production", renderer[raster + 1:raster + 7])):
        draw.rounded_rectangle((62, y, 1438, y + 263), radius=20, outline=EDGE, width=2, fill="#1c2b3e")
        draw.text((91, y + 18), label, fill=AFTER, font=bold(32))
        for index, line in enumerate(lines):
            draw.text((92, y + 65 + index * 27), line.rstrip(), fill=CREAM, font=mono)
    draw.text((66, 854), "Excerpts from the compiled Oxide Rust source.", fill=MUTED, font=normal(24))
    image.save(output / "technical-code.png")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ("comparison", "fonts", "output"):
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    data = json.loads(args.comparison.read_bytes())
    if data["hybrid_environment"]["stickloom_version"] != "0.1.0rc4.dev5":
        raise ValueError("This chart includes the measured 0.1.0rc4.dev5 configuration.")
    workloads = data["workloads"]
    args.output.mkdir()
    studio = workloads["I"]
    metrics = [
        ("cold-rendering", "Cold rendering", "Matched 30 fps projects · first complete output",
         time_rows(workloads, ("A", "B", "D")), "s", 2),
        ("complex-illustration", "Complex illustration", "Full film export · both resolutions preserved",
         time_rows(workloads, ("B", "D", "K")), "s", 2),
        ("incremental", "Incremental rendering", "60 frames redrawn · 540 lossless pictures reused",
         time_rows(workloads, ("F",)), "s", 2),
        ("cached-export", "Unchanged warm export", "Same delivered picture, narration and captions within each runtime",
         time_rows(workloads, ("G",)), "s", 3),
        ("batch-production", "Batch production", "Five silent 720p films · processed serially",
         time_rows(workloads, ("J",)), "s", 2),
        ("studio-startup", "Studio startup", "Cold managed CLI launch · same selectable example",
         [("Loopback listener", studio["listener_before_s"], studio["listener_hybrid_s"]),
          ("Usable selected preview", studio["before"]["median_s"], studio["hybrid"]["median_s"])], "s", 3),
        ("peak-memory", "Peak process-tree memory", "Summed sampled working sets may include shared pages",
         resource_rows(workloads, "peak_process_tree_rss_bytes", 1048576), "MiB", 0),
        ("cpu-time", "Observed render CPU time", "CPU seconds summed across sampled render processes",
         resource_rows(workloads, "sum_process_tree_cpu_seconds_observed"), "CPU s", 1),
        ("cpu-utilization", "Sampled CPU utilization", "Mean active render-process utilization · 100% equals one core",
         resource_rows(workloads, "mean_sampled_render_cpu_pct_of_one_core"), "%", 0),
    ]
    for item in metrics:
        draw_card(args.output, args.fonts, *item)
    technical_cards(args.output, args.fonts)


if __name__ == "__main__":
    main()
