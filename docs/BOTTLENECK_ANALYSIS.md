# Bottleneck analysis

The largest uncached 2D cost on both silent samples is the combined SVG rasterization and x264 process. On the initial full-canvas narrated smoke the schedule with Kokoro took 11.46 s of 15.48 s. SVG generation and output verification were smaller. Changing x264 threads from two to four did not consistently improve both workload classes, so the default remains two.

Blender EEVEE frame drawing dominates the short mechanical and cutaway jobs. A second Blender invocation also adds significant overhead on the small cam job. PNG validation and hashing, video encoding, review image generation and ZIP packaging are measurable but smaller on these short workloads. Repeated outputs skip EEVEE work and packaging when the content matches.
