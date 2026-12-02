# Benchmark methodology

Run on the same machine using the same resolution, FPS, scene inputs, graphics settings and local tool versions. Report medians over three paired runs. Empty output paths represent fresh job caches. This does not clear Windows file caches or GPU shader caches. Alternate Blender modes to reduce ordering effects. The 2D harness reports external wall-clock stages and tests an unchanged export and a visual edit; with narration it also times the same edit rendered without cache. Blender reports per-job wall time, including validation and packaging, plus externally timed batches.

```powershell
python benchmarks/run_2d.py C:\tmp\stickloom-2d-silent --runs 3
python benchmarks/run_2d.py C:\tmp\stickloom-2d-voice --runs 3 --models C:\Kokoro
python benchmarks/run_3d.py C:\tmp\stickloom-3d --runs 3
```

The example projects are [editable JSON](../src/stickloom/examples). The 2D narration test checks exact reuse of decoded speech, exact decoded video for matched art and a waveform-correlation floor for independently synthesized speech. The 3D harness compares the complete decoded RGB streams. The local evidence tree contains raw results.
