<picture>
  <source media="(max-width: 600px)" srcset="docs/assets/brand/hero-mobile.svg">
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/brand/hero-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/brand/hero-light.svg">
  <img src="docs/assets/brand/hero-default.svg" width="100%" alt="StickLoom. Make animation. Own every frame. The cup, spoon, paper fan and stapler perform under spotlights in The Missing Beat.">
</picture>

# StickLoom

An open-source animation studio and CLI for turning editable JSON scenes into illustrated 2D and mechanical 3D films on your computer.

**[Download for Windows](https://stickloom-studios.pages.dev/download/)** · **[Quickstart](#quickstart)** · **[Documentation](#documentation)** · **[AI coding agents](#create-with-ai)**

Windows 11 x64 · [RC6 early access](https://github.com/StickLoomStudios/stickloom/releases/tag/v0.1.0rc6) · [License](LICENSE)

**A 13.3-second film rendered in 12.85 seconds cold and 1.03 seconds cached.** RC6 rendered Lantern current at 1080p on a Ryzen 5 6600H laptop using the CPU SVG renderer. [See the measurements](#performance-on-one-laptop)

## Watch StickLoom in action

<a href="docs/assets/showcase/showreel-web.mp4">
  <picture>
    <source media="(prefers-reduced-motion: reduce)" srcset="docs/assets/showcase/showreel-poster.jpg">
    <img src="docs/assets/showcase/showreel-loop.webp" width="700" alt="The Missing Beat opens the showreel with a cup and band on stage, followed by Operation Toast.">
  </picture>
</a>

[Play the 24-second showreel with sound](docs/assets/showcase/showreel-web.mp4) · [Static poster](docs/assets/showcase/showreel-poster.jpg)

The scene footage was rendered in StickLoom. The soundtrack, titles and cuts are part of the edit.

## Showcase

### Recently rendered · Please Do Not Fold

<a href="docs/assets/showcase/please-do-not-fold.mp4"><img src="docs/assets/showcase/please-do-not-fold.jpg" width="560" alt="Two hands fold an envelope into a paper boat. Play Please Do Not Fold."></a>

[Watch Please Do Not Fold](docs/assets/showcase/please-do-not-fold.mp4). A tiny seaside town folds into an envelope that becomes a paper boat.

<table>
  <tr>
    <td width="50%"><a href="docs/assets/showcase/missing-beat.mp4"><img src="docs/assets/showcase/missing-beat.jpg" width="100%" alt="Cup, paper fan and stapler on a stationery stage"><br><strong>The Missing Beat</strong></a><br>A tabletop band finds its missing player.</td>
    <td width="50%"><a href="docs/assets/showcase/operation-toast.mp4"><img src="docs/assets/showcase/operation-toast.jpg" width="100%" alt="A slice of toast launches above a retro toaster"><br><strong>Operation Toast</strong></a><br>Mission control launches breakfast.</td>
  </tr>
  <tr>
    <td width="50%"><a href="docs/assets/showcase/version-me.mp4"><img src="docs/assets/showcase/version-me.jpg" width="100%" alt="An umbrella and a bright bridge span a dark channel"><br><strong>Version Me</strong></a><br>A small detail is worth keeping.</td>
    <td width="50%"><a href="docs/assets/showcase/smallest-lighthouse.mp4"><img src="docs/assets/showcase/smallest-lighthouse.jpg" width="100%" alt="A lighthouse beam guides a sailboat along a dark coast"><br><strong>The Smallest Lighthouse</strong></a><br>A small light changes a boat’s course.</td>
  </tr>
</table>

The Missing Beat includes [editable JSON and the cup-bounce tutorial](examples/the-missing-beat/README.md). The other four featured films are watch-only. [Source and film index](docs/SHOWCASE.md)


## Create with AI

1. In Studio, choose **Create with AI**, describe the film, and copy the prompt into your preferred assistant. Ask it for one complete StickLoom JSON project that follows the contract for your installed version.
2. Paste the returned JSON into Studio with **Import Project → Paste JSON**. Validate it, resolve any reported fields, preview the scenes, then render. Keep the editable JSON alongside the MP4.
3. For a local coding agent, choose **Copy Coding Agent Prompt**, point it to the release or authoring kit, and have it validate the file with the local CLI before previewing or rendering.

[Authoring quickstart](docs/AGENT_QUICK_START.md) · [Project contract](docs/AUTHORING_CONTRACT.md) · [Installable agent skill](skills/stickloom/SKILL.md)

## From JSON to film

<a href="docs/assets/showcase/cup-revision.mp4"><img src="docs/assets/showcase/cup-revision.svg" width="880" alt="The same frame before and after an edit. In the original the cup sits on its platform. In the revised render the cup jumps above it."></a>

In **The Missing Beat**, one new `translate_y` track gives the cup two bounces. Both versions were imported and rendered in RC6. The scene length and the other tracks stay the same.

[Open the source and reproduce the edit](examples/the-missing-beat/README.md) · [Watch both renders side by side](docs/assets/showcase/cup-revision.mp4) · [Try the smaller source example](examples/first-film.json)

## Inside StickLoom Studio

<a href="docs/assets/showcase/studio-workflow.mp4"><img src="docs/assets/showcase/studio-preview.jpg" width="880" alt="Actual StickLoom Studio playing The Missing Beat, with saved-video controls."></a>

[Watch the recorded Studio workflow](docs/assets/showcase/studio-workflow.mp4). Open a bundled example, paste editable JSON, render locally and play the saved animation.

## Quickstart

1. [Download StickLoom Setup for Windows](https://stickloom-studios.pages.dev/download/) and open it. The first installation downloads and verifies the video tools. The early-access installer is unsigned. [What Windows might show](docs/RC6_WINDOWS.md#windows-security-prompts)
2. In Studio, select **Open Lantern current** to see its storyboard and preview.
3. Select **Render video**, then **Play saved video**. Standard Windows installs save the MP4 in Downloads.

**Prefer the CLI?** Open PowerShell in a source checkout and follow the [copyable RC6 runtime and rendering commands](docs/getting-started.md#render-from-powershell). [Portable ZIP and setup help](docs/RC6_WINDOWS.md)

## Performance on one laptop

![Lantern current is 13.3 seconds long. Median cold render 12.85 seconds, cached export 1.03 seconds, and 266 of 399 picture frames reused after a scene edit.](docs/assets/benchmarks/rc6-render-timings.svg)

Three runs on Windows 11 using CPU resvg and a Ryzen 5 6600H. The silent example was 1080p at 30 fps. Editing one scene produced an 8.21-second median render and reused 266 of 399 frames. Timing covers the CLI render command. [Hardware, settings, receipts and reproduction](docs/rc6-launch-benchmarks.md) · [Cache scope](docs/CACHE_DESIGN.md)

## Documentation

- [Getting started and troubleshooting](docs/getting-started.md) · [Studio workflow](docs/STUDIO.md)
- [Project format, timing, narration and captions](docs/AUTHORING.md) · [AI authoring](docs/AGENT_QUICK_START.md)
- [Editable examples](examples/) · [Architecture](ARCHITECTURE.md) · [Contributing](CONTRIBUTING.md)

## Project status

**RC6 early access** includes Windows 11 x64 Setup, Studio and CLI, SVG 2D, optional mechanical Blender 3D and optional local speech. Previous releases verified selected CLI workflows on Ubuntu under WSL2. See [platform evidence](docs/PLATFORMS.md), [known limits](docs/KNOWN_ISSUES.md) and the [roadmap](docs/ROADMAP.md).

## Contribute

[Report a bug or propose a feature](https://github.com/StickLoomStudios/stickloom/issues/new/choose) · [Search existing issues](https://github.com/StickLoomStudios/stickloom/issues) · [Contribute an original example or focused fix](CONTRIBUTING.md) · [Report security issues](SECURITY.md)
