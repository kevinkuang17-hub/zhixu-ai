import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PetInteractionControlsBatch63Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.home = (ROOT / "templates" / "student_pet_home.html").read_text(encoding="utf-8")
        cls.engine = (ROOT / "static" / "pet3d.js").read_text(encoding="utf-8")

    def test_home_exposes_four_real_supported_animation_actions(self):
        for action in ("happy", "hop", "spin", "dance"):
            self.assertIn(f'data-pet-action="{action}"', self.home)
            self.assertIn(f"{action}", self.engine)
        self.assertIn("handle.play(action)", self.home)

    def test_interaction_controls_are_native_buttons_and_accessible(self):
        self.assertEqual(4, self.home.count('class="ph-action-btn"'))
        self.assertIn('aria-label="宠物互动动作"', self.home)
        self.assertIn('id="pet-action-status" role="status" aria-live="polite"', self.home)
        self.assertIn("选择一个动作", self.home)

    def test_action_feedback_is_local_and_does_not_post_or_award_experience(self):
        self.assertIn("function playAction(action)", self.home)
        self.assertIn("labels[action]", self.home)
        self.assertNotIn('data-pet-action="reward"', self.home)
        self.assertNotIn('data-pet-action="feed"', self.home)

    def test_reduced_motion_preference_is_respected(self):
        self.assertIn("prefers-reduced-motion: reduce", self.home)
        self.assertIn("if(reduced)", self.home)
        self.assertIn("sway:!reduced", self.home)

    def test_pet_renderer_api_supports_play_and_destroy(self):
        self.assertIn("play: function (k)", self.engine)
        self.assertIn("destroy: function ()", self.engine)
        self.assertIn("k === 'dance'", self.engine)
        self.assertIn("k === 'spin'", self.engine)

    def test_layout_has_small_screen_and_keyboard_focus_support(self):
        self.assertIn("@media(max-width:420px)", self.home)
        self.assertIn(".ph-action-btn:focus-visible", self.home)


if __name__ == "__main__":
    unittest.main()
