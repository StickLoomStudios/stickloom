"""Stage the matched Oxide baseline inputs from qualified public artifacts."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


def stage(ops, source, target):
    inputs = {
        ops / "r2/competition/rail-project.json":"rail-marker.json",
        source / "src/stickloom/examples/lantern-current.json":"lantern-current.json",
        ops / "r2/workloads-b/illustrated-120s.json":"illustrated-120s.json",
        ops / "r2/workloads-b/education-30s.json":"education-30s.json",
        ops / "r2/workloads-b/illustrated-15s.json":"illustrated-15s.json",
        ops / "r2/workloads-b/mechanical-30s.json":"mechanical-30s.json",
        source / "src/stickloom/examples/native-reference.json":"native-reference.json",
        source / "src/stickloom/examples/full-canvas-reference.json":"full-canvas-reference.json",
        ops / "r3/narrated-scene-edit-fixed/original.json":"estuary-original.json",
        ops / "r3/narrated-scene-edit-fixed/edited.json":"estuary-edited.json",
    }
    for origin,name in inputs.items():
        destination = target / name
        with destination.open("xb") as stream:
            stream.write(origin.read_bytes())
    original = json.loads((target/"estuary-original.json").read_bytes())
    edited = json.loads((target/"estuary-edited.json").read_bytes())
    assert len(original["scenes"]) == 10
    assert [i for i, pair in enumerate(zip(original["scenes"], edited["scenes"], strict=True))
            if pair[0] != pair[1]] == [4]
    assert {k:v for k,v in original.items() if k != "scenes"} == {k:v for k,v in edited.items() if k != "scenes"}

    production = ops / "magic/final-delivery/creative/EDITABLE_PROJECTS"
    cinematic = target / "cinematic"
    cinematic.mkdir()
    before = json.loads((production/"before.json").read_bytes())
    shutil.copyfile(production/"before.json",target/"storytelling-1080p.json")
    before["scenes"] = before["scenes"][-2:]
    before["title"] = "Save Me a Seat - Keeper and spring"
    (cinematic/"keeper.json").write_text(json.dumps(before,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    shutil.copyfile(production/"latch.json",cinematic/"latch.json")
    montage = json.loads((production/"landscape-master.json").read_bytes())
    montage["title"] = "Save Me a Seat - Keeper and spring"
    montage["clips"] = montage["clips"][:2]
    montage["clips"][0]["project"] = "keeper.json"
    (cinematic/"excerpt.json").write_text(json.dumps(montage,indent=2)+"\n",encoding="utf-8")

    files = sorted(target.rglob("*.json"))
    sums = "".join(f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f.relative_to(target).as_posix()}\n" for f in files)
    (target/"SHA256SUMS").write_text(sums,encoding="ascii")
    print(f"Hashed {len(files)} benchmark input files.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operations",type=Path)
    parser.add_argument("qualified_source",type=Path)
    parser.add_argument("output",type=Path)
    args = parser.parse_args()
    stage(args.operations,args.qualified_source,args.output)


if __name__ == "__main__":
    main()
