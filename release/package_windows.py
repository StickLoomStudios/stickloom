"""Assemble the Windows core and NSIS single-file setup."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
from zipfile import ZipFile

from assemble import VERSION, archive, manifest, sha


def unpack_pinned(pins, name, source, target):
    if source.stat().st_size != pins[name]["bytes"] or sha(source) != pins[name]["sha256"]:
        raise ValueError(f"{name} archive differs from the release pin")
    if name == "python":
        with tarfile.open(source) as bundle:
            bundle.extractall(target, filter="data")
    else:
        with ZipFile(source) as bundle:
            for member in bundle.namelist():
                if not (target / member).resolve().is_relative_to(target):
                    raise ValueError("Unexpected media archive member")
            bundle.extractall(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("python-archive", "native", "crt", "wheelhouse", "wheel", "nsis", "output", "source", "nsis-license"):
        parser.add_argument("--" + arg, type=lambda value: Path(value).resolve(), required=True)
    parser.add_argument("--ffmpeg-archive", type=lambda value: Path(value).resolve(),
                        help="Include the pinned archive when building an offline package with corresponding source")
    args = parser.parse_args()
    checkout = Path(__file__).resolve().parents[1]
    if args.wheel.name != f"stickloom-{VERSION}-py3-none-any.whl":
        parser.error("Pass the wheel for this exact candidate")
    with ZipFile(args.source) as source, ZipFile(args.wheel) as wheel:
        revision = source.comment.decode("ascii")
        if revision != subprocess.check_output(["git", "-C", str(checkout), "rev-parse", "HEAD"], text=True).strip():
            parser.error("The source ZIP and checkout must identify the same commit")
        if subprocess.check_output(["git", "-C", str(checkout), "status", "--porcelain"]):
            parser.error("Use a clean release checkout")
        for name in wheel.namelist():
            if name.startswith("stickloom/") and not name.endswith("/") and wheel.read(name) != source.read("src/" + name):
                parser.error(f"The wheel differs from the committed source at {name}")

    output = args.output
    portable = output / "portable"
    payload = portable / "app"
    runtime = payload / "runtime"
    runtime.mkdir(parents=True)
    (portable / ".stickloom-rc6").write_text("StickLoom Studio Windows RC6", encoding="ascii")
    install = checkout / "install"
    pins = json.loads((install / "dependencies.json").read_bytes())
    unpack_pinned(pins, "python", args.python_archive, runtime)
    if args.ffmpeg_archive:
        unpack_pinned(pins, "ffmpeg", args.ffmpeg_archive, runtime)
        media, = runtime.glob("ffmpeg-*")
        media.rename(runtime / "media")
    python = runtime / "python/python.exe"
    pip = [str(python), "-I", "-B", "-m", "pip", "--isolated", "--disable-pip-version-check",
           "install", "--no-index", "--no-compile", "--only-binary=:all:"]
    subprocess.run(pip + ["--find-links", str(args.wheelhouse), "--require-hashes",
                          "-r", str(checkout / "requirements-release.txt")], check=True)
    subprocess.run(pip + ["--no-deps", str(args.wheel)], check=True)
    pip_scripts = runtime / "python/Scripts"
    if pip_scripts.is_dir():
        # pip-generated entry points contain the assembly path. Studio uses python -m.
        shutil.rmtree(pip_scripts)
    native = runtime / "native"
    native.mkdir()
    for name in ("stickloom-studio.exe", "stickloom-svg-probe.exe", "THIRD_PARTY_LICENSES.zip"):
        shutil.copyfile(args.native / name, native / name)
    crt = sorted(args.crt.glob("*.dll"))
    if not {"msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll"} <= {p.name for p in crt}:
        raise ValueError("Use the complete authorized x64 Visual C++ CRT redistribution directory")
    for dll in crt:
        shutil.copyfile(dll, python.parent / dll.name)
    shutil.copyfile(args.crt / "vcruntime140.dll", native / "vcruntime140.dll")
    for name in ("dependencies.json", "stickloom.ico"):
        shutil.copyfile(install / name, payload / name)
    for name in ("LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"):
        shutil.copyfile(checkout / name, payload / name)
    shutil.copytree(checkout / "LICENSES", payload / "LICENSES")
    shutil.copyfile(args.nsis_license, payload / "NSIS-LICENSE.txt")
    (payload / "SOURCE_COMMIT").write_text(revision + "\n", encoding="ascii")

    def compile_nsis(name, destination, *defines):
        subprocess.run([str(args.nsis), "/V2", f"/DOUTPUT={destination}", *defines, str(install / name)], check=True)

    launcher = payload / "StickLoom Studio.exe"
    compile_nsis("Windows-Launcher.nsi", launcher)
    shutil.copyfile(launcher, portable / launcher.name)
    manifest(payload, (file for file in payload.rglob("*") if file.is_file()))
    exe = output / "StickLoom-Setup-x64.exe"
    media_definition = ("/DOFFLINE_MEDIA",) if args.ffmpeg_archive else ()
    compile_nsis("Windows-Setup.nsi", exe, f"/DPAYLOAD={payload}", *media_definition)
    portable_zip = output / f"stickloom-{VERSION}-portable-windows-x64.zip"
    archive(portable, portable_zip, (file for file in portable.rglob("*") if file.is_file()))
    source_zip = output / f"stickloom-{VERSION}-source.zip"
    shutil.copyfile(args.source, source_zip)
    manifest(output, (exe, portable_zip, source_zip))


if __name__ == "__main__":
    main()
