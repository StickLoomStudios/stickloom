"""Serve the packaged review page on loopback with seekable media."""
import argparse
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from functools import partial
from pathlib import Path
import re


RANGE = re.compile(r"bytes=(\d{0,20})-(\d{0,20})\Z")


class ReviewHandler(SimpleHTTPRequestHandler):
    remaining = None
    seekable = False

    def end_headers(self):
        if self.seekable:
            self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def reject_range(self, size):
        self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
        self.send_header("Content-Range", f"bytes */{size}")
        self.send_header("Content-Length", "0")
        self.end_headers()

    def send_head(self):
        self.remaining = None
        folder = Path(self.directory).resolve()
        source = Path(self.translate_path(self.path)).resolve()
        if not source.is_relative_to(folder):
            self.seekable = False
            self.send_error(HTTPStatus.NOT_FOUND)
            return None
        self.seekable = source.is_file() and source.suffix.lower() in {".mp4", ".webp", ".zip"}
        requested = self.headers.get("Range")
        if not (self.seekable and requested):
            return super().send_head()

        size = source.stat().st_size
        fields = RANGE.fullmatch(requested)
        if fields is None or not (fields[1] or fields[2]):
            self.reject_range(size)
            return None
        if fields[1]:
            first = int(fields[1])
            last = min(int(fields[2]), size-1) if fields[2] else size-1
        else:
            first = max(0,size-int(fields[2]))
            last = size-1
        if not 0 <= first <= last < size:
            self.reject_range(size)
            return None
        try:
            stream = source.open("rb")
        except OSError:
            self.send_error(HTTPStatus.NOT_FOUND)
            return None
        stream.seek(first)
        self.remaining = last-first+1
        self.send_response(HTTPStatus.PARTIAL_CONTENT)
        self.send_header("Content-Type", self.guess_type(str(source)))
        self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("Content-Length",str(self.remaining))
        self.end_headers()
        return stream

    def copyfile(self, source, output):
        if self.remaining is None:
            return super().copyfile(source, output)
        while self.remaining:
            chunk = source.read(min(65536,self.remaining))
            if not chunk:
                break
            output.write(chunk)
            self.remaining -= len(chunk)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--port",type=int,default=8793)
    cli.add_argument("--directory",type=Path,default=Path(__file__).resolve().parent)
    args = cli.parse_args()
    directory = args.directory.resolve(strict=True)
    if not (directory/"index.html").is_file():
        cli.error("Choose the packaged review site directory.")
    handler = partial(ReviewHandler,directory=str(directory))
    with ThreadingHTTPServer(("127.0.0.1",args.port),handler) as server:
        print(f"http://127.0.0.1:{server.server_port}",flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
