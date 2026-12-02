# Save Me a Seat

Use the exact qualified StickLoom 0.1.0rc3 package and 3D extras. Set STICKLOOM_FFMPEG, STICKLOOM_FFPROBE and STICKLOOM_BLENDER to the verified local tools, or have them discoverable on PATH. No voice model is needed. Use the same managed FFmpeg and Blender releases as the Windows qualification.

From the repository root, using the Python that has StickLoom installed:

```text
python -B -m showcase.magic.projects seat-project
python -B -m showcase.magic.sound seat-stems
python -m stickloom.cli mix seat-project/landscape-preview.json preview --cache seat-cache
python -m stickloom.cli mix seat-project/landscape-master.json picture-landscape --cache seat-cache
python -m stickloom.cli mix seat-project/portrait-master.json picture-portrait --cache seat-cache
ffmpeg -i picture-landscape/film.mp4 -i seat-stems/mix.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -movflags +faststart save-me-a-seat.mp4
ffmpeg -i picture-portrait/film.mp4 -i seat-stems/mix.wav -map 0:v:0 -map 1:a:0 -c:v copy -c:a aac -b:a 256k -movflags +faststart save-me-a-seat-portrait.mp4
python -B -m showcase.magic.verify_media save-me-a-seat.mp4 1440 1920 1080
python -B -m showcase.magic.verify_media save-me-a-seat-portrait.mp4 1440 1080 1920
python -B -m showcase.magic.cuts save-me-a-seat-portrait.mp4 social
python -B -m showcase.magic.loop little-dance.json
python -m stickloom.cli render little-dance.json loop --orientation vertical --resolution 720p
```

Use fresh output directories and preserve copied JSON siblings. The original production renders silent picture. Keep the separate sound-texture caption file with its mixed edition.

For a draft use the `landscape-preview` or `portrait-preview` montage. Generate selected 2D styleframes with `python -B -m showcase.magic.styleframes seat-project styleframes horizontal`. Blender stills can use a locally compiled master layout and the frames reported in the campaign styleframe receipt.

The original score uses NumPy from the locked 3D extras. Pillow is used for labelled review stills. Captured Studio scenes and the making-of use local Chrome, Puppeteer and FFmpeg. Preserve their capture and source evidence when copying the making-of material.
