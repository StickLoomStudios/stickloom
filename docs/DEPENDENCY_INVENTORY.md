# Dependency inventory

The installer entry point requires Python 3.12 and Pydantic 2. The `three-d` extra adds jsonschema, Pillow and NumPy. The `narration` extra adds Kokoro ONNX, ONNX Runtime, NumPy, phonemizer and eSpeak NG loader. Other indirect packages and wheel hashes are in the [release lock](../requirements-release.txt). A package-by-package inventory and machine-readable SBOM accompany the verification evidence.

FFmpeg and FFprobe are installed separately. Use a current Windows x64 FFmpeg build with librsvg decoding plus libx264 and AAC encoding. Blender 4.5 LTS is a separately installed optional renderer. The Windows tools are not vendored. [FFmpeg Windows build provider](https://github.com/BtbN/FFmpeg-Builds) · [Blender 4.5 LTS releases](https://www.blender.org/releases/4-5/).
