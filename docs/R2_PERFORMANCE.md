# R2 performance qualification

## Cold

Five preparation runs on the 399-frame illustrated project preserved all generated SVG bytes. Median Python frame preparation dropped from 0.339 s to 0.0073 s landscape and 0.438 s to 0.0086 s portrait. The rasterizer dominates cold time. Two contiguous raster subprocesses largely serialized behind their output pipes. Interleaving alternate frames with bounded pipe buffers took 25.97 s versus 45.48 s for serial rasterization and encoding, including full verification. All decoded pixels matched. The regular renderer uses serial x264 as fallback. The ratio for this fixture is 1.75×. The 2× stretch remains unproven.

On the 4 GB RTX 3050 Ti, the 30-second 720p gearbox used 200.91 s in Blender build and rendering and 214.48 s overall, with a 908 MiB sampled device peak. Its sustained EEVEE drawing remains the largest 3D bottleneck. Removing lossless PNG compression reduced the 30-frame benchmark median from 5.46 s to 5.24 s and increased intermediate storage from 8.19 to 20.80 MB. Pixels matched, but the storage cost outweighed the 4% time change. Compression stays enabled.

## Warm, incremental and cached

A standalone Blender process took about 5.52 s on the short 30-frame experiment. In an already running process, the drawing stage fell from about 4.77 s on the first job to about 3.37 s on the second, with exact RGB hashes. Reloading the same scene also retained a substantial part of the benefit. This isolates lifecycle and shader warmup effects on the tested scene. The product keeps process isolation because cross-project state and cancellation have a larger correctness cost, and the saved startup time was a small share of the 900-frame film.

A fresh Puck session took a median 1.66 s to load. Persistent use removed that cost but repeated line hashes drifted and one sample count changed. Production keeps the seeded fresh model session and exact speech reuse. The 15-second 720p artwork revision ran in 31.63 s and still rerasterizes the project. The unchanged export ran in 0.79 s with identical MP4 bytes.

## Encoding

On identical 180 decoded portrait frames, x264 took 1.66 s median with SSIM 0.999765 and 131,956 bytes. NVENC took 1.11 s with SSIM 0.999305 and 141,277 bytes. This is an encode-only experiment. Changing defaults would trade quality and size for a small share of the graphics pipeline. Default remains software x264. No GPU encoder is required.

See [larger productions](R2_LARGE_QUALIFICATION.md) and [competitive benchmark](COMPETITIVE_BENCHMARKS.md) for the other workload states.
