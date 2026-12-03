import ast
import unittest
from pathlib import Path
from datetime import date

from zhixu_pet_archive import (
    build_month_calendar,
    parse_archive_day,
    parse_archive_month,
)


ROOT = Path(__file__).resolve().parents[1]


def function_source(source, name):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(source, node)
    raise AssertionError("missing function: " + name)


class PetGrowthCalendarTests(unittest.TestCase):
    def test_month_parser_defaults_invalid_and_clamps_future_months(self):
        today = date(2026, 12, 3)
        self.assertEqual(parse_archive_month("2026-11", today), date(2026, 11, 1))
        self.assertEqual(parse_archive_month("not-a-month", today), date(2026, 12, 1))
        self.assertEqual(parse_archive_month("2026-13", today), date(2026, 12, 1))
        self.assertEqual(parse_archive_month("2027-01", today), date(2026, 12, 1))
        self.assertEqual(parse_archive_month("1999-12", today), date(2026, 12, 1))

    def test_day_filter_must_be_real_in_month_and_not_future(self):
        month = date(2026, 12, 1)
        today = date(2026, 12, 3)
        self.assertEqual(parse_archive_day("2026-12-02", month, today), date(2026, 12, 2))
        self.assertIsNone(parse_archive_day("2026-12-04", month, today))
        self.assertIsNone(parse_archive_day("2026-11-30", month, today))
        self.assertIsNone(parse_archive_day("2026-02-30", month, today))
        self.assertIsNone(parse_archive_day("2026-12-2", month, today))

    def test_calendar_is_monday_first_and_uses_real_daily_aggregates(self):
        calendar = build_month_calendar(
            date(2026, 12, 1),
            [
                (date(2026, 12, 2), 2, 3),
                (date(2026, 12, 4), 1, 1),
                (date(2026, 11, 30), 99, 99),
                ("invalid", 50, 50),
            ],
            date(2026, 12, 3),
            selected_day=date(2026, 12, 2),
        )
        self.assertEqual(calendar["weekdays"], ("一", "二", "三", "四", "五", "六", "日"))
        self.assertIsNone(calendar["cells"][0]["day"])
        day_two = next(item for item in calendar["cells"] if item.get("day") == 2)
        day_four = next(item for item in calendar["cells"] if item.get("day") == 4)
        self.assertTrue(day_two["is_selected"])
        self.assertEqual(day_two["event_count"], 2)
        self.assertEqual(day_two["experience"], 3)
        self.assertTrue(day_four["is_future"])
        self.assertEqual(calendar["event_count"], 3)
        self.assertEqual(calendar["experience"], 4)
        self.assertEqual(calendar["active_days"], 2)
        self.assertEqual(calendar["next_month"], None)
        self.assertEqual(calendar["previous_month"], "2026-11")

    def test_calendar_handles_leap_year_and_future_month_navigation(self):
        calendar = build_month_calendar(
            date(2028, 2, 1), [], date(2028, 2, 1)
        )
        self.assertEqual(sum(1 for item in calendar["cells"] if item["day"]), 29)
        self.assertEqual(calendar["month_label"], "2028年02月")
        self.assertEqual(calendar["next_month"], None)


class PetGrowthCalendarRouteContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.template = (ROOT / "templates" / "student_pet_archive.html").read_text(encoding="utf-8")
        cls.route = function_source(cls.sys_source, "student_pet_archive")

    def test_archive_calendar_is_scoped_to_authenticated_student_and_school(self):
        self.assertIn("_student_pet_context()", self.route)
        self.assertIn("student_id=student.id, school_id=school.id", self.route)
        self.assertIn("ZhixuStudentPetEvent.student_id == student.id", self.route)
        self.assertIn("ZhixuStudentPetEvent.school_id == school.id", self.route)
        self.assertNotIn("request.args.get('student_id')", self.route)

    def test_calendar_aggregates_only_real_mysql_event_rows(self):
        self.assertIn("func.date(ZhixuStudentPetEvent.created_at)", self.route)
        self.assertIn("func.count(ZhixuStudentPetEvent.id)", self.route)
        self.assertIn("func.sum(ZhixuStudentPetEvent.experience_delta)", self.route)
        self.assertIn("build_month_calendar(month_start, daily_rows, today, selected_day)", self.route)
        self.assertIn("parse_archive_month(request.args.get('month'), today)", self.route)
        self.assertIn("parse_archive_day(request.args.get('day'), month_start, today)", self.route)

    def test_day_filter_is_bounded_and_timeline_remains_paginated(self):
        self.assertIn("event_query = event_query.filter(", self.route)
        self.assertIn("day_start + timedelta(days=1)", self.route)
        self.assertIn(".offset((page - 1) * 20).limit(20)", self.route)
        self.assertIn("total_record_count=total_record_count", self.route)
        self.assertIn("previous_page_url=url_for(", self.route)
        self.assertIn("next_page_url=url_for(", self.route)

    def test_calendar_has_month_navigation_real_event_counts_and_accessible_day_links(self):
        for token in (
            "成长日历", "calendar.month_label", "calendar.previous_month",
            "calendar.next_month", "calendar.event_count", "calendar.active_days",
            "calendar.experience", "cell.event_count", "cell.date",
            "selected_day_label", "查看全部成长历程",
            'aria-label="切换月份"', 'aria-label="成长档案分页"',
        ):
            self.assertIn(token, self.template)
        self.assertIn("没有记录的日期不代表失败或落后", self.template)
        self.assertIn("不因休息、请假或暂时离开而受到惩罚", self.template)

    def test_calendar_does_not_add_a_second_pet_business_schema(self):
        models = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        self.assertNotIn("class ZhixuStudentPetCalendar", models)
        self.assertNotIn("class ZhixuStudentPetAchievement", models)


if __name__ == "__main__":
    unittest.main()
