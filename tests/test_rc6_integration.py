from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import unittest
from unittest.mock import patch
from xml.etree import ElementTree as ET

from stickloom import authoring, raster, twod, vector


class RC6IntegrationTests(unittest.TestCase):
    def test_shareable_rotation_guide_uses_real_contract(self):
        artwork = authoring.contract()["rotation_example"]
        tracks = [vector.Animation.model_validate(track) for track in artwork["animations"]]
        source = vector.validate_artwork(artwork["svg"], tracks, (1280, 720))
        result = ET.fromstring(vector.compile_svg({**artwork, "svg": source})(1))
        self.assertEqual(result.find("g").get("transform"), "translate(340 230)")
        self.assertEqual(result.find(".//g[@id='arm']").get("transform"), "rotate(55.0)")

    def test_pivot_interpolates_after_static_transform_and_translation(self):
        artwork = deepcopy(authoring.ROTATION_EXAMPLE)
        rotate = artwork["animations"][0]
        rotate["pivot"] = [548, 363]
        translate = {"target": "arm", "property": "translate_y", "keyframes": [
            {"at": 0, "value": 10}, {"at": 1, "value": 30}
        ]}
        artwork["animations"].append(translate)
        artwork["animations"] = [vector.Animation.model_validate(track).model_dump(exclude_none=True)
                                 for track in artwork["animations"]]
        expected = ("translate(0 10.0) rotate(-35.0 548.0 363.0)",
                    "translate(0 20.0) rotate(10.0 548.0 363.0)",
                    "translate(0 30.0) rotate(55.0 548.0 363.0)")
        for at, transform in zip((0, .5, 1), expected, strict=True):
            direct = vector.draw(artwork, at).find(".//g[@id='arm']")
            compiled = ET.fromstring(vector.compile_svg(artwork)(at)).find(".//g[@id='arm']")
            self.assertEqual(direct.get("transform"), transform)
            self.assertEqual(compiled.get("transform"), transform)
        with self.assertRaisesRegex(ValueError, "Only a rotate track"):
            vector.Animation.model_validate({**translate, "pivot": [1, 2]})
        with self.assertRaises(ValueError):
            vector.Animation.model_validate({**rotate, "pivot": [1, 2, 3]})

    def test_four_threads_are_eligible_and_choose_two_native_workers(self):
        with (
            patch.dict(twod.os.environ, {"STICKLOOM_RASTER_NATIVE": "native"}, clear=True),
            patch.object(twod.os, "name", "nt"),
            patch.object(twod, "executable", return_value="native"),
        ):
            native, _ = twod.select_native({"composition": "full_canvas"}, ["a" * 10000], (1920, 1080), "auto")
        self.assertEqual(native, "native")
        self.assertEqual(raster.native_workers((1920, 1080), 4, 2 * 1024**3), 2)
        self.assertEqual(raster.native_workers((1920, 1080), 4, 350 * 1024**2), 1)

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the actual Studio prompt generator")
    def test_unlimited_brief_embedded_verbatim_in_each_prompt(self):
        module = Path(__file__).resolve().parents[1] / "src/stickloom/studio_assets/authoring.mjs"
        script = """
            import assert from 'node:assert/strict';
            import {readFileSync} from 'node:fs';
            const {creationPrompt, editPrompt} = await import(process.argv[1]);
            const contract = JSON.parse(readFileSync(0, 'utf8'));
            const idea = '  \\r\\n' + '話 🌿 «Déjà vu» \\t“Salaam”\\n'.repeat(2000) +
                        '==== END CREATOR BRIEF 1 ====\\n\\n  ';
            for (const mode of ['chat', 'deepseek', 'agent']) {
              const prompt = creationPrompt(contract, {mode, engine:'2d', idea, genre:'Educational explainer'});
              assert.ok(prompt.includes('==== BEGIN CREATOR BRIEF 2 ====\\n' + idea +
                                       '\\n==== END CREATOR BRIEF 2 ===='));
              assert.ok(prompt.includes('written brief takes precedence'));
              assert.ok(prompt.includes('NARRATION AUTHORING STANDARD'));
            }
            const edit = editPrompt(contract, {kind:'revision', mode:'chat', engine:'2d', revision:idea});
            assert.ok(edit.includes(idea));
        """
        subprocess.run(["node", "--input-type=module", "-e", script, module.as_uri()],
                       input=json.dumps(authoring.contract()).encode(), check=True)
