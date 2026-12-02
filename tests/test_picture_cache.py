from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from stickloom import cache, picture


class PictureCacheTests(unittest.TestCase):
    def test_key_records_selected_artwork_and_render_settings(self):
        scene = {"line":"A transcript", "artwork":{
            "horizontal":{"svg":"original", "animations":[]},
            "vertical":{"svg":"portrait", "animations":[]}}}
        inputs = (scene,"full_canvas","horizontal",(1280,720),30,90,"renderer")
        fingerprint = picture.key(*inputs)
        scene["line"] = "A revised transcript with the same timed frames"
        scene["artwork"]["vertical"]["svg"] = "new portrait"
        self.assertEqual(picture.key(*inputs),fingerprint)
        for index,replacement in ((2,"vertical"), (3,(640,360)), (4,24), (5,91), (6,"changed renderer")):
            changed = list(inputs)
            changed[index] = replacement
            self.assertNotEqual(picture.key(*changed),fingerprint)
        scene["artwork"]["horizontal"]["svg"] = "revised artwork"
        self.assertNotEqual(picture.key(*inputs),fingerprint)

    def test_wrong_size_or_corruption_cannot_restore_a_picture(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            source = root/"entry.mkv"
            source.write_bytes(b"first decoded picture")
            entry = root/"pictures"/("a"*64)
            target = root/"restored.mkv"
            picture.publish(root,entry,source,90,(1280,720),1)
            self.assertEqual(cache.info(root)["pictures"],1)
            self.assertFalse(picture.restore(entry,target,91,(1280,720)))
            self.assertTrue(picture.restore(entry,target,90,(1280,720)))
            self.assertEqual(target.read_bytes(),source.read_bytes())
            target.unlink()
            (entry/"picture.mkv").write_bytes(b"other decoded picture")
            self.assertFalse(picture.restore(entry,target,90,(1280,720)))
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
