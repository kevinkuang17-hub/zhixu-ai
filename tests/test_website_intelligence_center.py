import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

from tools.reference_site_capture import (
    allowed_url,
    classify_interaction,
    compare_manifests,
    generate_development_tasks,
    normalize_url,
    origin,
    redact_metadata,
    redact_route_url,
    safe_filename,
)


class WebsiteIntelligencePolicyTests(unittest.TestCase):
    def test_url_normalization_and_secret_query_removal(self):
        self.assertEqual(
            normalize_url("https://EXAMPLE.com/pet?tab=gallery&session_token=secret&student_id=42#top"),
            "https://EXAMPLE.com/pet?tab=gallery",
        )
        for value in ("file:///etc/passwd", "javascript:alert(1)", "https://user:pass@example.com"):
            with self.assertRaises(ValueError):
                normalize_url(value)

    def test_route_metadata_masks_record_ids(self):
        self.assertEqual(
            redact_route_url("https://example.com/student/12345/pet?class_id=8&tab=gallery"),
            "https://example.com/student/{id}/pet?tab=gallery",
        )

    def test_origin_and_path_allowlist(self):
        allowed = {origin("https://example.com")}
        self.assertTrue(allowed_url("https://example.com/pets/list", allowed, ("/pets",)))
        self.assertFalse(allowed_url("https://evil.example/pets", allowed, ("/pets",)))
        self.assertFalse(allowed_url("https://example.com/admin", allowed, ("/pets",)))
        self.assertFalse(allowed_url("https://example.com.evil.test/pets", allowed, ("/pets",)))

    def test_sensitive_fields_removed_and_identifiers_redacted(self):
        source = {
            "title": "Pet Center",
            "session_token": "secret",
            "controls": [{"label": "Search", "email_hint": "x@example.com"}],
            "phone": "5555555555",
        }
        cleaned = redact_metadata(source)
        self.assertEqual(cleaned, {
            "title": "Pet Center",
            "controls": [{"label": "Search"}],
        })

    def test_only_low_risk_ui_controls_are_probeable(self):
        safe, reason = classify_interaction({
            "tag": "button", "label": "更多详情", "type": "button"
        })
        self.assertTrue(safe)
        self.assertEqual(reason, "allowlisted_read_only_label")
        safe_history, history_reason = classify_interaction({"tag": "button", "label": "兑换记录", "type": "button"})
        self.assertFalse(safe_history)
        self.assertEqual(history_reason, "manual_review_required")
        safe_tab, _ = classify_interaction({"tag": "a", "role": "tab", "label": "成长档案"})
        self.assertTrue(safe_tab)
        safe_modal, _ = classify_interaction({"tag": "a", "label": "更多", "toggle": "modal"})
        self.assertTrue(safe_modal)
        for item in (
            {"tag": "button", "label": "确认兑换", "type": "button"},
            {"tag": "button", "label": "开始 PK", "type": "button"},
            {"tag": "button", "label": "保存设置", "type": "submit"},
            {"tag": "button", "label": "展开", "inside_form": True},
            {"tag": "a", "label": "查看详情"},
        ):
            safe, _ = classify_interaction(item)
            self.assertFalse(safe)

    def test_stable_safe_filename(self):
        self.assertEqual(safe_filename("https://example.com/pet"), safe_filename("https://example.com/pet"))
        self.assertNotEqual(safe_filename("https://example.com/pet"), safe_filename("https://example.com/shop"))

    def test_manifest_diff_reports_page_and_control_changes(self):
        old = {"created_at": "old", "records": [{
            "source_url": "https://example.com/pet", "title": "Pet",
            "sections": [{"heading": "My pet"}], "controls": [{"label": "Gallery"}],
            "links": [], "asset_metadata": [], "captured_states": [],
        }]}
        new = {"created_at": "new", "records": [{
            "source_url": "https://example.com/pet", "title": "Pet",
            "sections": [{"heading": "Growth"}], "controls": [{"label": "Archive"}],
            "links": [], "asset_metadata": [], "captured_states": [],
        }, {
            "source_url": "https://example.com/shop", "access_status": "captured",
        }]}
        diff = compare_manifests(new, old)
        self.assertEqual(diff["summary"], {
            "added": 1, "removed": 0, "changed": 1, "unchanged": 0,
            "layout_changed": 0,
            "states_added": 0, "states_removed": 0, "states_changed": 0,
        })
        self.assertEqual(diff["changed"][0]["added_controls"], ["Archive"])
        self.assertEqual(diff["changed"][0]["removed_headings"], ["My pet"])

    def test_url_first_preflight_distinguishes_new_expired_and_out_of_scope_targets(self):
        template = (ROOT / "templates" / "zhixu" / "website_intelligence.html").read_text(encoding="utf-8")
        self.assertIn("URL 自动识别与采集计划", template)
        self.assertIn('id="wsi-url-preflight"', template)
        self.assertIn("function renderUrlPreflight", template)
        self.assertIn("const existingTarget=targetRecords.find(item=>item.origin===url.origin)", template)
        self.assertIn("已登记 · 需重新授权", template)
        self.assertIn("新站点 · 需授权登记", template)
        self.assertIn("已登记 · 路径超出授权范围", template)
        self.assertIn("不会自动扩大范围", template)
        self.assertIn("function safePlanUrl", template)
        self.assertIn("clean.searchParams.delete(key)", template)
        self.assertIn('name="screenshots_enabled" type="checkbox"', template)
        self.assertIn("screenshots_enabled:data.get('screenshots_enabled')==='on'", template)
        self.assertIn("max_pages:pages,max_depth:depth", template)
        self.assertIn("value='/'", template)
        self.assertNotIn("fetch(url.href", template)

    def test_url_first_plan_defaults_to_full_origin_and_bounded_deep_discovery(self):
        template = (ROOT / "templates" / "zhixu" / "website_intelligence.html").read_text(encoding="utf-8")
        self.assertIn('name="max_pages" type="number" min="1" max="100" value="100"', template)
        self.assertIn('name="max_depth" type="number" min="0" max="5" value="5"', template)
        self.assertIn("value='/';", template)
        self.assertIn("不同子域名需分别登记授权", template)
        self.assertIn("不会把部分采集伪装成全站完成", template)
        self.assertIn("最多连续 20 批（约 2,000 页）", template)
        self.assertIn("后台会在授权有效且范围不变时自动创建续采批次", template)

    def test_capture_results_template_uses_application_csrf_context(self):
        template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertEqual(template.count('name="_csrf_token" value="{{ csrf_token_value }}"'), 3)
        self.assertNotIn("csrf_token()", template)

    def test_development_tasks_are_reviewable_not_automatic(self):
        source = {"records": [{
            "source_url": "https://example.com/pet", "title": "Pet",
            "access_status": "captured", "sections": [{"heading": "My pet"}],
            "controls": [{"label": "Gallery"}], "asset_metadata": [],
            "screenshot_reference": None,
        }]}
        target = {"records": [{
            "source_url": "https://zhixu.example/pet", "access_status": "captured",
            "sections": [], "controls": [], "screenshot_reference": None,
        }]}
        mapping = [{
            "source_url": "https://example.com/pet",
            "target_url": "https://zhixu.example/pet",
            "target_route": "/student/pet",
        }]
        tasks = generate_development_tasks(source, target, mapping)
        self.assertEqual(tasks["task_count"], 1)
        self.assertIn("section_mapping_review", tasks["tasks"][0]["gaps"])
        self.assertIn("interaction_mapping_review", tasks["tasks"][0]["gaps"])
        self.assertEqual(tasks["tasks"][0]["status"], "needs_review")


if __name__ == "__main__":
    unittest.main()
