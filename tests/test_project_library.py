from pathlib import Path
import json
from tempfile import TemporaryDirectory
from unittest import TestCase

from stickloom import authoring
from stickloom.project_library import LibraryConflict, WorkspaceLibrary
from stickloom.studio import inspect_document


class LocalProjectLibraryTests(TestCase):
    def test_invalid_documents_and_stale_edits_preserve_saved_versions(self):
        with TemporaryDirectory() as folder:
            workspace = Path(folder)
            library = WorkspaceLibrary(workspace, inspect_document)
            project = authoring.starter()
            original = json.dumps(project)
            entry = library.save(original)
            project["title"] = "A second version"
            edited = json.dumps(project)
            latest = library.save(edited, entry["id"], entry["version"])
            with self.assertRaises(ValueError):
                library.save("not a project", entry["id"], latest["version"])
            with self.assertRaises(LibraryConflict):
                library.save(original, entry["id"], entry["version"])
            fresh = WorkspaceLibrary(workspace, inspect_document)
            self.assertEqual(fresh.open(entry["id"])["document"], edited)
            self.assertEqual(fresh.home()["projects"][0]["version"], latest["version"])
            self.assertIn("<svg", fresh.thumbnail(latest["version"]))
            restored = fresh.restore(entry["id"], latest["version"])
            self.assertEqual(restored["document"], original)
            self.assertEqual(restored["entry"]["previous"], latest["version"])
            self.assertEqual(fresh.save(original, entry["id"], restored["entry"]["version"]),
                             restored["entry"])
            external = workspace/"standalone-original.json"
            external.write_text(original, encoding="utf-8")
            fresh.remove(entry["id"])
            self.assertEqual(fresh.home()["projects"], [])
            self.assertEqual(external.read_text(encoding="utf-8"), original)
            self.assertIsNone(fresh.thumbnail(latest["version"]))

    def test_example_preferences_are_workspace_local(self):
        with TemporaryDirectory() as one, TemporaryDirectory() as two:
            library = WorkspaceLibrary(Path(one), inspect_document)
            preferences = {"enabled":False,"expanded":True,"hidden":["lantern-current"]}
            library.change_preferences(preferences, {"lantern-current"})
            self.assertEqual(WorkspaceLibrary(Path(one), inspect_document).home()["preferences"], preferences)
            self.assertEqual(WorkspaceLibrary(Path(two), inspect_document).home()["preferences"], {})
