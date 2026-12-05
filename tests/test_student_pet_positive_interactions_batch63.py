import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StudentPetPositiveInteractionsBatch63Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.home = (ROOT / "templates" / "student_pet_home.html").read_text(encoding="utf-8")
        cls.pet_page = (ROOT / "templates" / "student_pet.html").read_text(encoding="utf-8")

    def test_only_allowlisted_positive_interactions_are_recorded(self):
        start = self.source.index("elif action == 'interaction':")
        end = self.source.index("elif action == 'customize':", start)
        block = self.source[start:end]
        for action in ("feeding", "playing", "cleaning", "chat"):
            self.assertIn("'" + action + "'", block)
        self.assertIn("source_type='student_pet_interaction'", block)
        self.assertIn("source_id=source_id", block)
        self.assertIn("experience_delta=0", block)
        self.assertIn("day_key + ':' + interaction_type", block)

    def test_interactions_are_student_and_school_scoped_and_idempotent(self):
        start = self.source.index("elif action == 'interaction':")
        end = self.source.index("elif action == 'customize':", start)
        block = self.source[start:end]
        self.assertIn("student_id=student.id, school_id=school.id", block)
        self.assertIn("with_for_update()", block)
        self.assertIn("if existing:", block)
        self.assertIn("except IntegrityError:", block)

    def test_home_offers_five_voluntary_actions_with_daily_completion_state(self):
        for token in (
            'name="action" value="care"',
            'name="interaction_type" value="feeding"',
            'name="interaction_type" value="playing"',
            'name="interaction_type" value="cleaning"',
            'name="interaction_type" value="chat"',
            "today_interactions.get('feeding')",
            "today_interactions.get('playing')",
            "today_interactions.get('cleaning')",
            "today_interactions.get('chat')",
            "today_cared",
            "csrf_token_value",
        ):
            self.assertIn(token, self.home)

    def test_zero_experience_events_are_not_rendered_as_rewards(self):
        self.assertIn("陪伴记录", self.home)
        self.assertIn("陪伴记录", self.pet_page)

    def test_non_greeting_interactions_do_not_create_experience_or_points(self):
        self.assertIn("不增加经验或兑换积分", self.home)
        self.assertIn("experience_delta=0", self.source)
        self.assertIn("'feeding': '喂食互动'", self.source)
        self.assertIn("'playing': '玩耍互动'", self.source)
        self.assertIn("'cleaning': '清洁互动'", self.source)
        self.assertIn("'chat': '聊天互动'", self.source)


if __name__ == "__main__":
    unittest.main()
