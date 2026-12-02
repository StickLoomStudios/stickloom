# Showcase rendering

All five films were authored and rendered in StickLoom on a Windows 11 reference laptop. It has a Ryzen 5 6600H with 12 logical CPUs, 16 GB system RAM, and an RTX 3050 Ti Laptop GPU with 4 GiB VRAM. The native tools were FFmpeg N-129410-g7deb6639f9 with librsvg and libx264, and Blender 4.5.17 LTS with EEVEE. Every finished film has landscape 1280 × 720 and portrait 720 × 1280 editions at 30 fps.

- Illustrated films use the locally composed SVG and software H.264 quality setting CRF 18.
- Mechanical films use authored cameras at 15 EEVEE samples and CRF 17. Sampled whole-device usage peaked at 1,176 MiB in the 780-frame landscape Gearbox run on the reference GPU. Liquid levels and flow arrows are explanatory animation.
- The launch film joins real StickLoom pictures via the ordered montage command. Narration clips and silence are joined before the final AAC encode.
- Speech is local Kokoro Puck. Labels and subtitles use original source text and the system or Blender built-in font. There is no soundtrack or stock footage.
- Per-edition receipts give exact dimensions, frame rate, encoded SHA-256 and the tested rendering configuration. Wall times were recorded during a multi-job production session and do not support performance comparisons.

The visual review inspected six native samples distributed over each cut. The 2D story was revised to show the letter in an actual close-up. The science explainer uses a stable Sun position, a moving orbital marker and an Earth-view inset. The 3D titles and leaders were checked after correcting the built-in font initialization and limiting each label to its camera range. The launch film was checked across renderer changes. Narration QC measures decoded audio, detects speech signal in each caption interval, and checks onset and clipping. It does not represent an independent listener panel.

Re-create the projects with `python showcase/make_projects.py new-projects` from the source root. See the source distribution's `docs/SHOWCASE.md` for exact render commands. Editable source and per-project prompts, captions, and asset lists sit with each film.
