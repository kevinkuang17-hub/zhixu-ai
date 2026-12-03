"""Pure calendar helpers for the school-student pet growth archive."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta


WEEKDAY_LABELS = ("一", "二", "三", "四", "五", "六", "日")


def _as_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value[:10])
        except (TypeError, ValueError):
            return None
    return None


def parse_archive_month(value: str | None, today: date | datetime) -> date:
    """Return the first day of a valid past/current month; never allow future months."""
    today_value = _as_date(today)
    if today_value is None:
        raise ValueError("today must be a date")
    current_month = date(today_value.year, today_value.month, 1)
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}", value.strip()):
        return current_month
    try:
        parsed = date.fromisoformat(value.strip() + "-01")
    except ValueError:
        return current_month
    if parsed < date(2000, 1, 1) or parsed > current_month:
        return current_month
    return parsed


def parse_archive_day(
    value: str | None, month_start: date, today: date | datetime
) -> date | None:
    """Accept a real date only when it belongs to the selected month and is not future."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value.strip()):
        return None
    try:
        selected = date.fromisoformat(value.strip())
    except ValueError:
        return None
    today_value = _as_date(today)
    if today_value is None:
        return None
    if selected.year != month_start.year or selected.month != month_start.month:
        return None
    if selected > today_value:
        return None
    return selected


def build_month_calendar(
    month_start: date,
    daily_rows,
    today: date | datetime,
    selected_day: date | None = None,
) -> dict:
    """Build a Monday-first calendar using only real event aggregates."""
    if not isinstance(month_start, date) or month_start.day != 1:
        raise ValueError("month_start must be the first day of a month")
    today_value = _as_date(today)
    if today_value is None:
        raise ValueError("today must be a date")
    next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
    day_stats: dict[int, dict[str, int]] = {}
    for row in daily_rows or ():
        if len(row) < 3:
            continue
        event_day = _as_date(row[0])
        if event_day is None or event_day.year != month_start.year or event_day.month != month_start.month:
            continue
        day = event_day.day
        current = day_stats.setdefault(day, {"event_count": 0, "experience": 0})
        current["event_count"] += max(0, int(row[1] or 0))
        current["experience"] += max(0, int(row[2] or 0))

    cells = [{"day": None, "date": None} for _ in range(month_start.weekday())]
    for day in range(1, (next_month - month_start).days + 1):
        event_day = month_start.replace(day=day)
        stats = day_stats.get(day, {"event_count": 0, "experience": 0})
        cells.append({
            "day": day,
            "date": event_day.isoformat(),
            "event_count": stats["event_count"],
            "experience": stats["experience"],
            "is_today": event_day == today_value,
            "is_future": event_day > today_value,
            "is_selected": event_day == selected_day,
        })
    while len(cells) % 7:
        cells.append({"day": None, "date": None})

    month_event_count = sum(item["event_count"] for item in day_stats.values())
    month_experience = sum(item["experience"] for item in day_stats.values())
    current_month = date(today_value.year, today_value.month, 1)
    return {
        "month_start": month_start.isoformat(),
        "month_key": month_start.strftime("%Y-%m"),
        "month_label": month_start.strftime("%Y年%m月"),
        "previous_month": (month_start - timedelta(days=1)).strftime("%Y-%m"),
        "next_month": next_month.strftime("%Y-%m") if next_month <= current_month else None,
        "weekdays": WEEKDAY_LABELS,
        "cells": cells,
        "active_days": sum(1 for item in day_stats.values() if item["event_count"] > 0),
        "event_count": month_event_count,
        "experience": month_experience,
    }


GROWTH_BADGE_DEFINITIONS = (
    {
        "code": "first_footprint",
        "title": "初次相遇",
        "description": "留下第一条真实成长记录",
        "icon": "🐾",
        "metric": "event_count",
        "target": 1,
    },
    {
        "code": "warm_greetings",
        "title": "温暖问候",
        "description": "累计完成 5 次自愿问候",
        "icon": "💛",
        "metric": "greeting_count",
        "target": 5,
    },
    {
        "code": "teacher_encouragement",
        "title": "收到鼓励",
        "description": "记录一次来自老师的正向鼓励",
        "icon": "🌟",
        "metric": "encouragement_count",
        "target": 1,
    },
    {
        "code": "growth_companion",
        "title": "成长伙伴",
        "description": "累计留下 10 条成长记录",
        "icon": "📖",
        "metric": "event_count",
        "target": 10,
    },
    {
        "code": "experience_collector",
        "title": "经验收藏家",
        "description": "累计获得 50 点成长经验",
        "icon": "✨",
        "metric": "experience_total",
        "target": 50,
    },
)


def _nonnegative_int(value) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError, OverflowError):
        return 0


def build_growth_badges(
    event_count=0,
    experience_total=0,
    greeting_count=0,
    encouragement_count=0,
) -> list[dict]:
    """Derive non-rewarding growth badges only from the student's real ledger/profile."""
    metrics = {
        "event_count": _nonnegative_int(event_count),
        "experience_total": _nonnegative_int(experience_total),
        "greeting_count": _nonnegative_int(greeting_count),
        "encouragement_count": _nonnegative_int(encouragement_count),
    }
    badges = []
    for definition in GROWTH_BADGE_DEFINITIONS:
        current = metrics[definition["metric"]]
        target = definition["target"]
        progress = min(current, target)
        badges.append({
            **definition,
            "current": current,
            "progress": progress,
            "progress_percent": int(progress * 100 / target),
            "progress_label": f"{progress}/{target}",
            "unlocked": current >= target,
        })
    return badges


def build_growth_report(
    period_start,
    period_end,
    daily_rows,
    event_type_rows,
    today,
    label="成长报告",
) -> dict:
    """Summarize real event aggregates for a bounded period without streaks or ranking."""
    start = _as_date(period_start)
    end = _as_date(period_end)
    today_value = _as_date(today)
    if start is None or end is None or today_value is None or end <= start:
        raise ValueError("valid period dates and today are required")

    event_count = 0
    experience = 0
    active_days = 0
    for row in daily_rows or ():
        if len(row) < 3:
            continue
        event_day = _as_date(row[0])
        if event_day is None or event_day < start or event_day >= end:
            continue
        count = _nonnegative_int(row[1])
        event_count += count
        experience += _nonnegative_int(row[2])
        if count > 0:
            active_days += 1

    event_types = {}
    for row in event_type_rows or ():
        if len(row) < 2:
            continue
        event_type = str(row[0] or "").strip()
        if event_type:
            event_types[event_type] = _nonnegative_int(row[1])

    range_end = min(end - timedelta(days=1), today_value)
    if range_end < start:
        range_end = start
    return {
        "label": str(label or "成长报告"),
        "range_label": f"{start.isoformat()} — {range_end.isoformat()}",
        "event_count": event_count,
        "active_days": active_days,
        "experience": experience,
        "greeting_count": event_types.get("greeting", 0),
        "teacher_encouragement_count": event_types.get("teacher_encouragement", 0),
    }
