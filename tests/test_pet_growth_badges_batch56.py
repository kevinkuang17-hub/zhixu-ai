import ast
import unittest
from pathlib import Path

from zhixu_pet_archive import build_growth_badges


ROOT = Path(__file__).resolve().parents[1]


def function_source(source, name):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(source, node)
    raise AssertionError("missing function: " + name)


class PetGrowthBadgeHelperTests(unittest.TestCase):
    def test_empty_ledger_has_no_unlocked_badges(self):
        badges = build_growth_badges()
        self.assertEqual(len(badges), 5)
        self.assertTrue(all(not item["unlocked"] for item in badges))
        self.assertTrue(all(item["progress"] == 0 for item in badges))
        self.assertTrue(all(item["progress_percent"] == 0 for item in badges))

    def test_badges_unlock_only_at_real_metric_thresholds(self):
        badges = build_growth_badges(
            event_count=10,
            experience_total=50,
            greeting_count=5,
            encouragement_count=1,
        )
        self.assertTrue(all(item["unlocked"] for item in badges))
        self.assertEqual(
            {item["code"]: item["progress_label"] for item in badges},
            {
                "first_footprint": "1/1",
                "warm_greetings": "5/5",
                "teacher_encouragement": "1/1",
                "growth_companion": "10/10",
                "experience_collector": "50/50",
            },
        )

    def test_progress_is_bounded_and_invalid_inputs_are_safe(self):
        badges = build_growth_badges(
            event_count=-3,
            experience_total="not-a-number",
            greeting_count=3,
            encouragement_count=None,
        )
        by_code = {item["code"]: item for item in badges}
        self.assertEqual(by_code["first_footprint"]["progress"], 0)
        self.assertEqual(by_code["experience_collector"]["progress"], 0)
        self.assertEqual(by_code["warm_greetings"]["progress"], 3)
        self.assertEqual(by_code["warm_greetings"]["progress_percent"], 60)
        self.assertFalse(by_code["warm_greetings"]["unlocked"])
        self.assertEqual(by_code["teacher_encouragement"]["progress"], 0)


class PetGrowthBadgeRouteContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.route = function_source(cls.sys_source, "student_pet_archive")
        cls.template = (ROOT / "templates" / "student_pet_archive.html").read_text(encoding="utf-8")
        cls.models = (ROOT / "lq_models.py").read_text(encoding="utf-8")

    def test_badges_use_authenticated_student_and_school_ledger(self):
        self.assertIn("_student_pet_context()", self.route)
        self.assertIn("student_id=student.id, school_id=school.id", self.route)
        self.assertIn("base_query.filter_by(event_type='greeting').count()", self.route)
        self.assertIn("base_query.filter_by(event_type='teacher_encouragement').count()", self.route)
        self.assertIn("experience_total=pet.experience", self.route)
        self.assertIn("growth_badges=growth_badges", self.route)
        self.assertNotIn("request.args.get('student_id')", self.route)
        self.assertNotIn("request.args.get('school_id')", self.route)

    def test_badge_wall_is_read_only_and_explains_its_basis(self):
        for token in (
            "成长徽章",
            "根据真实成长记录自动展示",
            "徽章仅作纪念，不额外发放经验",
            "badge.progress_percent",
            "badge.progress_label",
            "已获得",
            "成长中",
        ):
            self.assertIn(token, self.template)
        self.assertNotIn("<form", self.template)

    def test_badges_reuse_existing_event_ledger_without_new_business_table(self):
        self.assertIn("class ZhixuStudentPetEvent", self.models)
        self.assertNotIn("class ZhixuStudentPetAchievement", self.models)
        self.assertNotIn("CREATE TABLE zhixu_student_pet_achievement", self.sys_source)


if __name__ == "__main__":
    unittest.main()
