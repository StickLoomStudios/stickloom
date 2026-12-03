# StickLoom Studio RC6 for Windows

Open **StickLoom-Setup-x64.exe**, select the installation folder and choose any optional components. The setup includes the local Python and FFmpeg runtimes and all required libraries. The Windows wizard opens Studio at the end when **Open StickLoom Studio** is selected. Windows 11 x64 is the target. Windows 10 reached its general end of support on October 14, 2025. The RC5 X270 field report records working 2D and repaired narration on Windows 10, and RC6 requires its own qualification there.

## Components and maintenance

- Local Puck speech uses a 183 MiB download. Setup verifies both files and generates a real local audio sample before enabling Puck. If synthesis fails, silent 2D projects remain available. Use **Settings**, **Install or repair components** to retry. Reopen Studio after an optional component changes.
- Blender 4.5.17 LTS is a separate 380 MiB download. It is optional for SVG projects. Previously verified downloads under the installation's `Data/downloads` directory are reused. Interrupted downloads keep their partial data. Optional assets are fetched over HTTPS and checked against the bundled hashes.
- To repair the app-local runtime, close Studio from **Settings** and re-open the same setup executable with the same installation folder. To remove the application, use the Windows installed-apps page. Projects, exports, preferences, browser profile and component download data stay in the installation's `Data` folder.
- To use the portable archive, extract it into a dedicated folder and open **StickLoom Studio.exe**. It keeps its own `Data` folder and its own Chrome or Edge profile. The portable archive leaves Windows shortcuts and registration alone.
- RC6 uses a separate location and starts on an available loopback port. To continue an RC5 project, open its editable JSON in RC6. Existing RC5 project libraries stay with their installations.

## Runtime and release checks

The Windows package uses the documented Visual Studio x64 Microsoft.VC145.CRT redistributable files app-locally. Microsoft services centrally installed copies through the system redistributable. StickLoom must refresh and redistribute its own app-local set when an applicable update is released. Setup requires no elevation and makes no system-wide runtime changes.

The founder review setup is unsigned. Public release signing, a clean Windows VM run and a physical X270 retest are separate release checks. [Microsoft Visual Studio redistribution](https://learn.microsoft.com/en-us/visualstudio/releases/2026/redistribution) · [Windows 10 lifecycle](https://learn.microsoft.com/en-us/lifecycle/products/windows-10-home-and-pro)
