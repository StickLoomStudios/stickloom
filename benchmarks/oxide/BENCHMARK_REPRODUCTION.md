# Project Oxide benchmark reproduction

The before installation is StickLoom 0.1.0rc3, wheel SHA‑256 `7ba76fa254a74f0fe472a782dd379ce96f2197aaf3129a498e09a7e6388217ca`, from source `b843cbee2995c0f02c3497492067ab927d710a0d`. Qualified Project Magic source is `f8450296d871c3fbe7807d2399d11e1121fda0e6`. Use the freeze manifest to validate the other file digests. The runner does not require any private production installation.

## Reference environment

Use a clean managed Python 3.12.16 installation of the wheel, the FFmpeg N‑129410‑g7deb6639f9 build with librsvg and libx264, Blender 4.5.17 LTS, and the pinned Kokoro model-files-v1.1 assets if measuring narration. Use the Windows font environment recorded with the evidence. Platform fonts are supplied by the OS. Keep the machine plugged in and use one fixed power profile for timed and recorded runs. Record the OS build, CPU, RAM, GPU, VRAM, drivers, power configuration, font fingerprint, runtime versions and pre-run load. Run the suite serially and keep background workloads comparable.

Use the folder layout and commands in [runner setup](README.md). Select fresh output directories, local Chrome and the pinned Puppeteer module. A primary repetition measures each renderer under its original settings, with no Chrome or recorder process for the benchmark. A recording is an independent experiment. Keep browser recording results out of the primary statistics.

## Workloads and exports

| ID | Comparable task | Settings |
| --- | --- | --- |
| A | Rail marker | 450 frames at 1280 × 720 |
| B | Lantern current | 399 frames at 1280 × 720 |
| C | Magic Keeper and spring order | 435 frames at 1920 × 1080, mixed SVG and Blender |
| D | Long illustrated production | 3,600 frames at 1280 × 720 |
| E | Narrated education | 900 frames at 720 × 1280, Puck voice |
| F | Estuary scene-five revision | 600 frames at 1280 × 720, Puck voice, primed unchanged source |
| G | Repeat revised Estuary export | Same revised file, full export cache warm |
| H | Mechanical 3D | 900 frames at 1280 × 720, Blender EEVEE |
| I | Studio startup | New listener and actual selected Lantern current preview |
| J | Five-film production batch | Five sequential 1280 × 720 jobs |
| K | Save Me a Seat illustrated storytelling | 630 frames at 1920 × 1080 |

The native timebase is 30 fps. The active renderer returns through export and packaging. The external verifier decodes actual media separately. The edit experiment primes an original input, times a one-scene revision and verifies 60 generated frames and 540 losslessly reused frames. The unchanged job starts immediately against the same revised export cache within a primary round.

## Results and comparison

Use the median of at least three primary runs and publish the observations, range and variation. Speedup is the median before divided by the median after. The time savings percentage is 100 × (1 − median after / median before). Treat listener time and first preview as separate observations. Collect raster, encode, speech and cache stages using the original receipt semantics and retain the raw process and GPU samples. Record through verification separately only for visual evidence.

The verifier checks frame count, resolution, timing, audio presence, full decode, decoded stream digests and VTT sidecar identity. A different renderer may produce different pixels. Record those differences with the promotion-specific quality evidence before making an equivalence claim. Preserve all variations and warnings in the raw results.

Screen recordings use the Chromium frame-swap timestamps and the actual measured invocation start. The synchronized trim is recorded in frames. Keep original recordings and rendered films. Screen capture and export use separate timing sources. The direct edit preserves the recorded cadence.
