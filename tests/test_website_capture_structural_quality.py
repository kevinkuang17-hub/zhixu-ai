"""Regression tests for Website Intelligence structural quality gating."""
import unittest

from tools.zhixu_website_worker import assess_page_structural_quality


class WebsiteCaptureStructuralQualityTests(unittest.TestCase):
    def test_script_text_without_rendered_dom_is_incomplete(self):
        record = {
            "title": "宠物成长档案 / 社区成长档案",
            "text_blocks": [
                "const PET_RESOURCES_URL = 'https://example.invalid/api'; const state = {};",
                "function renderPets() { const root = document.querySelector('#pets-grid');",
                "root.innerHTML = items.map((item) => { return {name: item.name}; });",
                "return state; };",
            ],
            "dom_elements": [],
            "sections": [],
            "headings": [],
            "links": [],
            "controls": [],
            "asset_metadata": [],
            "readiness": {"body_text_length": 22323},
        }
        quality = assess_page_structural_quality(record)
        self.assertEqual("incomplete", quality["level"])
        self.assertTrue(quality["evidence"]["source_payload_detected"])
        self.assertEqual(0, quality["evidence"]["structural_count"])

    def test_rendered_page_with_structure_and_visible_content_is_usable(self):
        record = {
            "title": "Pet Archive",
            "text_blocks": ["Pet archive", "Growth stages", "Community archive"],
            "headings": ["Pet archive"],
            "sections": [{"tag": "main", "heading": "Pet archive"}],
            "links": [{"label": "Community", "href": "/community"}],
            "dom_elements": [
                {"node_index": 0, "tag": "main"},
                {"node_index": 1, "tag": "section"},
                {"node_index": 2, "tag": "a"},
            ],
            "controls": [],
            "asset_metadata": [],
            "readiness": {"body_text_length": 240},
        }
        quality = assess_page_structural_quality(record)
        self.assertEqual("usable", quality["level"])
        self.assertEqual("structural_evidence_v2", quality["assessment_version"])

    def test_text_only_page_is_not_full_layout_capture(self):
        record = {
            "title": "Information",
            "text_blocks": ["A" * 200, "More text", "Additional text"],
            "readiness": {"body_text_length": 240},
        }
        quality = assess_page_structural_quality(record)
        self.assertEqual("incomplete", quality["level"])
        self.assertIn("结构", quality["reason"])


if __name__ == "__main__":
    unittest.main()
