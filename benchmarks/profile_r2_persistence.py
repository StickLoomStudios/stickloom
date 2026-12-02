"""Measure session reuse on the actual renderer and voice model."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter


def blender_worker(arguments):
    import bpy

    output, scene_path, mode = arguments
    output = Path(output)
    jobs = ("cold",) if mode == "single" else ("cold", "same_scene", "reload_scene")
    records = {}
    for job in jobs:
        started = perf_counter()
        if job != "same_scene":
            bpy.ops.wm.open_mainfile(filepath=scene_path, load_ui=False, use_scripts=False)
        loaded = perf_counter()
        folder = output/job
        folder.mkdir()
        scene = bpy.context.scene
        scene.render.threads_mode = "FIXED"
        scene.render.threads = 4
        scene.render.filepath = str(folder/"frame-####")
        scene.frame_set(scene.frame_start)
        bpy.ops.render.render(animation=True)
        finished = perf_counter()
        records[job] = {"scene_load_seconds":loaded-started,"render_seconds":finished-loaded}
    (output/"worker.json").write_text(json.dumps(records,indent=2),encoding="utf-8")


def image_hashes(path):
    from PIL import Image

    digest = hashlib.sha256()
    frames = sorted(path.glob("*.png"))
    if not frames:
        raise ValueError(f"No frames from {path.name}")
    for image in frames:
        with Image.open(image) as img:
            digest.update(img.convert("RGB").tobytes())
    return len(frames), digest.hexdigest()


def profile_blender(scene, output):
    from stickloom.media import executable

    blender = executable("blender")
    results = []
    for run in range(2):
        for mode in ("single","persistent") if run % 2 == 0 else ("persistent","single"):
            target = output/f"{mode}-{run}"
            target.mkdir()
            command=[blender,"-b","--factory-startup","--disable-autoexec","--python-exit-code","7",
                     "-P",Path(__file__).resolve(),"--",target,scene.resolve(),mode]
            t0 = perf_counter()
            with (target/"renderer.log").open("w",encoding="utf-8") as log:
                subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=180,check=True)
            elapsed = perf_counter() - t0
            records = json.loads((target/"worker.json").read_text())
            for job,item in records.items():
                item["frames"],item["decoded_hash"] = image_hashes(target/job)
            result = {"run":run,"mode":mode,"process_seconds":elapsed,"jobs":records}
            results.append(result)
            print(result,flush=True)
            (output/"blender.json").write_text(json.dumps(results,indent=2)+"\n",encoding="utf-8")


def profile_voice(models, output):
    from stickloom import voice

    rows = ["The little lantern shows how quickly water moves between two points.",
            "A mark on the bank gives you a second reference point."]
    model_paths, versions = voice.check_model(models)
    results = []
    persistent = None
    for mode in ("fresh","reused"):
        for i in range(3):
            start = perf_counter()
            engine = voice.synthesizer(model_paths) if mode == "fresh" or persistent is None else persistent
            if mode == "reused":
                persistent = engine
            opened = perf_counter()
            clips = [voice.pcm_for_line(engine,line) for line in rows]
            final = perf_counter()
            result = {"mode":mode,"attempt":i,"load_seconds":opened-start,
                      "synthesis_seconds":final-opened, "pcm_lengths":[len(c) for c in clips],
                      "sha256": [hashlib.sha256(c).hexdigest() for c in clips]}
            results.append(result)
            print(result, flush=True)
    (output/"narration.json").write_text(json.dumps({"versions":versions,"runs":results},indent=2)+"\n",encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("engine",choices=("blender","narration"))
    parser.add_argument("input",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    args.output.mkdir()
    if args.engine=="blender":
        profile_blender(args.input,args.output)
    else:
        profile_voice(args.input,args.output)


if __name__=="__main__":
    if "--" in sys.argv:
        blender_worker(sys.argv[sys.argv.index("--")+1:])
    else:
        main()
