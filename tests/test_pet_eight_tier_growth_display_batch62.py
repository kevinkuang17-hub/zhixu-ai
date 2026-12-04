import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TIERS = [
    (1, "初生"), (3, "成长"), (6, "优秀"), (9, "进阶"),
    (13, "稀有"), (18, "精英"), (23, "史诗"), (28, "传说"),
]


class PetEightTierGrowthDisplayBatch62Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pet_rules = (ROOT / "lqpet.py").read_text(encoding="utf-8")
        cls.home = (ROOT / "templates" / "student_pet_home.html").read_text(encoding="utf-8")
        cls.archive = (ROOT / "templates" / "student_pet_archive.html").read_text(encoding="utf-8")

    def test_backend_and_student_views_share_the_eight_tier_thresholds(self):
        for level, name in EXPECTED_TIERS:
            self.assertIn(str(level), self.pet_rules)
            self.assertIn(name, self.pet_rules)
            self.assertIn(f"({level}, '{name}')", self.home)
            self.assertIn(f"({level}, '{name}')", self.archive)

    def test_home_and_archive_show_current_and_next_tier(self):
        for template in (self.home, self.archive):
            self.assertIn("tier_state.current", template)
            self.assertIn("tier_state.next", template)
            self.assertIn("下一形态：", template)
            self.assertIn("还需 {{ tier_state.next[0] - pet.level }} 级", template)

    def test_tier_progress_is_accessible_and_bounded(self):
        for template in (self.home, self.archive):
            self.assertIn('aria-label="下一宠物形态解锁进度"', template)
            self.assertIn('aria-valuemin="0" aria-valuemax="100"', template)
            self.assertIn("tier_progress", template)

    def test_max_tier_has_a_clear_completion_state(self):
        for template in (self.home, self.archive):
            self.assertIn("已解锁全部八阶形态，传说形态已开放", template)

    def test_growth_display_is_read_only_and_adds_no_database_schema(self):
        for template in (self.home, self.archive):
            self.assertNotIn('name="action" value="evolve"', template)
            self.assertNotIn("ALTER TABLE", template)
            self.assertNotIn("CREATE TABLE", template)


if __name__ == "__main__":
    unittest.main()
