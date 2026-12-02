import copy
from importlib.resources import files
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import wave
import xml.etree.ElementTree as ET

from stickloom import cache, contracts, twod, vector, voice
from stickloom.media import sha256
from stickloom.threed.engine import contract as three


def sample(name):
    return json.loads(files("stickloom").joinpath("examples", name + ".json").read_bytes())


class ProjectTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.project = self.root / "project.json"

    def write(self, data):
        self.project.write_text(json.dumps(data), encoding="utf-8")
        return self.project

    def test_both_2d_project_types(self):
        for name in ("native-reference", "full-canvas-reference"):
            for orientation in contracts.ORIENTATIONS:
                with self.subTest(name=name, orientation=orientation):
                    story = contracts.load_story(self.write(sample(name)), orientation)
                    self.assertEqual(len(story["scenes"]), 2)

    def test_duplicate_json_keys_error(self):
        for load in (lambda p: contracts.load_story(p, "horizontal"), three.read_json):
            self.project.write_bytes(b'{"format": "a", "format": "b"}')
            with self.assertRaisesRegex(ValueError, "[Dd]uplicate"):
                load(self.project)

    def test_oversized_json_rejected(self):
        self.project.write_bytes(b" " * (contracts.MAX_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "2 MB"):
            contracts.load_story(self.project, "horizontal")
        with self.assertRaisesRegex(ValueError, "2,000,000"):
            three.read_json(self.project)

    def test_svg_active_content_and_external_resources_fail_validation(self):
        bases = ('<script/>', '<image href="https://example.org/example.png"/>',
                 '<rect fill="url(https://example.org/asset)"/>')
        for item in bases:
            with self.subTest(element=item), self.assertRaises(ValueError):
                vector.clean_svg(f'<svg viewBox="0 0 420 590">{item}</svg>')

    def test_svg_depth_and_clip_cycles_are_rejected(self):
        nested = "<g>" * 49 + "<rect/>" + "</g>" * 49
        cycle = '<defs><clipPath id="shape"><rect clip-path="url(#shape)"/></clipPath></defs>'
        for item in (nested, cycle):
            with self.assertRaisesRegex(ValueError, "deep or cyclic"):
                vector.clean_svg(f'<svg viewBox="0 0 420 590">{item}</svg>')

    def test_vector_repeat_preserves_final_keyframe(self):
        track = {"keyframes": [{"at": 0, "value": 10.0}, {"at": 1, "value": 60.0}],
                 "target": "stage", "property": "translate_x", "repeat": 2, "easing": "linear"}
        scene = {"svg": '<svg viewBox="0 0 420 590"><g id="stage" transform="scale(2)"/></svg>',
                 "animations": [track]}
        self.assertEqual(vector.draw(scene, .5)[0].get("transform"), "scale(2) translate(10.0 0)")
        self.assertEqual(vector.draw(scene, 1)[0].get("transform"), "scale(2) translate(60.0 0)")

    def test_compiled_svg_matches_original_tree_across_out_of_order_frames(self):
        keyframes = [{"at": 0, "value": 0.0}, {"at": 1, "value": 9.0}]
        scene = {
            "svg": '<svg id="view" viewBox="0 0 420 590"><g id="tile" transform="translate(16 24)">'
                   '<rect id="box"/><text>STICKLOOMANIMATION0STICKLOOMANIMATION &amp; safe</text></g></svg>',
            "animations": [
                {"target": "tile", "property": "rotate", "keyframes": keyframes, "repeat": 3},
                {"target": "box", "property": "x", "keyframes": keyframes},
                {"target": "tile", "property": "translate_y", "keyframes": keyframes},
                {"target": "view", "property": "width", "keyframes": keyframes},
            ],
        }
        config = {"width": "420", "xmlns": "http://www.w3.org/2000/svg"}
        compose = vector.compile_svg(scene, config)
        for at in (1, 0, .8, .4, 1):
            reference = vector.draw(scene, at)
            reference.attrib.update(config)
            self.assertEqual(compose(at), ET.tostring(reference, encoding="unicode"))

    def test_captions_follow_scene_frame_intervals(self):
        story = sample("native-reference")
        voice.write_captions(self.root, story, [31, 74])
        captions = (self.root / "captions.vtt").read_text(encoding="utf-8")
        self.assertIn("00:00:00.000 --> 00:00:01.033", captions)
        self.assertIn("00:00:01.033 --> 00:00:03.500", captions)

    def test_2d_media_cache_rejects_corruption(self):
        entry = self.root / "cache"
        source = self.root / "first.mp4"
        source.write_bytes(b"media")
        target = self.root / "second.mp4"
        twod.write_cached(entry, source, [40, 60], sha256(source))
        self.assertEqual(twod.read_cached(entry, target, 2), [40, 60])
        self.assertEqual(source.read_bytes(), target.read_bytes())
        (entry / "film.mp4").write_bytes(b"damaged")
        self.assertIsNone(twod.read_cached(entry, target, 2))
        self.assertFalse(target.exists())

    def test_heard_audio_reused_when_only_visuals_change(self):
        story = sample("native-reference")
        edited = copy.deepcopy(story)
        edited["scenes"][0]["svg"] = "a different drawing"
        first = self.root / "first"
        second = self.root / "second"
        first.mkdir()
        second.mkdir()
        with patch.object(voice, "synthesizer", return_value=object()) as synth, \
             patch.object(voice, "pcm_for_line", return_value=b"\1\0" * 4600):
            frames, audio, reused = voice.schedule(story, first, ("a", "b"), self.root / "speech", {"fake": "1"})
            self.assertEqual(reused, 0)
            self.assertEqual(synth.call_count, 1)
            edit_frames, edit_audio, reused = voice.schedule(edited, second, ("a", "b"), self.root / "speech", {"fake": "1"})
            self.assertEqual(reused, 2)
            self.assertEqual(synth.call_count, 1)
        self.assertEqual(audio.read_bytes(), edit_audio.read_bytes())
        self.assertEqual(frames, edit_frames)

    def test_cache_quota_does_not_write_past_ceiling(self):
        bucket = self.root / "speech"
        bucket.mkdir()
        (bucket / ("a" * 64 + ".pcm")).write_bytes(b"0" * (cache.MIB - 128))
        (bucket / "unrelated.pcm").write_bytes(b"outside the cache")
        with cache.quota(self.root, 1, 256) as allowed:
            self.assertFalse(allowed)
        with cache.quota(self.root, 1, 64) as allowed:
            self.assertTrue(allowed)
        self.assertEqual(cache.info(self.root)["speech_clips"], 1)

    def test_repeated_narration_uses_the_same_clip_with_or_without_disk_cache(self):
        story = sample("native-reference")
        story["scenes"][1]["line"] = story["scenes"][0]["line"]
        rendered = []
        for name, disk_cache in (("without", None), ("with", self.root / "speech")):
            work = self.root / name
            work.mkdir()
            with patch.object(voice, "synthesizer", return_value=object()), \
                 patch.object(voice, "pcm_for_line", return_value=b"\1\0" * 24000) as synth:
                _, wav, _ = voice.schedule(story, work, ("a", "b"), disk_cache)
                synth.assert_called_once()
            rendered.append(wav.read_bytes())
        self.assertEqual(*rendered)

    def test_explicit_duration_supports_two_minutes_at_30_fps(self):
        story = sample("full-canvas-reference")
        for scene in story["scenes"]:
            scene["duration_frames"] = 1800
        valid = contracts.load_story(self.write(story), "horizontal")
        frames, _, _ = voice.schedule(valid, None, None)
        self.assertEqual(frames, [1800, 1800])
        story["scenes"][1]["duration_frames"] = 1801
        with self.assertRaisesRegex(ValueError, "two minutes"):
            contracts.load_story(self.write(story), "horizontal")

    def test_narration_is_padded_to_authored_timing_and_refuses_clipping(self):
        story = sample("native-reference")
        story["scenes"][0]["duration_frames"] = 90
        with patch.object(voice, "synthesizer", return_value=object()),              patch.object(voice, "pcm_for_line", return_value=b"\1\0" * 24000):
            frames, wav, _ = voice.schedule(story, self.root, ("a", "b"))
            self.assertEqual(frames, [90, 43])
            with wave.open(str(wav), "rb") as stream:
                self.assertEqual(stream.getnframes(), 133 * voice.RATE // voice.FPS)
            story["scenes"][0]["duration_frames"] = 42
            with self.assertRaisesRegex(ValueError, "Scene 1 needs at least 43 frames"):
                voice.schedule(story, self.root, ("a", "b"))

    def test_partial_speech_cache_is_rejected(self):
        file = self.root / "entry.pcm"
        voice.save_pcm(file, b"\2\0" * 120)
        self.assertIsNotNone(voice.cached_pcm(file))
        file.write_bytes(file.read_bytes()[:-2])
        self.assertIsNone(voice.cached_pcm(file))

    def test_3d_projects_validate_and_generator_is_disabled(self):
        for name in ("cam-and-follower", "cutaway-drive"):
            with self.subTest(name=name):
                self.assertTrue(three.load_input(self.write(sample(name)))["nodes"])
        revised = sample("cam-and-follower")
        revised["objects"]["cam"]["geometry"] = {"op": "generator", "id": "example"}
        with self.assertRaises(ValueError):
            three.load_input(self.write(revised))

    def test_local_wav_requires_opt_in(self):
        revised = sample("cam-and-follower")
        revised["audio"] = {"stems": [{"file": "media/guide.wav", "start": 1}]}
        self.write(revised)
        media = self.root / "media"
        media.mkdir()
        with wave.open(str(media / "guide.wav"), "wb") as clip:
            clip.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
            clip.writeframes(b"\0\0" * 400)
        with self.assertRaisesRegex(ValueError, "allow-media"):
            three.load_input(self.project)
        self.assertIn("media/guide.wav", three.load_input(self.project, allow_media=True)["media"])

    def test_3d_schema_rejects_outside_media(self):
        revised = sample("cam-and-follower")
        revised["audio"] = {"stems": [{"file": "outside.wav", "start": 1}]}
        with self.assertRaises(ValueError):
            three.load_input(self.write(revised), allow_media=True)


if __name__ == "__main__":
    unittest.main()
