# Made with StickLoom

The five original films ship as editable JSON and verified MP4 in the showcase download. Each production includes its transcript, caption track, poster, contact sheet, animated preview, authoring prompt, asset notes and render receipt. Browse the films locally from the showcase archive.

| Film | What to look for |
| --- | --- |
| The Last Ferry | An illustrated night crossing, a letter wrapped in red string, and sunrise in a new harbor |
| Why the Moon changes shape | One consistent direction of sunlight, orbital positions and a synchronized view from Earth |
| Inside a planetary gearbox | Exploded assembly, a fixed ring gear and an annotated cutaway |
| A transfer loop in motion | Two sectional tanks, an opening valve and animated direction markers |
| Meet StickLoom | Real illustration, explainer and mechanical shots joined with original StickLoom titles |

[The Last Ferry preview](media/the-last-ferry.webp) · [Moon phases preview](media/moon-phases.webp) · [Gearbox preview](media/planetary-gearbox.webp) · [Transfer loop preview](media/transfer-loop.webp) · [Meet StickLoom preview](media/meet-stickloom.webp)

Open the first four editable projects directly from Studio's gallery. Render the fifth as an ordered montage using the included CLI workflow.

The Moon film depicts selected phases. Distances and sizes are schematic. Its overhead arrangement corresponds to the northern-view inset convention. [NASA's Moon phase reference](https://science.nasa.gov/moon/moon-phases/)

Rebuild the editable sources with `python showcase/make_projects.py new-projects`. Run `python showcase/render.py new-projects new-media --draft` for short 360p visual reviews. For 720p narrated delivery supply `--models <folder>` and run one or both aspects with `--aspect landscape` and `--aspect portrait` in separate output folders. Set FFmpeg, FFprobe and Blender paths before either run. The media helper uses FFmpeg's libwebp and libwebp_anim encoders for posters and short loops. The [authoring guide](AUTHORING.md) covers the formats.
