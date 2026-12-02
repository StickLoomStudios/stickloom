
"""Regression coverage for creator workflows and the shipped contract."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from stickloom import authoring, contracts, studio
from stickloom.threed.engine.contract import load_input

FIXTURE = Path(__file__).with_name("fixtures") / "founder-import-errors.json"


class AuthoringTests(unittest.TestCase):
    def validate(self, document, validator):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "project.json"
            path.write_text(json.dumps(document), encoding="utf-8")
            return validator(path)

    def test_prompt_examples_pass_runtime_validators(self):
        record = authoring.contract()
        self.assertEqual(record["contract_version"], 1)
        self.assertEqual(record["formats"]["2d"]["schema"], contracts.schema())
        for layout in record["orientations"]:
            for example in (record["formats"]["2d"]["example"], authoring.starter()):
                self.validate(example, lambda path: contracts.load_story(path, layout))
        self.validate(record["formats"]["3d"]["example"], load_input)

    def test_founder_errors_are_structured_and_repairable(self):
        document = json.loads(FIXTURE.read_bytes())
        old_document = deepcopy(document)
        with self.assertRaises(contracts.ProjectValidationError) as result:
            self.validate(document, lambda path: contracts.load_story(path, "horizontal"))
        self.assertEqual(document, old_document)
        self.assertEqual(
            [issue["path"] for issue in result.exception.issues],
            [["assets"], ["scenes", 0, "line"], ["scenes", 2, "svg"], ["scenes", 2, "animations", 1]],
        )
        self.assertTrue(all(issue["help"] and issue["message"] for issue in result.exception.issues))

    def test_studio_inspects_portrait_only_without_weakening_render_validation(self):
        portrait = authoring.starter(demonstration=True)
        for scene in portrait["scenes"]:
            del scene["artwork"]["horizontal"]
        settings = {"document": json.dumps(portrait), "orientation": "horizontal"}
        status, _, result = studio.project_action("/api/inspect", settings, None)
        self.assertEqual(status, 200)
        self.assertEqual(result["orientations"], ["vertical"])
        with self.assertRaisesRegex(ValueError, "no authored horizontal artwork"):
            studio.project_action("/api/preview", settings, None)
