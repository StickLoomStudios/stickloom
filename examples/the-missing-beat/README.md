# Give the cup a bounce

**The Missing Beat** is a six-scene, 24-second SVG animation with separately authored landscape and portrait artwork. This exercise changes one character’s movement in the landscape version. It uses the public RC6 Studio and the original project.

1. Save [the editable film](the-missing-beat.json) locally. In Studio, choose **Import Project** and browse to the JSON. You can also paste its contents into **Paste JSON**.
2. Select the **Stationery, live** scene and set the orientation to **Landscape**. Choose **720p**, click **Render video**, then click **Play saved video**. Export the original MP4 if you want a separate copy.
3. Expand **Project JSON** below the storyboard. In the fifth entry in `scenes`, find `artwork.horizontal.animations`. Add the [bounce motion track](cup-bounce-track.json) as a new item in that array. Keep the existing `h5-cup` rotation track. To skip editing by hand, paste [the revised full project](the-missing-beat-bounce.json).
4. Choose **Apply changes** if you edited inline, then **Validate**. In the same resolution and orientation, render again and play the finished film. The two bounces are visible around 16–18 seconds. Save the editable revision if you want a separate file.

The track moves SVG group `h5-cup` up 145 units on the first bounce and up 90 on the second. Negative `translate_y` values move the cup up in an SVG. The keyframes use normalized scene time, where `0` and `1` are the beginning and end of the scene. The scene duration and other tracks are unchanged. The portrait version keeps its original motion.

[Compare the two renders](../../docs/assets/showcase/cup-revision.mp4) · [Studio guide](../../docs/STUDIO.md) · [Authoring contract](../../docs/AUTHORING_CONTRACT.md)

## License and attribution

**The Missing Beat**, its editable SVG artwork and project JSON, and the two-bounce derivative in this folder are made available under the [Apache License, Version 2.0](../../LICENSES/Apache-2.0.txt). Copyright 2026 StickLoom contributors. The derivative adds the horizontal translation track described above. The sample carries original artwork, and it references no external media or fonts. It has no audio assets. StickLoom identity and trademarks remain subject to the license’s trademark terms. [Repository licensing](../../LICENSE) · [Asset licenses](../../docs/ASSET_LICENSES.md)
