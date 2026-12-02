"""Command-line entry point for local StickLoom projects."""
import argparse
from importlib.resources import files
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys

from . import ORIENTATIONS
from .media import executable, ffmpeg_capabilities, run

EXAMPLES = ("native-reference", "full-canvas-reference", "cam-and-follower", "cutaway-drive", "lantern-current",
            "the-last-ferry", "moon-phases", "planetary-gearbox", "transfer-loop")


def local_hardware():
    result = {"cpu_logical": os.cpu_count(), "free_bytes": shutil.disk_usage(Path.cwd()).free}
    if os.name == "nt":
        import ctypes

        class MemoryStatus(ctypes.Structure):
            _fields_ = [("length", ctypes.c_uint32), ("load", ctypes.c_uint32),
                        *[(field, ctypes.c_uint64) for field in (
                            "total_physical", "available_physical", "total_page_file", "available_page_file",
                            "total_virtual", "available_virtual", "available_extended_virtual")]]
        memory = MemoryStatus()
        memory.length = ctypes.sizeof(memory)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
            result["physical_memory_bytes"] = memory.total_physical
    try:
        nvidia = executable("nvidia-smi")
        lines = run([nvidia, "--query-gpu=name,memory.total,driver_version",
                     "--format=csv,noheader,nounits"], timeout=5).decode(errors="replace").splitlines()
        result["nvidia_devices"] = [
            {"name": name.strip(), "vram_mib": int(mib), "driver": driver.strip()}
            for name, mib, driver in (row.rsplit(",", 2) for row in lines)
        ]
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return result


def doctor():
    report = {"python": platform.python_version(), "platform": platform.system(),
              **local_hardware()}
    try:
        ffmpeg = executable("ffmpeg")
        ffprobe = executable("ffprobe")
        report["ffmpeg"] = run([ffmpeg, "-version"]).decode(errors="replace").splitlines()[0]
        report["ffprobe"] = run([ffprobe, "-version"]).decode(errors="replace").splitlines()[0]
        report["capabilities"] = ffmpeg_capabilities(ffmpeg)
        report["ready_2d"] = all(report["capabilities"][key] for key in ("librsvg", "libx264"))
        report["ready_2d_narration_encoder"] = report["capabilities"]["aac"]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        report["ready_2d"] = False
        report["media_error"] = str(error)
    try:
        blender = executable("blender")
        report["blender"] = run([blender, "--version"]).decode(errors="replace").splitlines()[0]
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        report["blender_status"] = str(error)
    print(json.dumps(report, indent=2))
    return 0 if report["ready_2d"] else 1


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "3d":
        try:
            from .threed.studio import main as main_3d
        except ModuleNotFoundError:
            print("stickloom: install stickloom[three-d] to use this command.", file=sys.stderr)
            return 1
        return main_3d(sys.argv[2:])
    parser = argparse.ArgumentParser(prog="stickloom", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("3d", help="Render a data-only Blender production")
    commands.add_parser("doctor", help="Check locally installed rendering tools")
    commands.add_parser("schema", help="Print the 2D project JSON Schema")
    commands.add_parser("authoring-contract", help="Print the versioned Studio authoring contract")
    studio = commands.add_parser("studio", help="Start the local visual studio")
    studio.add_argument("--workspace", type=Path, default=Path.home() / ".stickloom" / "studio")
    studio.add_argument("--port", type=int, default=8779)
    studio.add_argument("--models", type=Path)
    studio.add_argument("--open", action="store_true", help="Open Studio in the default browser")
    mix = commands.add_parser("mix", help="Render a mixed SVG and Blender montage")
    mix.add_argument("project", type=Path)
    mix.add_argument("output", type=Path)
    mix.add_argument("--cache", type=Path)
    mix.add_argument("--models", type=Path)
    mix.add_argument("--validate", action="store_true", help="validate the montage without rendering")
    demo = commands.add_parser("example", help="Save an editable example without overwriting existing files")
    demo.add_argument("name", choices=EXAMPLES)
    demo.add_argument("destination", type=Path)
    inspect = commands.add_parser("cache-info", help="Summarize the 2D cache without modifying it")
    inspect.add_argument("directory", type=Path)
    validate = commands.add_parser("validate", help="Check a 2D project")
    render = commands.add_parser("render", help="Render an MP4 and WebVTT into a new directory")
    for sub in (validate, render):
        sub.add_argument("project", type=Path)
        sub.add_argument("--orientation", choices=ORIENTATIONS, default="horizontal")
    render.add_argument("output", type=Path)
    render.add_argument("--resolution", choices=("360p", "720p", "1080p"), default="720p")
    render.add_argument("--models", type=Path, help="Local Kokoro model-files-v1.1 directory for Puck narration")
    render.add_argument("--cache", type=Path, help="Optional directory for verified export reuse")
    render.add_argument("--threads", type=int, choices=range(1, 9), default=2, metavar="1-8")
    render.add_argument("--cache-max-mib", type=int, default=1024, help="2D cache write ceiling in MiB (default: 1024)")
    render.add_argument("--raster-workers", type=int, choices=[1, 2], help="override compatibility raster workers")
    render.add_argument("--raster", choices=("auto", "native", "compatibility"),
                        help="choose the SVG renderer (default: auto)")
    args = parser.parse_args()
    try:
        if args.command == "studio":
            if native := os.environ.get("STICKLOOM_STUDIO_NATIVE"):
                from .native_studio import launch
                return launch(native, args.workspace, args.port, args.models, args.open)
            from .studio import launch
            return launch(args.workspace, args.port, args.models, args.open)
        if args.command == "mix":
            from .montage import load_montage, render_montage

            if args.validate:
                manifest, clips, _ = load_montage(args.project)
                result = {"valid": True, "title": manifest["title"], "clips": len(clips)}
            else:
                result = render_montage(args.project, args.output, executable("ffmpeg"), executable("ffprobe"),
                                        args.models, args.cache)
            print(json.dumps(result, indent=2))
            return 0
        if args.command == "cache-info":
            from . import cache
            print(json.dumps(cache.info(args.directory), indent=2))
            return 0
        if args.command == "doctor":
            return doctor()
        if args.command == "authoring-contract":
            from .authoring import contract
            print(json.dumps(contract(), indent=2, ensure_ascii=False))
            return 0
        if args.command == "schema":
            from .contracts import schema
            print(json.dumps(schema(), indent=2))
            return 0
        if args.command == "example":
            data = files("stickloom").joinpath("examples", args.name + ".json").read_bytes()
            with args.destination.open("xb") as stream:
                stream.write(data)
            return 0
        from .contracts import load_story
        story = load_story(args.project, args.orientation)
        if args.command == "validate":
            result = {"valid": True, "title": story["title"], "scenes": len(story["scenes"])}
        else:
            from .twod import render as render_story
            if not 1 <= args.cache_max_mib <= 1024 * 1024:
                raise ValueError("Cache write ceiling must be between 1 and 1,048,576 MiB.")
            result = render_story(story, args.output.resolve(), args.orientation, args.resolution,
                                  executable("ffmpeg"), executable("ffprobe"), args.models, args.cache,
                                  args.threads, args.cache_max_mib, raster_workers=args.raster_workers,
                                  raster_mode=args.raster)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f"stickloom: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("stickloom: interrupted.", file=sys.stderr)
        return 130
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
