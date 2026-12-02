# R2 visual Studio qualification

The loopback Studio adapts the Factories shell for project entry, validation, storyboard, rendering and media. The release contains first-party examples and routes to its audited renderers. The initial Windows browser run exposed a console-less process-group signal that could miss the target worker. Studio now requests cooperative cancellation, with a bounded fallback for its own process tree. Resuming verifies and reuses healthy Blender frames in the same project cache.

The final installed Chrome run passed 14 checks including exact Origin enforcement, the gallery, New project, JSON import, validation, storyboard, SVG preview, cancellation, resume, playback and byte-range export. It rendered and played a Blender project and a separate Puck job. The listener startup took 0.34 s and opening the first selected scene with Chrome launch took 3.15 s. A separate Blender preview recovered from interruption with seven saved frames and produced the same complete decoded picture sequence as a fresh render.

Use the smoke script at tests/studio_browser.cjs for the sequence. The final screenshots and timings are under r2/final-clean/studio in the operations workspace. [Final verification](R2_FINAL_VERIFICATION.md)

Interactive vector or Blender object editing and mixed import in the Studio remain unqualified. Ordered mixed cuts are available through the CLI.
