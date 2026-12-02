# Hardware compatibility

Measured on Windows 11 x64 with an AMD Ryzen 5 6600H, 12 logical CPU threads, 15.19 GiB RAM and an NVIDIA RTX 3050 Ti Laptop GPU with 4096 MiB VRAM. The 2D pipeline uses CPU for SVG, x264 and Puck. The Blender preview uses EEVEE.

| One instrumented 1280 × 720 export | Wall | Peak process-tree RSS | Sampled average CPU cores | Sampled process reads / writes | NVIDIA device peak memory / utilization |
| --- | ---: | ---: | ---: | ---: | ---: |
| Narrated full-canvas 2D | 9.11 s | 489 MiB | 1.38 | 354 / 2 MiB | 842 MiB / 45% |
| 24-frame cutaway 3D | 9.36 s | 755 MiB | 1.35 | 144 / 24 MiB | 908 MiB / 69% |

This single resource sample used independent November FFmpeg and current Blender 4.5 LTS. Process statistics were sampled at 250 ms and omit activity between samples. OS file counters include cached reads. GPU measurements are device-wide and include other running apps, so the 2D row does not establish use of hardware acceleration. Larger projects, other operating systems and other GPU vendors remain unqualified.
