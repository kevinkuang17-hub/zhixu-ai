import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "reference_site_capture.py"
SPEC = importlib.util.spec_from_file_location("reference_site_capture", MODULE_PATH)
CAPTURE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CAPTURE)


class ReferenceSiteCaptureSafetyTests(unittest.TestCase):
    def test_normalize_url_removes_sensitive_query_parameters(self):
        clean = CAPTURE.normalize_url(
            "https://example.test/pet?tab=archive&session=secret&student_id=123#section"
        )
        self.assertEqual("https://example.test/pet?tab=archive", clean)

    def test_normalize_url_rejects_credentials_and_non_http_schemes(self):
        for value in (
            "https://user:password@example.test/pet",
            "javascript:alert(1)",
            "file:///etc/passwd",
        ):
            with self.subTest(value=value), self.assertRaises(ValueError):
                CAPTURE.normalize_url(value)

    def test_allowed_url_requires_explicit_origin_and_safe_path(self):
        allowed = {"https://example.test", "https://cdn.example.test"}
        prefixes = ("/pet", "/assets")
        self.assertTrue(CAPTURE.allowed_url("https://example.test/pet/home", allowed, prefixes))
        self.assertTrue(CAPTURE.allowed_url("https://cdn.example.test/assets/pet.png", allowed, prefixes))
        self.assertFalse(CAPTURE.allowed_url("https://other.test/pet/home", allowed, prefixes))
        self.assertFalse(CAPTURE.allowed_url("https://example.test/admin/users/12345", allowed, prefixes))
        self.assertFalse(CAPTURE.allowed_url("https://example.test/account", allowed, prefixes))

    def test_hash_router_routes_obey_authorized_path_prefixes(self):
        allowed = {"https://example.test"}
        prefixes = ("/pet",)
        self.assertTrue(CAPTURE.allowed_url("https://example.test/#/pet/archive", allowed, prefixes))
        self.assertTrue(CAPTURE.allowed_url("https://example.test/#!/pet/archive", allowed, prefixes))
        self.assertFalse(CAPTURE.allowed_url("https://example.test/#/admin/users", allowed, prefixes))
        self.assertFalse(CAPTURE.allowed_url("https://example.test/#/pet/12345", allowed, prefixes))

    def test_checkpoint_restore_preserves_spa_hash_routes(self):
        import json
        import tempfile
        scope = {
            "schema_version": 1,
            "start_url": "https://example.test/#/pet/home",
            "allowed_origins": ["https://example.test"],
            "path_prefixes": ["/pet"],
            "resource_scopes": {},
            "max_pages": 5,
            "max_depth": 2,
            "capture_modules": ["auto"],
            "probe_interactions": False,
            "screenshots_enabled": False,
        }
        payload = {
            "schema_version": 1,
            "scope": scope,
            "queue": [["https://example.test/#/pet/archive", 1, "https://example.test/#/pet/home"]],
            "visited": ["https://example.test/#/pet/home"],
            "records": [],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            restored = CAPTURE._load_capture_checkpoint(
                path, scope, {"https://example.test"}, ("/pet",), 5, 2
            )
        self.assertEqual({"https://example.test/#/pet/home"}, restored["visited"])
        self.assertEqual(
            ("https://example.test/#/pet/archive", 1, "https://example.test/#/pet/home"),
            restored["queue"][0],
        )

    def test_page_inventory_captures_visible_dialogs_without_triggering_actions(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn("const visibleDialogs =", source)
        self.assertIn("dialogs:visibleDialogs", source)
        self.assertIn("text_preview:clean(el.innerText || '').slice(0,400)", source)
        self.assertIn(".filter(visible).slice(0,15).map(control =>", source)

    def test_link_discovery_summary_aggregates_visible_navigation_and_state_evidence(self):
        summary = CAPTURE._summarize_link_discovery([
            {"link_discovery_audit": {
                "visible_link_candidate_count": 12,
                "router_attribute_candidate_count": 3,
                "pagination_candidate_count": 2,
                "navigation_landmark_count": 1,
                "visible_dialog_count": 1,
                "visible_tab_count": 4,
                "expanded_control_count": 2,
                "same_origin_candidate_count": 8,
                "authorized_internal_link_count": 6,
                "out_of_scope_link_count": 2,
                "external_link_count": 4,
                "invalid_link_count": 0,
                "link_records_truncated": True,
            }},
            {"link_discovery_audit": {
                "visible_link_candidate_count": 5,
                "router_attribute_candidate_count": 0,
                "pagination_candidate_count": 0,
                "navigation_landmark_count": 2,
                "visible_dialog_count": 0,
                "visible_tab_count": 0,
                "expanded_control_count": 1,
                "same_origin_candidate_count": 5,
                "authorized_internal_link_count": 5,
                "out_of_scope_link_count": 0,
                "external_link_count": 0,
                "invalid_link_count": 0,
                "link_records_truncated": False,
            }},
        ])
        self.assertEqual(2, summary["evidence_page_count"])
        self.assertEqual(17, summary["visible_link_candidate_count"])
        self.assertEqual(3, summary["router_attribute_candidate_count"])
        self.assertEqual(1, summary["pages_with_visible_dialogs"])
        self.assertEqual(1, summary["link_records_truncated"])
        self.assertEqual(11, summary["authorized_internal_link_count"])

    def test_checkpoint_restore_discards_out_of_scope_and_duplicate_records_and_redacts_data(self):
        import tempfile
        from pathlib import Path
        scope = {
            "schema_version": 1,
            "start_url": "https://example.test/pet",
            "allowed_origins": ["https://example.test"],
            "path_prefixes": ["/pet"],
            "resource_scopes": {},
            "max_pages": 5,
            "max_depth": 2,
            "capture_modules": ["auto"],
            "probe_interactions": False,
            "screenshots_enabled": False,
        }
        payload = {
            "schema_version": 1,
            "scope": scope,
            "queue": [],
            "visited": ["https://example.test/pet"],
            "queued": [],
            "records": [
                {"source_url": "https://evil.test/pet", "title": "outside"},
                {"source_url": "https://example.test/admin", "title": "out of scope"},
                {"source_url": "https://example.test/pet", "title": "Contact test@example.com", "session_token": "secret", "_queue_links": ["https://evil.test/"]},
                {"source_url": "https://example.test/pet", "title": "duplicate"},
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            path.write_text(__import__("json").dumps(payload), encoding="utf-8")
            restored = CAPTURE._load_capture_checkpoint(
                path, scope, {"https://example.test"}, ("/pet",), 5, 2
            )
        self.assertEqual(1, len(restored["records"]))
        record = restored["records"][0]
        self.assertEqual("https://example.test/pet", record["source_url"])
        self.assertNotIn("session_token", record)
        self.assertNotIn("_queue_links", record)
        self.assertIn("[redacted-email]", record["title"])

    def test_checkpoint_restore_normalizes_unknown_status_and_rejects_oversized_records(self):
        import json
        import tempfile
        from pathlib import Path
        scope = {
            "schema_version": 1,
            "start_url": "https://example.test/pet",
            "allowed_origins": ["https://example.test"],
            "path_prefixes": ["/pet"],
            "resource_scopes": {},
            "max_pages": 5,
            "max_depth": 2,
            "capture_modules": ["auto"],
            "probe_interactions": False,
            "screenshots_enabled": False,
        }
        payload = {
            "schema_version": 1,
            "scope": scope,
            "queue": [],
            "visited": [],
            "records": [
                {"source_url": "https://example.test/pet/one", "access_status": "unexpected_state", "title": "valid url"},
                {"source_url": "https://example.test/pet/two", "access_status": "captured", "text_blocks": ["x" * (1024 * 1024 + 1)]},
                {"source_url": "javascript:alert(1)", "access_status": "captured"},
                {"source_url": "https://example.test/pet/three", "access_status": "captured", "title": "valid"},
            ],
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "checkpoint.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            restored = CAPTURE._load_capture_checkpoint(
                path, scope, {"https://example.test"}, ("/pet",), 5, 2
            )
        self.assertEqual(3, len(restored["records"]))
        self.assertEqual("capture_failed", restored["records"][0]["access_status"])
        self.assertEqual(500, len(restored["records"][1]["text_blocks"][0]))
        self.assertEqual("https://example.test/pet/three", restored["records"][2]["source_url"])

    def test_response_content_type_handles_missing_response_and_header_casing(self):
        from types import SimpleNamespace
        self.assertEqual("", CAPTURE._response_content_type(None))
        self.assertEqual("", CAPTURE._response_content_type(SimpleNamespace(headers=None)))
        self.assertEqual("text/html; charset=utf-8", CAPTURE._response_content_type(
            SimpleNamespace(headers={"Content-Type": "text/html; charset=utf-8"})
        ))
        self.assertEqual("application/json", CAPTURE._response_content_type(
            SimpleNamespace(headers={"content-type": "application/json"})
        ))

    def test_html_content_type_guard_rejects_script_and_api_responses(self):
        self.assertTrue(CAPTURE._is_html_document_content_type("text/html; charset=utf-8"))
        self.assertTrue(CAPTURE._is_html_document_content_type("application/xhtml+xml"))
        self.assertTrue(CAPTURE._is_html_document_content_type(""))
        for content_type in ("text/plain", "application/javascript", "application/json", "application/octet-stream"):
            with self.subTest(content_type=content_type):
                self.assertFalse(CAPTURE._is_html_document_content_type(content_type))

    def test_source_payload_detector_rejects_javascript_dump_not_normal_page_copy(self):
        source = """
        const app = document.querySelector('#app');
        window.addEventListener('load', () => {
          const state = { ready: true };
          document.querySelectorAll('.pet').forEach((item) => {
            item.addEventListener('click', function () { app.textContent = state.ready; });
          });
        });
        """ * 3
        prose = "宠物成长档案记录了成长等级、获得的装扮和每日学习成果。" * 20
        self.assertTrue(CAPTURE._looks_like_source_payload(source))
        self.assertFalse(CAPTURE._looks_like_source_payload(prose))

    def test_interaction_classifier_never_probes_business_side_effects(self):
        unsafe = [
            {"tag": "button", "label": "购买", "toggle": "modal"},
            {"tag": "button", "label": "兑换", "has_popup": True},
            {"tag": "button", "label": "删除记录"},
            {"tag": "button", "label": "保存", "inside_form": True},
            {"tag": "button", "label": "提交", "type": "submit"},
        ]
        for item in unsafe:
            with self.subTest(item=item):
                self.assertFalse(CAPTURE.classify_interaction(item)[0])

    def test_interaction_coverage_separates_attempted_skipped_and_limit_capped_candidates(self):
        summary = CAPTURE._interaction_coverage_summary([
            {
                "interaction_inventory": [
                    {"safe_to_probe": True, "probe_result": "captured"},
                    {"safe_to_probe": True, "probe_result": "not_visible_or_disabled"},
                    {"safe_to_probe": True, "probe_result": "disabled_by_job_policy"},
                    {"safe_to_probe": True},
                    {"safe_to_probe": False},
                ],
                "captured_states": [{"state_key": "one"}],
                "pagination_probe_summary": {
                    "candidate_count": 3, "attempted": 2, "captured": 1,
                    "skipped": 1, "discovered_pages": ["/archive?page=2"],
                },
                "interaction_probe_summary": {
                    "enabled": True, "safe_candidate_count": 4,
                    "attempted": 1, "captured": 1, "failed": 0, "skipped": 2,
                    "limit_reached": True,
                },
            }
        ])
        self.assertEqual(1, summary["attempted_candidates"])
        self.assertEqual(2, summary["skipped_candidates"])
        self.assertEqual(1, summary["unattempted_safe_candidates"])
        self.assertEqual(1, summary["pages_at_probe_limit"])
        self.assertEqual(0.25, summary["probe_coverage_ratio"])
        self.assertEqual(1.0, summary["state_capture_ratio"])
        self.assertEqual(3, summary["pagination_candidates"])
        self.assertEqual(2, summary["pagination_attempted"])
        self.assertEqual(1, summary["pagination_captured"])
        self.assertEqual(1, summary["pagination_skipped"])
        self.assertEqual(1, summary["pagination_discovered_pages"])

    def test_tab_probe_coverage_is_reported_separately_from_other_interactions(self):
        summary = CAPTURE._interaction_coverage_summary([{
            "interaction_inventory": [
                {"safe_to_probe": True, "decision": "semantic_tab", "probe_result": "captured"},
                {"safe_to_probe": True, "decision": "semantic_tab", "probe_result": "not_visible_or_disabled"},
                {"safe_to_probe": True, "decision": "declared_ui_toggle", "toggle": "tab", "probe_result": "disabled_by_job_policy"},
                {"safe_to_probe": True, "decision": "accessible_popup_trigger", "probe_result": "captured"},
            ],
            "captured_states": [
                {"state_key": "tab-one", "trigger": {"decision": "semantic_tab"}},
                {
                    "state_key": "dialog-one",
                    "dialogs": [{"heading": "商城"}],
                    "popup_panels": [{"role": "menu"}],
                    "tab_panels": [{"label": "成长"}],
                    "pagination": {"root_count": 1},
                },
            ],
            "interaction_probe_summary": {
                "enabled": True, "attempted": 2, "captured": 2, "failed": 0,
                "skipped": 2, "limit_reached": False,
            },
        }])
        self.assertEqual(3, summary["tab_candidates"])
        self.assertEqual(1, summary["tab_attempted"])
        self.assertEqual(1, summary["tab_captured"])
        self.assertEqual(2, summary["tab_skipped"])
        self.assertEqual(1, summary["pages_with_tab_states"])
        self.assertEqual(1, summary["captured_dialogs"])
        self.assertEqual(1, summary["captured_popup_panels"])
        self.assertEqual(1, summary["captured_tab_panels"])
        self.assertEqual(1, summary["captured_pagination_snapshots"])
        self.assertEqual(1, summary["pages_with_dialog_states"])
        self.assertEqual(1, summary["pages_with_popup_states"])
        self.assertEqual(1, summary["pages_with_pagination_states"])

    def test_interaction_classifier_rejects_ambiguous_pet_and_shop_actions(self):
        unsafe = [
            {"tag": "button", "label": "宠物商城"},
            {"tag": "button", "label": "兑换记录"},
            {"tag": "button", "label": "装扮"},
            {"tag": "button", "label": "记录"},
        ]
        for item in unsafe:
            with self.subTest(item=item):
                self.assertFalse(CAPTURE.classify_interaction(item)[0])

    def test_interaction_classifier_allows_pagination_context_but_not_ordinary_numbered_links(self):
        safe_page, reason = CAPTURE.classify_interaction({
            "tag": "a", "label": "2", "pagination_context": True
        })
        self.assertTrue(safe_page)
        self.assertEqual(reason, "read_only_pagination_navigation")
        self.assertFalse(CAPTURE.classify_interaction({
            "tag": "a", "label": "2", "pagination_context": False
        })[0])

    def test_pagination_probe_summary_records_attempts_and_discovered_routes(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn('"pagination_probe_summary"', source)
        self.assertIn('"discovered_pages"', source)
        self.assertIn('discovery_source = "pagination"', source)

    def test_pagination_discovery_selectors_cover_semantic_and_common_markup(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn("nav[aria-label*='pagination' i] a", source)
        self.assertIn("[class*='pagination' i] a", source)
        self.assertIn("[class*='pager' i] a", source)
        self.assertIn("a[rel='next']", source)
        self.assertIn("pagination_context:!!el.closest", source)

    def test_interaction_classifier_allows_only_semantically_declared_popup_triggers(self):
        self.assertTrue(CAPTURE.classify_interaction({
            "tag": "button", "label": "打开商城", "has_popup": True,
            "popup_type": "dialog"
        })[0])
        self.assertFalse(CAPTURE.classify_interaction({
            "tag": "div", "label": "打开商城", "has_popup": True
        })[0])

    def test_accessible_popup_type_is_bounded_to_disclosure_patterns(self):
        self.assertTrue(CAPTURE.classify_interaction({
            "tag": "button", "has_popup": True, "popup_type": "menu"
        })[0])
        self.assertFalse(CAPTURE.classify_interaction({
            "tag": "button", "has_popup": True, "popup_type": "grid"
        })[0])

    def test_probe_loop_rebinds_candidate_after_each_page_reload_and_reports_counts(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn("candidate marker by its bounded DOM index before every click", source)
        self.assertIn("candidate_not_found_after_reload", source)
        self.assertIn('"interaction_probe_summary"', source)
        self.assertIn('"limit_reached"', source)
        self.assertIn('"captured_state_count"', source)

    def test_interaction_classifier_allows_read_only_tabs_and_disclosures(self):
        safe = [
            {"tag": "button", "label": "成长档案", "role": "tab"},
            {"tag": "button", "label": "更多详情", "has_popup": True},
            {"tag": "button", "label": "图鉴", "toggle": "tab"},
        ]
        for item in safe:
            with self.subTest(item=item):
                self.assertTrue(CAPTURE.classify_interaction(item)[0])

    def test_metadata_redaction_drops_sensitive_keys_and_masks_contacts(self):
        value = CAPTURE.redact_metadata({
            "title": "Student contact test@example.com",
            "session_token": "secret",
            "phone": "12345678901",
            "safe_label": "Pet archive",
        })
        self.assertNotIn("session_token", value)
        self.assertNotIn("phone", value)
        self.assertIn("[redacted-email]", value["title"])
        self.assertEqual("Pet archive", value["safe_label"])

    def test_page_json_is_written_after_module_and_layout_enrichment(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        start = source.index('observed["interaction_inventory"] = redact_metadata(inventory)')
        end = source.index("records.append(observed)", start)
        block = source[start:end]
        self.assertLess(block.index('observed.pop("_queue_links", [])'), block.index("_derive_content_modules(observed)"))
        self.assertLess(block.index("_derive_content_modules(observed)"), block.index('(out / f"{filename}.json").write_text'))
        self.assertLess(block.index("_layout_signature(observed)"), block.index('(out / f"{filename}.json").write_text'))
        self.assertNotIn("_queue_links", block[block.index('(out / f"{filename}.json").write_text'):])

    def test_manifest_diff_detects_added_and_changed_pages(self):
        previous = {"records": [{
            "source_url": "https://example.test/pet",
            "title": "Pet", "sections": [], "controls": [], "links": [],
            "asset_metadata": [], "captured_states": [],
        }]}
        current = {"records": [
            {
                "source_url": "https://example.test/pet",
                "title": "Pet", "sections": [{"tag": "main", "heading": "My Pet"}],
                "controls": [], "links": [], "asset_metadata": [], "captured_states": [],
            },
            {
                "source_url": "https://example.test/archive",
                "title": "Archive", "sections": [], "controls": [], "links": [],
                "asset_metadata": [], "captured_states": [],
            },
        ]}
        diff = CAPTURE.compare_manifests(current, previous)
        self.assertEqual(1, diff["summary"]["added"])
        self.assertEqual(1, diff["summary"]["changed"])
        self.assertEqual("https://example.test/archive", diff["added"][0]["source_url"])

    def test_manifest_diff_detects_changes_inside_same_captured_interaction_state(self):
        previous = {"records": [{
            "source_url": "https://example.test/pet",
            "title": "Pet", "sections": [], "controls": [], "links": [],
            "asset_metadata": [],
            "captured_states": [{
                "state_key": "tab-main",
                "state_label": "宠物主页",
                "trigger": {"decision": "semantic_tab", "label": "主页"},
                "tabs": ["主页"], "tab_panels": [{"label": "主页", "text_length": 20}],
                "headings": ["我的宠物"],
            }],
        }]}
        current = {"records": [{
            "source_url": "https://example.test/pet",
            "title": "Pet", "sections": [], "controls": [], "links": [],
            "asset_metadata": [],
            "captured_states": [{
                "state_key": "tab-main",
                "state_label": "宠物主页",
                "trigger": {"decision": "semantic_tab", "label": "主页"},
                "tabs": ["主页"], "tab_panels": [{"label": "主页", "text_length": 75}],
                "headings": ["我的宠物", "成长记录"],
            }],
        }]}
        diff = CAPTURE.compare_manifests(current, previous)
        self.assertEqual(1, diff["summary"]["changed"])
        self.assertEqual(1, diff["summary"]["states_changed"])
        self.assertEqual(["tab-main"], diff["changed"][0]["changed_states"])
        self.assertEqual([], diff["changed"][0]["added_states"])
        self.assertEqual([], diff["changed"][0]["removed_states"])

    def test_manifest_state_diff_detects_dialog_content_but_ignores_volatile_url(self):
        base_record = {
            "source_url": "https://example.test/pet",
            "title": "Pet", "sections": [], "controls": [], "links": [],
            "asset_metadata": [],
        }
        old = {"records": [{
            **base_record,
            "captured_states": [{
                "state_key": "dialog-shop", "state_label": "商城弹窗",
                "url": "https://example.test/pet?session=old",
                "dialogs": [{"heading": "宠物商城", "text_preview": "商品列表 A"}],
            }],
        }]}
        new = {"records": [{
            **base_record,
            "captured_states": [{
                "state_key": "dialog-shop", "state_label": "商城弹窗",
                "url": "https://example.test/pet?session=new",
                "dialogs": [{"heading": "宠物商城", "text_preview": "商品列表 B"}],
            }],
        }]}
        diff = CAPTURE.compare_manifests(new, old)
        self.assertEqual(1, diff["summary"]["changed"])
        self.assertEqual(1, diff["summary"]["states_changed"])
        self.assertEqual(["dialog-shop"], diff["changed"][0]["changed_states"])

    def test_manifest_diff_detects_asset_moved_between_semantic_components(self):
        previous = {"records": [{
            "source_url": "https://example.test/catalog",
            "title": "Catalog", "sections": [], "controls": [], "links": [],
            "captured_states": [],
            "asset_metadata": [{
                "kind": "image", "asset_type": "image",
                "url": "https://cdn.example.test/assets/hero.webp",
                "width": 1200, "height": 600,
                "component_refs": [{
                    "component_type": "section",
                    "component_heading": "Hero banner",
                    "component_label": "Hero",
                    "reference_count": 1,
                }],
            }],
        }]}
        current = {"records": [{
            "source_url": "https://example.test/catalog",
            "title": "Catalog", "sections": [], "controls": [], "links": [],
            "captured_states": [],
            "asset_metadata": [{
                "kind": "image", "asset_type": "image",
                "url": "https://cdn.example.test/assets/hero.webp",
                "width": 1200, "height": 600,
                "component_refs": [{
                    "component_type": "section",
                    "component_heading": "Footer promotion",
                    "component_label": "Footer",
                    "reference_count": 1,
                }],
            }],
        }]}
        diff = CAPTURE.compare_manifests(current, previous)
        self.assertEqual(1, diff["summary"]["changed"])
        changed = diff["changed"][0]
        self.assertEqual("Footer promotion", changed["added_asset_components"][0]["component_heading"])
        self.assertEqual("Hero banner", changed["removed_asset_components"][0]["component_heading"])

    def test_task_generation_marks_uncaptured_reference_as_not_ready(self):
        manifest = {"records": [{
            "source_url": "https://example.test/pet",
            "title": "Pet", "access_status": "http_error",
            "sections": [], "controls": [], "asset_metadata": [],
        }]}
        tasks = CAPTURE.generate_development_tasks(manifest)
        self.assertEqual(1, tasks["task_count"])
        self.assertEqual("needs_review", tasks["tasks"][0]["status"])
        self.assertIn("source_page_not_captured", tasks["tasks"][0]["gaps"])


    def test_state_snapshot_records_pagination_roots_and_current_page_controls(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn("paginationRoots", source)
        self.assertIn("[aria-current=\"page\"]", source)
        self.assertIn("current_pages:paginationControls.filter", source)
        self.assertIn("links,pagination", source)

    def test_state_snapshot_includes_aria_controlled_popovers_and_nested_menu_panels(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn("controlledPopupIds", source)
        self.assertIn("document.getElementById(id)", source)
        self.assertIn("""'[role="menu"]'""", source)
        self.assertIn("""'[role="listbox"]'""", source)
        self.assertIn("popup_panels:popupPanels", source)

    def test_asset_inventory_covers_css_masks_border_images_and_pseudo_elements(self):
        source = MODULE_PATH.read_text(encoding="utf-8")
        self.assertIn("style.maskImage || style.webkitMaskImage", source)
        self.assertIn("style.borderImageSource", source)
        self.assertIn("style.listStyleImage", source)
        self.assertIn("getComputedStyle(el, pseudo)", source)
        self.assertIn("'css_pseudo_background'", source)
        self.assertIn("'css_pseudo_mask'", source)


    def test_spa_route_event_url_canonicalizes_same_origin_and_rejects_unsafe_paths(self):
        self.assertEqual(
            "https://example.test/pets?tab=history",
            CAPTURE.spa_route_event_url(
                "https://example.test/start",
                {"to": "/pets?token=private&tab=history"},
            ),
        )
        for route in (
            "//evil.example/path",
            "https://evil.example/path",
            "/\\\\evil.example/path",
            "/pets\n/other",
        ):
            with self.subTest(route=route):
                with self.assertRaises(ValueError):
                    CAPTURE.spa_route_event_url(
                        "https://example.test/start", {"to": route}
                    )

if __name__ == "__main__":
    unittest.main()
