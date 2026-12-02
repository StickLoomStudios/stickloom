"""Build local StickLoom installer and showcase archives from known release inputs."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
import tomllib
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


VERSION = tomllib.loads(Path(__file__).resolve().parents[1].joinpath("pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
NATIVE_NAMES = ("stickloom-studio.exe", "stickloom-svg-probe.exe", "THIRD_PARTY_LICENSES.zip")
FILMS = ("the-last-ferry", "moon-phases", "planetary-gearbox", "transfer-loop", "meet-stickloom")
DELIVERY = ("film.mp4", "captions.vtt", "contact.png", "poster.webp", "preview.webp", "receipt.json")


def package_version(value):
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?(?:\.dev\d+)?", value):
        raise argparse.ArgumentTypeError("Choose a dotted version or a release-candidate version.")
    return value


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def manifest(folder, paths):
    paths = sorted(paths, key=lambda p:p.relative_to(folder).as_posix())
    data = "".join(f"{sha(path)}  {path.relative_to(folder).as_posix()}\n" for path in paths)
    (folder/"SHA256SUMS").write_text(data,encoding="ascii")


def archive(root, destination, paths):
    source_epoch = os.environ.get("SOURCE_DATE_EPOCH")
    fixed_date = None
    if source_epoch is not None:
        # The ZIP format stores timestamps on a two-second grid from 1980 through 2107.
        earliest = datetime(1980, 1, 1, tzinfo=timezone.utc).timestamp()
        latest = datetime(2107, 12, 31, 23, 59, 58, tzinfo=timezone.utc).timestamp()
        epoch = min(latest, max(earliest, int(source_epoch)))
        fixed_date = datetime.fromtimestamp(epoch, timezone.utc).timetuple()[:6]
    with ZipFile(destination,"w",compression=ZIP_DEFLATED,compresslevel=6) as bundle:
        for item in sorted(paths):
            name = item.relative_to(root).as_posix()
            if fixed_date is None:
                bundle.write(item, name)
                continue
            member = ZipInfo(name, fixed_date)
            member.compress_type = ZIP_DEFLATED
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            member.file_size = item.stat().st_size
            with item.open("rb") as source, bundle.open(member, "w") as output:
                shutil.copyfileobj(source, output)
    with ZipFile(destination) as bundle:
        bad = bundle.testzip()
        if bad:
            raise ValueError(f"ZIP checksum failed for {bad}")


def extract_source(package, directory, version):
    with tarfile.open(package,"r:gz") as archive_:
        members = archive_.getmembers()
        for member in members:
            entry = PurePosixPath(member.name)
            if (entry.is_absolute() or any(value in {"..",".git",".venv","__pycache__"}
                for value in entry.parts) or "\\" in member.name or ":" in member.name or
                    not (member.isfile() or member.isdir())):
                raise ValueError(f"Unexpected source archive member: {member.name}")
        archive_.extractall(directory,filter="data")
    return directory / f"stickloom-{version}"


def windows_bundle(wheel, source, destination, native=()):
    shutil.copyfile(wheel,source/wheel.name)
    if native:
        binaries = source / "windows-native"
        binaries.mkdir()
        for name, file in zip(NATIVE_NAMES, native, strict=True):
            shutil.copyfile(file, binaries / name)
    installer_files = tuple(p for p in source.rglob("*") if p.is_file())
    manifest(source,installer_files)
    archive(source,destination,(*installer_files,source/"SHA256SUMS"))


def showcase(projects, landscape, portrait, root):
    for name in FILMS:
        dest = root / name
        dest.mkdir()
        for file in (projects/name).iterdir():
            if file.is_file() and file.suffix in {".json",".md"} and "-draft" not in file.stem:
                shutil.copyfile(file,dest/file.name)
        transcript = [" ".join(text.split()) for text in (dest/"NARRATION.md").read_text(encoding="utf-8").strip().split("\n\n")[1:]]
        for role, source in (("landscape",landscape),("portrait",portrait)):
            orientation = dest / role
            orientation.mkdir()
            for file in DELIVERY:
                shutil.copyfile(source/name/file,orientation/file)
            data = json.loads((orientation/"receipt.json").read_bytes())
            if data["draft"] or sha(orientation/"film.mp4") != data["sha256"]:
                raise ValueError(f"Missing final verified media for {name} {role}")
            streams = data["media"]["streams"]
            video = next(s for s in streams if s["codec_type"] == "video")
            expected = (1280,720) if role == "landscape" else (720,1280)
            if (video["width"],video["height"]) != expected or video["avg_frame_rate"] != "30/1" or not any(
                    s["codec_type"] == "audio" and s["codec_name"] == "aac" for s in streams):
                raise ValueError(f"Unexpected dimensions, timing or sound for {name} {role}")
            cues = []
            for block in (orientation/"captions.vtt").read_text(encoding="utf-8").strip().split("\n\n"):
                lines = block.splitlines()
                for index, line in enumerate(lines):
                    if " --> " in line:
                        cues.append(" ".join(" ".join(lines[index+1:]).split()))
                        break
            if cues != transcript:
                raise ValueError(f"Caption text differs from the editable transcript for {name} {role}.")
            data["media"]["format"]["filename"] = "film.mp4"
            (orientation/"receipt.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    (root/"README.md").write_text(
        "# StickLoom showcases\n\nEach film has editable JSON, Puck narration text and asset information. "
        "Landscape and portrait folders include media, captions, visual samples and render receipts.\n",
        encoding="utf-8")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("builds",type=Path)
    cli.add_argument("output",type=Path)
    cli.add_argument("--version",type=package_version,default=VERSION)
    cli.add_argument("--native-studio",type=Path)
    cli.add_argument("--native-svg",type=Path)
    cli.add_argument("--native-notices",type=Path)
    cli.add_argument("--windows-only",action="store_true")
    cli.add_argument("--projects",type=Path)
    cli.add_argument("--landscape",type=Path)
    cli.add_argument("--portrait",type=Path)
    cli.add_argument("--source-commit")
    cli.add_argument("--sbom",type=Path)
    cli.add_argument("--hardware",type=Path,help="Scope and hardware for the measured films")
    args = cli.parse_args()
    final = args.output.resolve()
    version = args.version
    native = (args.native_studio, args.native_svg, args.native_notices)
    if any(native) and not all(native):
        cli.error("Supply both Windows native executables and their bundled notices together.")
    native = native if all(native) else ()
    filenames = [f"stickloom-{version}-py3-none-any.whl",f"stickloom-{version}.tar.gz"]
    if args.windows_only:
        with TemporaryDirectory(prefix="stickloom-windows-") as temp:
            source = extract_source(args.builds/filenames[1],Path(temp),version)
            with final.open("xb"):
                pass
            windows_bundle(args.builds/filenames[0],source,final,native)
        return
    if not all((args.projects,args.landscape,args.portrait,args.source_commit,args.sbom,args.hardware)):
        cli.error("Complete assembly requires showcase sources, landscape and portrait, source commit, SBOM and hardware.")
    final.mkdir()
    for name in filenames:
        shutil.copyfile(args.builds/name,final/name)
    shutil.copyfile(args.sbom,final/"sbom.cyclonedx.json")
    (final/"SOURCE_COMMIT").write_text(args.source_commit.strip()+"\n",encoding="ascii")
    with TemporaryDirectory(prefix="release-packing-") as temp:
        stage = Path(temp)
        source = extract_source(final/filenames[1],stage,version)
        shutil.copyfile(source/"requirements-release.txt",final/"requirements-release.txt")
        shutil.copyfile(source/"docs"/"PUBLICATION_READINESS.md",final/"PUBLICATION_READINESS.md")
        windows_bundle(final/filenames[0],source,final/f"stickloom-{version}-windows-x64.zip",native)

        demo = stage/"showcases"
        demo.mkdir()
        showcase(args.projects,args.landscape,args.portrait,demo)
        shutil.copyfile(args.hardware,demo/"RENDERING.md")
        shutil.copyfile(source/"LICENSES"/"Apache-2.0.txt",demo/"LICENSE.txt")
        samples = tuple(p for p in demo.rglob("*") if p.is_file())
        manifest(demo,samples)
        archive(demo,final/f"stickloom-{version}-showcases.zip",(*samples,demo/"SHA256SUMS"))

    package_members = tuple(final.iterdir())
    manifest(final,package_members)
    archive(final,final/f"stickloom-{version}-complete.zip",(*package_members,final/"SHA256SUMS"))
    # The external manifest also addresses the complete archive.
    manifest(final,[p for p in final.iterdir() if p.name != "SHA256SUMS"])


if __name__ == "__main__":
    main()
