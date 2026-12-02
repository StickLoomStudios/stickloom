# Architecture

StickLoom consumes bounded, editable JSON and delivers local H.264 MP4 with render receipts and captions.

- **SVG** validates scene-local SVG, compiles animation templates and schedules precise frame counts. The guided Windows build uses a bounded Rust rasterizer for eligible artwork. The compatibility path decodes with librsvg. Both paths use the same x264 settings. A dedicated Windows cache can reuse lossless scene pictures and encode the completed film in one pass. [Cache design](docs/CACHE_DESIGN.md)
- **Blender** validates a data-only production, compiles original geometry, material parameters, tracks and camera choices, then uses Blender EEVEE. Verified frame receipts allow interrupted jobs to recover. [3D schema](src/stickloom/threed/production.schema.json)
- **Narration** uses optional local Kokoro Puck. Scene timing follows authored frame counts or the generated voice. WebVTT captions are created from the project transcript. [Authoring](docs/AUTHORING.md)
- **Ordered montage** joins compatible validated movie cuts and shifts narration and captions by their actual frame counts. [Mixed output](docs/R2_MIXED_QUALIFICATION.md)
- **Studio** serves the gallery, previews and streams on loopback through Laravel Rust in the guided Windows build. A private standard-I/O worker reuses the CLI and job records. The Windows launcher owns the render process tree. The compatibility Studio uses the same project operations. [Oxide architecture](docs/OXIDE_ARCHITECTURE.md) · [Security](docs/SECURITY_AUDIT.md)

The [guided installer](install/README.md) fetches separately licensed pinned tools after consent. The CLI and both renderers work locally after setup. [Measured performance](docs/PERFORMANCE.md)
