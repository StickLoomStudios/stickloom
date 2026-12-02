# Verified release claims

- The Windows launcher can install a verified per-user runtime after consent and open local Studio. A sanitized Windows setup downloaded Python, FFmpeg and hash-locked packages and rendered its first 200-frame film. Setup time depends on the network.
- On the tested Windows machine, three alternating cold runs measured median RC1 at 51.18 s and RC2 at 28.20 s for the same 399-frame illustrated 720p project. Complete decoded video matched.
- A matched second test found 28.56 s median with RC2 and 29.91 s with RC3 for that 399-frame export. All six decoded checksums matched and timing ranges overlapped.
- The installed RC3 CLI rendered the simple 15-second silent 720p rail-marker fixture in 3.54 s median on the reference laptop across three runs. All 450 decoded frames passed output verification. [Competitive method](COMPETITIVE_BENCHMARKS.md)
- One RC3 edit of a ten-scene 720p illustration took 12.59 s with nine reused pictures and 57.85 s on a fresh render. Decoded images and captions matched. The unchanged repeat took 0.51 s.
- The narrated form of the ten-scene edit reused nine scenes and also recovered one damaged cache entry. Its edited, fresh, cached and recovered files shared full decoded picture and audio checksums and caption timing.
- Studio renders and plays SVG and Blender projects and optional Puck narration. Exports include MP4 and separate WebVTT where generated. The UI provides route-verified cancellation and resume.
- Existing RC2 evidence covers a 30-second annotated local EEVEE workload on a 4 GiB RTX 3050 Ti and exact video after recovering an interrupted preview. See the current qualification for any RC3 repeat.
- Local rendering needs no service account or platform payment. Setup may fetch upstream binaries, Python packages and optional models from their pinned sources.

Use the exact workloads, configuration and timing states on the [performance page](PERFORMANCE.md). Match competitor claims to the one comparable silent fixture.
