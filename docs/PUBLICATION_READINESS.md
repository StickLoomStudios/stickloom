# Publication readiness

The final RC4 Windows archive verification, checksums and current platform scope are documented in [RC4 release evidence](RC4_RELEASE.md). The exact archive reached its verified first film in 173.613 seconds from local ZIP acquisition, including pinned provider downloads.

The earlier RC4 lifecycle archive passed clean guided setup, optional Blender and Puck dependency setup, native Studio preview, a 399-frame native SVG export, repair and uninstall. That earlier package reached its first film in 148.625 seconds. Its tested runtime files matched those of the final RC4 archive. All 30 Python tests and all 21 original Windows browser checks passed. A 66-run experiment measured RC3 and Oxide dev5 on AC. [Qualification history](RELEASE_QUALIFICATION.md) · [Oxide measurements](PERFORMANCE_OXIDE.md) · [Native build](../native/README.md)

## Earlier RC3 verification

| Gate | Evidence |
| --- | --- |
| Guided install | A fresh per-user Windows install took 186 s from loopback ZIP transfer through verified dependency downloads and first film. Optional Blender and Kokoro setup, refusal, repair and uninstall were tested. Uninstall preserved the original film. |
| Windows runtime | The installed wheel and source distribution passed 29 regressions, four example projects, dependency checks and optional narration. The local Studio passed 21 browser checks. A resumed Blender job matched all 90 decoded frames of its control. |
| Media | Five original projects produced ten narrated editions in landscape and portrait. A separate installed 120-second project decoded all 3,600 frames. |
| Performance | The 399-frame benchmark uses three order-alternated runs per installed version. The independent picture-cache tests verified a single-scene artwork edit, corruption recovery and a timing edit without picture, speech or caption differences relative to the corresponding fresh output. |
| Public documentation | The README, guided and manual install routes, schemas, gallery, authoring and contribution instructions are packaged. The public-only fresh agent authored, rendered and repaired a project. |
| Security and licensing | Dependency and artifact checks accompany the final delivery. The software and examples include the Apache-2.0 terms. The Blender adapter uses GPL-3.0-or-later. |

Publication and external invitations require founder approval. A fresh automated authoring trial and same-machine qualification do not establish independent human feedback. The [tester guide](EXTERNAL_TESTER.md) and [feedback form](TESTER_FEEDBACK.md) are ready. macOS and Linux Blender rendering are outside Windows early access. Read [test scope](TEST_RESULTS.md), [performance evidence](PERFORMANCE.md), [security](SECURITY_AUDIT.md) and [known limitations](KNOWN_ISSUES.md).
