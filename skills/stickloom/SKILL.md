---
name: stickloom
description: Make or revise editable local StickLoom films, including illustrated storytelling, narrated explainers, Blender mechanisms and ordered 2D and 3D cuts.
license: Apache-2.0
---

# Author a StickLoom film

Requires local shell and filesystem access, an installed StickLoom release and the appropriate media tools. Use `stickloom doctor` to check the local installation. Blender and Kokoro are optional.

Find the release checkout and read its AGENTS.md and docs/AGENT_QUICK_START.md. Use the versioned contract provided by Studio's authoring kit or the installed stickloom authoring-contract command. If installed separately, work from the user's local release or project.

1. Run `stickloom doctor`. For optional tools, use the environment probe. Ask before installing missing dependencies.
2. Storyboard the brief. Make the opening easy to read, plan one change in each shot and decide how to end. Choose a starter in [authoring](references/authoring.md).
3. Author a data-only project. For revision, copy existing source, preserve untouched scenes and reuse a trusted cache where eligible.
4. Validate, render a small draft, then inspect the opening, cuts and ending. Repair timing, visual or schema errors before final export.
5. Deliver editable sources, MP4, captions when applicable and receipts. Check dimensions, decoded frame count and audio alignment. State review limits.
