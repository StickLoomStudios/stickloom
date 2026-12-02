# Choose and verify a project format

**Illustrated SVG.** Run `stickloom example lantern-current project.json`. Write a separate SVG per intended orientation. Give animated elements unique IDs. Use 30 fps scene durations and key times from 0 to 1. Rotate a child around its local origin. Run `stickloom validate project.json` and `stickloom render project.json preview --resolution 360p`. Silent scenes still need words in the editable line field. For Puck, pass the verified local folder with `--models` and check speech and captions against action.

**Blender mechanism.** Run `stickloom example cam-and-follower mechanism.json`. Follow the data-only geometry, parent transforms and frame-indexed tracks. Run `stickloom 3d validate mechanism.json` and `stickloom 3d --output preview3d --profile preview run mechanism.json`. Verify axes, contact and clearances in actual poses. Reuse the same job directory for recovery.

**Ordered montage.** Follow the montage section of the release's authoring guide. Store child JSONs as siblings. Match dimensions, layout and frame rate. Run `stickloom mix montage.json unused-directory --validate`. Select a fresh export directory.

**Delivery.** Use FFprobe to count frames and FFmpeg to decode the whole file. Inspect visual samples at delivery size. Keep media, models and caches outside Git.
