import unittest
from datetime import date, datetime, timedelta
from types import SimpleNamespace

from teacher_analytics import build_learning_analytics


class TeacherLearningAnalyticsTests(unittest.TestCase):
    def test_aggregates_daily_and_subject_scores_without_student_fields(self):
        today = date(2026, 12, 2)
        rows = [
            SimpleNamespace(created_at=datetime(2026, 12, 2, 9), total=8, full=10, subject="数学", student_name="隐私"),
            SimpleNamespace(created_at=datetime(2026, 12, 2, 10), total=18, full=20, subject="数学", student_name="不输出"),
            SimpleNamespace(created_at=datetime(2026, 12, 1, 10), total=7, full=10, subject="英语", student_name="不输出"),
        ]
        result = build_learning_analytics(rows, today, 7)
        self.assertEqual(result["total_records"], 3)
        self.assertEqual(result["average"], 80.0)
        self.assertEqual(result["subjects"][0]["subject"], "数学")
        self.assertEqual(result["subjects"][0]["count"], 2)
        self.assertEqual(result["subjects"][0]["average"], 85.0)
        self.assertEqual(result["daily"][-1]["average"], 85.0)
        self.assertNotIn("student_name", str(result))

    def test_excludes_invalid_and_out_of_range_records(self):
        today = date(2026, 12, 2)
        rows = [
            SimpleNamespace(created_at=datetime(2026, 12, 2), total=12, full=10, subject="数学"),
            SimpleNamespace(created_at=datetime(2026, 12, 2), total=5, full=0, subject="数学"),
            SimpleNamespace(created_at=datetime(2026, 12, 2), total="bad", full=10, subject="数学"),
            SimpleNamespace(created_at=datetime(2026, 10, 1), total=8, full=10, subject="数学"),
        ]
        result = build_learning_analytics(rows, today, 30)
        self.assertEqual(result["total_records"], 0)
        self.assertIsNone(result["average"])
        self.assertEqual(result["subjects"], [])

    def test_period_is_clamped_and_daily_series_is_complete(self):
        today = date(2026, 12, 2)
        result = build_learning_analytics([], today, 500)
        self.assertEqual(result["days"], 90)
        self.assertEqual(len(result["daily"]), 90)
        self.assertEqual(result["daily"][0]["label"], (today - timedelta(days=89)).strftime("%m-%d"))

    def test_subject_names_are_bounded_and_empty_subject_is_grouped(self):
        today = date(2026, 12, 2)
        rows = [
            SimpleNamespace(created_at=datetime(2026, 12, 2), total=5, full=10, subject=""),
            SimpleNamespace(created_at=datetime(2026, 12, 2), total=7, full=10, subject="A" * 100),
        ]
        result = build_learning_analytics(rows, today, 7)
        self.assertIn("未分类", [row["subject"] for row in result["subjects"]])
        self.assertLessEqual(len(result["subjects"][1]["subject"]), 60)


if __name__ == "__main__":
    unittest.main()
