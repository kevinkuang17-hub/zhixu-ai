"""Aggregate-only teacher learning analytics; never expose student identifiers."""

from collections import defaultdict
from datetime import timedelta


def build_learning_analytics(records, today, days=30):
    """Summarize grading records into subject and daily aggregates."""
    days = max(7, min(int(days or 30), 90))
    start = today - timedelta(days=days - 1)
    daily = {start + timedelta(days=i): {"count": 0, "score_sum": 0.0} for i in range(days)}
    subjects = defaultdict(lambda: {"count": 0, "score_sum": 0.0})
    valid = 0

    for row in records:
        created = getattr(row, "created_at", None)
        if not created:
            continue
        day = created.date() if hasattr(created, "date") else created
        if day not in daily:
            continue
        try:
            score = float(getattr(row, "total", 0))
            full = float(getattr(row, "full", 0))
        except (TypeError, ValueError):
            continue
        if full <= 0 or score < 0 or score > full:
            continue
        percent = max(0.0, min(100.0, score * 100.0 / full))
        subject = (str(getattr(row, "subject", "") or "未分类").strip()[:60] or "未分类")
        daily[day]["count"] += 1
        daily[day]["score_sum"] += percent
        subjects[subject]["count"] += 1
        subjects[subject]["score_sum"] += percent
        valid += 1

    daily_rows = []
    for day, stats in daily.items():
        count = stats["count"]
        daily_rows.append({
            "label": day.strftime("%m-%d"),
            "count": count,
            "average": round(stats["score_sum"] / count, 1) if count else None,
        })

    subject_rows = []
    for name, stats in subjects.items():
        count = stats["count"]
        subject_rows.append({
            "subject": name,
            "count": count,
            "average": round(stats["score_sum"] / count, 1) if count else 0.0,
        })
    subject_rows.sort(key=lambda x: (-x["count"], x["subject"]))

    overall_count = sum(x["count"] for x in daily.values())
    overall_sum = sum(x["score_sum"] for x in daily.values())
    return {
        "days": days,
        "total_records": valid,
        "average": round(overall_sum / overall_count, 1) if overall_count else None,
        "daily": daily_rows,
        "subjects": subject_rows[:10],
    }
