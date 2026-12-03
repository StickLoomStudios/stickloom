"""Per-user Windows distribution and optional offline rendering components."""
from contextlib import contextmanager
import argparse
import ctypes
from ctypes import wintypes
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep
from uuid import UUID
from zipfile import ZipFile

from . import native_studio, voice
from .media import ffmpeg_capabilities, run, sha256

OWNER = ".stickloom-rc6"
SIGNATURE = "StickLoom Studio Windows RC6"
USER_DOWNLOADS = "Data/config/use-windows-downloads"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
DRIVE_FIXED = 3


def ordinary(path):
    for item in (path, *path.parents):
        try:
            if item.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ValueError(f"Choose a regular installation folder. Linked location: {item}")
        except FileNotFoundError:
            continue


def managed(root, name):
    path = root / name
    ordinary(path)
    return path


def extended_file_path(path):
    """Use Win32 extended paths for payload files without requiring a system setting."""
    value = str(path)
    if os.name != "nt" or value.startswith("\\\\?\\"):
        return path
    if value.startswith("\\\\"):
        return Path("\\\\?\\UNC\\" + value[2:])
    return Path("\\\\?\\" + value)


def windows_downloads():
    identifier = (ctypes.c_byte * 16).from_buffer_copy(UUID("374de290-123f-4565-9164-39c4925e467b").bytes_le)
    lookup = ctypes.windll.shell32.SHGetKnownFolderPath
    lookup.argtypes = (ctypes.c_void_p, wintypes.DWORD, wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p))
    release = ctypes.windll.ole32.CoTaskMemFree
    release.argtypes = (ctypes.c_void_p,)
    release.restype = None
    address = ctypes.c_void_p()
    try:
        if lookup(ctypes.byref(identifier), 0, None, ctypes.byref(address)) != 0 or not address:
            raise OSError("Windows Downloads folder is unavailable.")
        return Path(ctypes.wstring_at(address))
    finally:
        release(address)


def downloads_folder(root, data):
    if managed(root, USER_DOWNLOADS).is_file():
        try:
            folder = windows_downloads()
            # A mapped network drive or a reparse point must not receive automatic exports.
            drive_type = ctypes.windll.kernel32.GetDriveTypeW
            drive_type.argtypes = (wintypes.LPCWSTR,)
            drive_type.restype = wintypes.UINT
            if folder.is_absolute() and drive_type(folder.anchor) == DRIVE_FIXED:
                ordinary(folder)
                if folder.is_dir():
                    return folder
        except (OSError, ValueError):
            pass
    fallback = managed(data, "Downloads")
    fallback.mkdir(exist_ok=True)
    return fallback


def own(root, create=False):
    marker = managed(root, OWNER)
    if create and not marker.exists():
        if root == Path(root.anchor) or (root.exists() and any(root.iterdir())):
            raise ValueError("Choose an empty folder dedicated to StickLoom RC6.")
        root.mkdir(parents=True, exist_ok=True)
        with marker.open("x", encoding="ascii") as stream:
            stream.write(SIGNATURE)
    if not marker.is_file() or marker.read_text(encoding="ascii") != SIGNATURE:
        raise ValueError("This folder does not belong to StickLoom RC6.")


@contextmanager
def exclusive(path):
    import msvcrt

    path.parent.mkdir(parents=True, exist_ok=True)
    ordinary(path)
    with path.open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as error:
            raise ValueError("Close this StickLoom RC6 window and any active renders before trying again.") from error
        yield


def publish_directory(stage, target):
    previous = stage.with_name(stage.name + "-previous")
    if target.exists():
        target.rename(previous)
    try:
        stage.rename(target)
    except OSError:
        if previous.exists():
            previous.rename(target)
        raise
    if previous.exists():
        shutil.rmtree(previous)


def configure(root):
    app, data = managed(root, "app"), managed(root, "Data")
    for name in ("temp", "config", "cache", "projects", "browser", "logs"):
        managed(data, name).mkdir(parents=True, exist_ok=True)
    for key in tuple(os.environ):
        if key.startswith(("STICKLOOM_", "BLENDER_USER_", "FONTCONFIG_", "PHONEMIZER_")):
            del os.environ[key]
    os.environ.update({
        "STICKLOOM_FFMPEG": str(app / "runtime/media/bin/ffmpeg.exe"),
        "STICKLOOM_FFPROBE": str(app / "runtime/media/bin/ffprobe.exe"),
        "STICKLOOM_STUDIO_NATIVE": str(app / "runtime/native/stickloom-studio.exe"),
        "STICKLOOM_RASTER_NATIVE": str(app / "runtime/native/stickloom-svg-probe.exe"),
        "STICKLOOM_WINDOWS_ROOT": str(root),
        "STICKLOOM_WINDOWS_EXPORTS": str(downloads_folder(root, data)),
        "TEMP": str(data / "temp"),
        "TMP": str(data / "temp"),
        "BLENDER_USER_CONFIG": str(data / "config/blender"),
        "BLENDER_USER_SCRIPTS": str(data / "config/blender-scripts"),
        "BLENDER_USER_DATAFILES": str(data / "config/blender-data"),
        "BLENDER_USER_EXTENSIONS": str(data / "config/blender-extensions"),
    })
    blender = managed(data, "extras/blender/blender.exe")
    if blender.is_file():
        os.environ["STICKLOOM_BLENDER"] = str(blender)
    return app, data


def model_receipt(data):
    return managed(data, "extras/narration-ready.json")


def model_stats(data):
    return [[path.stat().st_size, path.stat().st_mtime_ns]
            for name in voice.MODEL_FILES if (path := managed(data, f"extras/kokoro/{name}")).is_file()]


def narration_ready(app, data):
    try:
        record = json.loads(model_receipt(data).read_bytes())
        return (record["build"] == (app / "SOURCE_COMMIT").read_text().strip()
                and record["sample_rate"] == voice.RATE and record["sample_frames"] > 0
                and len(record["files"]) == len(voice.MODEL_FILES) and record["files"] == model_stats(data))
    except (OSError, ValueError, KeyError):
        return False


def check_speech(app, data):
    receipt = model_receipt(data)
    receipt.unlink(missing_ok=True)
    models, versions = voice.check_model(managed(data, "extras/kokoro"))
    audio = voice.pcm_for_line(voice.synthesizer(models), "The lamp is lit. We can begin.")
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
    kernel.GetModuleHandleW.restype = wintypes.HMODULE
    kernel.GetModuleFileNameW.argtypes = (wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD)
    dlls = {}
    for name in ("msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll"):
        handle = kernel.GetModuleHandleW(name)
        buffer = ctypes.create_unicode_buffer(32768)
        if not handle or not kernel.GetModuleFileNameW(handle, buffer, len(buffer)):
            raise ValueError(f"Windows did not load the required narration runtime {name}.")
        path = Path(buffer.value).resolve()
        if path.parent != Path(sys.executable).resolve().parent:
            raise ValueError(f"Repair StickLoom to restore the app-local copy of {name}.")
        dlls[name] = str(path)
    result = {"build": (app / "SOURCE_COMMIT").read_text().strip(), "versions": versions, "files": model_stats(data),
              "sample_frames": len(audio) // 2, "sample_rate": voice.RATE, "runtime_dlls": dlls}
    temporary = receipt.with_suffix(".pending")
    temporary.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    temporary.replace(receipt)
    return result


def fetch_asset(asset, data, report):
    cache = managed(data, "cache/downloads")
    cache.mkdir(parents=True, exist_ok=True)
    final = managed(cache, asset["file"])
    retained = managed(data, f"downloads/{asset['file']}")
    for verified in (final, retained):
        if verified.is_file() and verified.stat().st_size == asset["bytes"] and sha256(verified) == asset["sha256"]:
            report(f"Verified cached {asset['label']}.")
            return verified
    partial = managed(cache, f"{final.name}.{asset['sha256']}.part")
    previous_partial = managed(retained.parent, partial.name)
    if not partial.exists() and previous_partial.is_file():
        shutil.copyfile(previous_partial, partial)
    curl = str(Path(os.environ["SystemRoot"]) / "System32/curl.exe")
    cmd = [curl, "-q", "--proto", "=https", "--proto-redir", "=https", "--fail", "--location", "--silent",
           "--show-error", "--connect-timeout", "15", "--speed-limit", "1024", "--speed-time", "45",
           "--max-time", "180", "--output", str(partial)]
    for attempt in range(1, 5):
        size = partial.stat().st_size if partial.exists() else 0
        if size >= asset["bytes"]:
            break
        resume = ["--continue-at", "-"] if size else []
        with subprocess.Popen(cmd + resume + [asset["url"]], creationflags=CREATE_NO_WINDOW) as transfer:
            previous = None
            while transfer.poll() is None:
                size = partial.stat().st_size if partial.exists() else 0
                percent = min(100, size * 100 // asset["bytes"])
                if percent != previous:
                    report(f"{asset['label']} · {percent}% · attempt {attempt}/4")
                    previous = percent
                sleep(.25)
            if transfer.returncode == 33 and resume:
                partial.unlink(missing_ok=True)
            if transfer.returncode == 0:
                break
    if not partial.is_file() or partial.stat().st_size < asset["bytes"]:
        raise ValueError(f"Download interrupted for {asset['label']}. Retry to resume from the saved data.")
    if partial.stat().st_size != asset["bytes"] or sha256(partial) != asset["sha256"]:
        partial.unlink()
        raise ValueError(f"Checksum verification failed for {asset['label']}. Retry to get a fresh copy.")
    partial.replace(final)
    return final


def extract_runtime_archive(archive, stage, required, label):
    with ZipFile(archive) as bundle:
        expanded = sum(info.file_size for info in bundle.infolist())
        if shutil.disk_usage(stage).free < expanded:
            raise ValueError(f"Free disk space to extract {label}.")
        for info in bundle.infolist():
            target = (stage / info.filename).resolve()
            if not target.is_relative_to(stage.resolve()) or stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError(f"The {label} archive has an unexpected entry.")
        bundle.extractall(stage)
    folders = list(stage.iterdir())
    if len(folders) != 1 or any(not (folders[0] / file).is_file() for file in required):
        raise ValueError(f"The {label} archive has an unexpected layout.")
    return folders[0]


def install_blender(asset, data, report):
    archive = fetch_asset(asset, data, report)
    report("Extracting the verified Blender archive.")
    with TemporaryDirectory(dir=managed(data, "extras"), prefix="blender-") as temporary:
        prepared = extract_runtime_archive(archive, Path(temporary), ("blender.exe",), "Blender")
        publish_directory(prepared, managed(data, "extras/blender"))


def ensure_media(app, data, report):
    runtime = managed(app, "runtime")
    media = managed(runtime, "media")
    ffmpeg, ffprobe = "bin/ffmpeg.exe", "bin/ffprobe.exe"
    if (media / ffmpeg).is_file() and (media / ffprobe).is_file():
        return
    asset = json.loads((app / "dependencies.json").read_bytes())["ffmpeg"]
    if shutil.disk_usage(data).free < asset["bytes"]:
        raise ValueError("Free disk space to download the required video tools.")
    report("Preparing the required video tools.")
    archive = fetch_asset(asset, data, report)
    report("Extracting and checking the verified video tools.")
    with TemporaryDirectory(dir=extended_file_path(runtime), prefix=".media-") as temporary:
        prepared = extract_runtime_archive(archive, Path(temporary), (ffmpeg, ffprobe), "FFmpeg")
        verify_media(prepared / ffmpeg)
        publish_directory(prepared, extended_file_path(media))


def verify_media(ffmpeg):
    executable = ffmpeg
    try:
        caps = ffmpeg_capabilities(executable)
        executable = ffmpeg.with_name("ffprobe.exe")
        run([executable, "-version"])
    except OSError as error:
        if getattr(error, "winerror", None) in (577, 1260, 4551):
            raise ValueError(
                f"Windows blocked {executable.name} (Windows error {error.winerror}). "
                "Keep Windows protections enabled and share the warning and file name with support."
            ) from error
        raise
    if not all(caps[key] for key in ("librsvg", "libx264", "aac")):
        raise ValueError("The video tools could not pass the media check.")


def install_extras(app, data, narration, blender, report):
    pins = json.loads((app / "dependencies.json").read_bytes())
    failures = []
    if narration:
        try:
            folder = managed(data, "extras/kokoro")
            folder.mkdir(parents=True, exist_ok=True)
            for asset in (pins["model"], pins["voices"]):
                destination = managed(folder, asset["file"])
                if destination.is_file() and sha256(destination) == asset["sha256"]:
                    continue
                if shutil.disk_usage(data).free < 1024**3:
                    raise ValueError("Free some disk space before adding local narration.")
                source = fetch_asset(asset, data, report)
                pending = managed(folder, destination.name + ".pending")
                shutil.copyfile(source, pending)
                pending.replace(destination)
            report("Generating a local speech sample to check narration.")
            result = check_speech(app, data)
            report(f"Narration ready · {result['sample_frames']} samples generated and verified.")
        except Exception as error:
            model_receipt(data).unlink(missing_ok=True)
            failures.append(f"Narration needs repair. {error}")
    if blender:
        try:
            if shutil.disk_usage(data).free < 3 * 1024**3:
                raise ValueError("Free some disk space before adding Blender.")
            managed(data, "extras").mkdir(exist_ok=True)
            install_blender(pins["blender"], data, report)
            report("Blender is ready.")
        except (OSError, ValueError) as error:
            failures.append(f"Blender needs repair. {error}")
    return failures


def verify_payload(source):
    for line in (source / "SHA256SUMS").read_text(encoding="ascii").splitlines():
        digest, name = line.split("  ", 1)
        file = source / name
        if not file.resolve().is_relative_to(source) or sha256(file) != digest:
            raise ValueError(f"Installer payload check failed for {name}.")


def install(source, root, narration, blender, user_downloads=False):
    own(root, create=True)
    upcoming = managed(root, "app")
    data = managed(root, "Data")
    data.mkdir(exist_ok=True)
    with exclusive(data / "studio.lock"), exclusive(data / "components.lock"):
        print("Verifying the application files and the Python runtime.", flush=True)
        verify_payload(source)
        if shutil.disk_usage(root).free < sum(p.stat().st_size for p in source.rglob("*") if p.is_file()):
            raise ValueError("Free disk space to install or repair StickLoom.")
        with TemporaryDirectory(dir=extended_file_path(root), prefix=".setup-") as staging:
            staged = Path(staging) / "app"
            shutil.copytree(source, staged)
            ensure_media(staged, data, lambda text: print(text, flush=True))
            stage_executable = root / staged.parent.name / "app/runtime/media/bin/ffmpeg.exe"
            verify_media(stage_executable)
            publish_directory(staged, extended_file_path(upcoming))
        marker = managed(root, USER_DOWNLOADS)
        if user_downloads:
            marker.parent.mkdir(exist_ok=True)
            marker.touch()
        else:
            marker.unlink(missing_ok=True)
        # Test speech with the final executable so app-local DLL paths can be checked.
        requested = narration or len(model_stats(data)) == len(voice.MODEL_FILES)
        command = [str(upcoming / "runtime/python/python.exe"), "-I", "-B", "-m", "stickloom.windows_app",
                   "extras", str(root)]
        if requested:
            command.append("--narration")
        if blender:
            command.append("--blender")
        return subprocess.run(command, creationflags=CREATE_NO_WINDOW).returncode


def open_browser(origin, data):
    import winreg

    browsers = [("Chrome", "Google/Chrome/Application/chrome.exe"), ("Edge", "Microsoft/Edge/Application/msedge.exe")]
    for name, relative in browsers:
        binary = next((candidate for key in ("ProgramFiles", "ProgramFiles(x86)")
                       if (candidate := Path(os.environ.get(key) or "C:/Program Files") / relative).is_file()), None)
        if binary is None:
            continue
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                vendor = "Google" if name == "Chrome" else "Microsoft"
                with winreg.OpenKey(hive, rf"SOFTWARE\Policies\{vendor}\{name}") as policy:
                    for key in ("UserDataDir", "DownloadDirectory"):
                        try:
                            winreg.QueryValueEx(policy, key)
                        except FileNotFoundError:
                            continue
                        raise ValueError(f"A {name} policy overrides the separate StickLoom profile.")
            except FileNotFoundError:
                pass
        profile = managed(data, f"browser/{name}")
        defaults = managed(profile, "Default")
        defaults.mkdir(parents=True, exist_ok=True)
        prefs = managed(defaults, "Preferences")
        if not prefs.exists():
            prefs.write_text(json.dumps({"download": {"default_directory": os.environ["STICKLOOM_WINDOWS_EXPORTS"],
                                                       "directory_upgrade": True}}), encoding="utf-8")
        subprocess.Popen([str(binary), f"--user-data-dir={profile}", "--no-first-run", "--no-default-browser-check",
                          "--disable-extensions", "--disable-sync", "--new-window", origin])
        return
    raise ValueError("Open the local Studio address in Chrome or Edge. No compatible browser was found.")


def component_picker(app, data):
    from queue import Empty, Queue
    from threading import Thread
    from tkinter import BooleanVar, StringVar, Tk, ttk

    window = Tk()
    window.title("StickLoom Studio components")
    window.iconbitmap(default=str(app / "stickloom.ico"))
    content = ttk.Frame(window, padding=20)
    content.pack(fill="both", expand=True)
    narration, blender = BooleanVar(value=not narration_ready(app, data)), BooleanVar(value=False)
    message = StringVar(value="Choose components to install or repair.")
    ttk.Checkbutton(content, text="Local Puck narration (183 MiB)", variable=narration).pack(anchor="w")
    ttk.Checkbutton(content, text="Blender 4.5 LTS (380 MiB)", variable=blender).pack(anchor="w")
    ttk.Label(content, wraplength=460, textvariable=message).pack(anchor="w", pady=12)
    updates = Queue()

    def poll():
        try:
            while True:
                update, done = updates.get_nowait()
                message.set(update)
                if done:
                    button.state(["!disabled"])
                    window.protocol("WM_DELETE_WINDOW", window.destroy)
                    return
        except Empty:
            window.after(150, poll)

    def start():
        selected = narration.get(), blender.get()
        if not any(selected):
            message.set("Choose at least one component.")
            return
        button.state(["disabled"])
        window.protocol("WM_DELETE_WINDOW", lambda: None)

        def install_requested():
            try:
                with exclusive(data / "components.lock"):
                    failures = install_extras(app, data, *selected, lambda text: updates.put((text, False)))
                updates.put(("\n".join(failures) if failures else "Ready. Reopen Studio to use the components.", True))
            except (OSError, ValueError) as error:
                updates.put((str(error), True))

        Thread(target=install_requested, daemon=True).start()
        poll()

    button = ttk.Button(content, text="Install or repair", command=start)
    button.pack(anchor="e")
    window.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("install", "studio", "components", "extras", "verify-speech", "check-remove"))
    parser.add_argument("root", type=lambda value: Path(os.path.abspath(value)))
    parser.add_argument("--source", type=lambda value: Path(value).resolve())
    parser.add_argument("--narration", action="store_true")
    parser.add_argument("--blender", action="store_true")
    parser.add_argument("--user-downloads", action="store_true")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    gui = sys.stdout is None
    try:
        if args.action == "install":
            return install(args.source, args.root, args.narration, args.blender, args.user_downloads)
        own(args.root)
        app, data = configure(args.root)
        if args.action == "components":
            component_picker(app, data)
        elif args.action == "check-remove":
            with exclusive(data / "studio.lock"), exclusive(data / "components.lock"):
                return 0
        elif args.action == "extras":
            failures = install_extras(app, data, args.narration, args.blender, lambda text: print(text, flush=True))
            for failure in failures:
                print(failure, flush=True)
            return 10 if failures else 0
        elif args.action == "verify-speech":
            print(json.dumps(check_speech(app, data), indent=2))
        else:
            with exclusive(data / "studio.lock"):
                if gui:
                    sys.stdout = sys.stderr = (data / "logs/studio.log").open("w", encoding="utf-8", buffering=1)
                ensure_media(app, data, lambda text: print(text, file=sys.stderr, flush=True))
                browser = None if args.no_browser else lambda origin: open_browser(origin, data)
                models = data / "extras/kokoro" if narration_ready(app, data) else None
                stop = managed(data, "config/studio-stop")
                stop.unlink(missing_ok=True)
                return native_studio.launch(None, data / "projects", 0, models, browser, stop)
    except Exception as error:
        if gui:
            ctypes.windll.user32.MessageBoxW(None, str(error), "StickLoom Studio", 0x10)
        else:
            print(f"StickLoom: {error}", file=sys.stderr, flush=True)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
