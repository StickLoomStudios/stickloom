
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
- Use the optional local Kokoro model files to generate the Puck voice. Scene timing must leave room for the generated line. Use the generated WebVTT asset to review captions and timing. Original narration belongs in the editable project.
- The 3D contract describes closed project fields for timeline, geometry, materials, cameras, tracks, lighting, narration and profiles. Runtime validation also checks references, mesh and modifier safety, camera samples, and cue timing. In Studio a 3D preview needs a render.
- An ordered montage requires at least one clip of each engine, simple sibling filenames, matched dimensions and 30 fps. It accepts the supported 360p, 720p and 1080p orientations and exports an ordered MP4 and WebVTT with audio when configured. Mixed tracks within a single scene are outside this format.

[Using the authoring workflow](AUTHORING.md) · [Motion and example projects](SHOWCASE.md) · [Remaining limitations](KNOWN_ISSUES.md)
