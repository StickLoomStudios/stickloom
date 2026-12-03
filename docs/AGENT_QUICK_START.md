# Create with an AI coding agent

Give your preferred coding assistant this release's link or local folder, the [project contract](AUTHORING_CONTRACT.md), and one instruction. Agents that support packaged skills can use the [StickLoom authoring skill](../skills/stickloom/SKILL.md).

> Read the StickLoom repository at [link or folder]. Follow its public agent instructions and ask before installing anything. Make a 20-second animated film about how a mechanical watch works. Deliver the finished MP4 and editable project.

A coding agent with local shell and file access can write, validate and render an editable project using your installed release. A chat assistant can return the complete JSON for you to save or paste into Studio. The installed validator checks the actual project before rendering.

In Studio select **Create with AI**, enter your brief, and use **Copy Coding Agent Prompt**. Provide the matching installed release or its authoring kit to the agent. The command `stickloom authoring-contract` returns the schema, runtime constraints and current examples. Give the creator the editable project and point them to the real Studio preview, render and export controls.

## Create with AI in Studio

Use **Copy AI Prompt** with ChatGPT, Claude and other compatible chat models. Use **Copy DeepSeek Prompt** to include standalone instructions before the same version-specific contract, creative settings and examples. The founder tested this workflow with DeepSeek. Review the returned JSON and let Studio validate it on import. Use **Copy Coding Agent Prompt** for a local agent that can validate projects and render previews.


## Install and discover

Use the [RC6 Windows package guide](RC6_WINDOWS.md) and the [copyable CLI walkthrough](getting-started.md#render-from-powershell) to run the installed CLI without changing system PATH. For the older guided installer and its different runtime layout, use [managed paths](../install/README.md#managed-paths-for-coding-agents). A contributor can use the [source setup](getting-started.md#build-from-source).

In the examples below, use the installed CLI invocation from that walkthrough if the `stickloom` command is missing. Start with `stickloom doctor` to check 2D readiness. See [release capabilities](capabilities.json) for the optional features and their requirements. Use `--raster compatibility` when matching earlier compatibility raster output.

| Mode | Starter | Validate |
| --- | --- | --- |
| 2D | `stickloom example lantern-current project.json` | `stickloom validate project.json` |
| Blender | `stickloom example cam-and-follower mechanism.json` | `stickloom 3d validate mechanism.json` |
| Ordered 2D/3D | [Authoring guide](AUTHORING.md#ordered-montage) | `stickloom mix montage.json empty-output --validate` |

Preview with `stickloom render project.json preview --resolution 360p` or `stickloom 3d --output preview3d --profile preview run mechanism.json`. Inspect actual shots, correct defects and verify full decode. In a silent project the required editable line can still appear in the VTT sidecar. Use the stream receipt to verify whether audio exists. [Authoring and repair](AUTHORING.md)

## Copyable requests

- **First film.** Use StickLoom at [link or folder] to explain how a seed opens in 15 seconds. Deliver the project and MP4.
- **Narration.** Use StickLoom at [link or folder] to explain photosynthesis. Deliver narrated MP4, captions and source.
- **Blender.** Use StickLoom at [link or folder] to animate a cam and follower. Make its contact point readable.
- **Illustrated story.** Use StickLoom at [link or folder] to make a dialogue-free short about a paper bird.
- **Revision.** Use StickLoom to clarify the action in scene three. Preserve the other scenes and reuse the trusted cache if eligible.
- **Batch.** Make separate StickLoom films from these briefs. Validate each and return each MP4, editable project and receipt.

[Skill installation and compatibility](AGENT_COMPATIBILITY.md) · [Security](../SECURITY.md)
