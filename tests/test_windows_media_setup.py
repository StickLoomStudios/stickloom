import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch
from zipfile import ZipFile

from stickloom import windows_app


@skipUnless(os.name == "nt", "Windows managed paths and runtime staging")
class WindowsMediaSetupTests(TestCase):
    def test_reports_when_windows_blocks_the_downloader_installed_probe(self):
        ffmpeg = Path("ffmpeg.exe")
        blocked = OSError("Application Control blocked this file")
        blocked.winerror = 4551
        caps = dict(librsvg=True, libx264=True, aac=True)
        with patch.object(windows_app, "ffmpeg_capabilities", return_value=caps), \
                patch.object(windows_app, "run", side_effect=blocked) as run:
            with self.assertRaisesRegex(ValueError, r"Windows blocked ffprobe\.exe .*4551"):
                windows_app.verify_media(ffmpeg)
            run.assert_called_once_with([Path("ffprobe.exe"), "-version"])

    def test_installs_the_fetched_pair_and_reuses_it_on_the_next_launch(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "app"
            data = root / "Data"
            (app / "runtime").mkdir(parents=True)
            data.mkdir()
            (app / "dependencies.json").write_text(json.dumps({"ffmpeg": {"bytes": 1000}}), encoding="utf-8")
            archive = root / "verified-source.zip"
            with ZipFile(archive, "w") as bundle:
                bundle.writestr("ffmpeg-test/bin/ffmpeg.exe", b"encoder")
                bundle.writestr("ffmpeg-test/bin/ffprobe.exe", b"probe")
            with patch.object(windows_app, "fetch_asset", return_value=archive) as fetch, \
                    patch.object(windows_app, "verify_media") as verify:
                windows_app.ensure_media(app, data, lambda _: None)
                windows_app.ensure_media(app, data, lambda _: None)
                fetch.assert_called_once()
                verify.assert_called_once()
            media = app / "runtime/media/bin"
            self.assertEqual((media / "ffmpeg.exe").read_bytes(), b"encoder")
            self.assertEqual((media / "ffprobe.exe").read_bytes(), b"probe")

    def test_incomplete_archive_does_not_replace_existing_runtime_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "app"
            data = root / "Data"
            media = app / "runtime/media/bin"
            media.mkdir(parents=True)
            data.mkdir()
            (media / "ffmpeg.exe").write_bytes(b"previous file")
            (app / "dependencies.json").write_text(json.dumps({"ffmpeg": {"bytes": 1000}}), encoding="utf-8")
            archive = root / "incomplete.zip"
            with ZipFile(archive, "w") as bundle:
                bundle.writestr("ffmpeg-test/bin/ffmpeg.exe", b"replacement")
            with patch.object(windows_app, "fetch_asset", return_value=archive):
                with self.assertRaisesRegex(ValueError, "unexpected layout"):
                    windows_app.ensure_media(app, data, lambda _: None)
            self.assertEqual((media / "ffmpeg.exe").read_bytes(), b"previous file")
