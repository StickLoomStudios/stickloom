
"""Versioned authoring material generated from the runtime contracts."""
from functools import lru_cache
from importlib.metadata import PackageNotFoundError, version
from importlib.resources import files
import json
from pathlib import Path
import tomllib

from . import ORIENTATIONS, contracts, montage, narration_guidance, vector

CONTRACT_VERSION = 1
ROTATION_EXAMPLE = {
    "svg": '<svg viewBox="0 0 1280 720"><g transform="translate(340 230)"><g id="arm">'
           '<path d="M 0 0 L 76 0" stroke="#c8f099" stroke-width="14" stroke-linecap="round"/>'
           '</g></g></svg>',
    "animations": [{"target": "arm", "property": "rotate",
                    "keyframes": [{"at": 0, "value": -35}, {"at": 1, "value": 55}]}],
}

GUIDANCE = {
    "2d": (
        "Return one project with format stickloom_mixed_v1. Set composition to full_canvas "
        "for authored illustration and motion graphics. A diagram omits composition and uses "
        "a scene-level svg and animations list.",
        "Every scene uses renderer fframes and has title, line, and explanation. Keep line "
        "under the schema limit even for a silent film. Use 12–220 words across all lines.",
        "Full-canvas scenes use artwork keys horizontal and/or vertical, with the same keys "
        "in every scene. Design each aspect independently. A diagram uses the inner 420 by "
        "590 SVG in either output orientation.",
        "Use inline self-contained SVG strings, no external assets, scripts, CSS or embedded "
        "images. Omit assets or supply an empty list. Use unique IDs, local references, and an "
        "exact viewBox of 0 0 followed by the specified canvas width and height.",
        "Give every animation a unique target/property pair. The target must exist inside "
        "that SVG. Keyframes use normalized at values, beginning at 0 and ending at 1. "
        "Values must change. Smooth uses cubic smoothstep between keys; linear uses a straight "
        "interpolation. A repeat restarts the track; the last sample holds the last key.",
        "Put a joint or hinge at (0, 0) in an inner SVG group and place the group with a static "
        "parent translate(x y). Animate the inner group to keep the shoulder, axle or hinge attached. "
        "For artwork already drawn away from its local origin, an optional rotate track pivot [x, y] "
        "specifies the joint in the target's local SVG coordinates. A rotate track without a pivot still uses (0, 0). "
        "For articulated parts, nest translated joint groups so a lower joint follows its parent. "
        "Preview the beginning, middle and end of the motion.",
        "Use duration_frames for intentional timing at 30 fps. The total authored duration "
        "is at most 3600 frames. Without explicit durations the engine derives timing from "
        "the lines or local narration.",
        "Studio previews the selected 2D scene and renders MP4 at 360p, 720p or 1080p with "
        "a separate WebVTT file. Narration needs the optional local Puck assets.",
    ),
    "3d": (
        "Return a data-only stickloom_3d_v1 project. Use only supported primitives, inline "
        "meshes, materials, lighting, cameras and geometry. Keep IDs unique and resolve "
        "each object, track, material and camera reference.",
        "Use a wide assembly view and a targeted motion or cutaway when it tells the story. "
        "Author composition and camera for each selected aspect and use a small preview profile.",
        "Use sorted frame keys and keep narration cues and camera samples inside their authored "
        "intervals. Review the rendered image to judge scale, light, occlusion and labels.",
        "Studio imports compatible mechanical projects and renders them with optional Blender. "
        "A 3D visual preview requires rendering; the SVG scrubber is for 2D.",
    ),
    "montage": (
        "The stickloom_montage_v1 project is a CLI-only ordered timeline of separate, sibling "
        "2D and Blender project JSON files. It needs at least one clip of each engine, in order.",
        "Use horizontal or vertical, 360p, 720p or 1080p, and matching Blender dimensions "
        "and 30 fps. The montage is limited to two minutes; keep every clip source editable.",
        "Supply the manifest and every referenced child JSON file. Do not represent montage "
        "cuts by mixing renderer-specific scene fields in a single Studio project.",
    ),
}


def release_version():
    try:
        return version("stickloom")
    except PackageNotFoundError:
        config = Path(__file__).resolve().parents[2] / "pyproject.toml"
        return tomllib.loads(config.read_text(encoding="utf-8"))["project"]["version"]


def starter(*, demonstration=False):
    """Create valid, editable full-canvas source for a new project or a prompt example."""
    titles = ("An object moves", "An object arrives") if demonstration else ("Opening scene", "Closing scene")
    lines = ("A bright marker moves across the frame.", "The marker stops so we can see it.") if demonstration else (
        "Describe what the viewer sees at the start.", "Describe how the animation ends for the viewer."
    )
    scenes = []
    for index, (title, line) in enumerate(zip(titles, lines)):
        artwork = {}
        for name, (width, height) in ORIENTATIONS.items():
            content = f'<rect width="{width}" height="{height}" fill="#14241e"/>'
            animation = []
            if demonstration:
                left = width * (index + 1) // 4
                right = width * (index + 2) // 4
                content += f'<circle id="marker" cx="{left}" cy="{height // 2}" r="40" fill="#c8f099"/>'
                animation.append({"target": "marker", "property": "cx",
                                  "keyframes": [{"at": 0, "value": left}, {"at": 1, "value": right}]})
            artwork[name] = {"svg": f'<svg viewBox="0 0 {width} {height}">{content}</svg>',
                             "animations": animation}
        scenes.append({"title": title, "line": line, "explanation": "Use this scene to advance the story.",
                       "duration_frames": 90, "renderer": "fframes", "artwork": artwork})
    return {"format": "stickloom_mixed_v1", "composition": "full_canvas",
            "title": "Moving marker" if demonstration else "Untitled project",
            "summary": "A compact illustration of supported motion." if demonstration else "An empty full-canvas starting point.",
            "scenes": scenes}


@lru_cache(maxsize=1)
def contract():
    package = files("stickloom")
    return {
        "contract_version": CONTRACT_VERSION,
        "release": release_version(),
        "repository": "https://github.com/StickLoomStudios/stickloom",
        "orientations": ORIENTATIONS,
        "diagram_canvas": [420, 590],
        "maximum_project_bytes": contracts.MAX_BYTES,
        "maximum_story_frames": contracts.MAX_STORY_FRAMES,
        "animation_properties": sorted(vector.PROPERTIES),
        "rotation_example": ROTATION_EXAMPLE,
        "svg_elements": sorted(vector.TAGS),
        "svg_attributes": sorted(vector.ATTRS),
        "narration": narration_guidance.guidance(),
        "formats": {
            "2d": {"schema": contracts.schema(), "guidance": GUIDANCE["2d"],
                   "example": starter(demonstration=True)},
            "3d": {"schema": json.loads(package.joinpath("threed", "production.schema.json").read_bytes()),
                   "guidance": GUIDANCE["3d"],
                   "example": json.loads(package.joinpath("examples", "cam-and-follower.json").read_bytes())},
            "montage": {"schema": montage.manifest_schema(), "guidance": GUIDANCE["montage"]},
        },
    }
