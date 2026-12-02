"""Check the permanent RC3 release, media-tool archives and project digests."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


RC3_SOURCE = "b843cbee2995c0f02c3497492067ab927d710a0d"
MAGIC_SOURCE = "f8450296d871c3fbe7807d2399d11e1121fda0e6"
MAGIC_ARCHIVE = "1b00f5300c0b0ec6b598c3eb29a6e607268b1c8cf12737c44974fe62cbbc3e7d"
WINDOWS_ARCHIVE = "stickloom-0.1.0rc3-windows-x64.zip"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def matches(folder, expected):
    result = {}
    for name,value in expected.items():
        file = (folder/name).resolve(strict=True)
        if not file.is_relative_to(folder.resolve()) or not file.is_file():
            raise ValueError(f"Out-of-scope manifest member: {name}")
        actual = sha(file)
        if actual != value:
            raise ValueError(f"Wrong SHA-256 for {name}")
        result[name] = {"sha256":actual,"bytes":file.stat().st_size}
    return result


def read_sums(folder):
    out = {}
    for row in (folder/"SHA256SUMS").read_text(encoding="ascii").splitlines():
        check,name = row.split("  ",1)
        out[name] = check
    return out


def collect_pinned(value):
    if isinstance(value,dict):
        if "sha256" in value and "file" in value and "bytes" in value:
            yield value["file"],value["sha256"]
        for entry in value.values():
            yield from collect_pinned(entry)
    if isinstance(value,list):
        for entry in value:
            yield from collect_pinned(entry)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("performance_media",type=Path)
    cli.add_argument("report",type=Path)
    args = cli.parse_args()
    root = args.performance_media.resolve(strict=True)
    freeze = root/"01-baseline"
    artifacts = freeze/"artifacts"
    if (artifacts/"SOURCE_COMMIT").read_text(encoding="ascii").strip()!=RC3_SOURCE:
        raise ValueError("Incorrect release source revision.")
    releases = read_sums(artifacts)
    releases["project-magic-source.zip"] = MAGIC_ARCHIVE
    verified_archives = matches(artifacts,releases)
    with ZipFile(artifacts/WINDOWS_ARCHIVE) as installer:
        downloads = dict(collect_pinned(json.loads(installer.read("install/dependencies.json"))))
    if len(downloads) != 5:
        raise ValueError("Expected the qualified five native and model download records.")
    runtime = matches(freeze/"bootstrap",downloads)
    projects = root/"05-project-fixtures"
    entries = matches(projects,read_sums(projects))
    if len(entries)!=14:
        raise ValueError("Expected the complete fourteen-file fixture set.")
    report = {"rc3_source":RC3_SOURCE,"magic_source":MAGIC_SOURCE,"archives":verified_archives,
              "pinned_downloads":runtime,"fixtures":entries}
    args.report.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(f"Verified {len(verified_archives)} release packages, {len(runtime)} downloads and {len(entries)} inputs.")


if __name__ == "__main__":
    main()
