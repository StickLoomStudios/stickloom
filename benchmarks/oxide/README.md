# Oxide before measurements

The measurement scripts run the independently installed RC3 wheel as a subprocess. They preserve the qualified compositor, speech, media and cache paths. Production software remains in its existing location.

`keyframe_corpus.py` creates deterministic binary64 observations using the frozen RC3 Python evaluator. Run `verify_keyframes.py` with the installed candidate and the `keyframe_probe` binary from `native/frame-pipe`. The receipt distinguishes Rust numeric parity from production Python SVG serialization parity. The keyframe binary is an experiment outside the shipped render path.

`verify_cache_matrix.py` uses the installed Windows Python, FFmpeg, FFprobe, native SVG executable and optional local Kokoro models. It creates a new output directory and tests actual renderer-separated archive reuse and recovery through the delivered CLI. The font test changes the subprocess inventory using a temporary copied font. The test exports independent media and fully decodes every movie.

Use the fixtures' SHA256SUMS, the original wheel and the release's pinned browser-independent runtime. Place verified assets in the operations directory with this structure.

```text
performance-media/
  01-baseline/
    runtime/python/python.exe
    runtime/media/bin/ffmpeg.exe
    runtime/media/bin/ffprobe.exe
    extras/blender/blender.exe
    extras/kokoro/
  05-project-fixtures/
  08-recording-tools/telemetry-deps/
```

The recording machine also needs Python 3.12, psutil 7.2.2 in telemetry-deps, Node, local Chrome and Puppeteer. Supply STICKLOOM_BROWSER and STICKLOOM_PUPPETEER as absolute paths to an existing Chrome executable and Puppeteer module. Use two separate output directories and execute only one benchmark process at a time.

```powershell
python -B benchmarks/oxide/baseline.py PERFORMANCE_MEDIA FRESH_PRIMARY --rounds 3 --require-ac
python -B benchmarks/oxide/record_baseline.py PERFORMANCE_MEDIA FRESH_RECORDINGS --require-ac
python -B benchmarks/oxide/audit_results.py FRESH_PRIMARY verified-baseline.json FRESH_RECORDINGS
```

The primary runner measures normal CLI invocations. Its startup case times listener readiness and the first actual selected preview from the local HTTP API. For rendering, CPU, memory, disk counters and GPU telemetry are in each run directory. The screen recorder captures the actual benchmark state and a verified playback excerpt. Treat cached exports, cold jobs, spoken projects and recorded demonstrations as different workloads. Reuse verified results only when the measured setup, power state and fixture hashes match.

The unrevised scene set primes a fresh cache per primary round. Case F edits scene five. Case G immediately exports the edited project against its saved entire-film entry. Standalone recorded F and G each prepare their own equivalent cache. Cached work and final MP4 decoded identity are checked separately.

## Quality and editorial checks

Use the quality tool after the timed runs. Select frame indices at important cut boundaries and while objects are moving. The contact sheet has reference frames on the left and candidate frames on the right. Review motion separately at original playback speed.

```powershell
python -B benchmarks/oxide/quality_pair.py BEFORE.mp4 AFTER.mp4 FRESH_QUALITY --ffmpeg FFMPEG --ffprobe FFPROBE --frames 399 --width 1280 --height 720 --review-frames 0 99 199 299 398
python -B benchmarks/oxide/compare_recordings.py BEFORE_CAPTURE AFTER_CAPTURE COMPARISON.mp4 --ffmpeg FFMPEG --ffprobe FFPROBE --font FONT --title 'Lantern current' --after-label 'Qualified candidate version' --conditions 'Windows 11 · AC power · 1280 × 720 · 30 fps'
```

Pass `--narrated` for films with audio. The quality tool tests each decoded video timestamp, matched output settings, audio and caption identity and the pixel digest. It reports whole-film SSIM and PSNR when decoded pixels differ. Metric evidence complements contact sheets and human viewing. The direct edit receives capture directories containing `verification.json` and `original.webm`. Its output is silent screen evidence. Preserve and review the verified movie files for narration.
