"""Record real RC3 benchmark events and verified playback in an isolated browser tab."""
from __future__ import annotations

import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
from threading import Lock, Thread
from time import perf_counter, sleep
from urllib.parse import urlsplit

from baseline import BATCH, CASES, PROJECTS, Suite, digest, save, now, runtime_options
from screen_alignment import alignment

# Reuse the companion's local static-media byte-range handling.
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"site"))
from serve import ReviewHandler


class View:
    def __init__(self, key, root, suite):
        self.lock = Lock()
        self.start = None
        self.measured = None
        self.media = None
        self.preview = None
        self.last_count = None
        self.last_scanned = 0.0
        self.key = key
        self.root = root
        title,settings = self.description(key)
        self.data = {"title":title,"settings":settings,"version":f"StickLoom {suite.version}",
                     "backend":suite.label,"status":"waiting","stage":"Ready to start",
                     "completed":None,"events":[],"playback":False,"preview":False}

    @staticmethod
    def description(key):
        if key == "I":
            return "Studio startup", "Loopback listener and first selectable Lantern current preview"
        if key == "J":
            return "Five-film batch", "Five separate jobs at 1280 × 720 · 30 fps · one at a time"
        name,_,frames,size,_,narrated = PROJECTS[key]
        speech = "Puck narration" if narrated else "silent render"
        return name,f"{size[0]} × {size[1]} · 30 fps · {frames:,} frames · {speech}"

    def update(self,start=None,status=None,stage=None,rendered_seconds=None,**values):
        with self.lock:
            if start is not None and self.start is None:
                self.start = start
            if status:
                self.data["status"] = status
            if stage and stage != self.data.get("stage"):
                self.data["stage"] = stage
                elapsed = perf_counter()-self.start if self.start is not None else None
                self.data["events"].append({"stage":stage,"at":elapsed,"utc":now()})
            if rendered_seconds is not None and self.key != "J":
                self.measured = rendered_seconds
            self.data.update(values)

    def completed(self,result):
        media = result["media"]
        if self.key == "I":
            self.preview = self.root/"I"/"studio-preview.svg"
        elif media:
            self.media = Path(media[-1]["path"])
        native = result.get("receipt",{})
        reused = native.get("reused_picture_frames")
        hit = native.get("cache_hit")
        if hit:
            label = "Verified export hit"
        elif reused:
            label = f"{reused:,} lossless picture frames reused"
        else:
            label = "No reported cache hit"
        with self.lock:
            self.measured = result.get("seconds",result["invocations"][0]["seconds"])
        self.update(status="verified",stage="Verified output available",completed=sum(r["frames"] for r in media) or None,
                    cache=label,verified="Full decode passed" if media else "Actual Studio preview checked",
                    preview=bool(self.preview),playback=bool(self.media))

    def state(self):
        with self.lock:
            current = perf_counter()
            if self.data["status"] == "rendering" and self.key == "H" and current-self.last_scanned > 1:
                exported = self.root/"H"/"export"
                self.last_count = sum(1 for _ in exported.glob("*/*/*/*/frames/frame-*.png"))
                self.last_scanned = current
            public = self.data.copy()
            if public["completed"] is None and self.last_count:
                public["completed"] = self.last_count
            public["elapsed"] = self.measured
            if public["elapsed"] is None and self.start is not None:
                public["elapsed"] = current-self.start
            public["measured"] = self.measured
            return public


class Dashboard(ReviewHandler):
    def __init__(self,*args,view):
        self.view = view
        super().__init__(*args,directory=str(view.root.resolve()))

    def send_bytes(self, body, kind):
        self.send_response(200)
        self.send_header("Content-Type",kind)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except ConnectionError:
            pass

    def do_GET(self):
        path = urlsplit(self.path).path
        if self.headers.get("Host") != f"127.0.0.1:{self.server.server_port}":
            return self.send_error(403)
        if path == "/":
            document = Path(__file__).with_name("dashboard.html").read_bytes()
            return self.send_bytes(document,"text/html; charset=utf-8")
        if path == "/state":
            return self.send_bytes(json.dumps(self.view.state()).encode(),"application/json")
        if path == "/studio-preview" and self.view.preview is not None:
            return self.send_bytes(self.view.preview.read_bytes(),"image/svg+xml")
        if path == "/media/film.mp4" and self.view.media is not None:
            self.path = "/"+self.view.media.resolve().relative_to(self.view.root.resolve()).as_posix()
            try:
                return super().do_GET()
            except ConnectionError:
                return None
        self.send_error(404)

    def do_HEAD(self):
        # Only GET is used by the dashboard and its browser.
        self.send_error(405)

    def log_message(self,*_):
        pass


def verified_capture(suite, path, movie, measured, started_utc):
    result = json.loads(subprocess.check_output([suite.ffprobe,"-v","error","-count_frames","-show_entries",
        "stream=width,height,codec_name,nb_read_frames,avg_frame_rate:format=duration","-of","json",movie],
        timeout=180))
    stream = result["streams"][0]
    frames = int(stream["nb_read_frames"])
    duration = frames / 30
    if (stream["width"],stream["height"]) != (1920,1080) or stream["avg_frame_rate"] != "30/1" or duration < measured:
        raise ValueError(f"Capture contract failed for {movie.name}.")
    subprocess.run([suite.ffmpeg,"-nostdin","-v","error","-xerror","-threads","1","-i",movie,"-f","null","-"],
                   check=True,timeout=max(240,duration*3))
    events = json.loads((path/"capture-events.json").read_bytes())
    assert events[0]["name"] == "screencast started" and events[-1]["status"] == "verified"
    clock = json.loads((path/"frame-clock.json").read_bytes())
    synchronized = alignment(clock,started_utc,measured,frames)
    result.update(sha256=digest(movie),full_decode=True,capture_events=events,
                  frame_clock=clock,alignment=synchronized,decoded_duration_s=duration)
    return result


def record(suite, root, case, require_ac=False):
    battery = suite.psutil.sensors_battery()
    if require_ac and (battery is None or not battery.power_plugged):
        raise RuntimeError("AC power must be present for this recorded run.")
    root.mkdir()
    browser_dir = root/"capture"
    browser_dir.mkdir()
    view = View(case,root,suite)
    with ThreadingHTTPServer(("127.0.0.1",0),partial(Dashboard,view=view)) as server:
        serving = Thread(target=server.serve_forever, daemon=True)
        serving.start()
        address = f"http://127.0.0.1:{server.server_port}"
        command = ["node",Path(__file__).with_name("capture.cjs"),address,browser_dir,suite.ffmpeg]
        with (browser_dir/"recorder.log").open("wb") as log:
            recorder = subprocess.Popen(command,stdout=log,stderr=log,stdin=subprocess.DEVNULL)
            try:
                ready = browser_dir/"recorder-ready.json"
                deadline = perf_counter()+45
                while not ready.is_file():
                    if recorder.poll() is not None or perf_counter()>deadline:
                        raise RuntimeError("Browser recorder did not become ready.")
                    sleep(.08)
                save(root/"render-start.json",{"utc":now(),"case":case,"mode":"recorded"})
                result = suite.case(case,root,view.update)
                battery = suite.psutil.sensors_battery()
                if require_ac and (battery is None or not battery.power_plugged or any(
                        inv["sampler"]["power_samples"].get("False",0) for inv in result["invocations"])):
                    save(root/"different-power-condition.json",result)
                    raise RuntimeError("This recorded workload crossed a power change.")
                save(root/"result.json",result)
                view.completed(result)
                if recorder.wait(timeout=60):
                    raise RuntimeError("Browser recorder failed.")
                invocation = result["invocations"][0]
                proof = verified_capture(suite,browser_dir,browser_dir/"original.webm",
                                         result.get("seconds",invocation["seconds"]),
                                         result.get("started_utc",invocation["started_utc"]))
                save(browser_dir/"verification.json",proof)
                print(f"RECORDED {case} {proof['decoded_duration_s']:.3f} s",flush=True)
            except BaseException:
                view.update(status="failed",stage="Render or recording interrupted",verified="Review evidence")
                raise
            finally:
                if recorder.poll() is None:
                    try:
                        recorder.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        recorder.terminate()
                        recorder.wait(timeout=10)
                server.shutdown()
                serving.join(timeout=5)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("media",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--cases",nargs="+",choices=CASES,default=CASES)
    parser.add_argument("--rounds",type=int,default=1)
    parser.add_argument("--require-ac",action="store_true")
    runtime_options(parser)
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(parents=True)
    suite = Suite(args.media.resolve(strict=True),output,args.candidate_python,args.native_svg,args.studio_server)
    receipts = []
    for index in range(1,args.rounds+1):
        for case in args.cases:
            result = record(suite,output/f"recorded-{index:02}-{case}",case,args.require_ac)
            receipts.append(result)
            save(output/"results.json",receipts)


if __name__ == "__main__":
    main()
