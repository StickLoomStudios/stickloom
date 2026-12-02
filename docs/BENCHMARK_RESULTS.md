# Benchmark results

Three paired repetitions on Windows 11 x64, Ryzen 5 6600H, RTX 3050 Ti (4 GiB), 15.19 GiB RAM and Python 3.12.10. Seconds shown are medians. Ranges are available in the local raw evidence.

## 2D at 1280 × 720 and 30 fps

| Example with Puck narration | Uncached build | Unchanged export | One artwork edit, reused speech | Same edit, fresh speech |
| --- | ---: | ---: | ---: | ---: |
| Editorial diagram, 204 frames | 9.94 s | 0.59 s | 4.41 s | 9.43 s |
| Full-canvas guide, 212 frames | 9.97 s | 0.58 s | 3.32 s | 8.65 s |

Unchanged exports took about 17× less time. Artwork edits were 2.14× and 2.61× faster with cached speech. Median narration time after the artwork edit decreased from 5.21 s to 0.031 s in the diagram and from 5.51 s to 0.028 s in the guide. Cold rendering still incurs rasterization, speech and encoding. Tested x264 thread counts had mixed results. No comparable cold 2D speedup is claimed. Timing includes launching the CLI. The whole unchanged file is byte-identical. A visual edit preserves the existing decoded audio and uses matching frame timing. Independent regenerated audio and edited video matched across the tested runs after seeding clean same-order synthesis.

## 3D EEVEE at 640 × 360 and 24 fps, 24 frames

| Example | Two Blender invocations | One Blender invocation | Verified repeat |
| --- | ---: | ---: | ---: |
| Cam and follower | 7.386 s | 5.950 s | 0.125 s |
| Cutaway drive | 6.705 s | 6.131 s | 0.121 s |

The single-process path was 1.24× and 1.09× faster at cold job level. All decoded RGB frames matched the two-process path in every paired run. Repeat timing excludes Python CLI launch and tool-version discovery and measures the current candidate's warm path. Three sampled runs observed device-wide memory peaks up to 842 MiB. A coarse sampler may miss peaks. These short previews cannot establish resource requirements for long, complex EEVEE work.

Raw results include frame counts, full settings, exact inputs, ranges, quality receipts and per-stage timings. Benchmark dependencies are the supplied FFmpeg build and Blender 4.5.14 LTS.
