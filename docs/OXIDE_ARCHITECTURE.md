# Project Oxide architecture

Project Magic f845029 and the Windows RC3 wheel built from b843cbe are the compatibility references. The public Studio and CLI share render functions. HTTP handling and the render pipeline have separate timing budgets.

```mermaid
flowchart TD
    Browser["Studio browser and storyboard"] --> HTTP["studio.py loopback handler"]
    HTTP --> Contracts["contracts.py and vector.py bounded JSON and SVG"]
    HTTP --> Jobs["Studio job store and bounded worker"]
    Jobs --> CLI["studio_worker.py to CLI subprocess"]
    Shell["CLI and agent skill"] --> CLI
    CLI --> Contracts
    CLI --> Mixed["montage.py ordered adapter"]
    CLI --> TwoD["twod.py timeline and composers"]
    Mixed --> TwoD
    Mixed --> ThreeD["3D validation, Blender build and EEVEE"]
    CLI --> ThreeD
    TwoD --> Voice["voice.py speech, frames and captions"]
    Voice --> ONNX["Kokoro Puck, native ONNX Runtime"]
    TwoD --> SVG["vector.py keyframe interpolation and compiled SVG"]
    SVG --> Picture["picture.py lossless scene cache"]
    SVG --> Raster["raster.py staged SVG and bounded raster lanes"]
    Picture --> Raster
    Raster --> Lib["FFmpeg librsvg decoder"]
    Lib --> Encoder["FFmpeg software x264 and AAC"]
    ThreeD --> Encoder
    Encoder --> Verify["FFprobe and complete FFmpeg decode"]
    Verify --> Export["MP4, captions and receipt"]
    Export --> HTTP
```

## Measured source inventory

| Area | Qualified files | Physical lines |
| --- | --- | ---: |
| Local Studio and direct subprocess worker | studio.py, studio_worker.py | 464 |
| 2D validation and SVG | contracts.py, vector.py | 362 |
| 2D scheduling, raster and cache | twod.py, raster.py, picture.py, cache.py | 525 |
| Media, montage and narration | media.py, montage.py, voice.py | 431 |
| CLI | cli.py | 158 |
| 3D | 12 Python adapters and engine files | 1,885 |

The renderer already relies on native librsvg, FFmpeg, Blender, Pydantic and ONNX Runtime. The previous profile reduced compiled SVG preparation to milliseconds on its original fixture. The current Oxide runner collects per-stage receipts, outer wall time and sampled process-tree data before selecting changes. [Existing performance](PERFORMANCE.md)

## Migration boundaries

- Prototype a framework-built loopback app serving the existing frontend. Use the qualified Python worker first and preserve cancellation, progress and final receipts.
- Keep rendering available independently from the server. Evaluate native animation and bounded frame queues as separate components.
- Preserve Blender's data-only compiler and GPL-3.0-or-later adapter boundary. Retain the seeded voice path, timelines and captions during the first release comparison.
- Keep renderer identity in cache keys. Verify lossless scene reuse and decoded final-film identity individually. Preserve the private applications and prior artifacts.

## Implemented Windows hybrid

```mermaid
flowchart TD
    Browser["Existing Studio frontend"] --> Laravel["Laravel Rust loopback listener"]
    Laravel --> Pipe["Bounded private standard-I/O requests"]
    Pipe --> Worker["Managed Python Studio worker and persisted jobs"]
    Worker --> CLI["Qualified local rendering CLI"]
    Terminal["CLI and coding agents"] --> CLI
    CLI --> Timeline["Existing validation, timeline and SVG templates"]
    Timeline --> Native["Bounded Rust SVG rasterizer for eligible artwork"]
    Timeline --> Legacy["Compatibility librsvg decoder"]
    Native --> Encoder["Pinned FFmpeg and x264"]
    Legacy --> Encoder
    CLI --> Blender["GPL Blender adapter and local EEVEE"]
    Blender --> Encoder
    CLI --> Puck["Existing local Puck and caption schedule"]
    Puck --> Encoder
    Encoder --> Receipt["Verified film, captions and rendering receipt"]
    Receipt --> Laravel
```

The Windows launcher owns the process tree. Only Laravel serves HTTP. The worker shares the existing validators, renderer and queue records. It can serve previews, submit work, cancel and recover jobs over its private pipe. The renderer and encoder keep their own bounded queues and cancellation. Installed binaries and per-renderer cache fingerprints preserve reproducible selection. The normal CLI works without opening Studio.
