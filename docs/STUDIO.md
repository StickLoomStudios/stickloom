# Studio

**Home** opens with the Lantern artwork, the example gallery and **Continue Creating** whenever you have recent projects. **My Projects** holds your editable project library and render history. Use **Create with AI**, **New blank project**, or the import panel to get started. Drop one JSON file anywhere in Studio, select **browse files**, or choose **Paste JSON** and paste raw JSON or a Markdown code block. After copying an AI prompt, use the import panel beside it to bring the result back. Rejected imports leave the current project open and can provide a repair prompt. [Versioned authoring contract](AUTHORING_CONTRACT.md)

Importing an updated JSON into a saved project adds a version. Choose **Import as a separate project** when bringing in an unrelated file. **Restore previous version** creates another version from the earlier source. **Save project JSON** makes a portable editable copy. Rename and Duplicate are also available on each card. **Remove** hides the card from Your Projects. Studio retains the project’s saved versions, original files, render history and exported videos. The Library has no permanent-delete action.

**Render history** keeps separate completed jobs. Play, export or copy the local path to an available video. **Open project** loads the exact editable source used for that render, including when the MP4 is missing. Choose **Save to Your Projects** to start a fresh editable project from that snapshot.

**Examples** contains the full bundled collection. You can hide examples individually or together. **Settings** can restore them and choose whether the gallery expands on Home. **Duplicate** creates your own editable copy. Keeping or hiding these cards leaves the bundled files intact.

The library and example preferences live in `project-library.sqlite3` inside the selected Studio workspace. Render jobs and their files stay in its `jobs` folder. Studio indexes only its own saved projects and jobs. Preserve this workspace folder to retain the library across restarts. Use the CLI for ordered mixed projects.

Arrow keys move between focused storyboard scenes. Home and End select the first and last scenes. The preview slider also supports the keyboard. Render progress reports the current phase when available. Rendered MP4 and WebVTT captions can be exported separately.
