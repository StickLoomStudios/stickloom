import errno
from http.client import HTTPConnection
from importlib.resources import files
from io import BytesIO
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
import sys
from unittest.mock import patch
from zipfile import ZipFile

from stickloom import contracts, media, montage, studio, twod
from stickloom.threed import studio as blender


def example(name):
    return json.loads(files("stickloom").joinpath("examples", f"{name}.json").read_bytes())


class ReleaseRiskTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, name, data):
        path = self.root / name
        path.write_text(json.dumps(data),encoding="utf-8")
        return path

    def manifest(self):
        three = example("cam-and-follower")
        three["timeline"]["fps"] = 30
        self.write("gear.json", three)
        self.write("svg.json", example("full-canvas-reference"))
        return {"format":montage.FORMAT,"title":"Fixture montage","orientation":"horizontal",
                "resolution":"360p","clips":[{"engine":"2d","project":"svg.json","narration":False},
                {"engine":"3d","project":"gear.json","composition":"landscape","profile":"preview"}]}

    def test_montage_matches_engine_dimensions_and_frame_rate(self):
        manifest = self.manifest()
        project = self.write("mix.json", manifest)
        _, clips, size = montage.load_montage(project)
        self.assertEqual([clip[1]["engine"] for clip in clips], ["2d", "3d"])
        self.assertEqual(size, (640,360))
        manifest["resolution"] = "1080p"
        with self.assertRaisesRegex(ValueError, "matching the montage"):
            montage.load_montage(self.write("mix.json", manifest))

    def test_montage_blocks_parent_absolute_and_device_paths(self):
        manifest = self.manifest()
        for path in ("../svg.json", "../gear.json", "C:/svg.json", "NUL.json"):
            with self.subTest(path=path):
                manifest["clips"][0]["project"] = path
                with self.assertRaisesRegex(ValueError, "sibling|separate project"):
                    montage.load_montage(self.write("mix.json", manifest))

    def test_caption_offsets_use_frames_without_segment_rounding_drift(self):
        caption = self.root / "line.vtt"
        caption.write_text("WEBVTT\n\n00:00:00.000 --> 00:00:00.033\nLine\n\n",encoding="utf-8")
        dest = self.root / "merged.vtt"
        montage.join_captions(dest,[(caption,1)]*3)
        self.assertIn("00:00:00.067 --> 00:00:00.100",dest.read_text())

    def test_render_falls_back_after_partial_parallel_encoder_failure(self):
        project = self.write("fixture.json",example("full-canvas-reference"))
        out = self.root / "export"
        story = contracts.load_story(project,"horizontal")
        story["scenes"][0]["duration_frames"] = story["scenes"][1]["duration_frames"] = 2
        def broken(ffmpeg, work, movie, *args):
            movie.write_bytes(b"partial")
            raise ValueError("worker exited")
        def fallback(ffmpeg, ffprobe, work, movie, *args):
            self.assertFalse(movie.exists())
            movie.write_bytes(b"expected media")
            return .02
        with patch.object(twod, "ffmpeg_capabilities", return_value={"librsvg":True,"libx264":True}), \
             patch.object(twod.raster, "stream_encode", side_effect=broken), \
             patch.object(twod, "encode", side_effect=fallback):
            status = twod.render(story,out,"horizontal","360p",Path("ffmpeg"),Path("ffprobe"),raster_workers=2)
        self.assertTrue(status["serial_fallback"])
        self.assertEqual(status["raster_workers"], 1)
        self.assertEqual((out/"film.mp4").read_bytes(), b"expected media")

    def test_native_failure_preserves_compatibility_output_and_cache_separation(self):
        project = self.write("native-fallback.json", example("full-canvas-reference"))
        native = self.root / "native-svg.exe"
        native.write_bytes(b"native renderer witness")
        story = contracts.load_story(project, "horizontal")
        story["scenes"][0]["duration_frames"] = story["scenes"][1]["duration_frames"] = 2
        exports = self.root / "cache"

        def broken(tool, ffmpeg, work, output, *args):
            Path(output[-1]).write_bytes(b"partial native movie")
            raise twod.raster.NativeRasterError("worker exited")

        def compatibility(ffmpeg, ffprobe, work, movie, *args):
            self.assertFalse(movie.exists())
            movie.write_bytes(b"compatibility movie")
            return .02

        with patch.object(twod, "select_native", return_value=(native, "Eligible test artwork")), \
             patch.object(twod, "renderer_signature", return_value="media witness"), \
             patch.object(twod, "ffmpeg_capabilities", return_value={"librsvg": True, "libx264": True}), \
             patch.object(twod.raster, "native_pipe", side_effect=broken), \
             patch.object(twod, "encode", side_effect=compatibility):
            result = twod.render(story, self.root / "automatic", "horizontal", "360p", Path("ffmpeg"),
                                 Path("ffprobe"), cache=exports, raster_mode="auto")
            with self.assertRaises(twod.raster.NativeRasterError):
                twod.render(story, self.root / "explicit", "horizontal", "360p", Path("ffmpeg"),
                            Path("ffprobe"), cache=exports, raster_mode="native")
        self.assertEqual(result["raster_backend"], "librsvg")
        self.assertTrue(result["native_fallback"])
        self.assertEqual(result["native_fallback_reason"], "worker exited")
        self.assertEqual((self.root / "automatic/film.mp4").read_bytes(), b"compatibility movie")
        self.assertFalse((self.root / "explicit").exists())
        self.assertFalse((exports / "exports").exists())

    def test_disk_full_leaves_no_partial_delivery(self):
        study = self.write("fixture.json",example("native-reference"))
        story = contracts.load_story(study,"horizontal")
        out = self.root / "export"
        with patch.object(twod, "ffmpeg_capabilities", return_value={"librsvg":True,"libx264":True}), \
             patch.object(twod, "encode", side_effect=OSError(errno.ENOSPC, "Disk full")):
            with self.assertRaisesRegex(OSError,"Disk full"):
                twod.render(story,out,"horizontal","360p",Path("ffmpeg"),Path("ffprobe"))
        self.assertFalse(out.exists())
        self.assertFalse(list(self.root.glob(".stickloom-*")))

    def test_bad_cache_receipt_becomes_a_miss_but_bad_queue_lock_fails_closed(self):
        path = self.root / "receipt.json"
        path.write_text("[broken",encoding="utf-8")
        self.assertEqual(blender.cache_record(path),{})
        lock = self.root / ".queue.lock"
        lock.write_text("[broken",encoding="utf-8")
        with self.assertRaises(ValueError):
            blender.unlock(self.root)
        self.assertTrue(lock.exists())

    def test_owned_native_process_honors_cancellation_marker(self):
        marker = self.root / "cancel"
        marker.touch()
        with patch.dict(os.environ, {"STICKLOOM_JOB_CANCEL_FILE": str(marker)}):
            with self.assertRaises(KeyboardInterrupt):
                media.run([sys.executable, "-c", "import time; time.sleep(30)"])

    def test_missing_dependency_is_reported_by_name(self):
        with patch.dict(os.environ, {"PATH": str(self.root)}):
            with self.assertRaisesRegex(ValueError, "Install unavailable-stickloom-tool"):
                media.executable("unavailable-stickloom-tool")

    def test_studio_refuses_wrong_host_cross_origin_and_non_json_input(self):
        with studio.StudioServer(0, self.root, None) as server:
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                def post(document, origin=server.origin, host=server.host):
                    session = HTTPConnection("127.0.0.1",server.server_port,timeout=4)
                    try:
                        session.request("POST","/api/inspect",json.dumps({"document":document}),
                                        {"Content-Type":"application/json","Origin":origin,"Host":host})
                        result=session.getresponse()
                        result.read()
                        return result.status
                    finally:
                        session.close()
                self.assertEqual(post("{}",origin="http://other.invalid"),403)
                self.assertEqual(post("{}",host="other.invalid"),403)
                archive = BytesIO()
                with ZipFile(archive,"w") as handle:
                    handle.writestr("inert.txt","Fixture archive")
                self.assertEqual(post(archive.getvalue().decode("latin1")),422)
                self.assertEqual(post(json.dumps(example("full-canvas-reference"))),200)
            finally:
                server.shutdown()
                server.jobs.close()
                worker.join(timeout=4)


if __name__=="__main__":
    unittest.main()
