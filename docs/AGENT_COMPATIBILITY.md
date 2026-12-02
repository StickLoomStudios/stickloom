# Agent compatibility

Copy the full [StickLoom skill](../skills/stickloom/SKILL.md) directory, including references, into the client's project skill location. Vercel Skills CLI also supports a local path. The following command installed the skill from a local checkout into an isolated Codex project.

```text
npm exec --yes --package=skills@1.9.1 -- skills add PATH_TO_STICKLOOM_SOURCE --skill stickloom --agent codex --copy --yes
```

Review the skill and approve npm dependencies before using this optional command. A manual copy needs neither npm nor a service account.

| Client | Discovery | Executed coverage |
| --- | --- | --- |
| Codex | Root AGENTS.md and .agents/skills/stickloom | Four separate local trials from staged public materials |
| Claude Code | CLAUDE.md or .claude/skills/stickloom | Standards review |
| Cursor | Agent Skills in supported versions or the quick-start prompt | Standards review |
| GitHub Copilot CLI | Repository instructions and configurable skill locations | Standards review |

## RC4 public-material rerun

Four fresh Codex trials used a pre-final Windows RC4 archive from source `35308f64b8b59c61f53bc34897462fbd9cc432b7`. They authored and verified a 17-second classroom film, an original 18-second 1080p illustrated story, an eight-second Blender Geneva mechanism, and an editable two-orientation Lantern revision. Each trial validated and rendered actual media, then checked the decoded output. The revision reused 266 picture frames in each orientation and retained exact captions. Exact-pixel verification used separate lossless masters because the continuous H.264 stream changed some decoded pixels in untouched scenes. The trial prompted corrections to the version prerequisite in the skill and the documented managed PowerShell commands. The final RC4 archive later passed separate clean installation and first-film verification. The fresh public GitHub URL trial follows publication. [Final release evidence](RC4_RELEASE.md)

[Agent Skills specification](https://agentskills.io/specification) · [Codex skills](https://learn.chatgpt.com/docs/build-skills) · [Claude Code skills](https://code.claude.com/docs/en/skills) · [Cursor skills](https://cursor.com/docs/skills?trk=public_post_comment-text) · [Copilot CLI skills](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills) · [Vercel Skills CLI](https://github.com/vercel-labs/skills/blob/main/docs/commands.md)

HyperFrames and Explainroo lead with a runnable command and load detailed authoring guidance on demand. StickLoom uses this pattern through its existing local CLI and data-only schemas. MCP remains deferred while the CLI covers the tested coding-agent workflow. [HyperFrames](https://github.com/heygen-com/hyperframes) · [Explainroo](https://github.com/vincentsch/explainroo) · [MCP specification](https://modelcontextprotocol.io/specification)
