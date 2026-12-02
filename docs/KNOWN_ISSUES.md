# Known limitations

- Chat prompts include a schema and an editable example. AI output still needs Studio or CLI validation. The authoring workflows exchange portable local JSON with the AI the creator selects.
- Certain historical project data needs manual reauthoring. Studio reports the incompatible fields and can copy a repair prompt. Original files are preserved.

- Guided setup targets x64 Windows. An Ubuntu 24.04 WSL2 trial verified the wheel and 2D export with optional narration. macOS and Linux Blender rendering and desktop browser interaction remain outside the verified release scope. [Platform verification](PLATFORMS.md)
- Studio edits project JSON and previews storyboard scenes. Direct object or keyframe editing and layered mixed compositions are outside its current UI.
- Ordered SVG and Blender cuts use the CLI. Studio needs Blender and a rendered preview to show 3D projects.
- Windows picture reuse needs FFV1 and a dedicated cache. It applies to projects of at least three scenes, 180 frames and 720p output. The first render populates lossless entries and can take longer. The write ceiling may skip entries. A custom Fontconfig configuration bypasses picture caching.
- The guided installer needs network access for missing dependencies. Download rates and first-film time depend on the network and machine.


- Cache receipts report reused lossless pictures and frame counts. The whole-film H.264 encoder can produce different decoded pixels in an unchanged scene across an edit. Exact before-and-after delivery requires separately encoded cuts and frame verification.


## Project Oxide · baseline

The RC3 CLI emits stage markers for its 2D pipeline. Per-frame counts cannot be inferred for stages that do not report them. The benchmark dashboard displays unavailable fields explicitly.


A browser tab capture can repeat the last received image between screen updates. Save the longest CDP frame gap and verify full coverage of the measured interval. Label final holds separately when two completed recordings differ in duration.


Chrome's streamed VP9 can omit container duration. The verifier uses decoded frame count at the verified 30 fps and retains the original metadata.


Puppeteer's default 180-second DevTools request deadline can interrupt a long capture even when the page wait timeout is disabled. The benchmark sets its protocol timeout above the measured renderer time limit.


The primary suite has three repetitions per workload. Recorded overhead has three observations for rail and Lantern and one for each other workload. Preserve this distinction in comparisons.


The native adapter needs the managed Python runtime and local FFmpeg for the current renderer. Startup numbers from the early debug probe include first-executable effects and cannot support a performance claim.


The native SVG producer changes some decoded pixels. Approved comparisons show small differences, and explicit compatibility remains available. Light work and authored masks stay on librsvg automatically. The initial hybrid Studio startup sample was slower and needs field recheck.


The mechanical workload showed effectively unchanged end-to-end time. The usable dev5 Studio preview median was 0.844 s versus the RC3 median of 0.487 s. The next package removes eager CLI imports and needs its own startup proof.


The qualified dev5 startup test is separate from the sealed RC4 lazy-import path. The benchmark timings remain attributed to dev5, and compatibility mode remains available for exact librsvg output. Current cache contracts couple a spoken line with its transcript. Silent caption-only and spoken transcript edits are exercised separately.


Sealed RC4 improved dev5 Studio startup to a usable preview median of 0.609 s. The original RC3 median was 0.487 s. Reuse of lossless picture frames is independent of final H.264 decoded pixel identity after a revision. The two-orientation author trial verified exact preservation separately in lossless masters.
