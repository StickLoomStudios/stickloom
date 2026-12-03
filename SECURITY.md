# Security

Treat downloaded JSON as untrusted input. Use locally installed, maintained Python, Blender and FFmpeg distributions. Select executable, output, model and cache paths you control. 3D local WAV access is opt-in. For a security report, contact StickLoom Studios to arrange a private channel before sharing a reproduction, credentials or project logs. [StickLoom Studios contact page](https://stickloom-studios.pages.dev/contact/)

See [Security audit](docs/SECURITY_AUDIT.md).


## Agent execution

Verify the release filename and checksum before guided setup. A coding agent inherits its host's existing permissions. Keep its work in an approved directory, review referenced assets and obtain consent before dependency downloads. The environment probe reports readiness without installing components. Studio and the Project Magic review page use local loopback.

The native Windows Studio accepts its exact loopback authority. State-changing requests require the matching Origin and JSON. It validates projects before dispatching the managed renderer, and media responses stay inside the selected job directory. Use the project and cache folders you control. See [Native Studio build and runtime](native/README.md).
