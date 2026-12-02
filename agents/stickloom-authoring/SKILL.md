---
name: stickloom-authoring
description: Author, validate, preview, repair and render editable StickLoom animation projects. Use for local StickLoom SVG scenes, mechanical Blender projects and ordered mixed productions.
---

Find the released source or the user's project root and read its AGENTS.md, docs/AGENT_QUICK_START.md and the relevant part of docs/AUTHORING.md. Use the installed StickLoom CLI and the versioned authoring contract and examples from Studio's kit or stickloom authoring-contract. When needed, run `stickloom doctor` before rendering.

- Choose the project contract by deliverable. 2D uses scene-local SVG and normalized animation keys. Blender uses frame-indexed geometry, material and timeline data. Mixed uses ordered cuts with matching 30 fps output.
- Keep the editable JSON, narration text and captions. Compose previews at a small resolution. Validate first and correct diagnostics before rendering.
- For Puck use installed verified local model assets. Leave enough time for speech in an authored frame window.
- Deliver the generated film, source, captions and native receipt. Check an actual frame sequence and complete decode. Give media and caches a separate local work directory.
