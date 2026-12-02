"""Produce local Oxide review videos from verified original footage and measured graphics."""
import argparse
from array import array
import json
from math import exp, sin, tau
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import wave

from baseline import digest, save
from compare_recordings import render, text_layer


BEFORE_DIR = {"A": "recording-smoke-retry", "I": "recording-smoke-retry",
              "B": "recorded-before", "C": "recorded-before"}
DIRECT = {
    "B": ("Lantern current", "Lantern current · actual render comparison"),
    "C": ("Save Me a Seat", "Save Me a Seat · mixed cinematic production"),
    "F": ("Estuary studies", "Estuary studies · one-scene revision"),
    "G": ("Warm export", "Estuary studies · unchanged export"),
    "I": ("Studio startup", "Open Studio and select Lantern current"),
    "K": ("Illustrated storytelling", "Save Me a Seat · native illustration"),
}


def original_score(path, frames):
    rate = 48_000
    seconds = frames / 30
    notes = (45, 52, 57, 60, 55, 48, 52, 59, 43, 50, 55, 59, 41, 48, 53, 57)
    hz = [440 * 2 ** ((note - 69) / 12) for note in notes]
    samples = array("h")
    beat = .52
    for index in range(round(seconds * rate)):
        elapsed = index / rate
        slot = int(elapsed / beat)
        step = elapsed - slot * beat
        current = hz[slot % len(hz)]
        phrase = min(1.0, elapsed / .65, (seconds - elapsed) / .85)
        tap = min(1.0, step * 75) * exp(-5 * step)
        voice = .09 * sin(tau * current * step) + .026 * sin(2 * tau * current * step)
        bass = .025 * sin(tau * (current / 2) * step)
        samples.append(round(32767 * phrase * tap * (voice + bass)))
    with wave.open(str(path), "wb") as stream:
        stream.setparams((1, 2, rate, 0, "NONE", "uncompressed"))
        stream.writeframes(samples.tobytes())


class Edits:
    def __init__(self, media, comparison, graphics, font, clips, social):
        self.media = media
        self.comparison = json.loads(comparison.read_bytes())
        self.graphics = graphics
        self.font = font
        self.clips = clips
        self.social = social
        tools = media / "01-baseline/runtime/media/bin"
        self.ffmpeg, self.ffprobe = tools / "ffmpeg.exe", tools / "ffprobe.exe"

    def sources(self, key):
        before, after = self.media / "01-baseline", self.media / "02-rust"
        if key == "I":
            return before / "actual-studio-startup", after / "actual-studio-dev5"
        return (before / BEFORE_DIR.get(key, "recorded-before-retry") / f"recorded-01-{key}/capture",
                after / "recorded-dev5" / f"recorded-01-{key}/capture")

    def direct(self, key, name):
        before, after = self.sources(key)
        times = self.comparison["workloads"][key]
        conditions = (f"Primary medians · RC3 {times['before']['median_s']:.2f} s · "
                      f"hybrid {times['hybrid']['median_s']:.2f} s · Windows 11 laptop on AC")
        destination = self.clips / name
        render(SimpleNamespace(before=before, after=after, output=destination, ffmpeg=self.ffmpeg,
            ffprobe=self.ffprobe, font=self.font, title=DIRECT[key][1],
            after_label="StickLoom 0.1.0rc4.dev5 · Hybrid", conditions=conditions))
        return destination

    def encode(self, destination, inputs, filters, frames, labels=None, score=False):
        with TemporaryDirectory(prefix="stickloom-performance-edit-") as stage:
            working = Path(stage)
            if labels:
                (working / "face.ttf").write_bytes(self.font.read_bytes())
                for name, value in labels.items():
                    (working / f"{name}.txt").write_text(value, encoding="utf-8")
            audio = ["-an"]
            if score:
                music = working / "original-score.wav"
                original_score(music, frames)
                audio = ["-map", f"{inputs.count('-i')}:a:0", "-c:a", "aac", "-b:a", "128k"]
                inputs = [*inputs, "-i", music]
            subprocess.run([self.ffmpeg, "-nostdin", "-v", "error", "-n", *inputs, "-filter_complex",
                filters, "-map", "[out]", "-frames:v", str(frames), "-r", "30", "-fps_mode", "cfr",
                "-c:v", "libx264", "-crf", "18",
                "-pix_fmt", "yuv420p", *audio, "-movflags", "+faststart", destination], cwd=working,
                check=True, timeout=1800)
        metadata = json.loads(subprocess.check_output([self.ffprobe, "-v", "error", "-select_streams", "v:0", "-count_frames",
            "-show_entries", "stream=width,height,nb_read_frames,avg_frame_rate", "-of", "json",
            destination], timeout=180))
        video, = metadata["streams"]
        if video["avg_frame_rate"] != "30/1" or int(video["nb_read_frames"]) != frames:
            raise ValueError(f"Unexpected edit timing in {destination.name}.")
        subprocess.run([self.ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", destination,
                        "-f", "null", "-"], check=True, timeout=600)
        return {"sha256": digest(destination), "frames": frames, "fps": 30,
                "dimensions": [video["width"], video["height"]], "fully_decoded": True,
                "audio": "original synthesized score" if score else None}

    def highlights(self, direct, total, name):
        provenance = json.loads(direct.with_suffix(".json").read_bytes())
        end = provenance["frames"]
        intro = min(180, total // 3)
        outro = min(180, total // 3)
        second = total - intro - outro
        start = max(intro, end - second)
        if start + second > end:
            raise ValueError("The flagship source has too little footage for this highlights cut.")
        card = self.graphics / "complex-illustration.png"
        filters = (f"[0:v]trim=end_frame={intro},setpts=PTS-STARTPTS[a];"
                   f"[0:v]trim=start_frame={start}:end_frame={start + second},setpts=PTS-STARTPTS[b];"
                   f"[1:v]scale=1800:1080,pad=1920:1080:60:0:0x111a2a,format=yuv420p,"
                   f"trim=end_frame={outro},setpts=PTS-STARTPTS[c];"
                   "[a][b][c]concat=n=3:v=1:a=0,"
                   + text_layer("badge", 35, 24, 23, "0xd9eca6") + "[out]")
        proof = self.encode(self.social / name, ["-i", direct, "-loop", "1", "-framerate", "30", "-i", card],
                            filters, total, {"badge": "HIGHLIGHTS · REAL PLAYBACK WITH CUTS"}, score=True)
        proof.update(edit="highlight cuts only", playback_rate=1, from_verified_sha256=provenance["output_sha256"])
        return proof

    def vertical(self, direct):
        provenance = json.loads(direct.with_suffix(".json").read_bytes())
        length = provenance["frames"]
        filters = (
            "[0:v]split=2[l][r];"
            "[l]crop=940:528:14:266,scale=1016:570[b];"
            "[r]crop=940:528:966:266,scale=1016:570[a];"
            "[b][a]xstack=inputs=2:layout=0_0|0_725:fill=0x111a2a,"
            "pad=1080:1920:32:270:0x111a2a,"
            + ",".join((text_layer("main", 34, 72, 60, "0xf0ecdd"),
                         text_layer("before", 34, 202, 41, "0xefb38f"),
                         text_layer("after", 34, 927, 41, "0xd9eca6"),
                         text_layer("method", 34, 1650, 32, "0xb9c9cf"),
                         text_layer("hold", 34, 1708, 28, "0xb9c9cf"))) + "[out]")
        proof = self.encode(self.social / "flagship-vertical.mp4", ["-i", direct], filters, length, {
            "main": "Lantern current", "before": "RC3 · Before", "after": "RC4 dev5 · Hybrid",
            "method": "Actual recordings aligned in real time.",
            "hold": "When a source ends, its last recorded frame stays onscreen.",
        }, score=True)
        proof.update(edit="vertical real-time layout", playback_rate=1)
        return proof

    def graphic_film(self):
        graphs = ["peak-memory", "cpu-time"]
        inputs = [arg for name in graphs for arg in ("-loop", "1", "-framerate", "30", "-i", self.graphics / f"{name}.png")]
        frames = 180
        filters = ";".join(f"[{i}:v]scale=1800:1080,pad=1920:1080:60:0:0x111a2a,format=yuv420p,"
                           f"trim=end_frame={frames},setpts=PTS-STARTPTS[p{i}]" for i in range(len(graphs)))
        proof = self.encode(self.social / "cpu-and-memory.mp4", inputs, filters +
                            ";[p0][p1]concat=n=2:v=1:a=0[out]", frames * len(graphs))
        proof.update(edit="observed resource graphics")
        return proof

    def technical(self, flagship):
        _, native = self.sources("K")
        result = json.loads((native.parent / "result.json").read_bytes())["media"][0]
        movie = Path(result["path"])
        if digest(movie) != result["sha256"]:
            raise ValueError("The verified cinematic export changed.")
        inputs = [arg for title in ("technical-architecture", "technical-code")
                  for arg in ("-loop", "1", "-framerate", "30", "-i", self.graphics / f"{title}.png")]
        inputs += ["-i", flagship, "-i", movie]
        durations = (210, 210, 165, 240)
        filters = [f"[{i}:v]scale=1800:1080,pad=1920:1080:60:0:0x111a2a,format=yuv420p,"
                   f"trim=end_frame={durations[i]},setpts=PTS-STARTPTS[t{i}]" for i in range(2)]
        for index, text in ((2, "evidence"), (3, "film")):
            overlay = text_layer(text, 36, 22, 26, "0xd9eca6")
            filters.append(f"[{index}:v]trim=end_frame={durations[index]},setpts=PTS-STARTPTS,{overlay}[t{index}]")
        filters.append("[t0][t1][t2][t3]concat=n=4:v=1:a=0[out]")
        proof = self.encode(self.social / "inside-oxide.mp4", inputs, ";".join(filters), sum(durations), {
            "evidence": "VERIFIED RUN EXCERPT · REAL PLAYBACK WITH CUTS",
            "film": "SAVE ME A SEAT · ACTUAL NATIVE ILLUSTRATION OUTPUT",
        }, score=True)
        proof.update(edit="technical migration, code and verified production excerpts", playback_rate=1)
        return proof

    def loop(self):
        _, native = self.sources("B")
        result = json.loads((native.parent / "result.json").read_bytes())
        movie = Path(result["media"][0]["path"])
        if digest(movie) != result["media"][0]["sha256"]:
            raise ValueError("The verified production video changed.")
        target = self.social / "lantern-scene-loop.gif"
        filters = ("[0:v]trim=duration=3,setpts=PTS-STARTPTS,fps=12,scale=640:-1,split=2[f][r];"
                   "[r]reverse,setpts=PTS-STARTPTS[rev];[f][rev]concat=n=2:v=1:a=0,split=2[a][b];"
                   "[a]palettegen[p];[b][p]paletteuse[out]")
        subprocess.run([self.ffmpeg, "-nostdin", "-v", "error", "-n", "-i", movie,
                        "-filter_complex", filters, "-map", "[out]", "-loop", "0", target],
                       check=True, timeout=600)
        subprocess.run([self.ffmpeg, "-nostdin", "-v", "error", "-xerror", "-i", target, "-f", "null", "-"],
                       check=True, timeout=60)
        return {"sha256": digest(target), "fully_decoded": True,
                "edit": "looped scene excerpt with reverse pass", "source_sha256": digest(movie)}


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("media", "comparison", "graphics", "font", "comparisons", "social"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    args.comparisons.mkdir()
    args.social.mkdir()
    edit = Edits(args.media.resolve(), args.comparison.resolve(), args.graphics.resolve(),
                 args.font.resolve(), args.comparisons.resolve(), args.social.resolve())
    destinations = {"B": "flagship-real-time.mp4", "C": "cinematic-real-time.mp4", "F": "incremental-real-time.mp4",
                    "G": "cached-real-time.mp4", "I": "studio-real-time.mp4", "K": "illustration-real-time.mp4"}
    files = {key: edit.direct(key, title) for key, title in destinations.items()}
    results = {}
    for frames, name in ((990, "flagship-social-33s.mp4"), (450, "flagship-social-15s.mp4")):
        results[name] = edit.highlights(files["B"], frames, name)
    results["flagship-vertical.mp4"] = edit.vertical(files["B"])
    results["cpu-and-memory.mp4"] = edit.graphic_film()
    results["lantern-scene-loop.gif"] = edit.loop()
    results["inside-oxide.mp4"] = edit.technical(files["B"])
    save(args.social / "edit-verification.json", results)


if __name__ == "__main__":
    main()
