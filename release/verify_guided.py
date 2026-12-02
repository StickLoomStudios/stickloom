"""Verify a local release ZIP from transfer through the guided first film."""
import argparse
from functools import partial
import hashlib
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
from threading import Thread
from time import perf_counter
from urllib.parse import quote
from urllib.request import urlopen
from zipfile import ZipFile


class QuietRequest(SimpleHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file,"sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    if os.name != "nt":
        parser.error("The guided release check requires Windows.")
    source = args.archive.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir()
    env = {key:value for key,value in os.environ.items() if not key.upper().startswith(("STICKLOOM_","PYTHON","PIP_"))}
    windows = Path(os.environ["SystemRoot"])
    env["PATH"] = os.pathsep.join((str(windows / "System32"),str(windows)))
    for key in ("HOME","USERPROFILE","APPDATA","LOCALAPPDATA","TEMP","TMP"):
        location = output / ("profile-" + key.lower())
        location.mkdir()
        env[key] = str(location)
    swap = output/"transfer"
    swap.mkdir()
    shutil.copyfile(source,swap/source.name)
    downloaded = output/source.name
    with ThreadingHTTPServer(("127.0.0.1",0),partial(QuietRequest,directory=swap)) as server:
        thread = Thread(target=server.serve_forever,daemon=True)
        thread.start()
        start = perf_counter()
        try:
            with urlopen(f"http://127.0.0.1:{server.server_port}/{quote(source.name)}",timeout=15) as stream:
                with downloaded.open("wb") as file:
                    shutil.copyfileobj(stream,file)
            download_seconds = perf_counter() - start
        finally:
            server.shutdown()
    if sha(downloaded) != sha(source):
        raise ValueError("Downloaded release ZIP differs from the archived input.")
    unpacked = output/"bundle"
    unpacked.mkdir()
    with ZipFile(downloaded) as bundle:
        for member in bundle.namelist():
            parts = PurePosixPath(member).parts
            if not parts or any(item in ("..","/") for item in parts) or ":" in member or "\\" in member:
                raise ValueError(f"Unexpected ZIP member: {member}")
        bundle.extractall(unpacked)
    for line in (unpacked/"SHA256SUMS").read_text(encoding="ascii").splitlines():
        digest,name = line.split("  ",1)
        member = (unpacked/name).resolve(strict=True)
        if not member.is_relative_to(unpacked) or sha(member) != digest:
            raise ValueError(f"Invalid payload digest: {name}")
    shell = windows/"System32/cmd.exe"
    root = output/"Managed runtime"
    beginning = perf_counter()
    with (output/"launcher.log").open("wb") as logs:
        code = subprocess.run(
            [shell,"/d","/c","Start-StickLoom.cmd","-Action","FirstFilm","-InstallDir",root,
             "-AcceptDownloads","-NoBrowser"],
            cwd=unpacked,env=env,stdout=logs,stderr=subprocess.STDOUT,timeout=900,
        ).returncode
    installation_seconds = perf_counter() - beginning
    total_seconds = perf_counter() - start
    if code:
        raise SystemExit(f"Guided installation returned {code}. See launcher.log.")
    needle, = (root/"Projects").glob("*/Export/receipt.json")
    report = json.loads(needle.read_bytes())
    media = needle.parent/"film.mp4"
    if (report["frames"],report["width"],report["height"],report["fps"],report["narration"]) != (200,640,360,30,False):
        raise ValueError("Unexpected first example output.")
    if sha(media) != report["sha256"]:
        raise ValueError("Unexpected first example hash.")
    data = {"loopback_transfer_seconds":download_seconds,"setup_and_render_seconds":installation_seconds,
            "transfer_through_first_render_seconds":total_seconds,"first_film":report,
            "archive_sha256":sha(source),"portable_path_only":True,"result":"pass"}
    (output/"verification.json").write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(data,indent=2))


if __name__ == "__main__":
    main()
