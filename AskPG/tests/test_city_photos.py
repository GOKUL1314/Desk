import json
from pathlib import Path
import re
import unittest

from askpg_app.locations import PICKER_LOCATIONS, location_key


PHOTOS = Path(__file__).resolve().parents[1] / "static" / "cities"


class CityPhotoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = json.loads((PHOTOS / "photos.json").read_text(encoding="utf-8"))

    def test_builtin_picker_and_fallback_photos(self):
        for key in ("all-cities", "online", "default", "san-francisco", "new-york", "bangalore"):
            self.assertIn(key, self.catalog)

    def test_permanent_locations_have_distinct_photos(self):
        keys = set()
        for name in PICKER_LOCATIONS:
            key = re.sub("[^a-z0-9]+", "-", location_key(name))
            if key == "bengaluru":
                key = "bangalore"
            with self.subTest(name=name):
                self.assertIn(key, self.catalog)
                self.assertNotIn(key, keys)
                keys.add(key)
        self.assertTrue({"york", "new-york", "boston", "tokyo", "montreal", "kings-county"} <= keys)

    def test_catalog_and_files_match(self):
        self.assertEqual(set(self.catalog), {path.stem for path in PHOTOS.glob("*.webp")})
        for key in self.catalog:
            with self.subTest(city=key):
                self.assertRegex(key, r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
                path = PHOTOS / f"{key}.webp"
                with path.open("rb") as photo:
                    header = photo.read(12)
                self.assertEqual(header[:4], b"RIFF")
                self.assertEqual(header[8:], b"WEBP")
                self.assertEqual(int.from_bytes(header[4:8], "little") + 8, path.stat().st_size)

    def test_each_photo_has_displayable_credits(self):
        for key, photo in self.catalog.items():
            with self.subTest(city=key):
                for field in ("title", "author", "license"):
                    self.assertTrue(photo[field].strip())
                for link in ("source", "licenseUrl"):
                    self.assertTrue(photo[link].startswith("https://"))
