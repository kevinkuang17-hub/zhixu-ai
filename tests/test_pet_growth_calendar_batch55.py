import unittest
from datetime import date

from zhixu_pet_archive import (
    build_month_calendar,
    parse_archive_day,
    parse_archive_month,
)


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


if __name__ == "__main__":
    unittest.main()
