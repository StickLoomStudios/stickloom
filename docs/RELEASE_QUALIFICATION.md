# Release qualification history

For the final 269-entry Windows package and its verified 173.613 s clean install, read [RC4 release evidence](RC4_RELEASE.md). Historical installer times describe the specific archive and environment used in each test.

## RC1 clean Windows installation

Tested the released wheel in a new virtual environment with locked dependency hashes and tested the source distribution in a second new environment from cached distributions, offline. Both were launched outside the checkout using isolated Python. Both passed the 14 automated tests and the end-to-end verifier. In the wheel check, dependency and package installation took 33.1 seconds. Time to first 360p MP4 from invoking the verifier was 5.68 seconds for the wheel check and 3.45 seconds for the source check. These timings exclude acquiring Python, media tools or separately supplied model files.

The source check used independently downloaded and checksum-verified Blender 4.5.17 LTS and FFmpeg/FFprobe build `N-129410-g7deb6639f9-20261130`. The wheel check used the same Blender but the October FFmpeg build used for the performance baseline. Each install rendered four bundled JSON examples and one narrated Blender case, verified portrait 1080p with a local 2D voice, checked every media file with full decoding and matched packaged-file hashes. The recovery test replaced a damaged Blender frame, reused the other 23 and reproduced the original MP4 SHA-256.

## Licensing and security

The creator approved both licenses. Apache-2.0 covers core source, documentation and examples. GPL-3.0-or-later covers the separately scoped Blender integration. The artifacts carry the full texts and notices. The SHA-256 manifest and CycloneDX package inventory accompany the candidate. After upgrading Pillow to 13.0.0, OSV reported zero known vulnerabilities for 22 locked Python dependencies. Gitleaks reported zero findings in the isolated Git history and extracted artifacts. See [Security audit](SECURITY_AUDIT.md) for the scope and native-tool responsibility.

## Performance and remaining scope

See [benchmarks](BENCHMARK_RESULTS.md) for the historical RC1 CLI baseline. The later [RC2 qualification](R2_FINAL_VERIFICATION.md) records large productions, ordered mixed timelines, Studio and the matched competitive benchmark.


## Earlier Oxide lifecycle qualification

The project builds a native x64 Windows Laravel Rust Studio and a separate native SVG rasterizer. The shipped Python CLI and local worker keep the existing input and output formats, Blender adapter and Puck narration. The development build passed the expanded 17-point API contract. The sealed RC4 Windows archive passed 30 Python tests and all 21 original browser checks, including decoded Blender and Puck exports.

The earlier RC4 Windows ZIP verified 265 entries and reached a fully verified 200-frame, 360p first film in 148.625 seconds from loopback archive transfer. The clean isolated setup downloaded pinned base tools. Optional Blender and speech used checksum-verified cached archives. Managed Studio served the gallery and actual scene preview. The installed native CLI delivered a 399-frame Lantern export. Repair restored an intentionally altered executable and uninstall preserved authored media. The installation time is a single network-dependent observation. [Measured development build](PERFORMANCE_OXIDE.md) · [Windows installer](../install/README.md)
