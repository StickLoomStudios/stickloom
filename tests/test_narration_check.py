"""Protect measured timing and the narration-only import boundary."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from stickloom import authoring, narration_check, studio, voice


class NarrationCheckTests(unittest.TestCase):
    def setUp(self):
        self.project = authoring.starter(demonstration=True)

    def test_2d_measures_all_lines_using_render_frame_rule(self):
        story = self.project
        story["scenes"][0]["duration_frames"] = 102
        story["scenes"][1]["duration_frames"] = 102
        with TemporaryDirectory() as folder, patch.object(voice, "check_model"), patch.object(
            voice, "speech_reader", return_value=(Mock(reused=0), lambda _: b"\0" * (voice.RATE * 6))
        ):
            voice.check_model.return_value = (None, None)
            result = narration_check.check("2d", story, None, Path(folder), Path(folder), measure=True)
        self.assertEqual(result["mode"], "measured")
        self.assertEqual(result["margin"], .42)
        self.assertEqual(result["repairable"], [["scenes", 0, "line"], ["scenes", 1, "line"]])
        self.assertEqual([row["required_frames"] for row in result["rows"]], [103, 103])

    def test_3d_uses_the_inclusive_cue_and_the_selected_profile(self):
        project = {"timeline": {"fps": 24}, "profiles": {"preview": {"narration": True}, "draft": {"narration": False}},
                   "audio": {"voice": "puck", "cues": [{"start": 11, "end": 34, "text": "Hold it there."}]}}
        reader = Mock(return_value=(1.25, 1.30, None, 24000))
        with TemporaryDirectory() as folder, patch.object(
            narration_check.finishing, "speech_reader", return_value=(Mock(reused=0), reader)
        ):
            root = Path(folder)
            on = narration_check.check("3d", project, "preview", root, root, measure=True)
            off = narration_check.check("3d", project, "draft", root, root, measure=False)
        reader.assert_called_once_with("Hold it there.", .96)
        self.assertEqual(on["rows"][0]["required_frames"], 31)
        self.assertEqual(on["repairable"], [["audio", "cues", 0, "text"]])
        self.assertEqual(off["mode"], "off")

    def test_models_missing_leaves_estimates(self):
        _, _, result = studio.project_action(
            "/api/narration-check", {"document": json.dumps(self.project), "mode": "estimate"},
            Mock(models=None, root=None))
        self.assertEqual(result["mode"], "estimate")
        self.assertFalse(result["repairable"])
        with TemporaryDirectory() as folder:
            result = narration_check.check("2d", self.project, None, None, Path(folder), measure=True)
        self.assertEqual(result["mode"], "estimate")
        self.assertIn("Kokoro", result["unavailable"])
        self.assertTrue(result["rows"])

    def test_repair_only_accepts_the_reported_narration_paths(self):
        source = json.dumps(self.project)
        updated = deepcopy(self.project)
        updated["scenes"][0]["line"] = "Ready. There it goes."
        paths = [["scenes", 0, "line"]]
        narration_check.validate_repair(source, json.dumps(updated), paths)
        for field, value in [("duration_frames", 91), ("line", "Changed an unaffected scene."), ("artwork", {})]:
            invalid = deepcopy(updated)
            invalid["scenes"][1][field] = value
            with self.assertRaisesRegex(ValueError, "outside the listed"):
                narration_check.validate_repair(source, json.dumps(invalid), paths)
        with self.assertRaisesRegex(ValueError, "unchanged"):
            narration_check.validate_repair(source, source, paths)

    def test_repair_request_uses_an_internal_source_snapshot(self):
        original = json.dumps(self.project)
        self.project["scenes"][0]["line"] = "Ready. There it goes."
        revised = json.dumps(self.project)
        check = {"source": original, "check_id": "measured", "pending": False,
                 "document_key": narration_check.document_key(original, None),
                 "repairable": [["scenes", 0, "line"]]}
        with TemporaryDirectory() as folder:
            jobs = studio.Jobs(Path(folder), None)
            try:
                jobs.narration_checks["measured"] = check
                _, _, public = studio.project_action("/api/narration-check", {"check_id": "measured"}, jobs)
                self.assertNotIn("source", public)
                with patch.object(jobs, "measure_narration") as measure:
                    status, _, _ = studio.project_action("/api/narration-check", {
                        "document": revised, "mode": "measure", "repair_of": "measured"
                    }, jobs)
                self.assertEqual(status, 202)
                self.assertEqual(measure.call_args.args[-1], revised)
            finally:
                jobs.close()

    def test_auto_timing_and_diagrams_are_outside_visual_preserving_repair(self):
        self.project["scenes"][0].pop("duration_frames")
        with TemporaryDirectory() as folder, patch.object(voice, "check_model", return_value=(None, None)), patch.object(
            voice, "speech_reader", return_value=(Mock(reused=0), lambda _: b"\0" * (voice.RATE * 8))
        ):
            path = Path(folder)
            canvas = narration_check.check("2d", self.project, None, path, path, measure=True)
            del self.project["composition"]
            diagram = narration_check.check("2d", self.project, None, path, path, measure=True)
        self.assertEqual(canvas["rows"][0]["status"], "auto")
        self.assertEqual(canvas["repairable"], [["scenes", 1, "line"]])
        self.assertTrue(diagram["diagram"])
        self.assertFalse(diagram["repairable"])

    def test_conservative_estimate_accounts_for_numbers_and_unsegmented_scripts(self):
        self.assertGreater(narration_check.estimate_seconds("Room 307. Did you say 3:45?"), 5.469)
        self.assertIsNone(narration_check.estimate_seconds("小さな扉が開いた"))
