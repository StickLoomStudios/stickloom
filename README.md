# StickLoom

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/hero-light.svg">
  <img src="docs/assets/brand/hero-default.svg" width="100%" alt="StickLoom Open Animation Workshop. The cup and its stationery band take the stage in The Missing Beat.">
</picture>

**Make animation. Own every frame.**

StickLoom is an open-source animation studio and CLI that turns editable JSON scenes into illustrated 2D and mechanical 3D films on your computer.

[Quickstart](#quickstart) · [Showcase](#showcase) · [Examples](examples/) · [Documentation](#documentation) · [Releases](https://github.com/StickLoomStudios/stickloom/releases)

[Windows 11 x64 · RC6 early access](https://github.com/StickLoomStudios/stickloom/releases/tag/v0.1.0rc6) · [License](LICENSE)

[![Release contract checks](https://github.com/StickLoomStudios/stickloom/actions/workflows/ci.yml/badge.svg)](https://github.com/StickLoomStudios/stickloom/actions/workflows/ci.yml)

## Watch StickLoom in action

<a href="docs/assets/showcase/showreel-web.mp4">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/showcase/showreel-poster.jpg">
    <img src="docs/assets/showcase/showreel-loop.webp" width="760" alt="A cup and its stationery band find the beat, followed by a breakfast space mission. Watch the full showreel.">
  </picture>
</a>

[Watch or download the 25-second showreel](docs/assets/showcase/showreel-web.mp4) · [Static poster](docs/assets/showcase/showreel-poster.jpg)

The reel edits together real local StickLoom renders. Its original synthesized score was added in the edit.

## Showcase

### The Missing Beat

[<img src="docs/assets/showcase/missing-beat.jpg" width="560" alt="A cup, stapler and paper fan perform under spotlights on a stationery stage.">](docs/assets/showcase/missing-beat.mp4)

A tabletop band finds its missing player. This project has landscape and portrait exports. [Watch the landscape film](docs/assets/showcase/missing-beat.mp4)

### Operation Toast

[<img src="docs/assets/showcase/operation-toast.jpg" width="560" alt="A slice of toast launches above a retro toaster in a sunlit kitchen.">](docs/assets/showcase/operation-toast.mp4)

Mission control treats breakfast like a space launch. [Watch the film](docs/assets/showcase/operation-toast.mp4)

### Version Me

[<img src="docs/assets/showcase/version-me.jpg" width="560" alt="A courier with an umbrella on a rain-soaked bridge beside a small lighthouse.">](docs/assets/showcase/version-me.mp4)

A creator fixes a broken crossing while keeping the one detail worth saving. [Watch the film](docs/assets/showcase/version-me.mp4)

### The Smallest Lighthouse

[<img src="docs/assets/showcase/smallest-lighthouse.jpg" width="560" alt="A lighthouse beam guides a small sailboat toward rocky shore at night.">](docs/assets/showcase/smallest-lighthouse.mp4)

A small light changes the course of a boat on a dark coast. [Watch the film](docs/assets/showcase/smallest-lighthouse.mp4)

Try the workflow with the [bundled editable examples](docs/SHOWCASE.md) or the [small source example below](#from-json-to-film).

## Quickstart

1. Download and open [StickLoom Setup for Windows](https://stickloom-studios.pages.dev/download/). The first installation needs internet to fetch and check the video tools.
2. In Studio, open **Lantern current** from the home screen.
3. Select **Render video**. When it finishes, use **Play saved video**. A standard Windows installation also saves the MP4 in Downloads.

[Setup, repair and portable ZIP](docs/RC6_WINDOWS.md) · [Copyable CLI walkthrough](docs/getting-started.md#render-from-powershell) · [Troubleshooting](docs/getting-started.md#troubleshooting)

## From JSON to film

![Editable scene data passes through validation, SVG or Blender rendering, optional local speech, and MP4 and WebVTT delivery.](docs/assets/diagrams/json-to-film.svg)

**Pull a thread** is a three-second example with two SVG scenes. Each track targets an SVG element by ID and maps its property over the scene’s duration. The same document supplies timing, artwork, and caption text.

```json
{
  "target": "shuttle",
  "property": "translate_x",
  "keyframes": [
    { "at": 0, "value": 0 },
    { "at": 1, "value": 690 }
  ]
}
```

[<img src="docs/assets/showcase/pull-a-thread.jpg" width="560" alt="A lime shuttle draws a thread across a dark horizontal frame.">](docs/assets/showcase/pull-a-thread.mp4)

[Open the complete valid JSON](examples/first-film.json) · [Watch the rendered result](docs/assets/showcase/pull-a-thread.mp4) · [Read the authoring contract](docs/AUTHORING_CONTRACT.md)

## Why StickLoom

- **Keep the source.** Change scene timing, shapes and keyframes in editable JSON. Render scene revisions on your own computer and reopen a saved render from Studio.
- **Work locally.** SVG illustration renders through the 2D pipeline. Mechanical 3D uses Blender. Optional Puck narration synthesizes speech locally, and captions export as WebVTT.
- **Reuse verified work.** Matching exports can reuse the final MP4. Eligible Windows projects can reuse unchanged lossless scene pictures when you edit a scene.
- **Use the authoring tools you choose.** Write JSON by hand, generate it from code, or give Studio’s prompt to an AI assistant. Bring the JSON back to Studio for validation, preview and rendering. The renderer produces frames from authored scene data.

## Performance on ordinary hardware

![Median of three Windows RC6 trials. Cold render 12.85 seconds, cached 1.03 seconds, single edit 8.21 seconds.](docs/assets/benchmarks/rc6-render-timings.svg)

On a Ryzen 5 6600H laptop, RC6 rendered **Lantern current**, a 399-frame film at 1080p and 30 fps, in **12.85 s** median across three cold runs. The identical cached render took **1.03 s**. Changing one scene took **8.21 s** and reused **266 of 399** picture frames. The timings measure the render command and exclude setup and authoring. [Hardware, settings, receipts and reproduction](docs/rc6-launch-benchmarks.md)

## Built for creators and developers

Start with short stories like [Version Me](docs/assets/showcase/version-me.mp4), build educational explainers from [Moon phases](src/stickloom/examples/moon-phases.json), or explore a mechanical cutaway with [Planetary gearbox](src/stickloom/examples/planetary-gearbox.json). The [CLI walkthrough](docs/getting-started.md#render-from-powershell) gives production scripts the same editable inputs.

## Documentation

- [Install, make a first animation and troubleshoot](docs/getting-started.md)
- [Studio workflow](docs/STUDIO.md) and [AI authoring quickstart](docs/AGENT_QUICK_START.md)
- [Project format, scene timing, narration and captions](docs/AUTHORING.md)
- [Example projects and reproduction](docs/SHOWCASE.md)
- [Architecture](ARCHITECTURE.md) and [contributing](CONTRIBUTING.md)

## Project status

**Available in RC6 early access** · Windows 11 x64 setup, illustrated SVG 2D, optional Blender 3D and local narration, the Studio and CLI.

**Compatibility evidence** · Previous releases qualified selected Python CLI workflows on Ubuntu under WSL2. See [platform verification](docs/PLATFORMS.md) for the tested versions and scope.

**Planned** · See the [roadmap](docs/ROADMAP.md) for work beyond RC6 and the [known limits](docs/KNOWN_ISSUES.md) for current boundaries.

## Contribute

Report a reproducible bug or propose a feature in [GitHub Issues](https://github.com/StickLoomStudios/stickloom/issues/new/choose). For usage questions, start by searching [existing issues](https://github.com/StickLoomStudios/stickloom/issues). Original examples and focused fixes are welcome. [Contribution guide](CONTRIBUTING.md) · [Security reports](SECURITY.md) · [License scopes](LICENSE)
