
# StickLoom authoring contract

The installed release supplies its contract through the Studio **Download authoring kit** action and the local command `stickloom authoring-contract`. That command reports the installed release, contract revision, the same schemas and examples Studio uses, and constraints that JSON Schema cannot express. `stickloom schema` remains the existing 2D schema entry point. The installed project's validator is the final authority on whether a source file can render.

| Workflow | Project format | Where to validate and render |
|---|---|---|
| Illustrated 2D or diagram | `stickloom_mixed_v1` | Studio, or the 2D validate and render commands |
| Mechanical 3D | `stickloom_3d_v1` | Studio, or the 3D validate and render commands. Blender is required for picture rendering. |
| Ordered montage | `stickloom_montage_v1` | Local CLI. The manifest and its 2D and 3D source files stay editable. |

## Runtime rules

- 2D diagram scenes use the inner 420 × 590 SVG and require at least one track per scene. Full-canvas scenes carry artwork under each authored orientation. The full-canvas dimensions are 1280 × 720 and 720 × 1280. Preserve the same set of authored orientations across scenes.
- Start with 2–12 scenes and 12–220 words across their spoken lines. A line is at most 155 characters. Use a frame count for intentional timing at 30 fps. The total explicitly authored length is limited to 3,600 frames. In the absence of an explicit length, timing follows authored text or generated speech.
- SVG is inline and scene-local. The contract command gives the allowlists for tags, attributes and animated properties. Use unique IDs, local fragment references and bounded numeric attributes. Keep assets empty. Scripts, external references, linked images and unsupported SVG attributes fail validation.
- Tracks start at 0 and end at 1, with strictly increasing positions and changing values. Linear interpolation uses straight segments. Smooth uses cubic smoothstep between keys. Repeating a track cycles within its scene and holds the last key on the final sample. Transform tracks apply translation, then rotation, then scale in the authored SVG transform string.
- For limbs and hinges, make the inner animated SVG group's origin the joint and use a parent translation to place it. An optional `pivot: [x, y]` on a `rotate` track specifies a point in that element's local coordinates. Omitting it preserves the legacy origin at (0, 0). Use the validated shoulder example in the authoring kit. Check the joint at the beginning, middle and end of the motion.
- Use the optional local Kokoro model files to generate the Puck voice. Scene timing must leave room for the generated line. Use the generated WebVTT asset to review captions and timing. Original narration belongs in the editable project.
- The 3D contract describes closed project fields for timeline, geometry, materials, cameras, tracks, lighting, narration and profiles. Runtime validation also checks references, mesh and modifier safety, camera samples, and cue timing. In Studio a 3D preview needs a render.
- An ordered montage requires at least one clip of each engine, simple sibling filenames, matched dimensions and 30 fps. It accepts the supported 360p, 720p and 1080p orientations and exports an ordered MP4 and WebVTT with audio when configured. Mixed tracks within a single scene are outside this format.

## Narration

The authoring kit and the local contract's `narration` section contain the same narration standard used in every Studio AI prompt. The timing examples come from the pinned local Kokoro Puck voice. Studio uses US English pronunciation. For projects written in other languages, listen to a preview and assess pronunciation separately from timing.

Use **Check narration** in Render settings for estimates and synthesized measurements when Kokoro is installed. The check lists scene or cue paths, available time and any frames needed. Narrated renders started in Studio measure speech before rendering the picture. Projects without explicit 2D scene timings derive their lengths from the measured lines. Check each authored clip separately for a montage.

Use **Fix narration only** for measured conflicts in fixed-duration full-canvas scenes or 3D cues. Paste the complete revised JSON into the repair dialog. Studio checks that only the flagged text values changed, measures the revised audio, and saves a new project version when it fits. Use **Restore previous version** to reopen the original. In diagram layouts the narration line also appears in the picture, so changing that line requires an ordinary project revision.

[Using the authoring workflow](AUTHORING.md) · [Motion and example projects](SHOWCASE.md) · [Remaining limitations](KNOWN_ISSUES.md)
