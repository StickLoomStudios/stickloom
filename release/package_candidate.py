"""Package the Windows candidate from an exact, locally committed source revision."""

import argparse
import hashlib
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from assemble import NATIVE_NAMES, VERSION, manifest, windows_bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--git", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--source-zip", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--native-studio", type=Path, required=True)
    parser.add_argument("--native-svg", type=Path, required=True)
    parser.add_argument("--native-notices", type=Path, required=True)
    parser.add_argument("--previous-layout", type=Path, required=True,
                        help="Verified branded Windows ZIP used only as a file layout reference.")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    source = Path(__file__).resolve().parents[1]

    def git(*command):
        return subprocess.check_output([args.git, "-C", str(source), *command]).strip()

    revision = args.revision
    if not re.fullmatch(r"[0-9a-f]{40}", revision) or git("rev-parse", "HEAD").decode() != revision:
        parser.error("The packaging checkout must be at the specified full Git commit.")
    if git("status", "--porcelain", "--untracked-files=all"):
        parser.error("Use a clean checkout of the exact release source.")
    if args.wheel.name != f"stickloom-{VERSION}-py3-none-any.whl":
        parser.error("The wheel must match the committed release version.")

    with ZipFile(args.source_zip) as archive:
        if archive.comment.decode("ascii") != revision or archive.testzip() is not None:
            parser.error("The source ZIP must be a Git archive of the release commit.")
        source_names = {name for name in archive.namelist() if not name.endswith("/")}
        with ZipFile(args.wheel) as wheel:
            for file in wheel.namelist():
                if file.startswith("stickloom/") and not file.endswith("/"):
                    if wheel.read(file) != archive.read("src/" + file):
                        parser.error(f"Wheel source differs from the committed release: {file}")

        with ZipFile(args.previous_layout) as previous:
            if previous.testzip() is not None:
                parser.error("The layout reference ZIP failed its checksum check.")
            previous_names = {name for name in previous.namelist() if not name.endswith("/")}
        selected = sorted(name for name in previous_names & source_names
                          if name != "SOURCE_COMMIT" and not name.startswith("windows-native/"))
        output = args.output.resolve()
        output.mkdir(exist_ok=False, parents=True)
        with TemporaryDirectory(dir=output.parent) as pending:
            bundle = Path(pending)
            for name in selected:
                file = bundle / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_bytes(archive.read(name))
            (bundle / "SOURCE_COMMIT").write_text(revision + "\n", encoding="ascii")
            windows_bundle(args.wheel, bundle, output / f"stickloom-{VERSION}-brand-windows-x64.zip",
                           (args.native_studio, args.native_svg, args.native_notices))

    shutil.copyfile(args.source_zip, output / f"stickloom-{VERSION}-source.zip")
    (output / "SOURCE_COMMIT").write_text(revision + "\n", encoding="ascii")
    manifest(output, list(output.iterdir()))


if __name__ == "__main__":
    main()
