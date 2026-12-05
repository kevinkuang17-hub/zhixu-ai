import unittest

from tools.zhixu_website_worker import evaluate_feature_gap_resolution


def manifest_record(url, *, quality="usable", access="captured", controls=None):
    return {
        "source_url": url,
        "access_status": access,
        "quality": {"level": quality},
        "controls": [{"label": label} for label in (controls or [])],
    }


class FeatureGapResolutionTests(unittest.TestCase):
    def setUp(self):
        self.reference = {
            "records": [manifest_record("https://reference.example/learn", controls=["开始学习", "提交作业"])]
        }

    def test_all_expected_features_present_is_candidate_resolved_not_accepted(self):
        verification = {
            "records": [manifest_record("https://zhixu.example/study", controls=["开始学习", "提交作业"])]
        }
        result = evaluate_feature_gap_resolution(
            self.reference, verification,
            "https://reference.example/learn", "https://zhixu.example/study",
            "controls", ["开始学习", "提交作业"],
        )
        self.assertEqual(result["status"], "candidate_resolved")
        self.assertEqual(result["found_count"], 2)
        self.assertEqual(result["remaining_count"], 0)

    def test_partial_and_missing_features_are_separated(self):
        verification = {
            "records": [manifest_record("https://zhixu.example/study", controls=["开始学习"])]
        }
        result = evaluate_feature_gap_resolution(
            self.reference, verification,
            "https://reference.example/learn", "https://zhixu.example/study",
            "controls", ["开始学习", "提交作业"],
        )
        self.assertEqual(result["status"], "partially_resolved")
        self.assertEqual(result["remaining_features"], ["提交作业"])

    def test_low_quality_verification_is_inconclusive(self):
        verification = {
            "records": [manifest_record("https://zhixu.example/study", quality="poor", controls=["开始学习", "提交作业"])]
        }
        result = evaluate_feature_gap_resolution(
            self.reference, verification,
            "https://reference.example/learn", "https://zhixu.example/study",
            "controls", ["开始学习", "提交作业"],
        )
        self.assertEqual(result["status"], "inconclusive")

    def test_missing_verification_page_is_inconclusive(self):
        result = evaluate_feature_gap_resolution(
            self.reference, {"records": []},
            "https://reference.example/learn", "https://zhixu.example/study",
            "controls", ["开始学习"],
        )
        self.assertEqual(result["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
