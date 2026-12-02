# Licensing audit

| Material | Evidence and disposition |
| --- | --- |
| Selected Factories renderer and generic artwork examples | Reviewed source and per-file origins recorded in a private local audit. The creator confirmed ownership and approved Apache-2.0 for the main application and examples. |
| 3D compiler | Installed source was verified against its original local compiler manifest. The creator confirmed ownership and approved GPL-3.0-or-later for the Blender integration. |
| Blender and scripted adapter | Blender Foundation publishes a GPL policy for the application and add-ons. The in-tree adapter and 3D host code use GPL-3.0-or-later. The Blender binary is independently installed. [Blender license](https://www.blender.org/about/license/) |
| FFmpeg, libx264 and librsvg | The tested build uses GPL components and shared DLLs. Users supply a maintained build. [FFmpeg legal terms](https://www.ffmpeg.org/legal.html) |
| Narration and models | See [Model licenses](MODEL_LICENSES.md). |
| Fonts, illustrations, audio and production files | See [Asset licenses](ASSET_LICENSES.md). |

The release carries both license texts, scopes and notices. Private production history remains in the original repositories. Any external distribution needs a separate decision.
