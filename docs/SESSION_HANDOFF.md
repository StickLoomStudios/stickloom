# Session handoff

Start with [current state](CURRENT_STATE.md), [publication readiness](PUBLICATION_READINESS.md), and the separately supplied release receipts. Preserve the previous candidate. The checksum file and source revision identify the specific archive tested.

From a Python 3.12 environment installed with the hash-locked requirements and the candidate wheel, run `stickloom doctor` and `python -m unittest discover -s tests -q`. The [guided installer](../install/README.md) and the [README](../README.md) cover both installation paths. For media runs, set the FFmpeg, FFprobe, Blender and optional model paths described in [authoring](AUTHORING.md). Generate public proof projects with `python showcase/make_projects.py new-projects` and follow [showcase render instructions](SHOWCASE.md). Reuse the same Blender output workspace for recovery and give new 2D exports a new destination.

Run `python release/check_docs.py .` from the source root. Benchmark commands and raw results are in [performance](PERFORMANCE.md).


For Project Magic, use [the production source and resume commands](../showcase/magic/README.md) with RC3 Python and native tools. The separate companion archive contains the rendered media and receipts. Preserve the original guided installer.


## Project Oxide · baseline

Start with the Project Oxide operations ACTIVE_WORK.md and the public benchmarks/oxide/README.md. Confirm the specific live measurement process before repeating work. Use the copied 01-baseline runtime, hashed fixtures and new output directories.


The capture adds `frame-clock.json` and a checked trim in each `capture/verification.json`. Use [benchmark reproduction](../benchmarks/oxide/BENCHMARK_REPRODUCTION.md) to replay the reference environment. Comparison inputs must be two independently verified originals with different candidate provenance.


Use the operations ACTIVE_WORK.md for current process handles. The valid preflight directory is `01-baseline/recording-smoke-retry`. Preserve the first WebM and retry evidence.


The recording audit accepts multiple evidence roots. Carry `recorded-before` for verified B and C and `recorded-before-retry` for remaining long or incomplete workloads. Count only cases with decoded capture proofs.


Use `ACTIVE_WORK.md` for the Cargo home, Rustup home, target path, build session and proof destinations. The original timed and screen evidence is under `oxide/performance-media`. `native/Cargo.lock` defines the provisional Windows prototype dependency set.


Use `STICKLOOM_STUDIO_NATIVE` with the managed Windows Python and see `native/README.md`. Stage A binary and receipt are preserved under `oxide/upstream/qualification-a`. The hybrid debug/browser proof is under `oxide/upstream/qualification-b`. Exact build command and current sessions are in ACTIVE_WORK.md.


The dev5 runtime, executable fingerprints, smoke data and active supervisors are in the operations ACTIVE_WORK.md. Do not replace that installed copy or its native binaries during the active matched runs.


The interrupted third mechanical invocation is preserved outside the primary root. `baseline.py --resume` verified the exact build hashes and resumed after the saved 29-row prefix. See the current process chain in the operations ACTIVE_WORK.md.


Start with `ACTIVE_WORK.md` in the separate operations evidence. Source for the sealed package is frozen at `35308f6`. Later test and documentation commits leave that artifact intact. Check `rc4-qualification/windows-verification.json`, `rc4-wsl-qualification/status.txt`, `rc4-cache-matrix/verification.json` and all four `author-trials` reports before restarting any stage. The operations handoff records the process handles and exact resume commands.
