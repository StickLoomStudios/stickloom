# Contributing to StickLoom

Use Python 3.12. In a new virtual environment, install the hash-locked dependencies and an editable checkout.

```text
python -m pip install --require-hashes -r requirements-release.txt
python -m pip install --no-deps -e .
python -m unittest discover -s tests -v
python -m compileall -q src
```

For a visual or renderer change, preview an original public example, capture an early, middle and late frame, then record the command, native tool versions and verified frame count. Use the optional browser smoke test with a locally installed Chromium and Puppeteer. See the [authoring guide](docs/AUTHORING.md) and [example projects](examples/).

Keep original film masters, caches, model weights and confidential assets out of source changes. Approved small documentation previews and original editable project data may accompany a change with a provenance note. Code and in-tree examples follow the [license scopes](LICENSE).

Review the [roadmap](docs/ROADMAP.md) for starter work. For a bug, include the smallest public-safe reproduction, project format, OS and a redacted receipt. Report security issues using [the security guidance](SECURITY.md).

The [release contracts workflow](.github/workflows/ci.yml) runs Python 3.12 tests, documentation link checks and package builds on Windows and Ubuntu. Installation and visual playback have separate qualification checks. [Platform verification](docs/PLATFORMS.md)
