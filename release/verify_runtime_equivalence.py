"""Verify that repacking release documentation leaves the delivered Windows runtime unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


def runtime_file(name):
    # The sdist file list records additional documentation and is never loaded at runtime.
    if name == "src/stickloom.egg-info/SOURCES.txt":
        return False
    return (name.startswith(("src/", "install/", "windows-native/", "LICENSES/"))
            or name in {"Start-StickLoom.cmd", "pyproject.toml", "requirements-release.txt", "LICENSE", "NOTICE",
                        "THIRD_PARTY_NOTICES.md"}
            or name.endswith(".whl")) and not name.endswith("/")


def digest(bundle, name):
    with bundle.open(name) as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify(previous, candidate):
    with ZipFile(previous) as original, ZipFile(candidate) as repacked:
        original_files = {name for name in original.namelist() if runtime_file(name)}
        repacked_files = {name for name in repacked.namelist() if runtime_file(name)}
        if original_files != repacked_files:
            raise ValueError(f"Runtime package inventory differs: {sorted(original_files ^ repacked_files)}")
        required = {"Start-StickLoom.cmd", "install/Setup.ps1", "windows-native/stickloom-studio.exe",
                    "windows-native/stickloom-svg-probe.exe"}
        if required - original_files or not any(name.endswith(".whl") for name in original_files):
            raise ValueError("A qualified Windows bundle needs the launcher, setup, wheel and native executables")
        hashes = {}
        for name in sorted(original_files):
            checksum = digest(original, name)
            if checksum != digest(repacked, name):
                raise ValueError(f"Runtime hash differs for {name}")
            hashes[name] = checksum
        return {"byte_identical_runtime_files": len(hashes), "files": hashes}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    receipt = verify(args.previous, args.candidate)
    with args.receipt.open("x", encoding="utf-8") as log:
        json.dump(receipt, log, indent=2)
        log.write("\n")
    print(f"Verified {receipt['byte_identical_runtime_files']} unchanged Windows runtime files")
