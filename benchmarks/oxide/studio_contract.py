"""Exercise the compatibility and safety boundaries of a local Studio process."""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
from time import perf_counter, sleep
from urllib.error import HTTPError
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class Reply:
    code: int
    body: bytes
    headers: dict

    def json(self):
        return json.loads(self.body)


def send(base, route, body=None, *, headers=None, timeout=15):
    request = Request(base+route,body,headers or {})
    try:
        with urlopen(request,timeout=timeout) as response:
            return Reply(response.status,response.read(),dict(response.headers))
    except HTTPError as response:
        return Reply(response.code,response.read(),dict(response.headers))


def post(base, route, value, **headers):
    media = {"Content-Type":"application/json","Origin":base,**headers}
    return send(base,route,json.dumps(value).encode(),headers=media)


def job(base, identifier, timeout=180):
    path = f"/api/jobs/{identifier}"
    deadline = perf_counter()+timeout
    while perf_counter()<deadline:
        response = send(base,path)
        assert response.code == 200, response
        status = response.json()
        if status["state"] in {"complete","failed","interrupted","canceled","cancelled"}:
            return status
        sleep(.12)
    raise TimeoutError("The local Studio did not complete its tiny compatibility fixture.")


def check(base, document):
    assert re.fullmatch(r"http://127\.0\.0\.1:\d+",base),base
    started = perf_counter()
    assert send(base,"/").code == 200
    assert send(base,"/",headers={"Host":"example.test"}).code == 403
    assert send(base,"/api/examples").code == 200
    assert len(send(base,"/api/examples").json()["examples"]) == 9
    assert send(base,"/api/capabilities").code == 200
    settings = {"document":document,"orientation":"horizontal","scene":0,"at":.5,
                "resolution":"360p","narration":False}
    assert post(base,"/api/inspect",settings,Origin="http://example.test").code == 403
    assert send(base,"/api/inspect",b"{}",headers={"Origin":base,"Content-Type":"text/plain"}).code == 403
    assert send(base,"/api/inspect",b"{",headers={"Origin":base,"Content-Type":"application/json"}).code == 422
    json_headers = {"Origin":base,"Content-Type":"application/json"}
    assert send(base,"/api/inspect",b'{"document":"{}","document":"{}"}',headers=json_headers).code == 422
    assert send(base,"/api/inspect",b" "*2_100_001,headers=json_headers).code == 413
    inspected = post(base,"/api/inspect",settings)
    assert inspected.code == 200, inspected
    project = inspected.json()
    assert project["engine"] == "2d" and len(project["scenes"]) == 2
    assert post(base,"/api/preview",{**settings,"scene":-1}).code == 422
    preview = post(base,"/api/preview",settings)
    assert preview.code == 200 and preview.body.startswith(b"<svg")
    submission = post(base,"/api/render",settings)
    assert submission.code == 202, submission
    queued = submission.json()
    identifier = queued["id"]
    assert re.fullmatch(r"[0-9a-f]{24}",identifier)
    status = job(base,identifier)
    assert status["state"] == "complete",status
    assert send(base,f"/api/jobs/{identifier}/cancel",b"{",headers=json_headers).code == 422
    path = f"/api/jobs/{identifier}/video"
    video = send(base,path)
    assert video.code == 200 and len(video.body)>64
    first = send(base,path,headers={"Range":"bytes=0-63"})
    assert first.code == 206 and first.body == video.body[:64]
    assert send(base,path,headers={"Range":f"bytes={len(video.body)+1}-"}).code == 416
    subtitles = send(base,f"/api/jobs/{identifier}/captions")
    assert subtitles.code == 200 and subtitles.body.startswith(b"WEBVTT")
    assert send(base,"/api/jobs/000000000000000000000000/video").code == 404
    return {"project":project["title"],"render":identifier,"bytes":len(video.body),"seconds":perf_counter()-started,
            "verified":["local host requirement","wrong Origin","wrong content type","malformed JSON","known gallery",
                        "duplicate JSON members","body size limit","capability response","project validation",
                        "real SVG preview","invalid scene index","malformed job action",
                        "background render","byte range","unsatisfiable range","caption sidecar","missing media"]}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("url")
    cli.add_argument("fixture",type=Path)
    cli.add_argument("receipt",type=Path)
    args = cli.parse_args()
    report = check(args.url,args.fixture.read_text(encoding="utf-8"))
    args.receipt.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
