# Performance baseline

Factories 2D, original worker, three fresh outputs at 1280 × 720, 30 fps and identical software x264 settings. Native diagram (189 frames) took 7.45, 3.78 and 3.28 seconds. Full-canvas guide (200 frames) took 4.01, 2.58 and 2.58 seconds. Reporting consecutive runs exposes Windows startup variability. The worker's clock includes encoding, full decoding and contact-sheet generation.

Original Blender 4.5.14 LTS path, two new 640 × 360, 24 fps / 24-frame EEVEE examples. First reference cam job took 13.18 seconds, with 4.35 s to build and 8.23 s to render. The following cutaway job took 6.76 seconds, with 0.72 s to build and 5.48 s to render. Paired three-run process comparisons on the port form the more controlled optimization baseline.
