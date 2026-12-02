# StickLoom 0.1.0rc2 final verification

This local Windows release candidate was built from `a6b841d43d4de92fb4c2e7e30c31539bdb31deed`. The final wheel, source archive, editable projects, pinned dependencies, SBOM and `SHA256SUMS` are in the operations directory `r2/rc2-final`. Every checksum entry matched its final file. The rc1 baseline is preserved at `32a33bd`.

## Clean install, Studio and recovery

The wheel and source distribution installed separately on Windows 11 with Python 3.12.10 using a warm dependency cache. Package installation took 1.26 s for the wheel and 3.40 s for the source distribution, excluding downloads. Both fresh environments passed dependency consistency checks, all 26 regressions, the four SVG and Blender examples, optional Puck narration, exact cache checks and a damaged-frame recovery. The first bundled 360p film took 3.92 s in the source environment, including the dependency doctor, example generation, validation and render. The doctor checked FFmpeg and FFprobe with librsvg, x264 and AAC, and identified Blender 4.5.17 LTS.

The README's pip installation also passed in another fresh Windows environment using PyPI and hash verification. The installed commands passed the dependency doctor and validation, then rendered the documented 200-frame 360p example.

The installed Studio passed 14 browser checks, including new project, JSON import, storyboard, preview, validation, render, Puck, Blender, playback, cancellation, resume and byte-range MP4 export. The local HTTP listener responded in 0.34 s. Browser launch and opening the first selected scene took 3.15 s. The 90-frame Blender recovery reused seven saved frames and reproduced the uninterrupted movie's full decoded video checksum. Under a bounded 1,760 MiB CUDA allocation with 1,536 MiB driver-reported free VRAM before rendering, an independent preview decoded identically to its control. Sampled whole-device usage reached 2,674 MiB during that test.

## Performance against installed rc1

| Workload and state | rc1 | rc2 | Verification |
| --- | ---: | ---: | --- |
| 399-frame illustrated 720p cold export | 50.05 s | 28.57 s | 1.75× throughput, 43% less elapsed time and identical decoded frames |
| 24-frame EEVEE cold preview | 5.92 s | 5.93 s | Median of three order-alternated runs for each version, identical decoded frames |
| Same EEVEE preview, unchanged cache | 0.79 s | 0.84 s | Median of three runs and verified export cache hits, identical decoded frames |
| 204-frame narrated 1080p portrait example | 13.09 s | 11.23 s | Separate installation smoke runs with the same full MP4 hash, including narration |

The cold 720p comparison used fresh output directories, equivalent 30 fps inputs, the same pinned executables and the regular installed commands. Its timings are a single pair. The narrated comparison confirms quality and timing parity on one example. Those smoke timings were collected separately and are unsuitable for a general speed claim. Both shipped short Blender examples matched rc1 at the MP4 byte level. See [stage and persistence experiments](R2_PERFORMANCE.md) for the reasons persistent Blender, persistent Puck, uncompressed PNG and default hardware encoding stayed outside the tested configuration.

Cold 2D cost was dominated by rasterization. Interleaved software rasterization supplies the reported speedup, with a serial fallback. In the 30-second mechanical case, Blender assembly and EEVEE drawing took 200.91 s out of 214.48 s. GPU utilization reached 82% during sampling. The measurements do not isolate CPU-to-GPU transfer costs or justify a geometry-instancing performance claim. The third major path was narration and its startup. Persistent Puck saved about 1.66 s of loading and changed generated audio, so the production path keeps exact narration reuse and fresh model sessions for new synthesis.

## Larger and competitive productions

All 12 monitored runs passed. They include a 15-second illustration with a repeat and an artwork revision, a 30-second narrated portrait lesson, a detailed 30-second 3D gearbox, a 60-second ordered montage and a two-minute illustrated film, plus the five-item batch. The two-minute film decoded all 3,600 frames at 720p in 249.94 s. The unchanged illustration exported in 0.79 s. Its artwork revision took 31.63 s and still rerasterizes the picture scenes. The 60-second cached montage took 6.73 s and matched all six sampled source frames across its cuts. See [larger workloads](R2_LARGE_QUALIFICATION.md) and [mixed production](R2_MIXED_QUALIFICATION.md).

The common silent 720p fixture exported in 4.10 s with Explainroo, 5.80 s with Motion Canvas, 6.19 s with StickLoom and 28.84 s with HyperFrames. All outputs had the same frame count, frame rate and dimensions and passed six motion checks. The runs use different capture and encoding paths. They support comparisons for that fixture alone. [Competitive benchmark and method](COMPETITIVE_BENCHMARKS.md)

## Security, licensing and release scope

OSV reported no known vulnerabilities across the 22 locked Python dependencies. Gitleaks found zero secrets in final extracted archives or release Git history. These checks cover the candidate's package set and content. Blender, FFmpeg, model weights and the operating system are independently supplied. The package retains the approved Apache-2.0 license for the application and examples and GPL-3.0-or-later for the Blender integration. Archive inspection verified the packaged license expression and both license texts. Build inspection also checked for safe archive paths and excluded executable binaries, models, media, caches and private configuration. [Licensing decision](LICENSE_DECISION.md) · [Security audit](SECURITY_AUDIT.md)

Qualification covers Windows 11 and the tested RTX 3050 Ti configuration. Interactive object and keyframe editing, layered mixed scenes, native Linux and macOS and heavier workloads under GPU pressure remain unqualified. Cold 2D and 3D stretch targets were 2× and 1.5× at the lower bound. The measurements above are the release claims. The candidate was assembled locally and the private Studio and Factories installations were preserved.

## Raw evidence

Paths identify the archived RC2 evidence. The reproducible public benchmarks are listed in [Benchmark methodology](BENCHMARK_METHODOLOGY.md).

- `installed-paired/results.json` and `installed-3d-paired/{summary,results}.json` contain the direct version comparisons, timings, receipts and decoded hashes. `r2-before-after.png` shows the compared visual samples.
- `final-clean/{wheel,sdist}-regressions.log` and `final-clean/{wheel,sdist}-examples/verification.json` record the installed checks. `final-clean/studio/browser.json` and the two PNG screenshots record the browser pass. `final-clean/recovery-parity/recovery.json` records the cancellation and output parity. `gpu-pressure-a/gpu-pressure.json` contains the pressure and control measurements.
- `qualification-a/results.json` and `mixed-cut-parity.json` cover the production matrix. `competition/comparison-a/measurements.json`, `motion-canvas-exact.json` and `verified-exact.json` contain competitor measurements and decoded comparisons.
- `osv-final.json`, `gitleaks-final-artifacts.json`, `gitleaks-final-history.json` and `rc2-final/SHA256SUMS` contain the release audits and checksums.
- `install-guide-check/first-film.json` and the adjacent pip, doctor and validation receipts record the README's fresh installation workflow.
