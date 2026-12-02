"""Generate the five release showcases and their editable sources."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from illustration import last_ferry, launch_bookend, moon_phases
from mechanical import planetary, transfer_loop


SHOWCASES = {
    "the-last-ferry": ("The Last Ferry", "Tell an original 42-second illustrated story about a tiny ferry crossing a foggy inlet. Shift from muted indigo to dawn amber. Use camera scale changes, slow water motion, and an intimate local narrator. Keep titles out of the action."),
    "moon-phases": ("Why the Moon changes shape", "Explain phases with five clear orbital arrangements and a synchronized Earth-view inset. Keep the Sun on one side, mark the lit hemisphere consistently and show why the shape changes. Use diagram labels and spoken names at the same point in time."),
    "planetary-gearbox": ("Inside a planetary gearbox", "Use 12 sun teeth, 8 planet teeth and 28 ring teeth. Stage a small assembly, then show relative motion and a legible housing cutaway. Keep the ring fixed and set angular velocities from these tooth ratios."),
    "transfer-loop": ("A transfer loop in motion", "Use open tank sections, moving level surfaces, a quarter-turn valve and directional markers in the pipe. Make the flow path easy to follow. The sound and labels describe a schematic animation with no fluid simulation."),
    "meet-stickloom": ("Meet StickLoom", "Make a 30–60 second launch film with original StickLoom title cards and real rendered sequences from the editable illustration, science and mechanical projects. Preserve legal and practical distinctions. Close with the local Studio workflow."),
}


def write(path, doc):
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def transcript(doc):
    return [scene["line"] for scene in doc["scenes"]] if "scenes" in doc else [cue["text"] for cue in doc["audio"]["cues"]]


def excerpt(source, indices, lines):
    clip = deepcopy(source)
    clip["scenes"] = [clip["scenes"][i] for i in indices]
    for scene, spoken in zip(clip["scenes"], lines, strict=True):
        scene["line"] = spoken
        scene["duration_frames"] = 150
    return clip


def create(root):
    projects = {
        "the-last-ferry": last_ferry(),
        "moon-phases": moon_phases(),
        "planetary-gearbox": planetary(),
        "transfer-loop": transfer_loop(),
        "meet-stickloom": {
            "intro": launch_bookend(),
            "illustration": excerpt(last_ferry(), (0,4), (
                "An illustrated story can start in mist and end in warm morning light.",
                "Every scene stays editable, with motion, artwork and words together.")),
            "explanation": excerpt(moon_phases(), (2,3), (
                "Teach an idea. Sync the labels, diagrams and speech.",
                "Preview the timing, then change the part you need.")),
            "mechanism": planetary(excerpt=True),
            "outro": launch_bookend(end=True),
        },
    }
    root.mkdir()
    for name, doc in projects.items():
        folder = root / name
        folder.mkdir()
        title, prompt = SHOWCASES[name]
        (folder/"AUTHORING_PROMPT.md").write_text(f"# {title}\n\n{prompt}\n", encoding="utf-8")
        (folder/"ASSETS.md").write_text(
            f"# {title} assets\n\nOriginal StickLoom scene artwork and geometry. "
            "Editable examples and project data are Apache-2.0. "
            "Narration uses the optional public Kokoro Puck assets. "
            "The documents reproduce shapes and tracks without external pictures or footage. "
            "The system Segoe UI font is rendered where available and is supplied by the operating system.\n",
            encoding="utf-8")
        if name != "meet-stickloom":
            write(folder/"project.json",doc)
            spoken = transcript(doc)
        else:
            for book, part in doc.items():
                write(folder/(book+".json"), part)
            for mode in ("draft", "release"):
                for aspect, orientation in (("landscape","horizontal"),("portrait","vertical")):
                    clip_list = [{"engine":"3d","project":f"{book}.json","composition":aspect,
                                  "profile":"showcase" if mode == "release" else "preview"}
                                 if book == "mechanism" else {"engine":"2d","project":f"{book}.json",
                                                            "narration":mode == "release"}
                                 for book in doc]
                    write(folder / f"{aspect}-{mode}.json", {"format":"stickloom_montage_v1","title":title,
                          "orientation":orientation,"resolution":"720p" if mode == "release" else "360p","clips":clip_list})
            spoken = [line for part in doc.values() for line in transcript(part)]
        (folder/"NARRATION.md").write_text(f"# {title}\n\n" + "\n\n".join(spoken) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    create(parser.parse_args().output)
