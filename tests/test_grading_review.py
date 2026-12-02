import unittest

from grading_review import normalize_review_score


class GradingReviewValidationTests(unittest.TestCase):
    def test_accepts_valid_integer_and_decimal_scores(self):
        self.assertEqual(normalize_review_score("86", 100), (86.0, None))
        self.assertEqual(normalize_review_score(12.34567, 20), (12.346, None))

    def test_rejects_negative_and_over_maximum_scores(self):
        self.assertEqual(normalize_review_score(-1, 100)[1], "score_out_of_range")
        self.assertEqual(normalize_review_score(101, 100)[1], "score_out_of_range")
        self.assertEqual(normalize_review_score(1, 0)[1], "score_out_of_range")

    def test_rejects_nan_and_infinity(self):
        self.assertEqual(normalize_review_score(float("nan"), 100)[1], "invalid_score")
        self.assertEqual(normalize_review_score(float("inf"), 100)[1], "invalid_score")
        self.assertEqual(normalize_review_score(1, float("inf"))[1], "invalid_score")

    def test_rejects_non_numeric_values(self):
        self.assertEqual(normalize_review_score("abc", 100)[1], "invalid_score")
        self.assertEqual(normalize_review_score(None, 100)[1], "invalid_score")


if __name__ == "__main__":
    unittest.main()
