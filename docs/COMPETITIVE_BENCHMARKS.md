# Competitive benchmarks

## RC4 paired measurements

The final RC4 runtime and the pinned peer tools each ran three times on two matched 1280 × 720, 30 fps, 450-frame scenes. Rail marker is the original vector case. Night crossing adds a fixed illustrated street and reflections with the same motion. The Chrome-dependent tools used Chrome for Testing 155.0.8059.39. Full command wall time includes each tool's startup, export and any validation it performs. All 24 outputs passed complete decode, consistent frame timing and the sampled motion gate. The illustrated comparison included 54 frame checks. Its lowest pixel agreement was 99.9718% within 24 code values per RGB channel.

| Tool | Version | Rail median | Night crossing median |
| --- | --- | ---: | ---: |
| StickLoom | 0.1.0rc4 | 3.188 s | 4.045 s |
| Explainroo | 0.6.2 | 4.459 s | 5.022 s |
| Motion Canvas | 3.17.2 | 6.450 s | 8.110 s |
| HyperFrames | 0.10.6 | 21.391 s | 25.244 s |

These figures describe the two fixtures and measured tool configurations. The acceptance gate allowed a verified silent AAC track. Earlier attempts with the installed browsers encountered rejected automation profiles or failed capture and were excluded from timing. [Rail statistics](benchmark-data/rc4-rail-summary.json) · [Night crossing statistics](benchmark-data/rc4-night-crossing-summary.json) · [Illustrated fixture generator](../benchmarks/oxide/illustrated_competitors.py)

## Earlier RC3 Rail marker

The common Rail marker workload contains two scenes of a rectangle sliding over fixed rail marks. All four tools produced H.264 at 1280 × 720 and 30 fps, exactly 450 frames and 15 seconds. The six sampled carrier positions and dimensions passed a 5-pixel tolerance. It uses original artwork, no speech or music, separate installations on the same Windows machine and fresh output folders.

| Tool | Version | Median wall | Range | Sample SD | Configuration |
| --- | --- | ---: | ---: | ---: | --- |
| StickLoom | 0.1.0rc3 | 3.54 s | 3.17–5.82 s | 1.44 s | Production CLI, software x264 CRF 18 and full verification |
| Explainroo | 0.6.2 | 4.07 s | 3.92–4.39 s | 0.24 s | Local two-worker fast API, preauthored timing, no TTS or extras |
| Motion Canvas | 3.17.2 | 5.57 s | 5.42–11.06 s | 3.21 s | Local browser and FFmpeg exporter, inclusive range 449/30 s |
| HyperFrames | 0.10.6 | 22.15 s | 20.70–24.48 s | 1.91 s | Two Chrome screenshot workers, software capture and CRF 18 |

Each tool ran three times with fresh production outputs and alternating tool order. All 12 exports passed the decoded comparison. The timer covers each tool's outer command, including local browser and Vite startup for Motion Canvas. Explainroo emitted an AAC stream containing silence. The tools have different capture, validation and encoding pipelines. These measurements describe the named small vector case. [Raw runs and decoded positions](benchmark-data/competition-runs.json) · [Summary statistics](benchmark-data/competition-summary.json)

The earlier RC2 same-fixture run measured StickLoom at 6.19 s, Explainroo at 4.10 s, Motion Canvas at 5.80 s and HyperFrames at 28.84 s. Keep those single-run results separate from the RC3 repetitions.

Use a separate writable location for the benchmark dependencies. Set `STICKLOOM_BROWSER` to a working Chromium executable and `STICKLOOM_PUPPETEER` to a local Puppeteer module. Set `STICKLOOM_FFMPEG` and `STICKLOOM_FFPROBE` to the same compatible release. Use Python from an installed StickLoom environment, with the 3D requirements for the decoded pixel verifier.

```powershell
New-Item -ItemType Directory rail-tools/hyperframes,rail-tools/explainroo,rail-tools/motion-canvas
npm install --prefix rail-tools/hyperframes --save-exact hyperframes@0.10.6
npm install --prefix rail-tools/explainroo --save-exact explainroo@0.6.2
npm install --prefix rail-tools/motion-canvas --save-exact vite@5.4.21 '@motion-canvas/2d@3.17.2' '@motion-canvas/core@3.17.2' '@motion-canvas/ffmpeg@3.17.2' '@motion-canvas/ui@3.17.2' '@motion-canvas/vite-plugin@3.17.2'
python benchmarks/competitor_fixture.py rail-tools
python benchmarks/compare_competitors.py rail-tools rail-results --rounds 3
```

The included [Motion Canvas exporter harness](../benchmarks/run_motion_canvas.cjs) drives the local browser. Its inclusive range ends at 449/30 s. The included [decoded frame checker](../benchmarks/check_competitor_frames.py) verifies the motion samples. The original 451-frame Motion Canvas attempt is excluded from the comparable result. [HyperFrames capture](https://github.com/heygen-com/hyperframes/blob/main/docs/guides/performance.mdx) · [Explainroo render path](https://www.explainroo.com/docs/how-it-works/) · [Motion Canvas export](https://motioncanvas.io/docs/rendering/).
