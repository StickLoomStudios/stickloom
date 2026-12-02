# Platform verification

Windows 11 x64 is the guided installation and media qualification platform. See the [Windows install guide](../install/README.md).

The exact RC4 universal wheel also passed 30 tests in a separate Ubuntu WSL2 environment. It delivered a 200-frame silent and a 204-frame narrated 640 × 360 MP4. Both passed full decoding. The Python Studio served all nine examples and a selected SVG over loopback. The 3D CLI validated the editable cam-and-follower source. Native Windows executables are not needed for this compatibility workflow.

A separate Ubuntu 24.04.5 x64 environment under WSL2 qualified the previous RC3 wheel with Python 3.12 and hash-locked dependencies. FFmpeg 6.1.1 from Ubuntu provided librsvg and x264. That run passed all 29 regressions, rendered a 640 × 360 silent 200-frame example, and rendered a separate narrated 2D example. Both decoded completely. The Studio returned its nine-entry gallery and validated an example over loopback. The Blender CLI validated the editable cam-and-follower JSON.

Use the following commands inside a fresh Python 3.12 virtual environment on Ubuntu 24.04 WSL2. Install the Ubuntu FFmpeg and FFprobe binaries and a local system font first.

```sh
python -m pip install --require-hashes -r requirements-release.txt
python -m pip install --no-deps stickloom-0.1.0rc4-py3-none-any.whl
stickloom doctor
stickloom example full-canvas-reference first.json
stickloom render first.json first-render --resolution 360p
```

Linux Blender rendering, desktop browser interaction and macOS use remain unqualified. The current lossless scene-picture cache is scoped to Windows. [Verified Ubuntu base image](https://cdimage.ubuntu.com/ubuntu-base/releases/24.04/release/)

[RC3 WSL receipt](benchmark-data/wsl-qualification.json)
