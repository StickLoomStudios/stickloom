# Quality regression report

The three paired Blender comparisons found matching decoded RGB hashes for each frame of both examples. Dimensions, frame rate and frame counts match. The render CLI reopens rendered files and requires a full fatal-on-error decode.

The three paired 2D narrated tests per example found the same MP4 bytes on unchanged exports. A visual edit kept the decoded narration bit-exact. The same edit with fresh narration matched its scene timings and decoded video. Waveform correlation rounded to 1.000 in each run after stabilizing same-order synthesis with a fixed ONNX seed. The seed leaves the voice, inference settings, encoder settings and keyframes intact. Fresh synthesis after switching line order may still vary.

The artwork still uses the original SVG layouts, interpolation, resolution and x264 mode. See [Benchmark results](BENCHMARK_RESULTS.md) for input scope and timings.
