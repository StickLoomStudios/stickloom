# Authoring and repair

Start with **Create with AI** in Studio. Choose a chat or local coding-agent prompt, then import the complete JSON result. **Download authoring kit** supplies the same versioned contract and examples. For invalid files use **Copy AI repair prompt**. For an open project use **Revise with AI**, then import the revision as new editable source.

[Versioned authoring contract](AUTHORING_CONTRACT.md)

## 2D story and animation

`stickloom schema` gives the authoring contract. Unwrap it with no additional conversion. Use 2–12 scenes and 12–220 spoken words for the whole story. The full-canvas [illustration](../src/stickloom/examples/lantern-current.json) has native 1280 × 720 horizontal and 720 × 1280 vertical SVG coordinates. The [diagram](../src/stickloom/examples/full-canvas-reference.json) is another runnable authoring guide.

Animate a distinct SVG ID within a scene. A typical track moves the center of a marker across 4 seconds. Keep the trajectory clear of diagram text.

```json
{
  "target": "marker",
  "property": "cx",
  "keyframes": [{"at": 0, "value": 345}, {"at": 1, "value": 930}],
  "easing": "smooth"
}
```

A static SVG may use an empty animations list. For small position changes, animate one coordinate on a `g` or shape. Use a separate visual group for a mask or clipped diagram. SVG is bounded and self-contained, with no external references. The JSON schema treats SVG as text. The CLI additionally checks the [SVG allowlist](../src/stickloom/vector.py). For example, use font size and position for layout when a diagnostic rejects `letter-spacing`. To repair an absent target, give the element the exact `id` referred to by `target`. For mismatched canvases, change the SVG `viewBox` and move the artwork for the authored format.

## Narration and timing

Put the spoken line in each scene's `line`. Puck is the optional 2D voice. `--models` uses verified local Kokoro assets. The scene duration is inferred from words or generated speech unless `duration_frames` is authored. At 30 fps, 120 frames is 4 s. Leave breathing room around important words. When speech exceeds an authored window, extend the window or shorten the spoken line and revalidate. Inspect VTT timing and listen through scene boundaries.

```powershell
stickloom validate project.json --orientation vertical
stickloom render project.json preview --orientation vertical --resolution 360p
stickloom render project.json delivery --orientation vertical --resolution 1080p --models C:\Kokoro --cache picture-cache
```

## Mechanical 3D

Read the [3D schema](../src/stickloom/threed/production.schema.json) and start with [cam-and-follower](../src/stickloom/examples/cam-and-follower.json). Add a wide assembly shot, a motion close-up and a cutaway where it clarifies the mechanism. Use named primitives and inline meshes, a broad key light, a lower-power fill and a distinct color for the moving component. Assign separate tracks for position, rotation and scale. Use sorted frame keys and a composition and profile that match the desired aspect and resolution. Screen annotations sit in camera space and can use an object leader where useful.

If the schema reports an unknown target, correct the track ID against the objects list. If a camera shot's sample is outside its interval, move the sample into the shot. Narration cues must fit their frame ranges. Start with a local silent preview at a small resolution and review the assembly, then render with the optional voice.

```powershell
stickloom 3d validate drive.json
stickloom 3d --output drive-review --composition landscape --profile preview run drive.json
```

## Ordered montage

Use a `stickloom_montage_v1` JSON with an orientation, resolution and ordered `clips`. Each child project must be a separate sibling JSON file. At least one child must use each engine. Blender must match the montage dimensions and 30 fps. See the [mixed qualification](R2_MIXED_QUALIFICATION.md) and generate a complete example with `python showcase/make_projects.py new-projects`. Validate then render the generated launch example.

```powershell
stickloom mix new-projects/meet-stickloom/landscape-draft.json mixed-preview --validate
stickloom mix new-projects/meet-stickloom/landscape-draft.json mixed-preview --cache montage-cache
```

## Troubleshooting

- **FFmpeg missing librsvg or x264.** Run the dependency doctor and check for an FFmpeg build with both capabilities. Keep FFprobe in the same directory.
- **Existing destination.** Select a new 2D export path. For an interrupted 3D project, rerun the original owned workspace after the worker has stopped.
- **Kokoro model missing.** Check both filenames in [Model licenses](MODEL_LICENSES.md). In Studio, restart with the configured model folder after installing the models.
- **Portrait artwork missing.** Use the authored orientation or create matching vertical artwork for every scene.
