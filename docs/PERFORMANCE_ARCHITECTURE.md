# Performance architecture

2D stays on the Factories SVG → librsvg → H.264 pipeline. Timings distinguish composition, narration, encode and decode verification. Whole-movie reuse skips rendering. Per-scene speech caching keeps the exact existing speech when drawings change. The Windows CLI keeps the tested default x264 thread count.

3D keeps EEVEE, the same scene and render parameters, and the same H.264 settings. A cold job now builds and renders with one Blender process. It retains the existing editable scene and per-frame crash recovery design. Repeated packaging uses hashes of the original production and delivery contents.
