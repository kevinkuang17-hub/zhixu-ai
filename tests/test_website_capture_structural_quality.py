"""Regression tests for Website Intelligence structural quality gating."""
import json
import tempfile
import unittest
from pathlib import Path

from tools.zhixu_website_worker import (
    assess_page_structural_quality,
    persist_capture_artifacts,
)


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

    def test_persisted_manifest_and_report_use_ingested_quality_status(self):
        # Mirrors the production false-positive: 120 text blocks and 22,323 chars,
        # but no rendered DOM evidence and source-code fragments in visible text.
        blocks = [
            "宠物成长档案 / 社区成长档案",
            "const PET_RESOURCES_URL = 'https://example.invalid/api'; const state = {};",
            "const CATEGORIES_MAP = { pets: [], rewards: [] };",
            "function renderPets() { const root = document.querySelector('#pets-grid');",
            "root.innerHTML = items.map((item) => { return {name: item.name}; });",
            "return state; };",
        ] + [f"visible text block {index}" for index in range(114)]
        record = {
            "source_url": "https://example.test/pets/archive",
            "title": "宠物成长档案 / 社区成长档案",
            "access_status": "captured",
            "text_blocks": blocks,
            "readiness": {"body_text_length": 22323, "document_height": 1000, "image_count": 0},
            "headings": [], "sections": [], "links": [], "navigation": [],
            "controls": [], "pagination": [], "dom_elements": [], "asset_metadata": [],
        }
        manifest = {"created_at": "2026-12-05T09:33:07Z", "records": [record]}
        job = {
            "job_key": "WSI-C9436FD61FA6636B",
            "target_origin": "https://example.test",
            "trigger_type": "manual",
        }

        with tempfile.TemporaryDirectory() as directory:
            attempt_dir = Path(directory)
            report = persist_capture_artifacts(attempt_dir, job, manifest)
            persisted_manifest = json.loads((attempt_dir / "manifest.json").read_text(encoding="utf-8"))
            persisted_report = json.loads((attempt_dir / "capture_report.json").read_text(encoding="utf-8"))

        self.assertEqual("capture_incomplete", persisted_manifest["records"][0]["access_status"])
        self.assertEqual("incomplete", persisted_manifest["records"][0]["quality"]["level"])
        self.assertEqual(0, persisted_report["result"]["usable_pages"])
        self.assertEqual(1, persisted_report["result"]["incomplete_pages"])
        self.assertEqual({"capture_incomplete": 1}, persisted_report["result"]["status_counts"])
        self.assertEqual(1, persisted_report["quality"]["quality_level_counts"]["incomplete"])
        self.assertEqual(report, persisted_report)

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
