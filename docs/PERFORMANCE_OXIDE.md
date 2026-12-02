# Performance results

Primary timings are three unrecorded runs per workload on the same AC-powered Windows 11 laptop with Ryzen 5 6600H, 12 logical threads, 16 GB RAM and an RTX 3050 Ti laptop GPU with 4 GB VRAM. Each pair used the same authored input, resolution, timebase and media settings. The after measurements use the installed 0.1.0rc4.dev5 hybrid. Its tested native executables ship in final RC4, which has a separate Python bootstrap. Screen recordings were separate.

| Workload | RC3 median s | Hybrid median s | Speedup | Wall-time reduction |
| --- | ---: | ---: | ---: | ---: |
| Rail marker | 3.415 | 3.566 | 0.96× | -4.4% |
| Lantern current | 28.416 | 4.180 | 6.80× | +85.3% |
| Save Me a Seat - Keeper and spring, 1920 × 1080, 435 frames | 119.140 | 54.507 | 2.19× | +54.2% |
| Two-minute illustration, 1280 × 720, 3,600 frames | 237.106 | 29.532 | 8.03× | +87.5% |
| Narrated educational sketch, 720 × 1280, 900 frames | 91.863 | 18.736 | 4.90× | +79.6% |
| Estuary studies - scene five revision | 11.851 | 4.583 | 2.59× | +61.3% |
| Estuary studies - unchanged export | 0.629 | 0.613 | 1.03× | +2.7% |
| Cutaway drive assembly | 208.722 | 208.889 | 1.00× | -0.1% |
| First usable Studio preview | 0.487 | 0.844 | 0.58× | -73.2% |
| Five-film batch | 71.861 | 20.491 | 3.51× | +71.5% |
| Save Me a Seat - illustrated storytelling | 128.743 | 13.725 | 9.38× | +89.3% |

The loopback listener alone measured 0.391 s for RC3 and 0.406 s for dev5. The table times a usable local preview. The exact installed RC4 reached the first usable preview in a median of 0.609 s across three separate same-machine AC runs, with a 0.604–0.638 s range. RC4 defers unrelated CLI imports and ships with the native executable bytes used in the dev5 series. The clean RC4 Lantern example produced the same encoded MP4 SHA-256 as the dev5 primary export.

The isolated Lantern measurements were 28.416 s for RC3, 28.879 s for Laravel Rust alone, 4.284 s for native SVG alone and 4.180 s for the integrated build. CPU SVG rasterization drove the export gain. Laravel Rust manages Studio and coordinates the local workers.

The decoded frame count, dimensions, timeline and caption bytes agreed for the render pairs. Narrated projects preserved the exact decoded audio. Native SVG pixels can differ, particularly at edges. Select `--raster compatibility` for the librsvg path. Blender time was effectively flat and the small Rail case ran slightly slower. [Reproduction](../benchmarks/oxide/BENCHMARK_REPRODUCTION.md) · [Final release evidence](RC4_RELEASE.md)

The raw comparison JSON includes individual timings, ranges, sample variation, available native stages and sampled process-tree RSS, CPU time and VRAM. Peak tree RSS may count shared working sets more than once.
