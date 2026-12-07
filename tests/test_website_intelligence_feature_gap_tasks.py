import unittest

from tools.reference_site_capture import generate_feature_gap_tasks


class FeatureGapTaskGenerationTests(unittest.TestCase):
    def setUp(self):
        self.report = {
            "source_page_count": 2,
            "target_page_count": 1,
            "pages": [
                {
                    "source_url": "https://reference.example/learn",
                    "source_title": "学习中心",
                    "target_url": "https://zhixu.example/study",
                    "target_title": "学习中心",
                    "match_confidence": 0.92,
                    "match_reason": "same_title",
                    "status": "matched",
                    "target_capture_incomplete": False,
                    "feature_gaps": {
                        "headings": {"missing": []},
                        "sections": {"missing": []},
                        "navigation": {"missing": []},
                        "controls": {"source_count": 8, "matched_count": 6, "missing": ["开始学习", "提交作业"]},
                        "assets": {"missing": []},
                        "modules": {"missing": []},
                    },
                },
                {
                    "source_url": "https://reference.example/community",
                    "source_title": "成长社区",
                    "target_url": None,
                    "target_title": None,
                    "match_confidence": 0,
                    "match_reason": "unmatched",
                    "status": "missing_target_page",
                    "target_capture_incomplete": False,
                    "feature_gaps": {},
                },
            ],
        }

    def test_matched_page_creates_only_the_missing_feature_field_task(self):
        result = generate_feature_gap_tasks(self.report, "WSI-SOURCE-01", "WSI-TARGET-01")
        self.assertEqual(result["task_count"], 2)
        feature = next(item for item in result["tasks"] if item["gap_field"] == "controls")
        self.assertEqual(feature["expected_features"], ["开始学习", "提交作业"])
        self.assertEqual(feature["source_job_key"], "WSI-SOURCE-01")
        self.assertEqual(feature["target_job_key"], "WSI-TARGET-01")
        self.assertEqual(feature["target_url"], "https://zhixu.example/study")
        self.assertEqual(feature["status"], "needs_review")
        self.assertTrue(feature["requires_mapping_confirmation"])
        self.assertEqual({
            "field": "controls",
            "source_count": 8,
            "matched_count": 6,
            "missing_count": 2,
            "expected_features": ["开始学习", "提交作业"],
        }, feature["evidence"]["comparison_dimension"])

    def test_comparison_counts_are_bounded_and_malformed_values_do_not_break_task_generation(self):
        report = {
            "pages": [{
                "source_url": "https://reference.example/study",
                "target_url": "https://zhixu.example/study",
                "status": "matched",
                "match_confidence": 0.95,
                "match_reason": "same_path",
                "feature_gaps": {
                    "controls": {
                        "source_count": "not-a-number",
                        "matched_count": -5,
                        "missing": ["提交作业"],
                    },
                },
            }],
        }
        result = generate_feature_gap_tasks(report, "WSI-SOURCE-01", "WSI-TARGET-01")
        dimension = result["tasks"][0]["evidence"]["comparison_dimension"]
        self.assertEqual(0, dimension["source_count"])
        self.assertEqual(0, dimension["matched_count"])
        self.assertEqual(1, dimension["missing_count"])

    def test_missing_target_page_becomes_manual_mapping_task_not_a_false_feature_gap(self):
        result = generate_feature_gap_tasks(self.report, "WSI-SOURCE-01", "WSI-TARGET-01")
        mapping = next(item for item in result["tasks"] if item["gap_field"] == "page_mapping")
        self.assertEqual(mapping["task_type"], "page_mapping_review")
        self.assertEqual(mapping["target_url"], "")
        self.assertEqual(mapping["expected_features"], [])
        self.assertTrue(mapping["requires_mapping_confirmation"])
        self.assertIn("人工确认", mapping["acceptance_criteria"][-1])

    def test_task_keys_are_deterministic_and_change_with_target_job(self):
        first = generate_feature_gap_tasks(self.report, "WSI-SOURCE-01", "WSI-TARGET-01")
        again = generate_feature_gap_tasks(self.report, "WSI-SOURCE-01", "WSI-TARGET-01")
        other = generate_feature_gap_tasks(self.report, "WSI-SOURCE-01", "WSI-TARGET-02")
        self.assertEqual([x["task_id"] for x in first["tasks"]], [x["task_id"] for x in again["tasks"]])
        self.assertNotEqual([x["task_id"] for x in first["tasks"]], [x["task_id"] for x in other["tasks"]])

    def test_same_path_match_does_not_require_manual_mapping_confirmation(self):
        report = {
            "pages": [{
                "source_url": "https://reference.example/study",
                "source_title": "学习中心",
                "target_url": "https://zhixu.example/study",
                "target_title": "学习中心",
                "match_confidence": 0.96,
                "match_reason": "same_path",
                "status": "matched",
                "feature_gaps": {"controls": {"missing": ["开始学习"]}},
            }]
        }
        result = generate_feature_gap_tasks(report, "WSI-SOURCE-01", "WSI-TARGET-01")
        self.assertEqual(result["task_count"], 1)
        self.assertFalse(result["tasks"][0]["requires_mapping_confirmation"])

    def test_asset_feature_values_include_component_level_relationships(self):
        from tools.reference_site_capture import _feature_values
        source = {
            "asset_metadata": [{
                "asset_type": "image",
                "component_refs": [{
                    "component_id": "component-1",
                    "component_type": "section",
                    "component_label": "Featured products",
                    "component_heading": "Featured products",
                    "reference_count": 2,
                }],
            }],
        }
        values = _feature_values(source, "assets")
        self.assertIn("component_type|section", values)
        self.assertIn("component_label|featured products", values)
        self.assertIn("component_heading|featured products", values)
        self.assertIn(
            "component_context|image|section|featured products",
            values,
        )

    def test_generated_asset_gap_task_requires_component_placement_review(self):
        report = {
            "source_page_count": 1,
            "target_page_count": 1,
            "pages": [{
                "source_url": "https://reference.example/catalog",
                "source_title": "Catalog",
                "target_url": "https://zhixu.example/catalog",
                "target_title": "Catalog",
                "match_confidence": 0.96,
                "match_reason": "same_path",
                "status": "matched",
                "feature_gaps": {
                    "assets": {
                        "missing": [
                            "component_context|image|section|featured products"
                        ]
                    }
                },
            }],
        }
        result = generate_feature_gap_tasks(report, "WSI-SOURCE-01", "WSI-TARGET-01")
        task = next(item for item in result["tasks"] if item["gap_field"] == "assets")
        self.assertTrue(any("对应页面组件" in item for item in task["acceptance_criteria"]))
        self.assertIn("component_context|image|section|featured products", task["expected_features"])

    def test_asset_component_comparison_exposes_structured_source_and_target_evidence(self):
        from tools.reference_site_capture import compare_site_features
        source = {
            "source_url": "https://reference.example/catalog",
            "title": "Catalog", "access_status": "captured",
            "asset_metadata": [{
                "asset_type": "image", "extension": "webp",
                "component_refs": [{
                    "component_type": "section", "component_label": "Hero",
                    "component_heading": "Featured collection", "reference_count": 2,
                }],
            }],
        }
        target = {
            "source_url": "https://zhixu.example/catalog",
            "title": "Catalog", "access_status": "captured",
            "asset_metadata": [{
                "asset_type": "image", "extension": "png",
                "component_refs": [{
                    "component_type": "section", "component_label": "Products",
                    "component_heading": "Product grid", "reference_count": 1,
                }],
            }],
        }
        report = compare_site_features({"records": [source]}, {"records": [target]})
        evidence = report["pages"][0]["feature_gaps"]["assets"]["component_evidence"]
        self.assertEqual("Featured collection", evidence["source"][0]["component_heading"])
        self.assertEqual("Product grid", evidence["target"][0]["component_heading"])
        self.assertEqual("Featured collection", evidence["missing"][0]["component_heading"])

    def test_asset_gap_task_carries_structured_component_evidence(self):
        from tools.reference_site_capture import compare_site_features
        source = {
            "source_url": "https://reference.example/catalog",
            "title": "Catalog", "access_status": "captured",
            "asset_metadata": [{
                "asset_type": "image",
                "component_refs": [{
                    "component_type": "section", "component_label": "Hero",
                    "component_heading": "Featured collection", "reference_count": 2,
                }],
            }],
        }
        target = {
            "source_url": "https://zhixu.example/catalog",
            "title": "Catalog", "access_status": "captured",
            "asset_metadata": [{
                "asset_type": "image",
                "component_refs": [{
                    "component_type": "section", "component_label": "Products",
                    "component_heading": "Product grid", "reference_count": 1,
                }],
            }],
        }
        report = compare_site_features({"records": [source]}, {"records": [target]})
        tasks = generate_feature_gap_tasks(report, "WSI-SOURCE-01", "WSI-TARGET-01")
        task = next(item for item in tasks["tasks"] if item["gap_field"] == "assets")
        self.assertEqual("Featured collection", task["evidence"]["asset_component_evidence"][0]["component_heading"])

    def test_invalid_job_key_is_rejected(self):
        with self.assertRaises(ValueError):
            generate_feature_gap_tasks(self.report, "../bad", "WSI-TARGET-01")


if __name__ == "__main__":
    unittest.main()
