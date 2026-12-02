# Performance on the Windows reference laptop

This page records the earlier release series and its original render settings. Read [Oxide performance](PERFORMANCE_OXIDE.md) for the current measured RC3-to-dev5 comparison and exact RC4 startup, and [RC4 release evidence](RC4_RELEASE.md) for installation timing.

The benchmark machine runs Windows 11 on a 12-thread Ryzen 5 6600H, 16 GB system RAM and an NVIDIA RTX 3050 Ti with 4 GiB VRAM. Native rendering uses FFmpeg N-129410-g7deb6639f9 with librsvg, software x264 and optional AAC. Blender measurements use EEVEE in 4.5.17 LTS. Numbers describe the named workloads.

## Cold illustrated render

The 399-frame Lantern current export uses 1280 × 720, H.264 YUV420p, 30 fps and CRF 18. Each CLI invocation uses a new output and no project cache. Three runs per installed release alternated order. Full decoded video matched across all six runs.

| Release | Median total | Range | Sample standard deviation |
| --- | ---: | ---: | ---: |
| RC1 | 51.18 s | 49.66–51.75 s | 1.08 s |
| RC2 | 28.20 s | 27.72–33.17 s | 3.02 s |

The measured RC2 median gives **1.81×** cold throughput versus RC1 on this workload. The separate earlier pair measured 1.75×. Use [compare_installed.py](../benchmarks/compare_installed.py) with installed Python paths and identical native tools. [Raw installed RC1 and RC2 data](benchmark-data/cold-rc1-rc2.json)

The RC2-to-RC3 comparison repeated the same cold fixture and parity check on separate installed environments using the same Python 3.12.16 and FFmpeg. Its results were as follows.

| Release | Median total | Range | Sample standard deviation |
| --- | ---: | ---: | ---: |
| RC2 | 28.56 s | 28.40–33.55 s | 2.93 s |
| RC3 | 29.91 s | 29.31–37.78 s | 4.72 s |

All six decoded checksums matched. The RC3 median was 4.7% longer in this sample. The measured ranges overlap and other local activity was present. These results support the separate incremental speed claim and do not establish a cold RC3 speedup. [Raw installed RC2 and RC3 data](benchmark-data/cold-rc2-rc3.json)

## Incremental and cached

| 600-frame 720p, 10-scene illustration | Wall time | Picture work |
| --- | ---: | --- |
| First render with empty cache | 60.76 s | Rasterized all 600 frames and populated lossless entries |
| One artwork change with seeded cache | 12.59 s | Rasterized 60 frames, reused nine scenes |
| Same artwork edit in a fresh render | 57.85 s | Rasterized all 600 frames |
| Unchanged export after the edit | 0.51 s | Reused the verified movie |

The edited and fresh outputs shared the same complete decoded video hash and caption text. Run [compare_scene_edit.py](../benchmarks/compare_scene_edit.py) on the included original illustrated scene set. Picture entries use independent lossless frames. One x264 encode preserves the composition's final frame order and encoding settings. A dedicated cache grows on the first render, subject to its write cap. [Raw scene-edit preflight](benchmark-data/scene-edit-preflight.json)

A separately installed narrated run on the 600-frame scene edit used 14.85 s for the edit and 53.71 s for the full render. It reused nine pictures, and the damaged-entry recovery reused the other nine pictures in 13.62 s. The unchanged export took 0.70 s. Edited, fresh, unchanged and recovered media matched in complete decoded video, decoded audio and caption text. Other verification work ran during this trial. Use it for correctness and the saved work count. [Narrated cache and corruption measurements](benchmark-data/scene-edit-narrated.json)

A separate 720p retiming test lengthened the middle of three narrated scenes from 72 to 91 frames. The renderer redrew only those 91 frames, reused the other two pictures and all three speech clips, and placed caption changes at the new boundaries. Full decoded video, audio and captions matched a fresh render. [Retiming data](benchmark-data/cache-retiming.json)

## Warm 3D and competitors

RC2's reusable 24-frame EEVEE preview took about 0.84 s for an unchanged cached export and 5.93 s for the cold median. The warm same-process shader experiment is documented separately from the production process. [3D and warm-stage measurements](R2_PERFORMANCE.md)

The matched competitor comparison is one equivalent 15-second silent vector case at 720p and 30 fps. Different capture tools and codec integrations limit the comparison. [Competitive method and results](COMPETITIVE_BENCHMARKS.md)

[Benchmark commands](BENCHMARK_METHODOLOGY.md) · [RC2 verification](R2_FINAL_VERIFICATION.md)
