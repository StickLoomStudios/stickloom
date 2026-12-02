"""Audit local documentation links in a Git checkout or an extracted source archive."""
import argparse
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit


MARKDOWN = re.compile(r"!?(?:\[[^\]\n]*\])\(([^)\s]+)(?:\s+[^)]*)?\)")
HTML = re.compile(r'\b(?:src|href)="([^"]+)"')
FOLDER_FILES = ("README.md", "README", "index.html")


def links(path):
    source = path.read_text(encoding="utf-8")
    for target in set(MARKDOWN.findall(source) + HTML.findall(source)):
        route = urlsplit(target.strip("<>"))
        if not route.scheme and not route.netloc:
            yield unquote(route.path), unquote(route.fragment)


def headings(path):
    if path.suffix.lower() != ".md":
        return None
    found = []
    for match in re.finditer(r"^#{1,6}\s+(.+)$", path.read_text(encoding="utf-8"), re.M):
        label = re.sub(r"[^\w\s-]", "", match[1].lower(), flags=re.UNICODE)
        found.append(re.sub(r"\s+", "-", label.strip()))
    return set(found)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    documents = sorted([*root.glob("*.md"), *(root/"docs").rglob("*.md"),
                        *(root/"install").rglob("*.md"), *(root/"showcase").rglob("*.md"),
                        *(root/"agents").rglob("*.md"), *(root/"skills").rglob("*.md"),
                        *(root/"site").rglob("*.md")])
    failures = []
    checked = 0
    for document in documents:
        for location, anchor in links(document):
            checked += 1
            path = (document.parent / location).resolve() if location else document
            if not path.is_relative_to(root) or not path.exists():
                failures.append(f"{document.relative_to(root)} -> {location}#{anchor}: missing")
                continue
            if path.is_dir() and anchor:
                path = next((path / name for name in FOLDER_FILES if (path / name).is_file()), path)
            identifiers = headings(path) if anchor else None
            if identifiers is not None and anchor not in identifiers:
                failures.append(f"{document.relative_to(root)} -> {location}#{anchor}: anchor missing")
    print(f"Checked {checked} local links across {len(documents)} documents.")
    if failures:
        raise SystemExit("\n".join(failures))


if __name__ == "__main__":
    main()
