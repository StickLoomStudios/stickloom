# Made with StickLoom

## GitHub showcase

| Film | Watch | Editable project |
| --- | --- | --- |
| The Missing Beat | [Film](assets/showcase/missing-beat.mp4) | [Original, revised JSON and cup-bounce tutorial](../examples/the-missing-beat/README.md) · Apache-2.0 |
| Please Do Not Fold | [Film](assets/showcase/please-do-not-fold.mp4) | Private source |
| Operation Toast | [Film](assets/showcase/operation-toast.mp4) | Private source |
| Version Me | [Film](assets/showcase/version-me.mp4) | Private source |
| The Smallest Lighthouse | [Film](assets/showcase/smallest-lighthouse.mp4) | Private source |

[Launch showreel](assets/showcase/showreel-web.mp4) combines rendered clips with an original edit score and includes a short shot from the bundled [Planetary gearbox](../src/stickloom/examples/planetary-gearbox.json). See [asset licenses](ASSET_LICENSES.md) for the scope of the edit and example sources.

## Bundled examples and showcase archive

The earlier showcase archive includes five productions with editable projects and verified MP4s. It also includes transcripts, captions, posters, contact sheets, preview loops, authoring prompts, asset notes and render receipts. The GitHub films above have the source availability listed separately.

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
