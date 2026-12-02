# R2 larger production qualification

| Workload | Resolution | 30 fps frames | Wall | Peak RSS | Peak device VRAM |
| --- | --- | ---: | ---: | ---: | ---: |
| 15 s illustration | 1280 × 720 | 450 | 32.98 s | 395 MiB | 0 MiB |
| Unchanged 15 s | 1280 × 720 | 450 | 0.79 s | 39 MiB | 0 MiB |
| Revised artwork | 1280 × 720 | 450 | 31.63 s | 392 MiB | 0 MiB |
| 30 s narrated lesson | 1080 × 1920 | 900 | 189.95 s | 660 MiB | 42 MiB |
| 30 s gearbox | 1280 × 720 | 900 | 214.48 s | 813 MiB | 908 MiB |
| 60 s cached montage | 1280 × 720 | 1800 | 6.73 s | 121 MiB | 51 MiB |

All six outputs passed media verification. Device readings represent coarse whole-device samples. The project monitor samples every 250 ms. The browser exercised actual interruption and resume on the 15-second project.

The final 120-second illustration decoded all 3,600 frames at 1280 × 720 in 249.94 s with 392 MiB peak sampled RSS. The five-film batch verified three SVG exports and two Blender exports.
