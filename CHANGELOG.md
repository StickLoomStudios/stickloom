# Changelog

## 0.1.0rc6

- Added the managed Windows setup and a portable ZIP for Windows 11 x64.
- Save finished renders and captions locally. Play a matching saved render after reopening Studio and keep distinct aspect and resolution variants.
- Improved authoring prompts, local narration timing checks and narration-only repair. Added an application-local Windows runtime for speech.
- Added optional rotation pivots and allowed the native SVG renderer to scale down to eligible lower-thread hardware.

## 0.1.0rc5

- Expanded the filmmaker workflow with prompt variants, JSON paste and drag-and-drop import, storyboard preview, local project versions and render history.
- Added the early-access Windows launcher and the illustrated example gallery.

## 0.1.0rc4

- Added a native Windows Studio backend with a private local render worker, streamed preview media, and supervised shutdown and recovery.
- Added native SVG rasterization for supported complex 720p and larger Windows productions. The existing renderer stays available through `--raster compatibility`.
- Added renderer-specific picture and export cache identities and Windows package verification for the native executables.
- Documented the separately measured application and rendering changes and preserved the editable JSON, FFmpeg, Blender and Puck workflows.

## 0.1.0rc3

- Added a guided Windows launcher with a managed per-user runtime and verified optional Blender and Kokoro setup.
- Refined Studio with first-party artwork, search, keyboard storyboards, scene and film preview, render phases and separate caption export.
- Added independent Windows picture caching for suitable projects while preserving one final timeline encode.
- Added five editable showcase productions and a public agent quick start, skill and verified authoring trial.
- Added public performance evidence, a contribution workflow and tester materials.

## 0.1.0rc2

- Added the loopback Studio with an example gallery, editable project source, storyboard, preview, local rendering, status, cancellation, resume and MP4 playback/export.
- Added authored scene lengths up to two minutes and a mixed SVG/Blender montage at 30 fps.
- Faster compiled SVG evaluation and interleaved rasterization, with automatic software serial fallback.
- Cooperative cancellation and verified 3D frame reuse, plus bounded import and asset routes.
- Expanded large-project fixtures, repeatable performance studies and regression checks.

## 0.1.0rc1

The original Windows CLI includes 2D SVG, editable Blender, H.264, optional Kokoro narration, captions, export receipts and caches. See the preserved rc1 release qualification.
