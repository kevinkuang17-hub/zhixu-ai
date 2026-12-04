import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PetInteractionControlsBatch63Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = (ROOT / "templates" / "student_pet_home.html").read_text(encoding="utf-8")
        cls.engine = (ROOT / "static" / "pet3d.js").read_text(encoding="utf-8")

    def test_home_exposes_four_supported_animation_actions(self):
        for action in ("happy", "hop", "spin", "dance"):
            self.assertIn(f'data-pet-action="{action}"', self.home)
            self.assertIn(f"k === '{action}'", self.engine)
        self.assertIn("handle.play(action)", self.home)

    def test_controls_are_accessible_native_buttons(self):
        self.assertEqual(4, self.home.count('class="ph-action-btn"'))
        self.assertIn('aria-label="宠物互动动作"', self.home)
        self.assertIn('id="pet-action-status" role="status" aria-live="polite"', self.home)

    def test_interactions_do_not_award_points_or_experience(self):
        self.assertIn("function playAction(action)", self.home)
        self.assertNotIn('data-pet-action="reward"', self.home)
        self.assertNotIn('data-pet-action="feed"', self.home)

    def test_reduced_motion_preference_is_respected(self):
        self.assertIn("prefers-reduced-motion: reduce", self.home)
        self.assertIn("sway:!reduced", self.home)

    def test_renderer_exposes_play_and_destroy(self):
        self.assertIn("play: function (k)", self.engine)
        self.assertIn("destroy: function ()", self.engine)

    def test_mobile_and_keyboard_accessibility(self):
        self.assertIn("@media(max-width:420px)", self.home)
        self.assertIn(".ph-action-btn:focus-visible", self.home)


if __name__ == "__main__":
    unittest.main()
