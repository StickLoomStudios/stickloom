"""Query public OSV advisory data for the exact Python and Rust versions in a release BOM."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


OSV = "https://api.osv.dev/v1"


def request(path, body=None):
    data = None if body is None else json.dumps(body).encode()
    query = Request(OSV + path, data, {"Content-Type": "application/json", "User-Agent": "StickLoom-release-audit"})
    for attempt in range(3):
        try:
            with urlopen(query, timeout=45) as response:
                return json.load(response)
        except (TimeoutError, URLError) as error:
            if attempt == 2 or isinstance(error, HTTPError) and error.code < 500 and error.code != 429:
                raise
            sleep(2 ** attempt)


def query_batch(purls):
    reports = {purl: {} for purl in purls}
    pending = [(purl, None) for purl in purls]
    while pending:
        values = [{"package": {"purl": purl}, **({"page_token": token} if token else {})}
                  for purl, token in pending]
        response = request("/querybatch", {"queries": values})["results"]
        next_page = []
        for (purl, token), entry in zip(pending, response, strict=True):
            reports[purl].update((record["id"], record) for record in entry.get("vulns", []))
            if following := entry.get("next_page_token"):
                if following == token:
                    raise ValueError("OSV repeated a pagination token.")
                next_page.append((purl, following))
        pending = next_page
    return {purl: list(items.values()) for purl, items in reports.items()}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("bom", type=Path)
    cli.add_argument("receipt", type=Path)
    args = cli.parse_args()
    bom = json.loads(args.bom.read_bytes())
    purls = sorted({item["purl"] for item in bom["components"] if item.get("type") == "library"
                    and item.get("purl", "").startswith(("pkg:pypi/", "pkg:cargo/"))})
    if not purls:
        raise ValueError("The release BOM contains no identified package dependencies.")
    matches = {}
    for offset in range(0, len(purls), 75):
        matches.update(query_batch(purls[offset:offset + 75]))
    found = {purl: items for purl, items in matches.items() if items}
    advisory_ids = sorted({item["id"] for items in found.values() for item in items})
    details = {identifier: request("/vulns/" + quote(identifier, safe="")) for identifier in advisory_ids}
    report = {"service": OSV, "checked_utc": datetime.now(timezone.utc).isoformat(), "queried_versions": purls,
              "matched_packages": found, "advisories": details}
    with args.receipt.open("x", encoding="utf-8") as file:
        json.dump(report, file, ensure_ascii=False, indent=2)
        file.write("\n")
    print(f"{len(purls)} exact package versions queried, {len(advisory_ids)} distinct advisory records.")


if __name__ == "__main__":
    main()
