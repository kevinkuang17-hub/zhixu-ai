import unittest

from tools.zhixu_website_worker import evaluate_feature_gap_resolution, evaluate_page_mapping_resolution


def manifest_record(url, *, quality="usable", access="captured", controls=None, assets=None):
    return {
        "source_url": url,
        "access_status": access,
        "quality": {"level": quality},
        "controls": [{"label": label} for label in (controls or [])],
        "asset_metadata": assets or [],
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

    def test_asset_component_gap_resolution_requires_the_correct_page_region(self):
        expected = ["component_context|image|section|featured collection"]
        reference = {
            "records": [manifest_record(
                "https://reference.example/catalog",
                assets=[{"asset_type": "image", "component_refs": [{
                    "component_type": "section", "component_heading": "Featured collection",
                }]}],
            )]
        }
        correct_target = {
            "records": [manifest_record(
                "https://zhixu.example/catalog",
                assets=[{"asset_type": "image", "component_refs": [{
                    "component_type": "section", "component_heading": "Featured collection",
                }]}],
            )]
        }
        wrong_region_target = {
            "records": [manifest_record(
                "https://zhixu.example/catalog",
                assets=[{"asset_type": "image", "component_refs": [{
                    "component_type": "section", "component_heading": "Product grid",
                }]}],
            )]
        }
        resolved = evaluate_feature_gap_resolution(
            reference, correct_target,
            "https://reference.example/catalog", "https://zhixu.example/catalog",
            "assets", expected,
        )
        missing = evaluate_feature_gap_resolution(
            reference, wrong_region_target,
            "https://reference.example/catalog", "https://zhixu.example/catalog",
            "assets", expected,
        )
        self.assertEqual("candidate_resolved", resolved["status"])
        self.assertEqual(1, resolved["component_asset_verification"]["found_count"])
        self.assertEqual("still_missing", missing["status"])
        self.assertEqual(1, missing["component_asset_verification"]["remaining_count"])
        self.assertIn("component_context|image|section|featured collection",
                      missing["component_asset_verification"]["remaining_evidence"])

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

    def test_manually_confirmed_target_route_is_candidate_resolved_when_usable(self):
        verification = {
            "records": [{
                "source_url": "https://zhixu.example/community",
                "title": "成长社区",
                "access_status": "captured",
                "quality": {"level": "usable"},
            }]
        }
        result = evaluate_page_mapping_resolution(
            verification, "https://zhixu.example/community"
        )
        self.assertEqual(result["status"], "candidate_resolved")
        self.assertEqual(result["found_count"], 1)

    def test_target_route_with_poor_quality_is_inconclusive(self):
        verification = {
            "records": [{
                "source_url": "https://zhixu.example/community",
                "access_status": "captured",
                "quality": {"level": "poor"},
            }]
        }
        result = evaluate_page_mapping_resolution(
            verification, "https://zhixu.example/community"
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
