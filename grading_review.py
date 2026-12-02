"""Strict score validation for teacher-side manual grading review."""

import math


def normalize_review_score(value, full_score):
    """Return a bounded finite score or a stable validation error."""
    try:
        score = float(value)
        full = float(full_score)
    except (TypeError, ValueError, OverflowError):
        return None, "invalid_score"
    if not math.isfinite(score) or not math.isfinite(full):
        return None, "invalid_score"
    if full <= 0 or score < 0 or score > full:
        return None, "score_out_of_range"
    return round(score, 3), None
