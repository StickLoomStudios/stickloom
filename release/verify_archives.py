"""Verify checksums, safe members and required files in the local release artifacts."""
import argparse
import hashlib
from pathlib import Path, PurePosixPath
import tarfile
from zipfile import ZipFile

from assemble import NATIVE_NAMES, VERSION, package_version

LICENSE = "Apache-2.0 AND GPL-3.0-or-later"
FILMS = ("the-last-ferry", "moon-phases", "planetary-gearbox", "transfer-loop", "meet-stickloom")
BANNED = {".git",".venv","node_modules","__pycache__","downloads","runtime","extras",".env"}
PRIVATE = {".exe",".dll",".onnx",".bin",".blend",".pem",".key",".pyc",".wav"}
NATIVE_FILES = {f"windows-native/{name}" for name in NATIVE_NAMES}


def assert_names(names, native_files=frozenset()):
    folded = set()
    for name in names:
        path = PurePosixPath(name)
        low = str(path).lower()
        if (not path.parts or path.is_absolute() or (path.suffix.lower() in PRIVATE and name not in native_files) or
                ":" in name or "\\" in name or ".." in path.parts or BANNED.intersection(path.parts) or low in folded):
            raise ValueError(f"Unsafe or private archive member: {name}")
        folded.add(low)


def digest(stream):
    return hashlib.file_digest(stream,"sha256").hexdigest()


def verify_manifest(manifest, names, opener, native_files=frozenset()):
    actual = set()
    for row in manifest.decode("ascii").splitlines():
        expected, item = row.split("  ",1)
        assert_names([item],native_files)
        if item in actual:
            raise ValueError(f"Duplicate checksum path: {item}")
        with opener(item) as stream:
            if digest(stream) != expected:
                raise ValueError(f"SHA-256 mismatch: {item}")
        actual.add(item)
    if actual != names - {"SHA256SUMS"}:
        raise ValueError(f"Unexpected checksum coverage: {names ^ (actual | {'SHA256SUMS'})}")
    return len(actual)


def verify_zip(path, critical, native_files=frozenset()):
    with ZipFile(path) as archive:
        names = archive.namelist()
        assert_names(names,native_files)
        if not critical.issubset(names):
            raise ValueError(f"Missing required files in {path.name}: {critical.difference(names)}")
        if any((item.external_attr >> 16) & 0o170000 == 0o120000 for item in archive.infolist()):
            raise ValueError("A release ZIP contains a symlink.")
        count = verify_manifest(archive.read("SHA256SUMS"),set(names),archive.open,native_files)
        for name in native_files:
            if name.endswith(".exe"):
                with archive.open(name) as stream:
                    if stream.read(2) != b"MZ":
                        raise ValueError(f"Native Windows file lacks a PE header: {name}")
        print(path.name, f"{count} entries verified")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("release",type=Path)
    parser.add_argument("--version",type=package_version,default=VERSION)
    parser.add_argument("--native",action="store_true",help="require the two native Windows binaries and notices")
    parser.add_argument("--windows-only",action="store_true",help="verify one Windows installer archive")
    args = parser.parse_args()
    root = args.release.resolve(strict=True)
    target = f"stickloom-{args.version}"
    wheel_name = f"{target}-py3-none-any.whl"
    required = {"README.md","AGENTS.md","requirements-release.txt","Start-StickLoom.cmd","install/Setup.ps1",
                "install/dependencies.json","docs/PUBLICATION_READINESS.md","docs/media/social-preview.png",
                "benchmarks/run_motion_canvas.cjs","docs/AUTHORING.md",".github/workflows/ci.yml",
                "agents/stickloom-authoring/SKILL.md","docs/EXTERNAL_TESTER.md","docs/TESTER_FEEDBACK.md"}
    native_files = NATIVE_FILES if args.native else frozenset()
    if args.native:
        required |= {"native/Cargo.lock","native/svg-probe/Cargo.lock","native/studio-server/src/main.rs"}
    if args.windows_only:
        verify_zip(root,required | {wheel_name} | native_files,native_files)
        return
    manifest = (root/"SHA256SUMS").read_bytes()
    names = {p.name for p in root.iterdir() if p.is_file()}
    count = verify_manifest(manifest,names,lambda name: (root/name).open("rb"))
    print(f"{count} release files match the outer manifest.")

    with ZipFile(root/wheel_name) as wheel:
        names = wheel.namelist()
        assert_names(names)
        if wheel.testzip():
            raise ValueError("The wheel ZIP integrity check failed.")
        meta = wheel.read(f"{target}.dist-info/METADATA").decode()
        assert f"License-Expression: {LICENSE}" in meta
        for name in ("Apache-2.0","GPL-3.0-or-later"):
            assert f"{target}.dist-info/licenses/LICENSES/{name}.txt" in names
        assert "stickloom/studio_assets/lantern-hero.webp" in names

    with tarfile.open(root/f"{target}.tar.gz","r:gz") as source:
        assert_names(source.getnames())
        if any(not (item.isfile() or item.isdir()) for item in source.getmembers()):
            raise ValueError("Source archive contains a special file or symlink.")
        relative = {PurePosixPath(name).relative_to(target).as_posix() for name in source.getnames()}
        if required - relative:
            raise ValueError(f"Source archive missing {required-relative}.")

    verify_zip(root/f"{target}-windows-x64.zip",required | {wheel_name} | native_files,native_files)
    showcase = {"LICENSE.txt","README.md","RENDERING.md"}
    for name in FILMS:
        project_files = ("project.json",) if name != "meet-stickloom" else (
            "landscape-release.json", "portrait-release.json", "intro.json", "illustration.json",
            "explanation.json", "mechanism.json", "outro.json",
        )
        showcase.update(f"{name}/{file}" for file in (*project_files,"AUTHORING_PROMPT.md","ASSETS.md","NARRATION.md"))
        for aspect in ("landscape","portrait"):
            showcase.update(f"{name}/{aspect}/{file}" for file in (
                "film.mp4","captions.vtt","contact.png","poster.webp","preview.webp","receipt.json",
            ))
    verify_zip(root/f"{target}-showcases.zip",showcase)
    verify_zip(root/f"{target}-complete.zip",{wheel_name,f"{target}.tar.gz",f"{target}-windows-x64.zip",
             f"{target}-showcases.zip","SOURCE_COMMIT","sbom.cyclonedx.json"})


if __name__ == "__main__":
    main()
