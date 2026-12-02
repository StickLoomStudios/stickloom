"""Report which StickLoom workflows the active Python can run locally."""
import argparse
from importlib import import_module
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import platform
import subprocess
import sys


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--require", action="append", choices=("2d", "3d", "narration"))
    parser.add_argument("--models", type=Path, help="locally installed verified Kokoro model directory")
    args = parser.parse_args()
    report = {"schema_version": 1, "python": platform.python_version(), "platform": platform.system(),
              "workflows": dict.fromkeys(("2d", "3d", "narration"), False), "actions": {}}
    try:
        report["stickloom"] = version("stickloom")
    except PackageNotFoundError:
        report["actions"]["install"] = "Install the matching StickLoom release using its guided or manual instructions."
    else:
        try:
            doctor = subprocess.run([sys.executable, "-I", "-m", "stickloom.cli", "doctor"],
                                    stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
            report["doctor"] = json.loads(doctor.stdout)
            detection = report["doctor"]
            report["workflows"]["2d"] = doctor.returncode == 0 and detection.get("ready_2d", False)
            if not report["workflows"]["2d"]:
                report["actions"]["2d"] = "Configure a matched FFmpeg/FFprobe pair with librsvg and libx264."
            media = bool(detection.get("ffmpeg") and detection.get("ffprobe") and
                         detection.get("capabilities", {}).get("libx264"))
            try:
                import_module("stickloom.threed.studio")
                report["workflows"]["3d"] = bool(detection.get("blender") and media)
            except ImportError:
                pass
            if not report["workflows"]["3d"]:
                report["actions"]["3d"] = "Configure Blender and FFmpeg/FFprobe with libx264 and install the StickLoom 3D extras."
            if args.models is not None:
                from stickloom.voice import check_model

                try:
                    _, packages = check_model(args.models)
                    report["narration_packages"] = packages
                    report["workflows"]["narration"] = bool(report["workflows"]["2d"] and
                                                           detection.get("ready_2d_narration_encoder"))
                    if not report["workflows"]["narration"]:
                        report["actions"]["narration"] = "Use FFmpeg with librsvg, libx264 and AAC for narrated 2D."
                except (OSError, ValueError) as error:
                    report["actions"]["narration"] = str(error)
            else:
                report["actions"]["narration"] = "Use --models with the verified local Kokoro model folder to check narration."
        except (OSError, ValueError, subprocess.TimeoutExpired):
            report["actions"]["doctor"] = "Run stickloom doctor directly to check the installed runtime."
    report["requested"] = args.require or ["2d"]
    report["ready"] = all(report["workflows"][name] for name in report["requested"])
    print(json.dumps(report, indent=2))
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
