# Optimization backlog

1. Verified repeat reuse for 2D rendered output, scene speech and Blender artifacts.
2. Verified single-process Blender launch for cold jobs with a controlled comparison.
3. Measure longer and more complex 3D, liquid-flow and portrait work at its authored output settings. Establish process CPU and RAM sampling, GPU utilization and VRAM ceilings.
4. Profile 2D raster and encoder separately using a longer multi-scene project. Evaluate lossless scene raster intermediates only if single-scene edits justify their higher disk and processing costs.
5. Evaluate bounded storage management and interrupted 2D rendering. Keep exact playback timing, scene dependency tracking and content parity as implementation requirements.
6. Evaluate the local visual editing surface and mixed-timeline workflow as separate release features.
