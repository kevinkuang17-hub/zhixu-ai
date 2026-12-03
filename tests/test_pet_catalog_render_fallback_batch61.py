import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PetCatalogRenderFallbackBatch61Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gallery = (ROOT / "templates" / "student_pet.html").read_text(encoding="utf-8")
        cls.home = (ROOT / "templates" / "student_pet_home.html").read_text(encoding="utf-8")
        cls.archive = (ROOT / "templates" / "student_pet_archive.html").read_text(encoding="utf-8")

    def test_catalog_generates_distinct_procedural_thumbnails_for_missing_static_art(self):
        self.assertIn('data-pet-thumbnail="true"', self.gallery)
        self.assertIn('Pet3D.snap(look,180,{zoom:1.08})', self.gallery)
        self.assertIn('hydrateVisiblePanel(code)', self.gallery)
        self.assertIn('data-pet-look=', self.gallery)

    def test_selected_pet_preview_uses_procedural_snapshot_before_emoji_fallback(self):
        self.assertIn('Pet3D.snap(parsed,300,{zoom:1.08})', self.gallery)
        self.assertIn('showStatic(src,em,label)', self.gallery)

    def test_home_and_archive_portraits_use_same_server_authoritative_look(self):
        self.assertIn('data-pet-snapshot=', self.home)
        self.assertIn('Pet3D.snap(portraitLook,300,{zoom:1.08})', self.home)
        self.assertIn('data-pet-snapshot=', self.archive)
        self.assertIn('Pet3D.snap(look,300,{zoom:1.08})', self.archive)

    def test_snapshot_fallback_keeps_existing_static_art_and_accessible_alt_text(self):
        self.assertIn("data-pet-image=", self.gallery)
        self.assertIn("img.alt=card.dataset.petName||'宠物形象'", self.gallery)
        self.assertIn("portraitFallback.dataset.petName", self.home)
        self.assertIn("portraitImg.alt", self.home)
        self.assertIn("fallback.dataset.petName", self.archive)
        self.assertIn("img.alt", self.archive)


if __name__ == "__main__":
    unittest.main()
