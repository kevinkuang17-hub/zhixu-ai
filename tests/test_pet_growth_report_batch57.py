import ast
import unittest
from datetime import date
from pathlib import Path

from zhixu_pet_archive import build_growth_report


ROOT = Path(__file__).resolve().parents[1]


def function_source(source, name):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(source, node)
    raise AssertionError("missing function: " + name)


class PetGrowthReportHelperTests(unittest.TestCase):
    def test_report_aggregates_only_rows_inside_the_requested_period(self):
        report = build_growth_report(
            date(2026, 12, 1),
            date(2026, 12, 8),
            [
                (date(2026, 12, 1), 2, 3),
                (date(2026, 12, 3), 1, 2),
                (date(2026, 11, 30), 99, 99),
                (date(2026, 12, 8), 99, 99),
                ("invalid", 10, 10),
            ],
            [("greeting", 2), ("teacher_encouragement", 1), ("unknown", 99)],
            date(2026, 12, 4),
            "本周成长报告",
        )
        self.assertEqual(report["label"], "本周成长报告")
        self.assertEqual(report["range_label"], "2026-12-01 — 2026-12-04")
        self.assertEqual(report["event_count"], 3)
        self.assertEqual(report["active_days"], 2)
        self.assertEqual(report["experience"], 5)
        self.assertEqual(report["greeting_count"], 2)
        self.assertEqual(report["teacher_encouragement_count"], 1)

    def test_report_handles_empty_and_invalid_metric_values_without_negative_stats(self):
        report = build_growth_report(
            "2026-12-01",
            "2026-12-04",
            [(date(2026, 12, 2), -5, -7)],
            [("greeting", "bad"), ("teacher_encouragement", None)],
            date(2026, 12, 3),
        )
        self.assertEqual(report["event_count"], 0)
        self.assertEqual(report["active_days"], 0)
        self.assertEqual(report["experience"], 0)
        self.assertEqual(report["greeting_count"], 0)
        self.assertEqual(report["teacher_encouragement_count"], 0)

    def test_report_requires_a_valid_nonempty_period(self):
        with self.assertRaises(ValueError):
            build_growth_report("bad", "2026-12-04", [], [], "2026-12-03")
        with self.assertRaises(ValueError):
            build_growth_report("2026-12-04", "2026-12-04", [], [], "2026-12-03")


class PetGrowthReportRouteContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.route = function_source(cls.sys_source, "student_pet_archive")
        cls.template = (ROOT / "templates" / "student_pet_archive.html").read_text(encoding="utf-8")
        cls.models = (ROOT / "lq_models.py").read_text(encoding="utf-8")

    def test_week_and_month_reports_are_scoped_to_authenticated_student_and_school(self):
        self.assertIn("_student_pet_context()", self.route)
        self.assertIn("student_id=student.id, school_id=school.id", self.route)
        self.assertIn("week_start = today - timedelta(days=today.weekday())", self.route)
        self.assertIn("week_end = today + timedelta(days=1)", self.route)
        self.assertIn("weekly_report = build_growth_report(", self.route)
        self.assertIn("monthly_report = build_growth_report(", self.route)
        self.assertIn("event_type_counts(week_start_dt, week_end_dt)", self.route)
        self.assertIn("event_type_counts(month_start_dt, next_month_start_dt)", self.route)
        self.assertIn("weekly_report=weekly_report, monthly_report=monthly_report", self.route)
        self.assertNotIn("request.args.get('student_id')", self.route)
        self.assertNotIn("request.args.get('school_id')", self.route)

    def test_report_ui_uses_neutral_real_data_and_avoids_streak_or_ranking_language(self):
        for token in (
            "成长周报 / 月报",
            "report.label",
            "report.range_label",
            "report.event_count",
            "report.active_days",
            "report.experience",
            "report.greeting_count",
            "report.teacher_encouragement_count",
            "不进行排名",
            "不要求连续互动",
        ):
            self.assertIn(token, self.template)
        self.assertNotIn("连续打卡", self.template)
        self.assertNotIn("排行榜", self.template)

    def test_reports_reuse_existing_event_ledger_without_new_pet_report_table(self):
        self.assertIn("class ZhixuStudentPetEvent", self.models)
        self.assertNotIn("class ZhixuStudentPetGrowthReport", self.models)


if __name__ == "__main__":
    unittest.main()
