# Fresh public authoring trial

A fresh coding-agent session received an extracted source release, the public quick start and paths to an installed Windows runtime. It received no private production context. This was an automated usability test.

The agent authored a new two-scene educational animation, [Follow the float](agent-example.json), which shows a marker following water level as a tank fills and drains. The public CLI validated the project and rendered a 12-second H.264 file at 640 × 360 and 30 fps. FFmpeg decoded all 360 frames. The agent checked six rendered frames and both 6-second WebVTT cues against the transcript. [Visual evidence](media/agent-contact.png)

The trial fixed its original draft after the validator rejected SVG `letter-spacing`. It also repaired a separate test project whose animation target did not exist in the artwork, then confirmed the corrected copy passed. The trial used the RC3 wheel. See the [current installation guide](getting-started.md) for RC6 and the [authoring guide](AUTHORING.md) for the runtime SVG allowlist.

Reproduce with `stickloom validate docs/agent-example.json` and `stickloom render docs/agent-example.json agent-export --resolution 360p`. The trial supplied no speech assets.
