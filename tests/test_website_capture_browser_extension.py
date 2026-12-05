import json
import re
import unittest
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WebsiteCaptureBrowserExtensionTests(unittest.TestCase):
    def test_extension_manifest_is_minimal_and_mv3(self):
        path = ROOT / "chrome-extension" / "website-intelligence" / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(3, manifest["manifest_version"])
        self.assertIn("activeTab", manifest["permissions"])
        self.assertIn("scripting", manifest["permissions"])
        self.assertEqual(["https://portal.aikstar.com/*"], manifest["host_permissions"])
        self.assertEqual("background.js", manifest["background"]["service_worker"])

    def test_extension_captures_semantic_metadata_only(self):
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        for token in (
            "document.querySelectorAll", "headings", "sections", "controls",
            "links", "asset_metadata", "design_tokens", "cleanUrl",
            "inside_form", "naturalWidth", "devicePixelRatio",
        ):
            self.assertIn(token, popup)
        capture_code = popup.split("const page=result", 1)[0]
        for forbidden in ("document.cookie", "localStorage", "sessionStorage", ".value", "captureVisibleTab"):
            self.assertNotIn(forbidden, capture_code)
        for forbidden in ("document.cookie", "localStorage", "sessionStorage", "captureVisibleTab"):
            self.assertNotIn(forbidden, popup)

    def test_extension_offers_bounded_automatic_recursive_capture_for_any_authorized_site(self):
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.html").read_text(encoding="utf-8")
        script = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        self.assertIn('id="autoCrawl" type="checkbox"', popup)
        self.assertIn('id="sessionCrawl" type="checkbox"', popup)
        self.assertIn('id="maxPages" type="number" min="1" max="100" value="20"', popup)
        self.assertNotIn('id="autoCrawl" type="checkbox" checked', popup)
        self.assertIn('id="maxPages" type="number" min="1" max="100" value="30"', popup)
        self.assertIn('id="maxDepth" type="number" min="0" max="5" value="3"', popup)
        self.assertIn('auto_crawl:autoCrawl,max_pages:maxPages,max_depth:maxDepth', script)
        self.assertNotIn("OurTeacher 页面", popup)

    def test_browser_capture_can_queue_an_authorized_recursive_worker_job(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        tree = __import__("ast").parse(source)
        node = next(
            item for item in __import__("ast").walk(tree)
            if isinstance(item, __import__("ast").FunctionDef)
            and item.name == "website_intelligence_browser_capture_api"
        )
        block = __import__("ast").get_source_segment(source, node)
        for token in (
            "data.get('auto_crawl') is True",
            "validate_job_limits(",
            "ZhixuWebsiteCaptureJob.status.in_(['queued', 'running'])",
            "trigger_type='extension'",
            "status='queued'",
            "crawl_job_key=crawl_job.job_key if crawl_job else None",
            "crawl_job_max_pages=crawl_job.max_pages if crawl_job else None",
            "crawl_job_max_depth=crawl_job.max_depth if crawl_job else None",
            "max_pages=crawl_max_pages, max_depth=crawl_max_depth",
        ):
            self.assertIn(token, block)
        self.assertIn("if crawl_job is None:", block)

    def test_backend_returns_only_server_validated_authorized_links_for_session_crawl(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("next_urls=[", source)
        self.assertIn("item.get('href') for item in metadata.get('links', [])", source)
        self.assertIn("][:100]", source)

    def test_logged_in_session_crawl_is_bounded_same_origin_and_restores_original_tab(self):
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        html = (ROOT / "chrome-extension" / "website-intelligence" / "popup.html").read_text(encoding="utf-8")
        self.assertIn('id="sessionCrawl" type="checkbox"', html)
        self.assertIn('type:"zhixu-wsi-session-crawl"', popup)
        self.assertIn("maxPages>20||maxDepth>3", popup)
        self.assertIn("async function crawlLoggedInSession", background)
        self.assertIn("maxPages>20", background)
        self.assertIn("pageUrl.origin!==originalOrigin", background)
        self.assertIn("next.origin!==originalOrigin", background)
        self.assertIn("await chrome.tabs.update(tabId,{url:originalUrl})", background)
        self.assertIn("const originalTab=await chrome.tabs.get(tabId)", background)
        self.assertIn("new URL(originalUrl).origin!==originalOrigin", background)
        self.assertIn("portalPost(page,{auto_crawl:false})", background)
        self.assertNotIn("chrome.cookies", background)
        self.assertNotIn("storage_state", background)

    def test_extension_requires_explicit_authorization_and_demo_confirmation(self):
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.html").read_text(encoding="utf-8")
        self.assertIn('id="demo"', popup)
        self.assertIn('id="authorize"', popup)
        script = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        self.assertIn('if(!$("demo").checked||!$("authorize").checked)', script)

    def test_background_forwards_recursive_capture_limits_to_authorized_backend(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        self.assertIn("async function portalPost(page,crawlOptions={})", source)
        self.assertIn("args:[page,crawlOptions]", source)
        self.assertIn("func:async(payload,options)=>", source)
        self.assertIn("auto_crawl:options.auto_crawl===true", source)
        self.assertIn("max_pages:options.max_pages", source)
        self.assertIn("max_depth:options.max_depth", source)
        self.assertIn("max_pages:message.max_pages,max_depth:message.max_depth", source)

    def test_background_uses_logged_in_first_party_admin_session_and_csrf(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        self.assertIn('active:false', source)
        self.assertIn('credentials:"same-origin"', source)
        self.assertIn('X-CSRF-Token', source)
        self.assertIn('/api/admin/website-intelligence/browser-captures', source)
        self.assertIn('chrome.tabs.remove(tab.id)', source)
        self.assertNotIn("chrome.cookies", source)
        self.assertNotIn("storage_state", source)

    def test_backend_route_requires_admin_csrf_authorization_and_target_scope(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        tree = __import__("ast").parse(source)
        node = next(
            item for item in __import__("ast").walk(tree)
            if isinstance(item, __import__("ast").FunctionDef)
            and item.name == "website_intelligence_browser_capture_api"
        )
        block = __import__("ast").get_source_segment(source, node)
        for token in (
            "current_user.role != 'admin'", "demo_data_confirmed",
            "authorization_confirmed", "ZhixuWebsiteCaptureTarget",
            "normalize_capture_url", "ZhixuWebsiteCaptureJob",
            "ZhixuWebsiteCapturePage", "status='succeeded'",
            "worker_id = 'chrome-extension'", "metadata_json",
        ):
            self.assertIn(token, block)

    def test_extension_capture_manifest_is_reconstructed_from_mysql(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("job.worker_id == 'chrome-extension'", source)
        self.assertIn("zhixu_ai_chrome_extension", source)
        self.assertIn("private, no-store", source)

    def test_admin_ui_documents_extension_install_and_two_reference_origins(self):
        source = (ROOT / "templates" / "zhixu" / "website_intelligence.html").read_text(encoding="utf-8")
        for token in (
            "Chrome 浏览器一键采集助手", "chrome://extensions",
            "chrome-extension/website-intelligence", "/next/chat",
            "/uploads/pet_view_0713", "截图、弹窗自动探测",
        ):
            self.assertIn(token, source)

    def test_completed_capture_jobs_support_one_click_feature_comparison(self):
        app_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        results_source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        capture_source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        self.assertIn("def website_intelligence_compare_jobs", app_source)
        self.assertIn("def load_job_manifest(capture_job)", app_source)
        self.assertIn("compare_site_features(source_manifest, target_manifest)", app_source)
        self.assertIn("capture_job.worker_id == 'chrome-extension'", app_source)
        self.assertIn("comparison_jobs=comparison_jobs", app_source)
        self.assertIn("生成两站功能差异报告", results_source)
        self.assertIn("csrf_token()", results_source)
        self.assertIn("def compare_site_features(source_manifest: dict, target_manifest: dict)", capture_source)
        self.assertIn("feature_gap_report.json", app_source)

    def test_feature_gap_comparison_covers_structure_navigation_assets_and_quality(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in (
            'fields = ("headings", "sections", "navigation", "controls", "assets", "modules")',
            'elif field == "sections":',
            'elif field == "navigation":',
            'elif field == "assets":',
            '"target_capture_incomplete": target_incomplete',
            'target_quality.get("level")',
        ):
            self.assertIn(token, source)

    def test_modal_snapshots_capture_dialog_content_and_control_inventory(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in (
            "[data-radix-dialog-content]", "text_preview:",
            "link_count:", "bounds:", "controls:",
            "aria-labelledby",
        ):
            self.assertIn(token, source)

    def test_capture_report_is_downloadable_from_admin_results_page(self):
        backend = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("website_intelligence_capture_report_download", backend)
        self.assertIn("capture_report_available=capture_report_available", backend)
        self.assertIn("下载采集质量报告", template)

    def test_checkpoint_saves_discovered_frontier_after_page_inventory(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        start = source.index("records.append(observed)")
        end = source.index("except CaptureCancelled:", start)
        page_block = source[start:end]
        self.assertLess(
            page_block.index("enqueue_discovered(target"),
            page_block.index("report_progress(url)"),
        )
        self.assertIn("temporary_path.replace(checkpoint_path)", source)

    def test_monitoring_migration_adds_target_job_fields_and_indexes(self):
        source = (ROOT / "ops" / "migrations" / "20261205_website_intelligence_v5.py").read_text(encoding="utf-8")
        for token in (
            '"monitor_enabled": "BOOLEAN NOT NULL DEFAULT FALSE"',
            '"monitor_interval_hours": "SMALLINT NOT NULL DEFAULT 24"',
            '"monitor_next_at": "DATETIME(6) NULL"',
            '"monitor_last_change_detected": "BOOLEAN NOT NULL DEFAULT FALSE"',
            '"monitor_last_change_summary": "VARCHAR(500) NOT NULL DEFAULT \'\'"',
            '"trigger_type": "VARCHAR(20) NOT NULL DEFAULT \'manual\'"',
            "ix_zhixu_wsi_target_monitor_due",
            "ix_zhixu_wsi_job_trigger",
            "def upgrade(engine)",
            "def main()",
        ):
            self.assertIn(token, source)

    def test_admin_monitor_api_requires_admin_active_authorization_and_baseline(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        tree = __import__("ast").parse(source)
        node = next(
            item for item in __import__("ast").walk(tree)
            if isinstance(item, __import__("ast").FunctionDef)
            and item.name == "website_intelligence_monitor_target_api"
        )
        block = __import__("ast").get_source_segment(source, node)
        for token in (
            "current_user.role != 'admin'",
            "target.is_active",
            "authorization_expires_at",
            "interval_hours",
            "ZhixuWebsiteCaptureJob",
            "status='succeeded'",
            "demo_data_confirmed=True",
            "monitor_next_at",
            "A.audit",
        ):
            self.assertIn(token, block)

    def test_monitor_disable_cancels_queued_and_stops_running_monitor_jobs(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        tree = __import__("ast").parse(source)
        node = next(
            item for item in __import__("ast").walk(tree)
            if isinstance(item, __import__("ast").FunctionDef)
            and item.name == "website_intelligence_monitor_target_api"
        )
        block = __import__("ast").get_source_segment(source, node)
        self.assertIn("trigger_type='monitor', status='queued'", block)
        self.assertIn("trigger_type='monitor', status='running'", block)
        self.assertIn("job.status = 'cancelled'", block)
        self.assertIn("job.cancel_requested_at = now", block)

    def test_worker_schedules_periodic_jobs_only_for_authorized_sites(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        start = source.index("def schedule_due_monitor_jobs")
        end = source.index("def record_monitor_result", start)
        block = source[start:end]
        for token in (
            "t.monitor_enabled = 1",
            "t.is_active = 1",
            "t.authorization_expires_at >= :now",
            "j2.status = 'succeeded'",
            "j2.demo_data_confirmed = 1",
            "active_job.status IN ('queued', 'running')",
            "FOR UPDATE SKIP LOCKED",
            "'monitor'",
            "probe_interactions, screenshots_enabled",
            "0, 0, 1",
        ):
            self.assertIn(token, block)
        self.assertIn("schedule_due_monitor_jobs(engine, limit=2)", source)

    def test_worker_persists_automatic_monitor_change_alerts(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        start = source.index("def record_monitor_result")
        end = source.index("def claim_next_job", start)
        block = source[start:end]
        self.assertIn("version_diff_summary", block)
        self.assertIn("发现网站结构变化", block)
        self.assertIn("monitor_last_change_detected", block)
        self.assertIn("monitor_last_change_summary", block)
        self.assertIn("monitor_last_at = :now", block)
        self.assertIn("record_monitor_result(engine, job, manifest)", source)
        self.assertIn("record_monitor_result(engine, job, error_summary=summary)", source)

    def test_monitoring_controls_and_deployment_migration_are_wired(self):
        ui = (ROOT / "templates" / "zhixu" / "website_intelligence.html").read_text(encoding="utf-8")
        deploy = (ROOT / "ops" / "zhixu-deploy-root.sh").read_text(encoding="utf-8")
        workflow = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        for token in (
            "自动版本监测", "data-monitor-enabled", "data-monitor-interval",
            "data-save-monitor", "/monitor", "monitor_last_change_summary",
        ):
            self.assertIn(token, ui)
        self.assertIn("python ops/migrations/20261205_website_intelligence_v5.py", deploy)
        self.assertIn("20261205_website_intelligence_v5.py", workflow)

    def test_capture_checkpoint_round_trip_and_scope_validation(self):
        from tools import reference_site_capture as capture
        allowed = {"https://example.test"}
        prefixes = ("/docs",)
        scope = {
            "schema_version": 1,
            "start_url": "https://example.test/docs",
            "allowed_origins": ["https://example.test"],
            "path_prefixes": ["/docs"],
            "resource_scopes": {},
            "max_pages": 5,
            "max_depth": 2,
            "capture_modules": ["auto"],
            "probe_interactions": False,
            "screenshots_enabled": False,
        }
        pending_url = "https://example.test/docs/next"
        completed_url = "https://example.test/docs"
        with tempfile.TemporaryDirectory() as directory:
            checkpoint_path = Path(directory) / "WSI-TEST" / "checkpoint.json"
            capture._save_capture_checkpoint(
                checkpoint_path, scope,
                [(pending_url, 1, completed_url)],
                {completed_url},
                {completed_url, pending_url},
                [{"source_url": completed_url, "access_status": "captured"}],
            )
            loaded = capture._load_capture_checkpoint(
                checkpoint_path, scope, allowed, prefixes, 5, 2
            )
            self.assertIsNotNone(loaded)
            self.assertEqual([(pending_url, 1, completed_url)], loaded["queue"])
            self.assertEqual({completed_url}, loaded["visited"])
            self.assertEqual(1, len(loaded["records"]))
            mismatched_scope = dict(scope, max_pages=6)
            self.assertIsNone(capture._load_capture_checkpoint(
                checkpoint_path, mismatched_scope, allowed, prefixes, 6, 2
            ))

    def test_capture_checkpoint_rejects_out_of_scope_urls_and_restores_screenshots(self):
        from tools import reference_site_capture as capture
        allowed = {"https://example.test"}
        prefixes = ("/docs",)
        scope = {
            "schema_version": 1,
            "start_url": "https://example.test/docs",
            "allowed_origins": ["https://example.test"],
            "path_prefixes": ["/docs"],
            "resource_scopes": {},
            "max_pages": 5,
            "max_depth": 2,
            "capture_modules": ["auto"],
            "probe_interactions": False,
            "screenshots_enabled": True,
        }
        safe_url = "https://example.test/docs/next"
        with tempfile.TemporaryDirectory() as directory:
            job_dir = Path(directory) / "WSI-TEST"
            old_attempt = job_dir / "attempt-1"
            new_attempt = job_dir / "attempt-2"
            old_attempt.mkdir(parents=True)
            new_attempt.mkdir(parents=True)
            (old_attempt / "page.png").write_bytes(b"png")
            checkpoint_path = job_dir / "checkpoint.json"
            capture._save_capture_checkpoint(
                checkpoint_path, scope,
                [
                    (safe_url, 1, "https://example.test/docs"),
                    ("https://outside.test/private", 1, "https://example.test/docs"),
                ],
                {"https://example.test/docs"},
                {"https://example.test/docs", safe_url},
                [{
                    "source_url": "https://example.test/docs",
                    "access_status": "captured",
                    "screenshot_reference": "page.png",
                    "captured_states": [{"screenshot_reference": "page.png"}],
                }],
            )
            loaded = capture._load_capture_checkpoint(
                checkpoint_path, scope, allowed, prefixes, 5, 2
            )
            self.assertEqual(1, len(loaded["queue"]))
            self.assertEqual(safe_url, loaded["queue"][0][0])
            capture._restore_checkpoint_screenshots(loaded["records"], new_attempt)
            self.assertEqual(b"png", (new_attempt / "page.png").read_bytes())

    def test_capture_report_builder_counts_real_manifest_evidence(self):
        from tools.zhixu_website_worker import build_capture_report
        job = {"job_key": "WSI-TEST123", "target_origin": "https://example.test"}
        manifest = {
            "created_at": "2026-12-05T00:00:00+00:00",
            "records": [
                {"access_status": "captured", "page_categories": ["宠物"], "content_modules": ["成长档案"]},
                {"access_status": "capture_incomplete", "page_categories": ["宠物"], "content_modules": []},
                {"access_status": "http_error", "page_categories": [], "content_modules": []},
            ],
            "asset_summary": {"unique_asset_count": 4, "type_count": 2},
            "asset_inventory": {"image": {"count": 4, "examples": []}},
            "hierarchy_summary": {"max_level": 3, "module_count": 1},
            "site_hierarchy": [{"url": "/"}],
            "version_diff_summary": {"available": True, "added": 2},
            "resume_summary": {
                "enabled": True, "resumed": True,
                "previously_completed_pages": 7,
                "remaining_queue_at_manifest": 1,
            },
        }
        report = build_capture_report(job, manifest)
        self.assertEqual(3, report["result"]["page_count"])
        self.assertEqual(1, report["result"]["usable_pages"])
        self.assertEqual(1, report["result"]["incomplete_pages"])
        self.assertEqual(1, report["result"]["failed_pages"])
        self.assertEqual(3, report["site_structure"]["max_level"])
        self.assertEqual(1, report["site_structure"]["module_counts"]["成长档案"])
        self.assertEqual(4, report["assets"]["unique_asset_count"])
        self.assertTrue(report["version_diff"]["available"])
        self.assertTrue(report["resume"]["resumed"])
        self.assertEqual(7, report["resume"]["previously_completed_pages"])

    def test_worker_uses_per_job_checkpoint_path(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn('resume_state_path=str((artifact_root / job_key / "checkpoint.json").resolve())', source)
        self.assertIn('"resume": manifest.get("resume_summary")', source)

    def test_worker_generates_structured_capture_report(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        for token in (
            "def build_capture_report(job: dict, manifest: dict)",
            '"usable_pages": usable', '"incomplete_pages": incomplete',
            '"status_counts": status_counts', '"category_counts": category_counts',
            '"module_counts": module_counts', '"version_diff": diff',
            'report_path = attempt_dir / "capture_report.json"',
            'manifest["capture_report_file"] = "capture_report.json"',
        ):
            self.assertIn(token, source)

    def test_worker_supports_bounded_configurable_concurrency(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn("from concurrent.futures import ThreadPoolExecutor", source)
        self.assertIn('os.environ.get("WSI_MAX_CONCURRENT_JOBS", "1")', source)
        self.assertIn("min(4, int(os.environ.get", source)
        self.assertIn("worker_id=base_worker_id + \"-\" + str(index + 1)", source)
        self.assertIn("while not SHUTDOWN_EVENT.is_set()", source)

    def test_compose_exposes_worker_concurrency_setting(self):
        source = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
        self.assertIn("WSI_MAX_CONCURRENT_JOBS: ${WSI_MAX_CONCURRENT_JOBS:-1}", source)

    def test_results_page_renders_modal_text_and_control_details(self):
        source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("弹窗：", source)
        self.assertIn("dialog.get('text_preview'", source)
        self.assertIn("dialog.get('controls'", source)

    def test_manifest_builds_nested_hierarchy_tree_from_observed_parent_urls(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        self.assertIn("def _build_site_hierarchy(records: list[dict])", source)
        self.assertIn("parent = nodes.get(parent_url)", source)
        self.assertIn('"children": []', source)
        self.assertIn('"site_hierarchy_tree": hierarchy_tree', source)

    def test_pagination_inventory_covers_numbered_and_data_href_controls(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in (
            "pagination = [...document.querySelectorAll(", "[data-page][data-href]",
            "el.getAttribute('data-href')", "page:el.getAttribute('data-page')",
            "slice(0,160).map(el=>({",
        ):
            self.assertIn(token, source)

    def test_asset_inventory_covers_lazy_images_srcset_and_video_posters(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in (
            "data-src", "data-original", "data-lazy-src", "data-srcset",
            "const addSrcset =", "image_srcset", "lazy_srcset",
            "video_poster", "document_resource_hint",
        ):
            self.assertIn(token, source)

    def test_safe_interaction_capture_records_tab_panels_with_stable_targets(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        self.assertIn("tab_panels:tabPanels", source)
        self.assertIn("role=\"tabpanel\"", source)
        self.assertIn("data-zhixu-probe-id", source)
        self.assertIn("probe_id:probeId", source)
        self.assertIn("'[data-zhixu-probe-id=\"%s\"]' % candidate[\"probe_id\"]", source)

    def test_capture_discovers_authorized_robots_sitemaps(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        self.assertIn("import xml.etree.ElementTree as ET", source)
        self.assertIn('re.match(r"\\s*sitemap\\s*:\\s*(\\S+)", line, re.I)', source)
        self.assertIn('origin(start) + "/sitemap.xml"', source)
        self.assertIn("ET.fromstring(xml_text)", source)
        self.assertIn("if not allowed_url(loc, allow, prefixes)", source)
        self.assertIn('"robots_sitemap_directives"', source)

    def test_capture_discovers_authorized_spa_data_href_navigation(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        self.assertIn("const linkSelector = 'a[href],[role=\"link\"][href],[role=\"link\"][data-href],[data-href]'", source)
        self.assertIn("new URL(raw, document.baseURI).href", source)
        self.assertIn("href_source", source)

    def test_worker_reports_page_level_capture_quality_reasons(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn("def summarize_capture_diagnostics(records)", source)
        self.assertIn("robots.txt 不允许采集", source)
        self.assertIn("页面已打开，但未达到结构质量标准", source)
        self.assertIn("failure_summary = summarize_capture_diagnostics(manifest.get(\"records\") or [])", source)
        self.assertIn("error_summary=failure_summary", source)
        self.assertIn('item["quality"].get("level")', source)

    def test_ci_validates_and_packages_the_new_extension(self):
        workflow = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        self.assertIn("chrome-extension/website-intelligence/manifest.json", workflow)
        self.assertIn("node --check chrome-extension/website-intelligence/popup.js", workflow)
        self.assertIn("node --check chrome-extension/website-intelligence/background.js", workflow)
        self.assertIn("Package website intelligence Chrome extension", workflow)
        self.assertIn('WSI_DIR="chrome-extension/website-intelligence"', workflow)
        self.assertIn('zhixu-ai-website-intelligence-extension-v${WSI_VERSION}.zip', workflow)
        self.assertIn("zhixu-ai-chrome-extension-v*.zip", workflow)
        self.assertIn("actions/upload-artifact@v4", workflow)


if __name__ == "__main__":
    unittest.main()
