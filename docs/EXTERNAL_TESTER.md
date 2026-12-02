# Early-access tester guide

Use a clean x64 Windows environment and the provided `stickloom-0.1.0rc4-windows-x64.zip`. Record Windows build, processor, RAM, GPU and whether Python, FFmpeg and Blender were already present. Start the clock before copying or downloading the package. Verify the ZIP digest supplied with your invitation.

1. Extract the bundle and open `Start-StickLoom.cmd`. Read the component list and approve the offered setup when ready. Record the package transfer and install times separately.
2. Open Studio. Search the examples for a mechanical animation, then open the illustrated film and use the storyboard keys. Render at 360p and export the MP4 and captions. Record the time to your first playable movie.
3. Choose whether to install Blender and Kokoro. Try their gallery workflows if you install them. A short Blender render is sufficient.
4. Start a longer render, cancel it and resume. Import a small deliberately invalid JSON file and see whether the error helps you fix it.
5. Use the [feedback form](TESTER_FEEDBACK.md). Include exact errors and relevant receipts. Share only public example files and scrub private names from logs.

Use [repair or uninstall](../install/README.md) after testing if you want to remove the managed runtime. The Projects folder is retained.
