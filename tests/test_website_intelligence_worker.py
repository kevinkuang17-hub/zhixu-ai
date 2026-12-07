import socket
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from tools import reference_site_capture as capture
from tools import zhixu_website_worker as worker


class WebsiteIntelligenceWorkerTests(unittest.TestCase):
    def test_layout_tree_ignores_invalid_indexes_and_bounds_without_failing(self):
        tree = capture._derive_layout_tree({
            "dom_elements": [
                {"node_index": 0, "parent_index": -1, "tag": "main",
                 "bounds": {"x": "not-a-number", "y": None, "width": 100, "height": 50}},
                {"node_index": 0, "parent_index": -1, "tag": "duplicate"},
                {"node_index": 999, "parent_index": 0, "tag": "out-of-range"},
                {"node_index": True, "parent_index": 0, "tag": "boolean-index"},
            ]
        })
        self.assertEqual(1, tree["node_count"])
        self.assertEqual(0, tree["nodes"][0]["bounds"]["x"])
        self.assertEqual(100, tree["nodes"][0]["bounds"]["width"])

    def test_version_diff_detects_computed_layout_style_only_changes(self):
        old = {
            "records": [{
                "source_url": "https://example.test/page",
                "title": "Page", "text_blocks": [], "sections": [],
                "controls": [], "links": [], "asset_metadata": [],
                "dom_elements": [{
                    "node_index": 0, "parent_index": -1, "tag": "main",
                    "class_hint": "page-shell",
                    "layout": {"display": "grid", "gap": "16px"},
                    "visual": {"background_color": "rgb(255, 255, 255)", "font_size": "16px"},
                }],
            }]
        }
        new = {
            "records": [{
                "source_url": "https://example.test/page",
                "title": "Page", "text_blocks": [], "sections": [],
                "controls": [], "links": [], "asset_metadata": [],
                "dom_elements": [{
                    "node_index": 0, "parent_index": -1, "tag": "main",
                    "class_hint": "page-shell",
                    "layout": {"display": "grid", "gap": "24px"},
                    "visual": {"background_color": "rgb(240, 240, 240)", "font_size": "16px"},
                }],
            }]
        }
        diff = capture.compare_manifests(new, old)
        self.assertEqual(1, diff["summary"]["changed"])
        self.assertEqual(1, diff["summary"]["layout_changed"])
        self.assertTrue(diff["changed"][0]["layout_changed"])
        self.assertNotEqual(diff["changed"][0]["old_layout_signature"], diff["changed"][0]["new_layout_signature"])

    def test_asset_component_summary_links_assets_to_dom_node_geometry(self):
        summary = capture._asset_component_summary([{
            "source_url": "https://example.test/home",
            "asset_metadata": [{
                "asset_type": "image",
                "component_refs": [{
                    "component_id": "component-1",
                    "component_node_index": 7,
                    "component_tag": "section",
                    "component_role": "region",
                    "component_class_hint": "pet-hero",
                    "component_bounds": {"x": 10, "y": 20, "width": 600, "height": 300},
                    "component_type": "region",
                    "component_label": "宠物展示",
                    "component_heading": "我的宠物",
                    "reference_count": 2,
                }],
            }],
        }])
        component = summary["components"][0]
        self.assertEqual(7, component["component_node_index"])
        self.assertEqual("section", component["component_tag"])
        self.assertEqual("pet-hero", component["component_class_hint"])
        self.assertEqual(600, component["component_bounds"]["width"])
        self.assertEqual(2, component["reference_count"])

    def test_layout_signature_includes_responsive_viewport_behavior(self):
        base = {
            "dom_elements": [],
            "responsive_layout": {
                "snapshots": [{
                    "viewport": {"width": 390, "height": 844},
                    "horizontal_overflow": False,
                    "components": [{
                        "tag": "main", "role": "", "class_hint": "page-shell",
                        "display": "block", "flex_direction": "column",
                        "grid_template_columns": "none", "gap": "12px",
                    }],
                }]
            },
        }
        changed = {
            "dom_elements": [],
            "responsive_layout": {
                "snapshots": [{
                    "viewport": {"width": 390, "height": 844},
                    "horizontal_overflow": True,
                    "components": [{
                        "tag": "main", "role": "", "class_hint": "page-shell",
                        "display": "grid", "flex_direction": "row",
                        "grid_template_columns": "240px 1fr", "gap": "24px",
                    }],
                }]
            },
        }
        self.assertNotEqual(capture._layout_signature(base), capture._layout_signature(changed))

    def test_responsive_layout_summary_detects_overflow_and_cross_viewport_changes(self):
        snapshots = [
            {
                "viewport": {"width": 1440, "height": 900},
                "horizontal_overflow": False,
                "components": [{
                    "node_index": 0, "tag": "main", "class_hint": "page-shell",
                    "display": "grid", "flex_direction": "row",
                    "grid_template_columns": "240px 1fr", "gap": "24px",
                }],
            },
            {
                "viewport": {"width": 768, "height": 1024},
                "horizontal_overflow": False,
                "components": [{
                    "node_index": 0, "tag": "main", "class_hint": "page-shell",
                    "display": "grid", "flex_direction": "row",
                    "grid_template_columns": "180px 1fr", "gap": "16px",
                }],
            },
            {
                "viewport": {"width": 390, "height": 844},
                "horizontal_overflow": True,
                "components": [{
                    "node_index": 0, "tag": "main", "class_hint": "page-shell",
                    "display": "block", "flex_direction": "row",
                    "grid_template_columns": "none", "gap": "0px",
                }],
            },
        ]
        summary = capture._summarize_responsive_snapshots(snapshots)
        self.assertEqual("responsive_layout_observation_v1", summary["schema"])
        self.assertEqual([390, 768, 1440], summary["observed_widths"])
        self.assertTrue(summary["overflow_detected"])
        self.assertEqual([390], summary["horizontal_overflow_widths"])
        self.assertEqual(1, summary["layout_change_component_count"])
        self.assertTrue(summary["complete"])

    def test_layout_tree_reconstructs_visible_dom_hierarchy_and_style_evidence(self):
        tree = capture._derive_layout_tree({
            "dom_elements": [
                {
                    "node_index": 0, "parent_index": -1, "tag": "main",
                    "class_hint": "page-shell", "bounds": {"x": 0, "y": 0, "width": 1200, "height": 900},
                    "layout": {"display": "grid", "grid_template_columns": "240px 1fr", "gap": "24px"},
                    "visual": {"background_color": "rgb(255, 255, 255)", "font_family": "Inter"},
                },
                {
                    "node_index": 1, "parent_index": 0, "tag": "section",
                    "text": "宠物成长档案", "bounds": {"x": 260, "y": 20, "width": 900, "height": 700},
                    "layout": {"display": "flex", "flex_direction": "column"},
                    "visual": {"font_size": "16px"},
                },
                {
                    "node_index": 2, "parent_index": 1, "tag": "button",
                    "role": "button", "label": "查看记录", "interactive": True,
                    "bounds": {"x": 300, "y": 80, "width": 120, "height": 40},
                    "layout": {"display": "inline-flex"},
                    "visual": {"border_radius": "8px"},
                },
            ]
        })
        self.assertEqual("visible_dom_layout_tree_v1", tree["schema"])
        self.assertEqual(3, tree["node_count"])
        self.assertEqual(1, tree["root_count"])
        root = tree["nodes"][0]
        self.assertEqual("main", root["tag"])
        self.assertEqual("grid", root["layout"]["display"])
        self.assertEqual("24px", root["layout"]["gap"])
        self.assertEqual("section", root["children"][0]["tag"])
        control = root["children"][0]["children"][0]
        self.assertEqual("查看记录", control["label"])
        self.assertTrue(control["interactive"])
        self.assertEqual("8px", control["visual"]["border_radius"])

    def test_worker_generates_site_mapping_and_coverage_tasks_from_full_site_evidence(self):
        tasks = worker.build_auto_engineering_tasks(
            {
                "id": 77, "job_key": "WSI-EXAMPLE77",
                "target_origin": "https://example.test",
                "start_url": "https://example.test/home",
            },
            {
                "records": [
                    {
                        "source_url": "https://example.test/home",
                        "title": "Home",
                        "access_status": "captured",
                        "page_archetypes": [{"label": "navigation_hub"}],
                        "content_modules": ["Header", "Pet Center"],
                        "layout_signature": "layout-a",
                        "asset_metadata": [{"asset_type": "image"}, {"asset_type": "font"}],
                    },
                    {
                        "source_url": "https://example.test/archive?access_token=secret-value",
                        "title": "Archive",
                        "access_status": "authentication_required",
                    },
                ],
                "discovery_summary": {
                    "frontier_audit": {
                        "candidate_count": 8, "queued_count": 2,
                        "rejected": {"page_limit": 1, "depth_limit": 1},
                    }
                },
            },
        )
        self.assertEqual(2, len(tasks))
        self.assertTrue(tasks[0]["task_key"].startswith("WSI-SITE-"))
        self.assertTrue(tasks[1]["task_key"].startswith("WSI-COVER-"))
        self.assertIn("布局、版式、字体、颜色、间距", tasks[0]["acceptance_criteria"])
        self.assertIn("navigation_hub", tasks[0]["description"])
        self.assertIn("Pet Center", tasks[0]["description"])
        self.assertIn("authentication_required", tasks[1]["description"])
        self.assertIn("不得将参考站点存在的功能直接认定为知序 AI 缺失", tasks[0]["description"])

    def test_worker_creates_only_site_review_task_when_coverage_is_complete(self):
        tasks = worker.build_auto_engineering_tasks(
            {
                "id": 78, "job_key": "WSI-CLEAN78",
                "target_origin": "https://example.test",
                "start_url": "https://example.test/",
            },
            {
                "records": [{"source_url": "https://example.test/", "access_status": "captured"}],
                "discovery_summary": {
                    "frontier_audit": {
                        "candidate_count": 1, "queued_count": 1, "rejected": {}
                    }
                },
                "resume_summary": {"remaining_queue_at_manifest": 0},
            },
        )
        self.assertEqual(1, len(tasks))
        self.assertTrue(tasks[0]["task_key"].startswith("WSI-SITE-"))

    def test_frontier_continuation_checkpoint_preserves_depth_and_authorization_scope(self):
        payload = {
            "scope": {
                "start_url": "https://example.test/",
                "allowed_origins": ["https://example.test"],
                "path_prefixes": ["/"],
                "max_pages": 100,
                "max_depth": 5,
            },
            "queue": [
                ["https://example.test/a", 2, "https://example.test/"],
                ["https://example.test/b", 5, "https://example.test/a"],
                ["https://outside.test/no", 1, "https://example.test/"],
                ["https://example.test/a", 2, "https://example.test/"],
                ["https://example.test/invalid", 9, "https://example.test/"],
            ],
            "frontier_audit": {"candidate_count": 5, "queued_count": 2},
            "visited": ["https://example.test/"],
            "records": [{"source_url": "https://example.test/"}],
        }
        result = worker.prepare_frontier_continuation(
            {"max_pages": 100, "max_depth": 5}, payload
        )
        self.assertIsNotNone(result)
        self.assertEqual(payload["scope"], result["scope"])
        self.assertEqual([
            ["https://example.test/a", 2, "https://example.test/"],
            ["https://example.test/b", 5, "https://example.test/a"],
        ], result["queue"])
        self.assertEqual([], result["visited"])
        self.assertEqual([], result["records"])
        self.assertEqual(2, len(result["queued"]))

    def test_frontier_continuation_checkpoint_rejects_empty_or_malformed_frontier(self):
        self.assertIsNone(worker.prepare_frontier_continuation(
            {}, {"scope": {}, "queue": []}
        ))
        self.assertIsNone(worker.prepare_frontier_continuation(
            {}, {"scope": {}, "queue": [["bad"]]}
        ))

    def test_frontier_continuation_is_queued_idempotently_with_active_authorization(self):
        import json
        import tempfile
        from pathlib import Path

        with tempfile.TemporaryDirectory() as temp:
            job = {
                "id": 91, "job_key": "WSI-ROOT91", "target_id": 7,
                "created_by_id": 3, "start_url": "https://example.test/",
                "job_path_prefixes_json": '["/"]',
                "max_pages": 100, "max_depth": 5,
                "probe_interactions": False, "screenshots_enabled": False,
                "demo_data_confirmed": True, "capture_modules_json": '["auto"]',
            }
            checkpoint_dir = Path(temp) / job["job_key"]
            checkpoint_dir.mkdir()
            (checkpoint_dir / "checkpoint.json").write_text(json.dumps({
                "scope": {"start_url": "https://example.test/", "allowed_origins": ["https://example.test"], "path_prefixes": ["/"], "max_pages": 100, "max_depth": 5},
                "queue": [["https://example.test/next", 2, "https://example.test/"]],
                "frontier_audit": {"candidate_count": 1, "queued_count": 1},
            }), encoding="utf-8")
            connection = MagicMock()
            connection.execute.side_effect = [
                MagicMock(mappings=MagicMock(return_value=MagicMock(first=MagicMock(return_value={
                    "id": 7, "is_active": 1, "authorization_expires_at": None
                })))),
                MagicMock(first=MagicMock(return_value=None)),
                MagicMock(scalar=MagicMock(return_value=0)),
                MagicMock(),
            ]
            engine = MagicMock()
            engine.begin.return_value.__enter__.return_value = connection
            engine.begin.return_value.__exit__.return_value = False
            key = worker.schedule_frontier_continuation(engine, job, Path(temp))
            self.assertTrue(key.startswith("WSI-C-"))
            self.assertTrue((Path(temp) / key / "checkpoint.json").is_file())
            self.assertEqual(4, connection.execute.call_count)
            insert_params = connection.execute.call_args_list[-1].args[1]
            self.assertEqual(key, insert_params["job_key"])
            self.assertEqual("https://example.test/", insert_params["start_url"])

    def test_capture_report_counts_login_wall_as_incomplete_and_includes_asset_component_map(self):
        report = worker.build_capture_report(
            {"job_key": "WSI-TEST", "target_origin": "https://example.test"},
            {
                "records": [
                    {"access_status": "captured", "content_modules": ["Home"]},
                    {"access_status": "authentication_required"},
                    {"access_status": "capture_failed"},
                ],
                "asset_summary": {"unique_asset_count": 2, "type_count": 1},
                "asset_inventory": {"image": {"count": 2, "examples": []}},
                "asset_component_summary": {
                    "asset_count": 2, "associated_asset_count": 1,
                    "unassociated_asset_count": 1, "association_rate": 0.5,
                    "component_count": 1, "components": [{"component_label": "Hero", "asset_count": 1}],
                },
            },
        )
        self.assertEqual(1, report["result"]["usable_pages"])
        self.assertEqual(1, report["result"]["incomplete_pages"])
        self.assertEqual(1, report["result"]["failed_pages"])
        self.assertEqual(0.5, report["assets"]["component_association"]["association_rate"])
        self.assertEqual("Hero", report["assets"]["component_association"]["components"][0]["component_label"])

    def test_capture_report_exposes_per_dimension_evidence_coverage_without_inventing_score(self):
        report = worker.build_capture_report(
            {"job_key": "WSI-EVIDENCE", "target_origin": "https://example.test"},
            {
                "records": [
                    {
                        "access_status": "captured",
                        "headings": ["Home"], "sections": [{"heading": "Hero"}],
                        "navigation": [{"label": "Main"}], "controls": [{"label": "Open"}],
                        "captured_states": [{"state_key": "dialog-open"}],
                        "asset_metadata": [{"asset_type": "image"}],
                        "links": [{"label": "Archive"}], "design_tokens": {"font": "system"},
                        "readiness": {"state": "ready"}, "scroll_capture": {"steps": 3},
                        "content_modules": ["Home"], "quality": {"level": "usable"},
                    },
                    {
                        "access_status": "captured",
                        "headings": [], "sections": [], "navigation": [],
                        "controls": [], "asset_metadata": [], "links": [],
                        "quality": {"level": "usable"},
                    },
                    {"access_status": "authentication_required", "headings": ["Login"]},
                ],
            },
        )
        quality = report["quality"]
        self.assertEqual(2, quality["evidence_coverage"]["headings"]["usable_page_denominator"])
        self.assertEqual(1, quality["evidence_coverage"]["headings"]["pages_with_evidence"])
        self.assertEqual(0.5, quality["evidence_coverage"]["headings"]["coverage_ratio"])
        self.assertEqual(1, quality["evidence_coverage"]["dialogs"]["pages_with_evidence"])
        self.assertEqual(1, quality["pages_without_core_structure"])
        self.assertEqual({"usable": 2, "unrated": 1}, quality["quality_level_counts"])
        self.assertEqual("captured_pages_only", quality["coverage_denominator"])
        self.assertIn("不代表全站完整度", quality["coverage_notice"])
        self.assertNotIn("quality_score", quality)
        template = (Path(__file__).resolve().parents[1] / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        for token in ("wsi-evidence-coverage", "页面结构证据覆盖率", "coverage_ratio",
                      "pages_without_core_structure", "coverage_notice",
                      "evidence_gap_pages", "结构证据缺口页面", "missing_fields",
                      "布局/样式变化", "layout_tree"):
            self.assertIn(token, template)

    def test_capture_report_recommends_next_run_from_frontier_and_page_quality(self):
        manifest = {
            "records": [
                {"access_status": "captured"},
                {"access_status": "authentication_required"},
                {"access_status": "capture_incomplete"},
                {"access_status": "robots_disallowed"},
                {"access_status": "http_error"},
            ],
            "discovery_summary": {
                "frontier_audit": {
                    "candidate_count": 12,
                    "queued_count": 5,
                    "rejected": {"page_limit": 2, "depth_limit": 3, "out_of_scope": 1},
                    "by_source": {"navigation": 8, "sitemap": 4},
                },
                "limits": {"max_pages": 30, "max_depth": 2},
            },
            "resume_summary": {"remaining_queue_at_manifest": 4},
        }
        report = worker.build_capture_report(
            {"job_key": "WSI-PLAN", "target_origin": "https://example.test"},
            manifest,
        )
        plan = report["next_capture_plan"]
        codes = {item["code"] for item in plan["recommendations"]}
        self.assertEqual("needs_follow_up", plan["status"])
        self.assertTrue({
            "authorized_session_required", "recapture_incomplete_pages",
            "respect_robots_policy", "review_failed_pages",
            "increase_page_limit", "increase_discovery_depth",
            "review_authorized_scope",
        }.issubset(codes))
        self.assertEqual({"max_pages": 60, "max_depth": 3}, plan["suggested_next_run"])
        self.assertFalse(plan["authorization_scope_changed"])
        self.assertEqual([], plan["automatic_actions_taken"])
        self.assertNotIn("https://", str(plan))

    def test_capture_plan_lists_page_level_missing_evidence_and_preserves_scope(self):
        report = worker.build_capture_report(
            {"job_key": "WSI-GAPS", "target_origin": "https://example.test"},
            {
                "records": [
                    {
                        "access_status": "captured",
                        "source_url": "https://example.test/home",
                        "title": "Home",
                        "headings": ["Home"],
                        "sections": [{"heading": "Hero"}],
                        "navigation": [{"label": "Main"}],
                        "controls": [{"label": "Open"}],
                        "asset_metadata": [{"kind": "image"}],
                        "links": [{"href": "/archive"}],
                        "design_tokens": {"font": "system"},
                        "content_modules": ["Home"],
                        "layout_tree": {"nodes": [{
                            "tag": "main", "interactive": False,
                            "layout": {"display": "grid"}, "children": [{
                                "tag": "section", "interactive": False,
                                "layout": {"display": "flex"}, "children": [],
                            }],
                        }]},
                        "responsive_layout": {
                            "snapshots": [{"viewport": {"width": 1440}}, {"viewport": {"width": 390}}],
                            "summary": {
                                "overflow_detected": True,
                                "horizontal_overflow_widths": [390],
                                "observed_widths": [390, 1440],
                                "layout_change_component_count": 2,
                            },
                        },
                    },
                    {
                        "access_status": "captured",
                        "source_url": "https://example.test/archive",
                        "title": "Archive",
                        "headings": [],
                        "sections": [],
                        "navigation": [],
                        "controls": [],
                        "asset_metadata": [],
                        "links": [],
                        "design_tokens": {},
                        "content_modules": [],
                    },
                    {"access_status": "authentication_required", "source_url": "https://example.test/private"},
                ],
            },
        )
        plan = report["next_capture_plan"]
        gaps = plan["evidence_gap_pages"]
        self.assertEqual(1, plan["evidence"]["pages_with_evidence_gaps"])
        self.assertEqual(1, plan["evidence"]["missing_evidence_counts"]["headings"])
        self.assertEqual(1, len(gaps))
        self.assertEqual("https://example.test/archive", gaps[0]["url"])
        self.assertIn("fill_evidence_gaps", {item["code"] for item in plan["recommendations"]})
        self.assertFalse(plan["authorization_scope_changed"])
        self.assertEqual([], plan["automatic_actions_taken"])
        self.assertNotIn("private", str(gaps))
        self.assertNotIn("secret-value", str(gaps))
        layout_coverage = report["quality"]["evidence_coverage"]["layout_tree"]
        self.assertEqual(1, layout_coverage["pages_with_evidence"])
        self.assertEqual(2, layout_coverage["usable_page_denominator"])
        layout_summary = report["site_structure"]["layout_summary"]
        self.assertEqual(1, layout_summary["pages_with_layout_tree"])
        self.assertEqual(2, layout_summary["node_count"])
        self.assertEqual(1, layout_summary["grid_node_count"])
        self.assertEqual(1, layout_summary["flex_node_count"])
        responsive_coverage = report["quality"]["evidence_coverage"]["responsive_layout"]
        self.assertEqual(1, responsive_coverage["pages_with_evidence"])
        responsive_summary = report["site_structure"]["responsive_layout_summary"]
        self.assertEqual(1, responsive_summary["pages_with_responsive_observations"])
        self.assertEqual(1, responsive_summary["pages_with_horizontal_overflow"])
        self.assertEqual([390, 1440], responsive_summary["observed_widths"])
        self.assertEqual(2, responsive_summary["layout_change_component_count"])

    def test_capture_report_exposes_interaction_state_version_diff_counts(self):
        report = worker.build_capture_report(
            {"job_key": "WSI-STATE-DIFF", "target_origin": "https://example.test"},
            {
                "records": [],
                "version_diff_summary": {
                    "available": True, "added": 0, "removed": 0, "changed": 1,
                    "unchanged": 0, "states_added": 2, "states_removed": 1,
                    "states_changed": 3,
                },
            },
        )
        self.assertEqual(2, report["version_diff"]["states_added"])
        self.assertEqual(1, report["version_diff"]["states_removed"])
        self.assertEqual(3, report["version_diff"]["states_changed"])

    def test_capture_plan_never_recommends_bypassing_robots_or_authorization_scope(self):
        report = worker.build_capture_report(
            {"job_key": "WSI-SCOPE", "target_origin": "https://example.test"},
            {
                "records": [{"access_status": "robots_disallowed"}],
                "discovery_summary": {
                    "frontier_audit": {
                        "candidate_count": 2, "queued_count": 1,
                        "rejected": {"out_of_scope": 1},
                    },
                    "limits": {"max_pages": 30, "max_depth": 2},
                },
            },
        )
        plan_text = str(report["next_capture_plan"])
        self.assertIn("robots.txt", plan_text)
        self.assertIn("不会绕过", plan_text)
        self.assertIn("不会自动扩展授权", plan_text)
        self.assertIn("不会绕过 robots.txt", plan_text)
        self.assertNotIn("自动绕过", plan_text)

    def test_capture_plan_marks_clean_capture_ready_for_comparison(self):
        report = worker.build_capture_report(
            {"job_key": "WSI-CLEAN", "target_origin": "https://example.test"},
            {
                "records": [{"access_status": "captured", "headings": ["Home"], "sections": [{"heading": "Hero"}], "navigation": ["Main"], "controls": ["Open"], "asset_metadata": [{"kind": "image"}], "links": ["/archive"], "design_tokens": {"font": "system"}, "content_modules": ["Home"]}],
                "discovery_summary": {
                    "frontier_audit": {"candidate_count": 1, "queued_count": 1, "rejected": {}},
                    "limits": {"max_pages": 30, "max_depth": 2},
                },
                "resume_summary": {"remaining_queue_at_manifest": 0},
            },
        )
        plan = report["next_capture_plan"]
        self.assertEqual("ready_for_comparison", plan["status"])
        self.assertEqual("compare_or_monitor_baseline", plan["recommendations"][0]["code"])

    def test_capture_plan_respects_system_maximums_for_next_run_settings(self):
        report = worker.build_capture_report(
            {"job_key": "WSI-MAX", "target_origin": "https://example.test"},
            {
                "records": [{"access_status": "captured"}],
                "discovery_summary": {
                    "frontier_audit": {
                        "candidate_count": 3, "queued_count": 1,
                        "rejected": {"page_limit": 1, "depth_limit": 1},
                    },
                    "limits": {"max_pages": 100, "max_depth": 5},
                },
                "resume_summary": {"remaining_queue_at_manifest": 1},
            },
        )
        plan = report["next_capture_plan"]
        self.assertIsNone(plan["suggested_next_run"]["max_pages"])
        self.assertIsNone(plan["suggested_next_run"]["max_depth"])
        self.assertIn("100 页上限", str(plan))
        self.assertIn("最大发现深度 5", str(plan))

    def test_dns_pinning_accepts_only_public_ipv4_answers(self):
        public = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))]
        with patch.object(worker.socket, "getaddrinfo", return_value=public):
            self.assertEqual(worker.resolve_public_ipv4("example.com"), "93.184.216.34")

    def test_dns_pinning_rejects_private_or_mixed_answers(self):
        private = [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 443))]
        with patch.object(worker.socket, "getaddrinfo", return_value=private):
            with self.assertRaisesRegex(ValueError, "non_public"):
                worker.resolve_public_ipv4("example.com")
        mixed = [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443)),
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("127.0.0.1", 443)),
        ]
        with patch.object(worker.socket, "getaddrinfo", return_value=mixed):
            with self.assertRaisesRegex(ValueError, "non_public"):
                worker.resolve_public_ipv4("example.com")

    def test_capture_diagnostics_explain_robots_block_without_suggesting_bypass(self):
        summary = worker.summarize_capture_diagnostics([{
            "source_url": "https://example.com/pet",
            "access_status": "robots_disallowed",
        }])
        self.assertIn("robots.txt", summary)
        self.assertIn("不会绕过", summary)
        self.assertIn("联系站点管理员", summary)
        self.assertNotIn("扩大授权路径", summary)

    def test_capture_diagnostics_explain_http_errors_with_status_and_exact_url_check(self):
        summary = worker.summarize_capture_diagnostics([{
            "source_url": "https://example.com/pet.html",
            "access_status": "http_error",
            "http_status": 404,
        }])
        self.assertIn("HTTP 404", summary)
        self.assertIn("完整页面 URL", summary)
        self.assertIn("文件名", summary)

    def test_capture_diagnostics_distinguish_rendering_quality_from_access_denial(self):
        summary = worker.summarize_capture_diagnostics([{
            "source_url": "https://example.com/app",
            "access_status": "capture_incomplete",
            "quality": {"reason": "页面正文未完成渲染"},
        }])
        self.assertIn("页面正文未完成渲染", summary)
        self.assertIn("客户端渲染", summary)
        self.assertNotIn("robots.txt 明确禁止", summary)

    def test_worker_metadata_is_redacted_and_bounded(self):
        record = {
            "title": "Demo class — teacher@example.com",
            "controls": [{"label": "Open pet gallery", "access_token": "secret"}],
            "asset_metadata": [{"url": "https://example.com/pet/image.png", "alt": "demo"}] * 500,
            "captured_states": [{"state_label": "Demo", "cookie": "session-secret"}] * 100,
        }
        encoded = worker._bounded_metadata(record)
        self.assertLessEqual(len(encoded.encode("utf-8")), worker.METADATA_LIMIT)
        self.assertNotIn("teacher@example.com", encoded)
        self.assertNotIn("session-secret", encoded)
        self.assertNotIn("access_token", encoded)

    def test_job_path_scope_is_intersected_with_live_target_scope(self):
        self.assertEqual(
            worker.intersect_path_prefixes(("/",), ("/pet",)),
            ("/pet",),
        )
        self.assertEqual(
            worker.intersect_path_prefixes(("/pet",), ("/pet/archive",)),
            ("/pet/archive",),
        )
        self.assertEqual(
            worker.intersect_path_prefixes(("/pet/archive",), ("/pet",)),
            ("/pet/archive",),
        )
        with self.assertRaisesRegex(ValueError, "no_longer_authorized"):
            worker.intersect_path_prefixes(("/pet",), ("/teacher",))

    def test_capture_policy_blocks_record_id_routes(self):
        allow = {"https://example.com"}
        self.assertTrue(capture.allowed_url("https://example.com/pet/archive", allow, ("/pet",)))
        self.assertFalse(capture.allowed_url("https://example.com/pet/12345", allow, ("/pet",)))
        self.assertFalse(capture.allowed_url("https://example.com/pet/550e8400-e29b-41d4-a716-446655440000", allow, ("/pet",)))

    def test_capture_worker_contract_uses_mysql_skip_locked_and_lease(self):
        import inspect
        source = inspect.getsource(worker.claim_next_job)
        self.assertIn("FOR UPDATE SKIP LOCKED", source)
        self.assertIn("lease_expires_at", source)
        self.assertIn("next_attempt_at", source)
        self.assertIn("attempt_count", source)

    def test_browser_capture_uses_pinned_dns_context_routes_and_progress(self):
        import inspect
        source = inspect.getsource(capture.collect)
        self.assertIn("--host-resolver-rules=MAP", source)
        self.assertIn("await context.route", source)
        self.assertIn("progress_callback", source)
        self.assertIn("cancel_check", source)
        self.assertIn("service_workers=\"block\"", source)

    def test_worker_deployment_is_separate_and_uses_shared_artifacts(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
        dockerfile = (root / "Dockerfile.wsi-worker").read_text(encoding="utf-8")
        requirements = (root / "requirements-wsi-worker.txt").read_text(encoding="utf-8")
        self.assertIn("zhixu-wsi-worker:", compose)
        self.assertIn("./data/website-intelligence:/data/wsi", compose)
        self.assertIn("Dockerfile.wsi-worker", compose)
        self.assertIn("--healthcheck", compose)
        self.assertIn("cap_add:", compose)
        self.assertIn("playwright install --with-deps chromium", dockerfile)
        self.assertIn("playwright", requirements)
        self.assertNotIn("ports:", compose[compose.index("zhixu-wsi-worker:"):compose.index("zhixu-web:")])

    def test_worker_source_has_no_manual_login_or_cookie_import(self):
        import inspect
        source = inspect.getsource(worker.run_job)
        self.assertIn("wait_for_manual_login=False", source)
        self.assertIn("screenshot_consent_required", source)
        self.assertNotIn('raise ValueError("demo_data_confirmation_required")', source)
        self.assertNotIn("storage_state", source)
        self.assertNotIn("cookies()", source)

    def test_production_deploy_builds_starts_and_health_checks_the_worker(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        deploy = (root / "ops" / "zhixu-deploy-root.sh").read_text(encoding="utf-8")
        self.assertIn("docker compose -p zhixu-ai build zhixu-web zhixu-wsi-worker", deploy)
        self.assertIn("docker compose -p zhixu-ai up -d --no-deps zhixu-wsi-worker", deploy)
        self.assertIn("worker_healthy", deploy)
        self.assertIn("data/website-intelligence", deploy)
        self.assertIn("docker compose -p zhixu-ai stop zhixu-wsi-worker", deploy)


    def test_ci_refuses_stale_vps_deploy_entrypoint_before_running_deploy(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        workflow = (root / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        start = workflow.index("name: Verify VPS deploy entrypoint matches this release")
        end = workflow.index("name: Deploy without deployment backups", start)
        preflight = workflow[start:end]
        deploy_start = workflow.index("name: Deploy without deployment backups", end)
        deploy_block = workflow[deploy_start:workflow.index("name:", deploy_start + 10)]
        self.assertIn("ops/zhixu-deploy-root.sh", preflight)
        self.assertIn("sha256sum /usr/local/sbin/zhixu-deploy", preflight)
        self.assertIn("VPS deploy entrypoint is stale", preflight)
        self.assertIn("sudo /usr/local/sbin/zhixu-deploy", deploy_block)
        self.assertLess(start, deploy_start)
        deploy_script = (root / "ops" / "zhixu-deploy-root.sh").read_text(encoding="utf-8")
        self.assertIn("FINAL_WINDOWS_FILES:", deploy_script)
        self.assertIn("FINAL_CHROME_FILES:", deploy_script)


    def test_capture_failure_codes_distinguish_robots_http_and_quality(self):
        self.assertEqual(
            "robots_disallowed",
            worker.classify_capture_failure([{"access_status": "robots_disallowed"}]),
        )
        self.assertEqual(
            "page_not_found",
            worker.classify_capture_failure([{"access_status": "http_error", "http_status": 404}]),
        )
        self.assertEqual(
            "page_not_found",
            worker.classify_capture_failure([{"access_status": "http_error", "http_status": 410}]),
        )
        self.assertEqual(
            "http_error",
            worker.classify_capture_failure([{"access_status": "http_error", "http_status": 503}]),
        )
        self.assertEqual(
            "authentication_required",
            worker.classify_capture_failure([{"access_status": "authentication_required"}]),
        )
        self.assertEqual(
            "capture_incomplete",
            worker.classify_capture_failure([{"access_status": "capture_incomplete"}]),
        )
        self.assertEqual(
            "capture_quality_too_low",
            worker.classify_capture_failure([
                {"access_status": "http_error", "http_status": 404},
                {"access_status": "robots_disallowed"},
            ]),
        )


if __name__ == "__main__":
    unittest.main()
