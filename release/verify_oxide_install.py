"""Qualify a clean Windows Oxide install, optional tools, portable Studio, repair and removal."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from time import perf_counter, sleep
from urllib.request import urlopen

from assemble import NATIVE_NAMES
from verify_guided import sha

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks/oxide"))
from baseline import media_info
from native_studio_smoke import interrupt_console_process
from studio_contract import post


PROFILE_KEYS = ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP")


def clean_env(output):
    env = {key: value for key, value in os.environ.items()
           if not key.upper().startswith(("STICKLOOM_", "PYTHON", "PIP_"))}
    windows = Path(os.environ["SystemRoot"])
    env["PATH"] = os.pathsep.join((str(windows / "System32"), str(windows)))
    for key in PROFILE_KEYS:
        env[key] = str(output / ("profile-" + key.lower()))
    return env


def launch_command(root, action, *args):
    shell = Path(os.environ["SystemRoot"]) / "System32/cmd.exe"
    return [shell, "/d", "/c", "Start-StickLoom.cmd", "-Action", action, "-InstallDir",
            root, "-NoBrowser", "-AcceptDownloads", *args]


def action(output, root, env, name, *args):
    start = perf_counter()
    with (output / f"{name.lower()}.log").open("xb") as logs:
        subprocess.run(launch_command(root, name, *args), cwd=output / "bundle", env=env,
                       stdin=subprocess.DEVNULL, stdout=logs, stderr=subprocess.STDOUT, timeout=1200, check=True)
    return perf_counter() - start


def studio(output, root, env):
    startup = subprocess.STARTUPINFO()
    startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startup.wShowWindow = subprocess.SW_HIDE
    log = output / "managed-studio.log"
    with log.open("xb") as logs:
        proc = subprocess.Popen(launch_command(root, "Studio", "-Port", "0"), cwd=output / "bundle",
                                env=env, stdin=subprocess.DEVNULL, stdout=logs, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NEW_CONSOLE, startupinfo=startup)
        try:
            deadline = perf_counter() + 25
            while perf_counter() < deadline and proc.poll() is None:
                match = re.search(r"^http://127\.0\.0\.1:\d+$", log.read_text(encoding="utf-8", errors="replace"), re.M)
                if match:
                    break
                sleep(.1)
            else:
                raise ValueError("The guided launcher did not open the private Studio listener.")
            origin = match[0]
            with urlopen(origin + "/health", timeout=10) as answer:
                health = json.load(answer)
            with urlopen(origin + "/api/examples", timeout=10) as answer:
                gallery = json.load(answer)["examples"]
            with urlopen(origin + "/api/capabilities", timeout=10) as answer:
                capabilities = json.load(answer)
            if (health != {"status": "ready", "framework": "laravel-rust"}
                    or len(gallery) != 9 or not capabilities["narration"]):
                raise ValueError("Packaged Studio did not expose the qualified native and optional workflows.")
            with urlopen(origin + "/api/examples/lantern-current", timeout=10) as answer:
                document = answer.read().decode("utf-8")
            preview = post(origin, "/api/preview", {"document": document, "scene": 0, "at": .5})
            if preview.code != 200 or not preview.body.startswith(b"<svg"):
                raise ValueError("Packaged Studio did not show a usable example preview.")
            return {"framework": health["framework"], "examples": len(gallery),
                    "narration_available": capabilities["narration"], "actual_preview": True}
        finally:
            if proc.poll() is None:
                interrupt_console_process(proc.pid)
                try:
                    proc.wait(timeout=15)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)


def seeded_optional(output, root, cache):
    pins = json.loads((output / "bundle/install/dependencies.json").read_bytes())
    if cache is not None:
        for label in ("blender", "model", "voices"):
            asset = pins[label]
            source = cache / asset["file"]
            if sha(source) != asset["sha256"].lower():
                raise ValueError(f"Optional archive SHA-256 mismatch for {label}.")
            shutil.copyfile(source, root / "downloads" / source.name)
    return pins


def packaged_native_render(output, root, env):
    python = root / "runtime/python/python.exe"
    tools = root / "runtime/media/bin"
    ffmpeg, ffprobe = tools / "ffmpeg.exe", tools / "ffprobe.exe"
    paths = {"STICKLOOM_FFMPEG": ffmpeg, "STICKLOOM_FFPROBE": ffprobe,
             "STICKLOOM_RASTER_NATIVE": root / "runtime/native/stickloom-svg-probe.exe"}
    configured = {**env, **{key: str(path) for key, path in paths.items()}}
    command = [python, "-I", "-B", "-m", "stickloom.cli"]
    project = output / "lantern-current.json"
    subprocess.run([*command, "example", "lantern-current", project], env=configured, check=True, timeout=30)
    export = output / "native-lantern"
    result = subprocess.run([*command, "render", project, export, "--resolution", "720p"],
                            env=configured, check=True, capture_output=True, timeout=120)
    native = json.loads(result.stdout)
    if native["raster_backend"] != "resvg" or native["native_fallback"]:
        raise ValueError("The clean managed renderer did not use the packaged native SVG engine.")
    return media_info(ffmpeg, ffprobe, export / "film.mp4", 399, (1280, 720), False)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--optional-cache", type=Path)
    args = cli.parse_args()
    output = args.output.resolve()
    subprocess.run([sys.executable, "-B", Path(__file__).with_name("verify_guided.py"),
                    args.archive.resolve(strict=True), output], check=True, timeout=1200)
    root = output / "Managed runtime"
    managed = root / "runtime/native"
    env = clean_env(output)
    expected = {name: sha(output / "bundle/windows-native" / name) for name in NATIVE_NAMES}
    actual = {name: sha(managed / name) for name in NATIVE_NAMES}
    if actual != expected:
        raise ValueError("The guided installer did not deploy the archived native executables.")
    if sha(managed / "vcruntime140.dll") != sha(root / "runtime/python/vcruntime140.dll"):
        raise ValueError("The app-local native runtime does not match the verified Python payload.")
    original, = (root / "Projects").glob("*/Export/film.mp4")
    original_hash = sha(original)

    pins = seeded_optional(output, root, args.optional_cache)
    optional_seconds = action(output, root, env, "Setup", "-WithBlender", "-WithKokoro")
    if not (root / "extras/blender/blender.exe").is_file():
        raise ValueError("The optional Blender tool was not installed.")
    for label in ("model", "voices"):
        if sha(root / "extras/kokoro" / pins[label]["file"]) != pins[label]["sha256"].lower():
            raise ValueError(f"Invalid installed Kokoro payload for {label}.")
    browser = studio(output, root, env)
    media = packaged_native_render(output, root, env)

    target = managed / NATIVE_NAMES[1]
    with target.open("ab") as stream:
        stream.write(b"repair verification")
    repair_seconds = action(output, root, env, "Repair")
    if sha(target) != expected[target.name] or sha(original) != original_hash:
        raise ValueError("Repair did not restore the runtime and preserve the produced film.")
    uninstall_seconds = action(output, root, env, "Uninstall")
    if any((root / name).exists() for name in ("runtime", "extras", "downloads")) or sha(original) != original_hash:
        raise ValueError("Uninstall did not remove only the managed runtime and preserve the produced film.")
    summary = {"native_hashes": expected, "studio": browser, "native_render": media, "optional_install_seconds": optional_seconds,
               "optional_archives_preseeded": args.optional_cache is not None,
               "repair_seconds": repair_seconds, "uninstall_seconds": uninstall_seconds,
               "preserved_project_film_sha256": original_hash, "lifecycle": "pass"}
    (output / "oxide-install.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
