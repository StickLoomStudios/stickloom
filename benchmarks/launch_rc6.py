import argparse
from hashlib import file_digest
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from time import perf_counter


REPO = Path(__file__).resolve().parents[1]


def configuration():
    parser = argparse.ArgumentParser(description='Benchmark the installed RC6 Lantern render on Windows.')
    parser.add_argument('--runtime', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    return parser.parse_args()


ARGS = configuration()
RUNTIME = ARGS.runtime.resolve()
BIN = RUNTIME / 'media/bin'
DESTINATION = ARGS.output.resolve()
ENV = {key:value for key,value in os.environ.items() if not key.startswith(('STICKLOOM_', 'BLENDER_USER_', 'PYTHON', 'FONTCONFIG'))}
ENV.update(STICKLOOM_FFMPEG=str(BIN / 'ffmpeg.exe'), STICKLOOM_FFPROBE=str(BIN / 'ffprobe.exe'),
           STICKLOOM_RASTER_NATIVE=str(RUNTIME / 'native/stickloom-svg-probe.exe'))
CLI = [sys.executable,'-I','-B','-m','stickloom.cli']

def execute(args, timeout=150):
    return subprocess.check_output(list(map(str,args)),cwd=REPO,env=ENV,timeout=timeout)


def recipe(name, source, cache, resolution, root):
    output = root / name
    start = perf_counter()
    result = json.loads(execute([*CLI,"render",source,output,"--orientation","horizontal",
                                "--resolution",resolution,"--threads","2","--cache",cache]))
    result["cli_seconds"] = round(perf_counter()-start,3)
    with (output/"film.mp4").open("rb") as stream:
        result["mp4_sha256"] = file_digest(stream,"sha256").hexdigest()
    execute([BIN/"ffmpeg.exe","-nostdin","-v","error","-i",output/"film.mp4","-f","null","NUL"])
    result["decoded"] = True
    return result


def main():
    DESTINATION.mkdir()
    temporary = DESTINATION / "temp"
    temporary.mkdir()
    ENV.update(TEMP=str(temporary),TMP=str(temporary))
    source = RUNTIME/"python/Lib/site-packages/stickloom/examples/lantern-current.json"
    revised = DESTINATION/"lantern-edit.json"
    data = json.loads(source.read_bytes())
    selected = data["scenes"][1]["artwork"]["horizontal"]
    match = re.search(r'fill="#[0-9a-fA-F]{6}"',selected["svg"])
    assert match
    selected["svg"] = selected["svg"][:match.start()] + 'fill="#283850"' + selected["svg"][match.end():]
    revised.write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    runs = []
    for index in range(1,4):
        run = DESTINATION / f"trial-{index}"
        run.mkdir()
        cache = run/"cache"
        cold = recipe("cold",source,cache,"1080p",run)
        warm = recipe("warm",source,cache,"1080p",run)
        edit = recipe("edit",revised,cache,"1080p",run)
        assert not cold["cache_hit"] and warm["cache_hit"] and not edit["cache_hit"]
        assert warm["mp4_sha256"] == cold["mp4_sha256"]
        assert edit["mp4_sha256"] != cold["mp4_sha256"]
        runs.append({"cold":cold,"warm":warm,"edited":edit})
        print(f'{index}: cold={cold["cli_seconds"]:.2f}s warm={warm["cli_seconds"]:.2f}s edited={edit["cli_seconds"]:.2f}s '
              f'reused={edit["reused_picture_frames"]}/{edit["frames"]}',flush=True)
    (DESTINATION/"results.json").write_text(json.dumps(runs,indent=2)+"\n",encoding="utf-8")


if __name__ == "__main__":
    main()
