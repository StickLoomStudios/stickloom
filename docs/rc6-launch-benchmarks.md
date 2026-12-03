# RC6 release render measurements

**Lantern current** is 399 frames, 13.3 seconds at 30 fps, silent and landscape at 1920 × 1080. Its exact source ships in RC6. RC6 public source was `aa1665857686a49024ef406621799245de5c7525`. This was the isolated published Windows setup.

| Scenario | Median CLI time | Run range | Picture reuse |
| --- | ---: | ---: | --- |
| Fresh cache, original source | 12.85 s | 12.12–14.46 s | 0 of 399 |
| Same original, same cache | 1.03 s | 1.02–1.04 s | Reused the complete, SHA-256 identical MP4 |
| One authored scene’s visible fill changed | 8.21 s | 7.54–8.41 s | 266 of 399 lossless frames |

Windows 11 Home build 26300. AMD Ryzen 5 6600H, 6 cores and 12 logical threads, with 15.19 GiB reported physical RAM. The laptop reports an NVIDIA RTX 3050 Ti Laptop GPU with 4 GiB VRAM. These SVG trials used CPU resvg with four workers, then FFmpeg with two encoding threads. FFmpeg identifies as `N-129410-g7deb6639f9-20261130`. The equivalent warm run reused the already verified export and used zero raster workers.

The CLI timing starts immediately before invoking the render command and ends when it exits. Each MP4 was decoded separately after the measurement. Peak process memory was not recorded. Installer, AI authoring, and video review time were outside the timed runs. This measures a single workload on this laptop and does not establish minimum hardware requirements or cross-engine comparisons.

## Reproduce

Use the RC6 installed Python runtime, FFmpeg, FFprobe and native SVG renderer. Start with a fresh named output directory and cache for each cold trial. The warm run uses the same scene data and cache but a new output directory. The revision changes the first literal hexadecimal fill in the second scene’s horizontal SVG to `#283850`.

```powershell
$runtime = Join-Path $env:LOCALAPPDATA 'StickLoom Studios\Studio RC6\app\runtime'
& (Join-Path $runtime 'python\python.exe') -I -B .\benchmarks\launch_rc6.py --runtime $runtime --output .\launch-render-trials
```

[Machine-readable results](assets/benchmarks/rc6-trials.json) · [Editable benchmark graphic](assets/benchmarks/rc6-render-timings.svg) · [Cache behavior and limits](CACHE_DESIGN.md)
