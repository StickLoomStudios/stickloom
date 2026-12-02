"""Build the Windows Rust dependency inventory and retain bundled upstream notices."""
import argparse
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZIP_DEFLATED, ZipFile

from assemble import package_version


def locked(path):
    return {(entry["name"], entry["version"]): entry["checksum"]
            for entry in tomllib.loads(path.read_text(encoding="utf-8"))["package"] if "checksum" in entry}


def platform_packages(path):
    data = json.loads(path.read_bytes())
    by_id = {package["id"]: package for package in data["packages"]}
    graph = {node["id"]: node["deps"] for node in data["resolve"]["nodes"]}
    pending = list(data["workspace_members"])
    reachable = set()
    while pending:
        identifier = pending.pop()
        if identifier in reachable:
            continue
        reachable.add(identifier)
        pending.extend(dep["pkg"] for dep in graph[identifier]
                       if any(spec["kind"] != "dev" for spec in dep["dep_kinds"]))
    return [by_id[identifier] for identifier in reachable]


def license_files(package):
    root = Path(package["manifest_path"]).parent.resolve(strict=True)
    paths = {entry for entry in root.iterdir() if entry.is_file()
             and entry.name.upper().startswith(("LICENSE", "LICENCE", "NOTICE", "COPYING", "COPYRIGHT", "UNLICENSE"))}
    for folder in root.iterdir():
        if folder.is_dir() and folder.name.lower() in {"licenses", "licences"}:
            paths.update(entry for entry in folder.rglob("*") if entry.is_file())
    if package.get("license_file"):
        declared = (root / package["license_file"]).resolve(strict=True)
        if not declared.is_relative_to(root) or not declared.is_file():
            raise ValueError(f"Unexpected license path for {package['name']}")
        paths.add(declared)
    if any(not path.resolve(strict=True).is_relative_to(root) for path in paths):
        raise ValueError(f"An upstream notice for {package['name']} is outside its crate.")
    return root, sorted(paths)


def component(package, hashes):
    name, version = package["name"], package["version"]
    identifier = f"pkg:cargo/{name}@{version}"
    result = {"type": "library" if package["source"] else "application", "name": name, "version": version,
              "purl": identifier, "bom-ref": identifier}
    if package.get("license"):
        result["licenses"] = [{"expression": package["license"].replace(" / ", " OR ").replace("/", " OR ")}]
    if package["source"]:
        result["hashes"] = [{"alg": "SHA-256", "content": hashes[(name, version)]}]
        result["externalReferences"] = [{"type": "distribution", "url": f"https://crates.io/crates/{name}/{version}"}]
    return result


def build(args):
    packages = {}
    hashes = {}
    for meta, lock in args.graph:
        hashes.update(locked(Path(lock)))
        for crate in platform_packages(Path(meta)):
            key = (crate["name"], crate["version"])
            packages[key] = crate

    rows = []
    with TemporaryDirectory(prefix="stickloom-license-") as directory:
        stage = Path(directory)
        for (name, version), crate in sorted(packages.items()):
            if crate["source"] is None:
                continue
            folder = stage / "crates" / f"{name}-{version}"
            root, paths = license_files(crate)
            notices = []
            for path in paths:
                destination = folder / path.relative_to(root)
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(path.read_bytes())
                notices.append(destination.relative_to(stage).as_posix())
            rows.append({"name": name, "version": version, "declared_license": crate.get("license"),
                         "upstream": f"https://crates.io/crates/{name}/{version}",
                         "notices": notices})
        (stage / "licenses.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
        (stage / "README.md").write_text(
            "# StickLoom native dependency notices\n\n"
            "The included inventory records the declared license and corresponding source of each Windows crate. "
            "Package-supplied license and notice files are retained under crates/. "
            "These notices accompany the Laravel Studio and native SVG renderer.\n",
            encoding="utf-8")
        with ZipFile(args.output / "THIRD_PARTY_LICENSES.zip", "x", compression=ZIP_DEFLATED) as archive:
            for path in sorted(stage.rglob("*")):
                if path.is_file():
                    archive.write(path, path.relative_to(stage).as_posix())

    base = json.loads(args.python_bom.read_bytes())
    base["metadata"]["component"].update(version=args.version, purl=f"pkg:pypi/stickloom@{args.version}")
    base["components"].extend(component(data, hashes) for _, data in sorted(packages.items()))
    (args.output / "sbom.cyclonedx.json").write_text(json.dumps(base, indent=2) + "\n", encoding="utf-8")
    (args.output / "native-licenses.json").write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")
    review = [row for row in rows if not row["declared_license"] or not row["notices"]]
    (args.output / "native-license-review.json").write_text(json.dumps(review, indent=2) + "\n", encoding="utf-8")
    print(f"{len(rows)} platform Rust dependencies; {len(review)} have incomplete package-supplied notices.")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("python_bom", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--version", type=package_version, required=True)
    cli.add_argument("--graph", nargs=2, metavar=("METADATA", "LOCK"), action="append", required=True)
    args = cli.parse_args()
    args.output.mkdir()
    build(args)


if __name__ == "__main__":
    main()
