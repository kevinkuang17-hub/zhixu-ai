import json
import re
import subprocess
import unittest
import tempfile
from pathlib import Path

from tools import reference_site_capture as capture
from tools import zhixu_website_worker as wsi_worker

ROOT = Path(__file__).resolve().parents[1]


class WebsiteCaptureBrowserExtensionTests(unittest.TestCase):
    def test_admin_capture_ui_describes_system_managed_recursive_extension_flow(self):
        template = (ROOT / "templates" / "zhixu" / "website_intelligence.html").read_text(encoding="utf-8")
        for token in (
            "扩展只读取后台指定页面并回传脱敏证据",
            "不允许普通使用者自行添加站点或修改采集范围",
            "后台负责发现页面并创建任务",
            "后台验证任务租约和授权范围",
            "Chrome 仍可能要求用户授予该站点的可选访问权限",
        ):
            self.assertIn(token, template)
        self.assertNotIn("扩展本地只保存断点队列", template)
        self.assertNotIn("扩展在当前 Chrome 登录会话中按授权范围发现页面", template)

    def test_extension_manifest_is_minimal_and_mv3(self):
        path = ROOT / "chrome-extension" / "website-intelligence" / "manifest.json"
        manifest = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(3, manifest["manifest_version"])
        self.assertIn("activeTab", manifest["permissions"])
        self.assertIn("scripting", manifest["permissions"])
        self.assertIn("storage", manifest["permissions"])
        self.assertIn("alarms", manifest["permissions"])
        self.assertEqual(["https://*/*"], manifest["optional_host_permissions"])
        self.assertEqual(["https://portal.aikstar.com/*"], manifest["host_permissions"])
        self.assertEqual("background.js", manifest["background"]["service_worker"])
        workflow = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        package_version = manifest["version"]
        self.assertIn("zhixu-ai-website-intelligence-extension-v" + package_version + ".zip", workflow)
        self.assertNotIn("zhixu-ai-website-intelligence-extension-v1.0.987.zip", workflow)

    def test_authenticated_capture_consumes_backend_owned_bounded_queue(self):
        manifest = json.loads((ROOT / "chrome-extension/website-intelligence/manifest.json").read_text(encoding="utf-8"))
        background = (ROOT / "chrome-extension/website-intelligence/background.js").read_text(encoding="utf-8")
        popup = (ROOT / "chrome-extension/website-intelligence/popup.js").read_text(encoding="utf-8")
        popup_html = (ROOT / "chrome-extension/website-intelligence/popup.html").read_text(encoding="utf-8")
        self.assertIn("storage", manifest["permissions"])
        self.assertIn("alarms", manifest["permissions"])
        for token in (
            "wsiStartAuthenticatedCrawl", "wsiProcessNextCrawlPage",
            "chrome.storage.local", "chrome.alarms.onAlarm",
            "const maxPages=Math.min(20", "const maxDepth=3",
            "portalGetCaptureScope(state.scope.origin)",
            "portalClaimBrowserTask(state.session_id)",
            "task_key:task.job_key", "task.crawl_group",
            "queue:[],visited:[startUrl]",
            "await portalPost(startPage,{idempotency_key:",
            "wsiIdempotencyKey", "zhixu-wsi-start-crawl",
            "wsiStopAuthenticatedCrawl", "zhixu-wsi-stop-crawl",
            "chrome.runtime.onStartup",
        ):
            self.assertIn(token, background)
        process_start = background.index("async function wsiProcessNextCrawlPage")
        process_end = background.index("async function wsiStopAuthenticatedCrawl", process_start)
        process_block = background[process_start:process_end]
        self.assertNotIn("state.queue.push", process_block)
        self.assertNotIn("page.links", process_block)
        self.assertNotIn("state.queue.shift", process_block)
        for token in ("zhixu-wsi-start-crawl", "demo_data_confirmed:true", "authorization_confirmed:true"):
            self.assertIn(token, popup)
        self.assertIn("chrome.permissions.request", popup)
        self.assertIn("停止后台采集会话", popup_html)
        self.assertIn("zhixu-wsi-stop-crawl", popup)
        self.assertIn("retry_count", popup)
        self.assertIn("last_error", popup)
        self.assertNotIn("chrome.cookies", background)
        self.assertNotIn("document.cookie", background)
        self.assertNotIn("localStorage", background)
        self.assertNotIn("sessionStorage", background)

    def test_extension_uses_shared_bounded_background_capture_for_semantic_and_lazy_assets(self):
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        for token in (
            "zhixu-wsi-capture-current", "demo_data_confirmed:true",
            "authorization_confirmed:true",
        ):
            self.assertIn(token, popup)
        start = background.index("async function wsiReadPage(tabId)")
        end = background.index("chrome.runtime.onMessage.addListener", start)
        capture_code = background[start:end]
        for token in (
            "document.querySelectorAll", "headings", "sections", "controls", "links",
            "asset_metadata", "design_tokens", "dialogs", "tabs", "tab_panels", "expanded",
            "scroll_capture", "maxScrollSteps=8", "window.scrollTo",
            "data-src", "data-original", "data-lazy-src", "data-srcset",
            "srcsetCandidates", "css_background", "naturalWidth", "devicePixelRatio",
        ):
            self.assertIn(token, capture_code)
        for forbidden in (
            "document.cookie", "localStorage", "sessionStorage", "captureVisibleTab",
            "chrome.cookies",
        ):
            self.assertNotIn(forbidden, capture_code)
        self.assertIn("restored_scroll_y", capture_code)
        self.assertIn("visible_semantic_metadata_and_bounded_lazy_load_scroll", capture_code)

    def test_browser_extension_discovers_spa_router_destinations_without_clicking(self):
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        start = background.index("async function wsiReadPage(tabId)")
        end = background.index("chrome.runtime.onMessage.addListener", start)
        block = background[start:end]
        for token in (
            "button[data-route]", '[role="button"][data-route]',
            "[data-to]", "router-link[to]", "[routerlink]",
            "href_source", "linkMap", "safeUrl(e.getAttribute(hrefSource))",
        ):
            self.assertIn(token, block)
        self.assertIn("const links=[...linkMap.values()].slice(0,250)", block)
        self.assertNotIn("e.click()", block)
        self.assertNotIn("dispatchEvent", block)
        self.assertIn("preserveSpaHash=true", block)
        self.assertIn('const hashbang=fragment.startsWith("!/")', block)
        self.assertIn('u.hash=(hashbang?"#!":"#")+normalizePath(routeUrl.pathname)+routeUrl.search', block)
        self.assertIn("safeUrl(location.href)", block)
        self.assertIn("safeUrl(raw,true,false)", block)
        self.assertIn("Ordinary in-page anchors are not independent SPA route identities", block)

    def test_recursive_crawl_group_page_tree_aggregates_mysql_page_lineage(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        template = (ROOT / "templates" / "zhixu" / "website_intelligence_crawl_group.html").read_text(encoding="utf-8")
        results = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_crawl_group_page(")
        end = source.index("def website_intelligence_results_page(", start)
        route = source[start:end]
        for token in (
            "current_user.role != 'admin'",
            "re.fullmatch(r'[A-F0-9]{32}', crawl_group)",
            "ZhixuWebsiteCapturePage.metadata_json.like",
            "ZhixuWebsiteCaptureJob.worker_id == 'chrome-extension'",
            "context.get('crawl_group') != crawl_group",
            "pages.sort(key=lambda item: (item['sequence'], item['depth'], item['id']))",
            "_evidence_count('sections')",
            "_evidence_count('controls')",
            "_evidence_count('dialogs')",
            "_evidence_count('asset_metadata')",
            "(metadata.get('scroll_capture') or {}).get('steps', 0)",
            "evidence_totals =",
            "status_counts =",
            "group_prefix = 'X' + crawl_group + '-'",
            "page_job_ids = db.session.query(",
            "ZhixuWebsiteCaptureJob.job_key.like(group_prefix + '%')",
            "batch_status_counts",
            "'discovered': batch_total",
            "'queued': batch_status_counts.get('queued', 0)",
            "'running': batch_status_counts.get('running', 0)",
            "'failed': batch_failed",
            "batch_overall_status = 'running' if batch_status_counts.get('running', 0) else 'queued'",
            "batch_overall_status = 'partial'",
            "batch_overall_status = 'failed'",
            "batch_overall_status = 'cancelled'",
            "batch_unclassified = max(",
            "batch_overall_status = 'partial'",
            "batch_overall_status = 'succeeded'",
            "'overall_status': batch_overall_status",
            "batch_summary=batch_summary",
        ):
            self.assertIn(token, route)
        for token in ("page.evidence.sections", "page.evidence.controls", "page.evidence.dialogs",
                      "page.evidence.assets", "evidence_totals.get('scroll_steps', 0)",
                      "不等于页面完整度或视觉验收通过"):
            self.assertIn(token, template)
        for token in (
            "batch_summary.total", "batch_summary.queued",
            "batch_summary.running", "batch_summary.succeeded",
            "batch_summary.failed", "batch_summary.cancelled",
            "batch_summary.pending", "batch_summary.overall_status",
            "全部任务完成", "部分完成，存在失败或取消任务",
            "全部任务失败", "任务已取消", "正在执行", "等待执行",
        ):
            self.assertIn(token, template)
        self.assertIn("page.referrer_url", template)
        self.assertIn("page.depth", template)
        self.assertIn("page.job_key", template)
        self.assertIn("website_intelligence_crawl_group_page", results)

    def test_backend_preserves_safe_spa_route_identity_and_filters_sensitive_route_query(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def _wsi_browser_page_identity_url(")
        end = source.index("_WSI_EXT_SENSITIVE = re.compile(", start)
        block = source[start:end]
        self.assertIn("normalize_capture_url(raw_url, allowed_origin, prefixes)", block)
        self.assertIn("fragment.startswith('!/')", block)
        self.assertIn("route.startswith('/')", block)
        self.assertIn("route.startswith('//')", block)
        self.assertIn("unsafe_spa_route", block)
        self.assertIn("urllib.parse.parse_qsl", block)
        self.assertIn("_WSI_EXT_SENSITIVE.search(key)", block)
        self.assertIn("return canonical + '#' + ('!' if hashbang else '') + safe_route", block)
        api_start = source.index("def website_intelligence_browser_capture_api(")
        api_end = source.index("idempotency_key = str(data.get('idempotency_key')", api_start)
        api = source[api_start:api_end]
        self.assertIn("_wsi_browser_page_identity_url(raw_url, target.origin, prefixes)", api)
        self.assertIn("_wsi_browser_page_identity_url(parent_url, target.origin, prefixes)", api)

    def test_authenticated_extension_waits_for_stable_spa_route_before_capture(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        start = source.index("function wsiWaitForTab(")
        end = source.index("async function wsiIdempotencyKey", start)
        block = source[start:end]
        self.assertIn("change.url", block)
        self.assertIn("currentUrl!==expectedUrl", block)
        self.assertIn('tab.status==="complete"', block)
        self.assertIn("Date.now()-stableSince>=1200", block)
        self.assertIn("setTimeout(inspect,120)", block)
        self.assertNotIn("new URL(tab.url).origin===new URL(expectedUrl).origin", block)


    def test_browser_session_capture_derives_generic_modules_and_page_archetypes(self):
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        for token in (
            'document.querySelectorAll("nav,[role=navigation],header nav,aside nav")',
            'document.querySelectorAll("body *")', "node_index", "parent_index", "grid_template_columns", "background_color",
            "const navigation=", "const dom_elements=", "asset_type",
        ):
            self.assertIn(token, background)
        backend = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = backend.index("def website_intelligence_browser_capture_api")
        end = backend.index("idempotency_key = str(data.get('idempotency_key')", start + 20)
        block = backend[start:end]
        self.assertIn("_asset_component_summary", block)
        self.assertIn("metadata['asset_component_summary']", block)
        self.assertIn("_derive_content_modules(metadata)", block)
        self.assertIn("_derive_structural_understanding(metadata, source_url)", block)
        self.assertIn("_derive_layout_tree(metadata)", block)
        self.assertIn("metadata['layout_tree']", block)
        self.assertIn("_layout_signature", block)
        self.assertIn("metadata['layout_signature']", block)
        self.assertIn("'navigation'", block)
        self.assertIn("'dom_elements'", block)
        self.assertNotIn("ourteacher", block.casefold())
        results = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("page_archetypes", results)
        self.assertIn("content_modules", results)
        self.assertIn("页面布局树与计算样式", results)
        self.assertIn("桌面 / 平板 / 手机响应式布局观察", results)
        self.assertIn("响应式布局：", results)
        capture_source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        self.assertIn("visible_dom_layout_tree_v1", capture_source)
        self.assertIn("responsive_layout_observation_v1", capture_source)
        self.assertIn("component_node_index:indexedScope ? visibleDomIndex.get(indexedScope) : null", capture_source)
        self.assertIn('"component_bounds": ref.get("component_bounds")', capture_source)
        self.assertIn("DOM 节点 #", results)
        self.assertIn("_responsive_layout_snapshot(page, viewport_width, viewport_height)", capture_source)
        self.assertIn("window.scrollTo(0, scrollY)", capture_source)

    def test_extension_has_one_shared_capture_channel_without_legacy_duplicate(self):
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        self.assertIn("zhixu-wsi-capture-current", background)
        self.assertIn("wsiReadPage(tabId)", background)
        self.assertIn("zhixu-wsi-capture-current", popup)
        for legacy in ("captureTabPage", "crawlLoggedInSession", "zhixu-wsi-session-crawl", "zhixu-wsi-upload"):
            self.assertNotIn(legacy, background)

    def test_browser_capture_scroll_metadata_is_validated_and_rendered(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_api")
        end = source.index("# Links remain same-origin", start + 20)
        block = source[start:end]
        self.assertIn("'scroll_capture'", block)
        self.assertIn("not isinstance(metadata['scroll_capture'], dict)", block)
        results = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("登录态页面滚动与懒加载采集", results)
        self.assertIn("lazy_candidate_count", results)

    def test_extension_is_data_only_and_only_manages_bounded_local_crawl_state(self):
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        html = (ROOT / "chrome-extension" / "website-intelligence" / "popup.html").read_text(encoding="utf-8")
        self.assertIn("zhixu-wsi-capture-current", popup)
        self.assertIn("zhixu-wsi-start-crawl", popup + background)
        self.assertIn("portalPost(page", background)
        self.assertIn("wsiProcessNextCrawlPage", background)
        self.assertIn("chrome.storage.local", background)
        self.assertIn("chrome.alarms", background)
        self.assertIn("启动后台派发采集", html)
        self.assertNotIn("chrome.cookies", background)
        self.assertNotIn("document.cookie", background)
        self.assertNotIn("localStorage", background)
        self.assertNotIn("sessionStorage", background)
        self.assertNotIn("captureVisibleTab", background)

    def test_browser_capture_api_never_creates_recursive_crawl_jobs(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_api")
        end = len(source)
        block = source[start:end]
        self.assertIn("ZhixuWebsiteCaptureJob(", block)
        self.assertIn("ZhixuWebsiteCapturePage(", block)
        self.assertIn("'crawl_context'", block)
        self.assertIn("_wsi_browser_page_identity_url(parent_url, target.origin, prefixes)", block)
        self.assertIn("'crawl_group': crawl_group", block)
        self.assertIn("engineering_task_key = 'WSI-DATA-'", block)
        self.assertIn("engineering_task_created = False", block)
        self.assertNotIn("crawl_job", block)
        self.assertNotIn("auto_crawl", block)
        self.assertNotIn("validate_job_limits", block)

    def test_backend_persists_extension_page_as_mysql_capture_record(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_api")
        end = len(source)
        block = source[start:end]
        self.assertIn("row = task_row or ZhixuWebsiteCaptureJob(", block)
        self.assertIn("page_row = ZhixuWebsiteCapturePage(", block)
        self.assertIn("db.session.commit()", block)
        self.assertIn("worker_id='chrome-extension'", block)
        self.assertIn("metadata_json=json.dumps(metadata, ensure_ascii=False)", block)
        self.assertIn("engineering_task_key = 'WSI-DATA-'", block)
        self.assertIn("ZhixuEngineeringTask.query.filter_by", block)
        self.assertIn("module_id='website_intelligence'", block)
        self.assertIn("status='proposed'", block)
        self.assertIn("db.session.add(ZhixuEngineeringTask(", block)
        self.assertIn("处理要求：研发人员需在知序 AI 中确认对应目标页面", block)

    def test_extension_uses_system_managed_site_scope_and_default_capture_mode(self):
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.html").read_text(encoding="utf-8")
        script = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        self.assertNotIn('id="sessionCrawl"', popup)
        self.assertIn('id="demo" type="checkbox"', popup)
        self.assertIn('id="authorize" type="checkbox"', popup)
        self.assertNotIn('id="demo" type="checkbox" checked', popup)
        self.assertNotIn('id="authorize" type="checkbox" checked', popup)
        self.assertNotIn('id="autoCrawl"', popup)
        self.assertNotIn('id="maxPages" type="number"', popup)
        self.assertIn('type:"zhixu-wsi-scope",origin:u.origin', script)
        self.assertIn('type:"zhixu-wsi-capture-current"', script)
        self.assertIn('任务已由知序 AI 后台自动登记', script)
        self.assertIn('pathInScope(u.pathname,prefixes)', script)
        self.assertIn('此网站尚未由管理员登记授权', script)
        self.assertNotIn("OurTeacher 页面", popup)


    def test_backend_returns_only_server_validated_authorized_links_for_session_crawl(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("next_urls=[", source)
        self.assertIn("item.get('href') for item in metadata.get('links', [])", source)
        self.assertIn("][:100]", source)


    def test_extension_requires_explicit_authorization_and_demo_confirmation(self):
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.html").read_text(encoding="utf-8")
        self.assertIn('id="demo"', popup)
        self.assertIn('id="authorize"', popup)
        script = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        self.assertIn('if(!$("demo").checked||!$("authorize").checked)', script)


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
            "Chrome 浏览器页面数据采集助手", "chrome://extensions",
            "chrome-extension/website-intelligence", "/next/chat",
            "/uploads/pet_view_0713", "扩展只负责取数", "后台验证任务租约和授权范围", "不截图",
        ):
            self.assertIn(token, source)

    def test_completed_capture_jobs_support_one_click_feature_comparison(self):
        app_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        results_source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        capture_source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        self.assertIn("def website_intelligence_compare_jobs", app_source)
        self.assertIn("def load_job_manifest(capture_job)", app_source)
        self.assertIn("compare_site_features(", app_source)
        self.assertIn("manual_mappings=manual_mappings", app_source)
        self.assertIn("capture_job.worker_id == 'chrome-extension'", app_source)
        self.assertIn("comparison_jobs=comparison_jobs", app_source)
        self.assertIn("生成两站功能差异报告", results_source)
        self.assertIn("csrf_token_value", results_source)
        self.assertIn("def compare_site_features(", capture_source)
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
            page_block.index("enqueue_discovered("),
            page_block.index("report_progress(url)"),
        )
        self.assertIn('source = discovered.get("source") or "navigation"', page_block)
        self.assertIn('"source": "spa_runtime"', source)
        self.assertIn('"queued_route_count"', source)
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
            "wsi-monitor-alert-panel", "wsi-monitor-alert-rows",
            "查看监测证据", "changedTargets=targetRecords.filter",
            "wsi-monitor-history-panel", "wsi-monitor-history-rows",
            "monitorJobs=(jobs.jobs||[]).filter(j=>j.trigger_type==='monitor')",
            "查看监测结果",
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
                frontier_audit={
                    "candidate_count": 3, "queued_count": 1,
                    "by_source": {"sitemap": 2, "navigation": 1},
                    "rejected": {"duplicate": 1, "unexpected": 99},
                },
            )
            loaded = capture._load_capture_checkpoint(
                checkpoint_path, scope, allowed, prefixes, 5, 2
            )
            self.assertIsNotNone(loaded)
            self.assertEqual([(pending_url, 1, completed_url)], loaded["queue"])
            self.assertEqual({completed_url}, loaded["visited"])
            self.assertEqual(1, len(loaded["records"]))
            self.assertEqual(3, loaded["frontier_audit"]["candidate_count"])
            self.assertEqual(2, loaded["frontier_audit"]["by_source"]["sitemap"])
            self.assertNotIn("unexpected", loaded["frontier_audit"]["rejected"])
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
        manifest["discovery_summary"] = {
            "frontier_audit": {
                "candidate_count": 8, "queued_count": 5,
                "rejected": {"out_of_scope": 2, "duplicate": 1},
                "by_source": {"sitemap": 3, "navigation": 5},
            },
            "limits": {"max_pages": 100, "max_depth": 4},
        }
        report = build_capture_report(job, manifest)
        self.assertEqual(8, report["discovery"]["frontier_audit"]["candidate_count"])
        self.assertEqual(2, report["discovery"]["frontier_audit"]["rejected"]["out_of_scope"])
        self.assertEqual(100, report["discovery"]["limits"]["max_pages"])

    def test_worker_uses_per_job_checkpoint_path(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn('resume_state_path=str((artifact_root / job_key / "checkpoint.json").resolve())', source)
        self.assertIn('"resume": manifest.get("resume_summary")', source)

    def test_auto_engineering_tasks_are_evidence_backed_and_deterministic(self):
        job = {
            "job_key": "WSI-ABC123",
            "target_origin": "https://reference.example",
            "start_url": "https://reference.example/home",
        }
        manifest = {
            "records": [
                {
                    "access_status": "captured",
                    "page_archetypes": [{"label": "landing"}],
                    "content_modules": ["hero", "navigation"],
                    "layout_signature": "layout-a",
                    "asset_metadata": [{"asset_type": "image"}],
                    "source_url": "https://reference.example/home",
                    "title": "Home",
                },
                {
                    "access_status": "authentication_required",
                    "source_url": "https://reference.example/account",
                    "title": "Account",
                },
            ],
            "discovery_summary": {
                "frontier_audit": {
                    "candidate_count": 4,
                    "queued_count": 1,
                    "rejected": {"page_limit": 2, "depth_limit": 0},
                }
            },
            "resume_summary": {"remaining_queue_at_manifest": 1},
        }
        first = wsi_worker.build_auto_engineering_tasks(job, manifest)
        second = wsi_worker.build_auto_engineering_tasks(job, manifest)
        self.assertEqual(first, second)
        self.assertEqual(2, len(first))
        self.assertTrue(first[0]["task_key"].startswith("WSI-SITE-"))
        self.assertTrue(first[1]["task_key"].startswith("WSI-COVER-"))
        self.assertIn("不得将参考站点存在的功能直接认定为知序 AI 缺失", first[0]["description"])
        self.assertIn("authentication_required", first[1]["description"])
        self.assertIn("frontier_queued", first[0]["description"])

    def test_feature_gap_resolution_requires_usable_evidence_and_reports_partial_state(self):
        reference = {
            "records": [{
                "source_url": "https://reference.example/home",
                "access_status": "captured",
                "quality": {"level": "usable"},
                "headings": ["Overview", "Rewards"],
            }]
        }
        target = {
            "records": [{
                "source_url": "https://zhixu.example/home",
                "access_status": "captured",
                "quality": {"level": "usable"},
                "headings": ["Overview"],
            }]
        }
        result = wsi_worker.evaluate_feature_gap_resolution(
            reference, target,
            "https://reference.example/home", "https://zhixu.example/home",
            "headings", ["Overview", "Rewards"],
        )
        self.assertEqual("partially_resolved", result["status"])
        self.assertEqual(["Overview"], result["found_features"])
        self.assertEqual(["Rewards"], result["remaining_features"])
        target["records"][0]["quality"]["level"] = "insufficient"
        blocked = wsi_worker.evaluate_feature_gap_resolution(
            reference, target,
            "https://reference.example/home", "https://zhixu.example/home",
            "headings", ["Overview", "Rewards"],
        )
        self.assertEqual("inconclusive", blocked["status"])

    def test_frontier_continuation_keeps_only_deduplicated_authorized_urls(self):
        job = {"job_key": "WSI-ROOT"}
        checkpoint = {
            "scope": {
                "allowed_origins": ["https://reference.example"],
                "path_prefixes": ["/docs"],
            },
            "queue": [
                ["https://reference.example/docs/start", 1, "https://reference.example/docs"],
                ["https://reference.example/docs/start", 1, "https://reference.example/docs"],
                ["https://reference.example/admin", 1, "https://reference.example/docs"],
                ["https://outside.example/docs/other", 1, "https://reference.example/docs"],
                ["https://reference.example/docs/deep", 6, "https://reference.example/docs"],
                ["https://reference.example/docs/child", 2, "https://outside.example/"],
                ["//outside.example/docs", 1, "https://reference.example/docs"],
            ],
            "frontier_audit": {"candidate_count": 7, "rejected": {"out_of_scope": 2}},
        }
        result = wsi_worker.prepare_frontier_continuation(job, checkpoint)
        self.assertIsNotNone(result)
        self.assertEqual(
            [["https://reference.example/docs/start", 1, "https://reference.example/docs"]],
            result["queue"],
        )
        self.assertEqual(
            ["https://reference.example/docs/start"],
            result["queued"],
        )
        self.assertEqual([], result["visited"])
        self.assertEqual([], result["records"])
        self.assertEqual(2, result["frontier_audit"]["rejected"]["out_of_scope"])

    def test_page_mapping_resolution_requires_exact_usable_target_page(self):
        verification = {
            "records": [
                {
                    "source_url": "https://zhixu.example/pets/",
                    "access_status": "captured",
                    "quality": {"level": "usable"},
                    "title": "Pet Center",
                },
                {
                    "source_url": "https://zhixu.example/account/",
                    "access_status": "captured",
                    "quality": {"level": "insufficient"},
                    "title": "Account",
                },
            ]
        }
        resolved = wsi_worker.evaluate_page_mapping_resolution(
            verification, "https://zhixu.example/pets/"
        )
        self.assertEqual("candidate_resolved", resolved["status"])
        self.assertEqual(0, resolved["remaining_count"])
        self.assertIn("administrator acceptance", resolved["reason"])

        weak = wsi_worker.evaluate_page_mapping_resolution(
            verification, "https://zhixu.example/account/"
        )
        self.assertEqual("inconclusive", weak["status"])
        self.assertEqual(1, weak["remaining_count"])

        missing = wsi_worker.evaluate_page_mapping_resolution(
            verification, "https://zhixu.example/missing/"
        )
        self.assertEqual("inconclusive", missing["status"])
        self.assertEqual(0, missing["found_count"])
        self.assertEqual(1, missing["remaining_count"])

    def test_worker_generates_structured_capture_report(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        for token in (
            "def build_capture_report(job: dict, manifest: dict)",
            '"usable_pages": usable', '"incomplete_pages": incomplete',
            '"status_counts": status_counts', '"category_counts": category_counts',
            '"module_counts": module_counts', '"version_diff": diff',
            "def persist_capture_artifacts(attempt_dir: Path, job: dict, manifest: dict)",
            'manifest["capture_report_file"] = "capture_report.json"',
            '(attempt_dir / "capture_report.json").write_text(',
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

    def test_asset_component_summary_maps_assets_to_semantic_components(self):
        summary = capture._asset_component_summary([
            {
                "source_url": "https://example.test/catalog",
                "asset_metadata": [
                    {"asset_type": "image", "component_refs": [
                        {"component_id": "component-1", "component_type": "section", "component_label": "Featured", "reference_count": 2}
                    ]},
                    {"asset_type": "vector_icon", "component_refs": [
                        {"component_id": "component-1", "component_type": "section", "component_label": "Featured", "reference_count": 1},
                        {"component_id": "component-2", "component_type": "nav", "component_label": "Main menu", "reference_count": 1}
                    ]},
                    {"asset_type": "font", "component_refs": []},
                ],
            },
            {
                "source_url": "https://example.test/about",
                "asset_metadata": [
                    {"asset_type": "image", "component_refs": [
                        {"component_id": "component-3", "component_type": "article", "component_label": "About", "reference_count": 1}
                    ]},
                ],
            },
        ])
        self.assertEqual(4, summary["asset_count"])
        self.assertEqual(3, summary["associated_asset_count"])
        self.assertEqual(1, summary["unassociated_asset_count"])
        self.assertEqual(0.75, summary["association_rate"])
        self.assertEqual(3, summary["component_count"])
        featured = next(item for item in summary["components"] if item["component_label"] == "Featured")
        self.assertEqual(2, featured["asset_count"])
        self.assertEqual(3, featured["reference_count"])

    def test_playwright_asset_inventory_attaches_semantic_component_references(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in ("componentContext", "component_refs", "component_heading", "_asset_component_summary(records)"):
            self.assertIn(token, source)

    def test_browser_extension_asset_inventory_attaches_component_references(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        for token in ("component_ref", "component_refs", "component_id", "...assetContext(e)"):
            self.assertIn(token, source)

    def test_results_ui_displays_asset_to_component_relationships(self):
        source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("关联页面组件：", source)
        self.assertIn("asset.get('component_refs', [])[:8]", source)
        self.assertIn("组件关联：未识别到明确的语义组件归属", source)

    def test_capture_report_exposes_asset_component_association(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn('"component_association": manifest.get("asset_component_summary")', source)

    def test_hash_router_urls_remain_distinct_crawl_identities(self):
        from tools.reference_site_capture import normalize_discovery_url, allowed_url
        first = normalize_discovery_url("https://example.test/#/pets")
        second = normalize_discovery_url("https://example.test/#/shop")
        self.assertNotEqual(first, second)
        self.assertEqual("https://example.test/#/pets", first)
        self.assertTrue(allowed_url(first, {"https://example.test"}, ()))

    def test_spa_route_event_targets_are_canonicalized_and_reject_unsafe_paths(self):
        from tools.reference_site_capture import spa_route_event_url
        base = "https://example.test/app"
        self.assertEqual(
            "https://example.test/#/pets",
            spa_route_event_url(base, {"to": "/#/pets?student_id=123"}),
        )
        self.assertEqual(
            "https://example.test/settings",
            spa_route_event_url(base, {"to": "/settings?token=private"}),
        )
        for invalid in (
            "//outside.example/path",
            "https://outside.example/path",
            "/\\\\outside.example/path",
            "/bad\\\\path",
            "",
        ):
            with self.subTest(route=invalid):
                with self.assertRaises(ValueError):
                    spa_route_event_url(base, {"to": invalid})

    def test_hash_router_normalization_removes_sensitive_fragment_parameters(self):
        from tools.reference_site_capture import normalize_discovery_url, redact_route_url
        normalized = normalize_discovery_url(
            "https://example.test/#/users/12345?tab=profile&access_token=secret"
        )
        self.assertIn("#/users/12345?tab=profile", normalized)
        self.assertNotIn("secret", normalized)
        redacted = redact_route_url(normalized)
        self.assertIn("#/users/", redacted)
        self.assertNotIn("12345", redacted)
        self.assertNotIn("secret", redacted)

    def test_hashbang_routes_preserve_bang_marker(self):
        from tools.reference_site_capture import normalize_discovery_url, redact_route_url
        route = normalize_discovery_url("https://example.test/#!/dashboard")
        self.assertEqual("https://example.test/#!/dashboard", route)
        self.assertEqual("https://example.test/#!/dashboard", redact_route_url(route))

    def test_non_route_anchor_fragments_are_not_crawled_as_distinct_pages(self):
        from tools.reference_site_capture import normalize_discovery_url
        self.assertEqual(
            "https://example.test/help",
            normalize_discovery_url("https://example.test/help#faq"),
        )

    def test_spa_runtime_summary_aggregates_framework_and_router_evidence(self):
        from tools.reference_site_capture import _spa_runtime_summary
        summary = _spa_runtime_summary([
            {"spa_runtime": {"framework": "react", "routing_mode": "history_or_attribute_router", "app_mount_detected": True, "client_route_link_count": 4}},
            {"spa_runtime": {"framework": "vue", "routing_mode": "hash_router", "app_mount_detected": True, "client_route_link_count": 3}},
            {"spa_runtime": {"framework": "unknown", "routing_mode": "standard_or_unknown", "app_mount_detected": False, "client_route_link_count": 0}},
        ])
        self.assertEqual(3, summary["diagnosed_page_count"])
        self.assertEqual({"react": 1, "vue": 1, "unknown": 1}, summary["framework_counts"])
        self.assertEqual(2, summary["app_mount_pages"])
        self.assertEqual(7, summary["client_route_link_count"])

    def test_capture_inventory_includes_generic_spa_runtime_diagnostics(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in ("spa_runtime:spaRuntime", "hash_router", "history_or_attribute_router", "framework_evidence", "app_mount_detected"):
            self.assertIn(token, source)

    def test_reference_capture_observes_spa_history_transitions_without_executing_controls(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in (
            "context.add_init_script",
            "__zhixuWsiRouteObserverInstalled",
            "__zhixuWsiRouteEvents",
            "history[method]",
            "popstate",
            "hashchange",
            "spa_route_transitions",
            "events:(window.__zhixuWsiRouteEvents || []).slice(0,100)",
        ):
            self.assertIn(token, source)
        self.assertIn("url.hash.split('?')[0]", source)
        self.assertNotIn("document.querySelector('button').click()", source)

    def test_reference_capture_queues_observed_spa_routes_through_authorized_frontier(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in (
            'observed.get("spa_route_transitions", {}).get("events")',
            'route_event.get("to")',
            'route_path.startswith("/")',
            'route_path.startswith("//")',
            'spa_route_event_url(url, route_event)',
            'discovered_links.append({',
            '"source": "spa_runtime"',
            'enqueue_discovered(\n                            target, depth + 1, url, source',
            '"queued_route_count"',
            'json.dumps(observed, ensure_ascii=False, indent=2)',
        ):
            self.assertIn(token, source)


        from tools.reference_site_capture import _detect_authentication_wall
        login = _detect_authentication_wall(
            "https://example.test/account/sign-in",
            "Welcome back",
            ["Please sign in"],
            ["Enter your password to continue"],
            [{"type": "password", "label": "Password"}],
        )
        self.assertEqual("login_required", login["status"])
        self.assertTrue(login["login_wall_detected"])
        self.assertIn("visible_password_field", login["evidence"])
        self.assertFalse(login["credentials_collected"])
        ordinary = _detect_authentication_wall(
            "https://example.test/help/login-options",
            "Login options explained",
            ["How account login works"],
            ["Contact support for help"],
            [{"type": "text", "label": "Search"}],
        )
        self.assertEqual("not_detected", ordinary["status"])
        password_only = _detect_authentication_wall(
            "https://example.test/profile",
            "Profile",
            ["Profile details"],
            ["Update your account"],
            [{"type": "password", "label": "Current password"}],
        )
        self.assertEqual("not_detected", password_only["status"])

    def test_authentication_coverage_summary_counts_login_walls(self):
        from tools.reference_site_capture import _authentication_coverage_summary
        summary = _authentication_coverage_summary([
            {"authentication": {"status": "login_required"}},
            {"authentication": {"status": "not_detected"}},
            {},
        ])
        self.assertEqual(3, summary["page_count"])
        self.assertEqual(1, summary["login_required_pages"])
        self.assertEqual(1, summary["status_counts"]["unknown"])
        self.assertEqual(0.3333, summary["login_wall_rate"])

    def test_worker_persists_authentication_required_as_reviewable_page_status(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn('"authentication_required"', source)
        self.assertIn('item.get("access_status") in {"capture_incomplete", "authentication_required"}', source)
        self.assertIn('fingerprint = capture._fingerprint(record) if access_status == "captured" else None', source)

    def test_capture_report_exposes_authentication_coverage(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn('"authentication_coverage": manifest.get("authentication_coverage_summary")', source)

    def test_interaction_coverage_summary_distinguishes_safe_attempted_and_captured(self):
        from tools.reference_site_capture import _interaction_coverage_summary
        records = [
            {
                "interaction_inventory": [
                    {"safe_to_probe": True, "probe_result": "captured"},
                    {"safe_to_probe": True, "probe_result": "failed:TimeoutError"},
                    {"safe_to_probe": True},
                    {"safe_to_probe": False, "decision": "form_submission"},
                ],
                "captured_states": [{"state_key": "s1"}, {"state_key": "s2"}],
            },
            {
                "interaction_inventory": [{"safe_to_probe": True, "probe_result": "blocked_external_navigation"}],
                "captured_states": [],
            },
        ]
        summary = _interaction_coverage_summary(records)
        self.assertEqual(2, summary["page_count"])
        self.assertEqual(4, summary["safe_candidates"])
        self.assertEqual(1, summary["unsafe_candidates"])
        self.assertEqual(3, summary["attempted_candidates"])
        self.assertEqual(2, summary["captured_states"])
        self.assertEqual(1, summary["failed_probes"])
        self.assertEqual(1, summary["blocked_external_navigation"])
        self.assertEqual(1, summary["unattempted_safe_candidates"])
        self.assertEqual(0.75, summary["probe_coverage_ratio"])

    def test_capture_report_exposes_dynamic_interaction_coverage(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn('"interaction_coverage": manifest.get("interaction_coverage_summary")', source)

    def test_site_hierarchy_keeps_orphans_and_breaks_cycles(self):
        from tools.reference_site_capture import _build_site_hierarchy, _hierarchy_integrity_summary
        records = [
            {"source_url": "https://example.test/a", "title": "A", "site_level": 1, "parent_url": "https://example.test/b"},
            {"source_url": "https://example.test/b", "title": "B", "site_level": 2, "parent_url": "https://example.test/a"},
            {"source_url": "https://example.test/c", "title": "C", "site_level": 3, "parent_url": "https://example.test/missing"},
            {"source_url": "https://example.test/d", "title": "D", "site_level": 2, "parent_url": "https://example.test/a"},
            {"source_url": "https://example.test/e", "title": "E", "site_level": 3, "parent_url": "https://example.test/b"},
        ]
        tree = _build_site_hierarchy(records)
        def flatten(nodes):
            result = []
            for node in nodes:
                result.append(node)
                result.extend(flatten(node["children"]))
            return result
        nodes = {node["url"]: node for node in flatten(tree)}
        self.assertEqual(len(records), len(nodes))
        self.assertEqual("invalid_parent_order", nodes["https://example.test/a"]["relationship_status"])
        self.assertEqual("linked", nodes["https://example.test/b"]["relationship_status"])
        self.assertEqual("missing_parent", nodes["https://example.test/c"]["relationship_status"])
        self.assertEqual("linked", nodes["https://example.test/d"]["relationship_status"])
        self.assertEqual("linked", nodes["https://example.test/e"]["relationship_status"])
        summary = _hierarchy_integrity_summary(records)
        self.assertEqual(len(records), summary["page_count"])
        self.assertEqual(2, summary["detached_page_count"])
        self.assertEqual(3, summary["relationship_counts"]["linked"])

    def test_capture_report_exposes_hierarchy_integrity_summary(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn('"hierarchy_integrity": manifest.get("hierarchy_integrity_summary")', source)

    def test_results_ui_summarizes_authentication_required_pages(self):
        source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("authentication_required=0, spa_pages=0", source)
        self.assertIn("overview.spa_pages = overview.spa_pages + 1", source)
        self.assertIn("SPA 诊断页面 {{ overview.spa_pages }}", source)
        self.assertIn("overview.authentication_required = overview.authentication_required + 1", source)
        self.assertIn("需要登录验证 {{ overview.authentication_required }}", source)

    def test_results_ui_shows_asset_component_associations(self):
        source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("素材组件关联：已关联", source)
        self.assertIn("component_assets.get('components', [])", source)
        self.assertIn("关联率", source)

    def test_results_ui_shows_per_page_spa_runtime_diagnostics(self):
        source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("前端运行诊断：框架", source)
        self.assertIn("spa.get('routing_mode')", source)
        self.assertIn("spa.get('client_route_link_count', 0)", source)

    def test_results_ui_labels_authentication_required_pages(self):
        source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("'authentication_required':'需要登录验证'", source)

    def test_results_hierarchy_ui_keeps_detached_pages_visible(self):
        source = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("parent.level>=node.level", source)
        self.assertIn("node.relationship='missing_parent'", source)
        self.assertIn("node.relationship='invalid_parent_order'", source)
        self.assertIn("已作为独立节点保留", source)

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
        self.assertRegex(source, r"tab_panels\s*:\s*tabPanels")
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
        self.assertIn("const linkSelector = 'a[href],[role=\"link\"][href],[role=\"link\"][data-href],[data-href],button[data-route],[role=\"button\"][data-route],[data-to],router-link[to],[routerlink]'", source)
        self.assertIn("new URL(raw, document.baseURI).href", source)
        self.assertIn("href_source:hrefSource || 'unknown'", source)
        self.assertIn("const routeAttributes = ['href','data-href','data-route','data-to','routerlink','to']", source)

    def test_headless_spa_route_discovery_does_not_execute_controls(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        start = source.index("const linkMap = new Map();")
        end = source.index("const links = [...linkMap.values()]", start)
        block = source[start:end]
        for token in ("button[data-route]", "[data-to]", "router-link[to]", "[routerlink]", "new URL(raw, document.baseURI).href"):
            self.assertIn(token, block)
        self.assertNotIn(".click(", block)
        self.assertNotIn("dispatchEvent(", block)

    def test_results_show_asset_semantic_context_and_load_provenance(self):
        template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        start = template.index("{% for asset in page.metadata.get('asset_metadata', [])[:80] %}")
        end = template.index("</ul>", start)
        block = template[start:end]
        for token in ("asset_type", "intrinsic_width", "load_status", "visibility_status", "parent_heading", "parent_role", "element_path", "source_attribute", "component_refs"):
            self.assertIn(token, block)

    def test_resumed_crawl_initializes_sitemap_audit_before_optional_discovery(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        init = source.index("    sitemap_seen = set()")
        resume_gate = source.index("        if not resumed:", init)
        sitemap_use = source.index('"sitemap_candidates_checked": len(sitemap_seen)', resume_gate)
        self.assertLess(init, resume_gate)
        self.assertLess(resume_gate, sitemap_use)

    def test_frontier_audit_counts_queued_and_rejected_discovery_without_urls(self):
        from tools.reference_site_capture import _record_frontier_decision
        audit = {"candidate_count": 0, "queued_count": 0, "rejected": {}, "by_source": {}}
        _record_frontier_decision(audit, "queued", "sitemap")
        _record_frontier_decision(audit, "out_of_scope", "navigation")
        _record_frontier_decision(audit, "depth_limit", "interaction")
        self.assertEqual(audit["candidate_count"], 3)
        self.assertEqual(audit["queued_count"], 1)
        self.assertEqual(audit["rejected"]["out_of_scope"], 1)
        self.assertEqual(audit["by_source"]["sitemap"], 1)
        self.assertNotIn("urls", audit)

    def test_discovery_frontier_records_bounded_reason_counters(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for reason in ("depth_limit", "page_limit", "invalid_url", "duplicate", "out_of_scope"):
            self.assertIn('"' + reason + '"', source)
        self.assertIn('"frontier_audit": frontier_audit', source)
        self.assertIn('"max_pages": int(args.max_pages)', source)

    def test_structural_quality_rejects_title_only_capture(self):
        from tools.zhixu_website_worker import assess_page_structural_quality
        result = assess_page_structural_quality({"title": "成长档案", "metadata": {"title": "成长档案"}})
        self.assertEqual(result["level"], "incomplete")
        self.assertLess(result["score"], 25)

    def test_structural_quality_accepts_meaningful_page_evidence(self):
        from tools.zhixu_website_worker import assess_page_structural_quality
        result = assess_page_structural_quality({
            "title": "成长档案",
            "metadata": {"headings": ["成长"], "sections": ["成长档案"],
                         "text_blocks": ["介绍", "等级", "成长记录"]}
        })
        self.assertEqual(result["level"], "usable")
        self.assertGreaterEqual(result["score"], 25)

    def test_worker_persists_structural_quality_status_on_manifest_record(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn('record["access_status"] = access_status', source)
        self.assertIn("def _normalize_capture_record_status(record: dict)", source)
        self.assertIn('if quality.get("level") != "usable":', source)
        self.assertIn("access_status = _normalize_capture_record_status(record)", source)

    def test_structural_quality_preserves_existing_incomplete_finding(self):
        from tools.zhixu_website_worker import assess_page_structural_quality
        record = {"title": "页面", "quality": {"level": "poor", "reason": "页面未渲染"}}
        self.assertEqual(assess_page_structural_quality(record)["reason"], "页面未渲染")

    def test_worker_reports_page_level_capture_quality_reasons(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn("def summarize_capture_diagnostics(records)", source)
        self.assertIn("robots.txt 不允许采集", source)
        self.assertIn("页面已打开，但未达到结构质量标准", source)
        self.assertIn("failure_summary = summarize_capture_diagnostics(manifest.get(\"records\") or [])", source)
        self.assertIn("error_summary=failure_summary", source)
        self.assertIn('quality = item.get("quality") if isinstance(item.get("quality"), dict) else {}', source)
        self.assertIn('reason = str(quality.get("reason") or item.get("failure_type") or "")', source)
        self.assertIn('elif status == "capture_incomplete":', source)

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


    def test_auto_url_capture_needs_no_manual_natural_language_request(self):
        template = (ROOT / "templates" / "zhixu" / "website_intelligence.html").read_text(encoding="utf-8")
        self.assertIn('name="site_url"', template)
        self.assertNotIn('name="request"', template)
        self.assertIn("const existingTarget=targetRecords.find(item=>item.origin===url.origin)", template)
        self.assertIn("existingTarget&&!existingTarget.is_usable", template)
        self.assertIn("path_prefixes", template)
        self.assertIn("api('/api/admin/website-intelligence/jobs','POST'", template)
        self.assertIn("pendingAutoPlan", template)
        self.assertIn("max_pages:plan?plan.max_pages:data.get('initial_max_pages')", template)
        self.assertIn("max_depth:plan?plan.max_depth:data.get('initial_max_depth')", template)
        self.assertIn("系统不会自动扩大授权范围", template)
        self.assertIn("/\\s/.test(raw)", template)
        result_template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("understanding_method", result_template)
        self.assertIn("page_archetypes", result_template)
        self.assertIn("classification_evidence", result_template)


    def test_structural_page_understanding_uses_observed_evidence_not_site_names(self):
        record = {
            "title": "Overview",
            "headings": ["Overview", "Recent activity"],
            "sections": [
                {"tag": "main", "role": "main", "heading": "Overview"},
                {"tag": "section", "role": "", "heading": "Recent activity"},
                {"tag": "article", "role": "article", "heading": "Update"},
            ],
            "navigation": [{"links": [{"href": "/a"}, {"href": "/b"}, {"href": "/c"}]}],
            "links": [{"label": "Open"}, {"label": "Details"}],
            "controls": [{"inside_form": True}, {"inside_form": True}],
            "asset_metadata": [{"asset_type": "image"}, {"asset_type": "image"}, {"asset_type": "image"}],
            "dom_elements": [{"tag": "form"}, {"tag": "table"}, {"tag": "article", "role": "article"}],
        }
        result = capture._derive_structural_understanding(record, "https://example.org/overview")
        labels = {item["label"] for item in result["page_archetypes"]}
        self.assertEqual("structural_evidence_v1", result["understanding_method"])
        self.assertTrue({"navigation_hub", "form_workflow", "data_table_or_grid", "media_rich_page", "article_content"} <= labels)
        self.assertEqual(3, result["classification_evidence"]["image_asset_count"])
        self.assertGreater(result["understanding_confidence"], 0)

    def test_structural_page_understanding_does_not_hardcode_ourteacher_modules(self):
        record = {
            "title": "Workspace",
            "headings": ["Workspace"],
            "sections": [{"tag": "main", "role": "main", "heading": "Workspace"}],
            "navigation": [],
            "links": [],
            "controls": [],
            "asset_metadata": [],
            "dom_elements": [],
        }
        result = capture._derive_structural_understanding(record, "https://another-site.example/workspace")
        labels = {item["label"] for item in result["page_archetypes"]}
        self.assertEqual({"general_content_page"}, labels)
        self.assertNotIn("宠物与成长", labels)
        self.assertNotIn("教师与班级管理", labels)






    def test_background_scope_lookup_uses_logged_in_first_party_admin_session(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        self.assertIn("browser-capture-scope?origin=", source)
        self.assertIn('credentials:"same-origin"', source)
        self.assertIn("type===\"zhixu-wsi-scope\"", source)
        self.assertIn("chrome.tabs.remove(tab.id)", source)
        self.assertNotIn("chrome.cookies", source)

    def test_backend_scope_endpoint_returns_only_registered_active_authorization(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        tree = __import__("ast").parse(source)
        node = next(
            item for item in __import__("ast").walk(tree)
            if isinstance(item, __import__("ast").FunctionDef)
            and item.name == "website_intelligence_browser_capture_scope_api"
        )
        block = __import__("ast").get_source_segment(source, node)
        for token in (
            "current_user.role != 'admin'", "ZhixuWebsiteCaptureTarget",
            "is_active=True", "authorization_expires_at",
            "normalize_path_prefixes", "path_prefixes=prefixes",
        ):
            self.assertIn(token, block)



    def test_extension_capture_inventories_visible_dialog_tabs_and_expanded_panels(self):
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        for token in (
            "const dialogs=", "const tabs=", "const tab_panels=", "const expanded=",
            "const dialogs=", "const tabs=", "const tab_panels=", "const expanded=",
            "dialogs,tabs,tab_panels,expanded",
        ):
            self.assertIn(token, background)
        # Inventory is observational: no click or form submission is performed by this capture path.
        self.assertNotIn("element.click()", background)
        self.assertNotIn("form.submit()", background)


    def test_extension_asset_inventory_covers_srcset_posters_css_backgrounds_and_linked_assets(self):
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        for token in (
            "const assetMap=new Map()", "picture source", "srcset",
            "video_poster", "css_background", "link[rel~='icon']",
            "link[rel='preload']", "svg image[href]", "asset_metadata",
            "source_page_url:safeUrl(location.href)",
        ):
            self.assertIn(token, background)


    def test_reference_capture_reports_asset_load_quality_and_duplicate_references(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in (
            "loadStatus='unknown'", "load_status:loadStatus", "source_page_url:location.href",
            "el.complete ? (el.naturalWidth > 0 ? 'loaded' : 'failed') : 'pending'",
            "el.readyState >= 2", '"load_status_counts"',
            '"duplicate_references"', '"images_missing_dimensions"',
            '"failed_assets"',
        ):
            self.assertIn(token, source)


    def test_reference_capture_never_treats_hidden_cloak_source_as_visible_page_text(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        for token in (
            "bodyVisible = !!(body && body.getClientRects().length",
            "body_visible:bodyVisible",
            "body_visibility_reason:bodyVisible ? '' : 'body_hidden_or_not_rendered'",
            "['un-cloak','v-cloak','x-cloak','data-cloak']",
            "const rawBodyText = bodyVisible ? (bodyElement.innerText || '') : '';",
            "substantive = body_visible and (",
            "页面主体仍被隐藏或未完成渲染",
        ):
            self.assertIn(token, source)
        self.assertIn("bodyVisible ? (body.innerText || '').trim().length : 0", source)

    def test_cross_origin_page_dependencies_require_registered_resource_scopes_and_are_audited(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        self.assertIn("allowed_resource_url(request_url, origin(start), resource_scopes)", source)
        self.assertIn('"not_in_authorized_resource_scope"', source)
        self.assertIn('"blocked_request_count": len(network_audit["blocked"])', source)
        self.assertIn('"blocked_requests": list(network_audit["blocked"])', source)
        worker = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn("load_authorized_resource_scopes(engine, target_origin)", worker)

    def test_network_resource_audit_is_scoped_bounded_and_persisted(self):
        capture = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        worker = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        results = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        for token in (
            'page.on("response", record_resource_response)',
            'page.on("requestfailed", record_resource_failure)',
            'len(network_audit["responses"]) >= 1000',
            'len(network_audit["failures"]) >= 500',
            '"http_error_count"',
            '"network_resource_audit"',
        ):
            self.assertIn(token, capture)
        self.assertIn('"network_resource_audit"', worker)
        self.assertIn("网络资源响应审计", results)
        self.assertIn("HTTP {{ item.get('status') }}", results)


    def test_imported_wsi_engineering_tasks_link_back_to_capture_evidence(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_sync_development_tasks")
        end = source.index("@app.route('/admin/website-intelligence/jobs/<int:job_id>/pages/", start)
        block = source[start:end]
        self.assertIn("ZhixuEngineeringTask.query.filter_by(task_key=proposed_key).first()", block)
        self.assertIn("evidence_url=url_for('website_intelligence_results_page', job_id=job_id)", block)
        self.assertIn("'来源：网站智能采集中心'", block)
        self.assertIn("'采集任务：' + str(job.job_key)", block)
        self.assertIn("'来源页面：' + str(proposal.get('source_url') or '')", block)


    def test_deploying_wsi_task_queues_authorized_verification_capture(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def engineering_task_transition_api")
        end = source.index("@app.route('/api/admin/engineering/risks'", start)
        block = source[start:end]
        self.assertIn("target == 'deployed' and row.module_id == 'website_intelligence'", block)
        self.assertIn("采集任务：([A-Z0-9][A-Z0-9._-]{1,39})", block)
        self.assertIn("source_target.is_active", block)
        self.assertIn("source_target.authorization_expires_at", block)
        self.assertIn("trigger_type='task_verify'", block)
        self.assertIn("requested_url", block)
        self.assertIn("source_page_match", block)
        self.assertIn("verification_queued=bool(verification_job)", block)
        self.assertIn("WSI-V-", block)
        self.assertIn("wsi_source_capture_reference_missing", block)
        self.assertIn("wsi_source_capture_unavailable", block)
        self.assertIn("wsi_target_authorization_unavailable", block)
        self.assertIn("wsi_source_page_out_of_scope", block)
        self.assertIn("if verification_job is None:", block)


    def test_wsi_verification_worker_compares_original_and_new_capture(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        start = source.index("def persist_task_verification_result")
        end = source.index("\ndef run_job", start)
        block = source[start:end]
        for token in (
            "trigger_type", "task_verify", "zhixu_engineering_task",
            "status = 'deployed'", "hashlib.sha256", "compare_manifests",
            "source_manifest_key", "verification_manifest_key",
            "review_required", "automated_acceptance",
            "UPDATE zhixu_engineering_task", "[WSI复验结果]",
        ):
            self.assertIn(token, block)
        self.assertIn("persist_task_verification_result(engine, job, artifact_root, manifest)", source)

    def test_wsi_verification_does_not_auto_accept_engineering_task(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        start = source.index("def persist_task_verification_result")
        end = source.index("\ndef run_job", start)
        block = source[start:end]
        self.assertIn('"automated_acceptance": False', block)
        self.assertIn("SET description = CONCAT(description, :result_line)", block)
        self.assertNotIn("SET status = 'accepted'", block)

    def test_wsi_verification_report_is_confined_to_artifact_root(self):
        source = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        start = source.index("def persist_task_verification_result")
        end = source.index("\ndef run_job", start)
        block = source[start:end]
        self.assertIn("artifact_root.resolve() not in source_path.parents", block)
        self.assertIn("artifact_root.resolve() not in report_dir.parents", block)
        self.assertIn("os.replace(temp_path, report_path)", block)


    def test_wsi_verification_report_download_is_admin_scoped(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def engineering_task_wsi_verification_report")
        end = source.index("@app.route('/admin/website-intelligence/jobs/<int:job_id>/feature-gap-report')", start)
        self.assertIn("@app.route('/admin/engineering/tasks/<task_key>/wsi-verification-report')", source)
        block = source[start:end]
        for token in (
            "current_user.role != 'admin'", "module_id='website_intelligence'",
            "'[WSI复验结果]'", "task-verifications/",
            "Cache-Control", "X-Content-Type-Options",
        ):
            self.assertIn(token, block)




    def test_browser_capture_idempotency_key_prevents_duplicate_page_jobs(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        for token in ("idempotency_key", "idempotent_replay=True", "idempotency_key_conflict"):
            self.assertIn(token, source)

    def test_browser_capture_concurrent_idempotency_race_returns_replay_not_server_error(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_api")
        end = source.index("    A.audit(" + chr(10) + "        'browser_capture'", start)
        block = source[start:end]
        self.assertIn("except IntegrityError:", block)
        self.assertIn("db.session.rollback()", block)
        self.assertIn("raced_job = ZhixuWebsiteCaptureJob.query.filter_by(", block)
        self.assertIn("raced_page.source_url_hash == expected_hash", block)
        self.assertIn("idempotent_replay=True", block)
        self.assertIn("capture_persistence_conflict", block)



    def test_extension_browser_capture_persists_dialog_and_tab_inventories(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        for token in ("'dialogs'", "'tabs'", "'tab_panels'", "'expanded'"):
            self.assertIn(token, source)

    def test_structural_understanding_is_derived_from_observed_evidence(self):
        capture = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        worker = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        self.assertIn("def _derive_structural_understanding", capture)
        self.assertIn("structural_evidence_v1", capture)
        self.assertIn('"page_archetypes"', worker)
        self.assertIn('"classification_evidence"', worker)




    def test_wsi_admin_route_endpoint_names_are_unique(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        ast = __import__("ast")
        tree = ast.parse(source)
        endpoints = {}
        for node in tree.body:
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            is_app_route = any(
                isinstance(decorator, ast.Call)
                and isinstance(decorator.func, ast.Attribute)
                and decorator.func.attr == "route"
                and isinstance(decorator.func.value, ast.Name)
                and decorator.func.value.id == "app"
                for decorator in node.decorator_list
            )
            if not is_app_route:
                continue
            endpoint = node.name
            self.assertNotIn(
                endpoint, endpoints,
                f"Duplicate Flask endpoint {endpoint}: lines {endpoints.get(endpoint)} and {node.lineno}",
            )
            endpoints[endpoint] = node.lineno
        self.assertIn("engineering_task_wsi_verification_report", endpoints)
        self.assertIn("website_intelligence_browser_capture_scope_api", endpoints)


    def test_navigation_landmarks_include_spa_router_attributes(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        start = source.index("const navigation = [...document.querySelectorAll")
        end = source.index("const pagination =", start)
        block = source[start:end]
        for token in ("button[data-route]", "[data-to]", "router-link[to]", "[routerlink]"):
            self.assertIn(token, block)
        self.assertIn("href_source:hrefSource || 'unknown'", block)
        self.assertIn("new URL(raw,document.baseURI).href", block)
        self.assertNotIn(".click(", block)
        self.assertNotIn("dispatchEvent(", block)


    def test_spa_navigation_routes_are_queued_only_within_authorized_scope(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        start = source.index("# SPA router controls are navigation evidence too")
        end = source.index('observed["pagination_links"]', start)
        block = source[start:end]
        self.assertIn('for landmark in observed.get("navigation") or []', block)
        self.assertIn('origin(route_url) != origin(url)', block)
        self.assertIn('allowed_url(route_url, allow, prefixes)', block)
        self.assertIn('"discovery_source": "semantic_navigation_route"', block)
        self.assertIn('observed["_queue_links"]', block)
        self.assertNotIn(".click(", block)
        self.assertNotIn("dispatchEvent(", block)


    def test_authenticated_extension_navigation_records_spa_route_attributes(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        start = source.index("const navigation=")
        end = source.index("const dom_elements=", start)
        block = source[start:end]
        for token in ('button[data-route]', '[data-to]', 'router-link[to]', '[routerlink]'):
            self.assertIn(token, block)
        self.assertIn("href_source:hrefSource||\"unknown\"", block)
        self.assertIn("safeUrl(link.getAttribute(hrefSource))", block)
        self.assertNotIn(".click(", block)
        self.assertNotIn("dispatchEvent(", block)


    def test_authenticated_extension_inventories_offscreen_lazy_assets_without_clicking(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        self.assertIn('document.querySelectorAll("img,picture source,video,video source,audio,audio source,source")].slice(0,1000)', source)
        self.assertIn('visibility_status:visible(e)?"visible":"offscreen_or_hidden"', source)
        self.assertIn('in_viewport:', source)
        self.assertIn('const lazyAttrs=["data-src","data-original","data-lazy-src","data-srcset"]', source)
        self.assertIn('document.querySelectorAll("body *")].slice(0,1200)', source)
        read_block = source[source.index("async function wsiReadPage(tabId)"):source.index("const WSI_CRAWL_STATE_KEY")]
        self.assertNotIn(".click(", read_block)
        self.assertNotIn("dispatchEvent(", read_block)



    def test_authenticated_extension_asset_inventory_records_dimensions_and_hints(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        for field in ("declared_width:", "declared_height:", "intrinsic_width:", "intrinsic_height:", "loading_hint:", "decoding_hint:", "media_type_hint:"):
            self.assertIn(field, source)
        self.assertIn('source_attribute:index===0?"currentSrc"', source)
        self.assertIn('visibility_status:visible(e)?"visible":"offscreen_or_hidden"', source)
        read_block = source[source.index("async function wsiReadPage(tabId)"):source.index("const WSI_CRAWL_STATE_KEY")]
        self.assertNotIn(".click(", read_block)
        self.assertNotIn("dispatchEvent(", read_block)



    def test_authenticated_extension_inventories_dialog_and_disclosure_states_without_interaction(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        self.assertIn('const dialogCandidates=[...document.querySelectorAll', source)
        for field in ("hidden_attribute:", "display_none:", "state,", "expanded:", "open:isDetails?e.open:null", "control_count:"):
            self.assertIn(field, source)
        self.assertIn('details', source)
        read_block = source[source.index("async function wsiReadPage(tabId)"):source.index("const WSI_CRAWL_STATE_KEY")]
        self.assertNotIn(".click(", read_block)
        self.assertNotIn("dispatchEvent(", read_block)
        probe_block = source[source.index("async function wsiProbeSafeViews(tabId)"):source.index("async function wsiReadPage(tabId)")]
        self.assertIn("const DENY=", probe_block)
        self.assertIn("const ALLOW=", probe_block)
        self.assertIn('el.closest("form")', probe_block)
        self.assertIn("if(chosen.length>=8)break;", probe_block)



    def test_cross_site_asset_comparison_uses_semantic_context_not_positional_dom_path(self):
        source = (ROOT / "tools" / "reference_site_capture.py").read_text(encoding="utf-8")
        start = source.index('    elif field == "assets":', source.index("def _feature_values"))
        end = source.index('    elif field == "modules":', start)
        block = source[start:end]
        for token in ("parent_heading", "parent_role", "asset_type", '"context|"', '"context_role|"'):
            self.assertIn(token, block)
        self.assertNotIn("element_path", block)

    def test_asset_inventory_binds_media_to_bounded_dom_context(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        self.assertIn("const assetElementPath=e=>", source)
        self.assertIn("element_path:assetElementPath(e)", source)
        self.assertIn("parent_heading:redact(heading?label(heading):" + '""' + ")", source)
        self.assertIn("...assetContext(e)", source)
        self.assertIn("parts.length<6", source)
        self.assertIn(".slice(0,1000)", source)




    def test_single_page_capture_does_not_spawn_recursive_tasks_without_crawl_context(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_api")
        end = source.index("engineering_task_key = 'WSI-DATA-'", start)
        block = source[start:end]
        self.assertIn("'max_pages': 1, 'max_depth': 0, 'referrer_url': ''", block)
        self.assertIn("if context['depth'] < context['max_depth']", block)

    def test_browser_task_submission_validates_and_completes_claimed_lease(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_api")
        end = source.index("engineering_task_key = 'WSI-DATA-'", start)
        block = source[start:end]
        for token in (
            "data.get('task_key')",
            "task_row.worker_id != 'chrome-extension'",
            "task_row.status != 'running'",
            "task_row.lease_expires_at < now",
            "row.status = 'succeeded'",
            "row.lease_expires_at = None",
        ):
            self.assertIn(token, block)

    def test_browser_task_claim_cancels_jobs_when_target_authorization_is_unavailable(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_task_next_api")
        end = source.index("@app.route('/api/admin/website-intelligence/browser-captures'", start)
        block = source[start:end]
        self.assertIn("authorization_unavailable", block)
        self.assertIn("ZhixuWebsiteCaptureTarget.is_active.is_(False)", block)
        self.assertIn("ZhixuWebsiteCaptureTarget.authorization_expires_at < now", block)
        self.assertIn("unavailable_job.status = 'cancelled'", block)

    def test_backend_queue_reports_failed_child_count_when_no_task_is_claimable(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_task_next_api")
        end = source.index("@app.route('/api/admin/website-intelligence/browser-captures'", start)
        block = source[start:end]
        self.assertIn("failed_count = ZhixuWebsiteCaptureJob.query.filter", block)
        self.assertIn("failed_count=failed_count", block)


    def test_browser_task_claim_and_submission_honor_admin_cancellation(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_task_next_api")
        end = source.index("@app.route('/api/admin/website-intelligence/browser-captures'", start)
        self.assertIn("cancel_requested_at.isnot(None)", source[start:end])
        capture_start = source.index("def website_intelligence_browser_capture_api")
        capture_end = source.index("engineering_task_key = 'WSI-DATA-'", capture_start)
        self.assertIn("task_row.cancel_requested_at is not None", source[capture_start:capture_end])


    def test_browser_task_lease_can_be_renewed_only_by_current_authorized_owner(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_task_renew_api")
        end = source.index("@app.route('/api/admin/website-intelligence/browser-captures'", start)
        block = source[start:end]
        for token in (
            "job_key.startswith(group_prefix)",
            "job.trigger_type != 'browser_extension'",
            "job.worker_id != 'chrome-extension'",
            "job.status != 'running'",
            "job.cancel_requested_at is not None",
            "job.lease_expires_at <= now",
            "target.is_active",
            "job.lease_expires_at = now + timedelta(seconds=180)",
        ):
            self.assertIn(token, block)

    def test_extension_renews_claimed_browser_lease_after_navigation(self):
        source = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        self.assertIn("async function portalRenewBrowserTask(task)", source)
        self.assertIn("/renew", source)
        start = source.index("async function wsiProcessNextCrawlPage")
        end = source.index("async function wsiStopAuthenticatedCrawl", start)
        block = source[start:end]
        self.assertIn("await portalRenewBrowserTask(task)", block)


    def test_backend_child_task_key_collision_does_not_drop_distinct_page_url(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def website_intelligence_browser_capture_api")
        end = source.index("engineering_task_key = 'WSI-DATA-'", start)
        block = source[start:end]
        self.assertIn("while existing_child is not None and existing_child.start_url != href", block)
        self.assertIn("collision_salt += 1", block)
        self.assertIn("child_key = group_prefix + collision_digest[:6]", block)


    def test_extension_popup_describes_backend_owned_queue_not_local_discovery(self):
        html = (ROOT / "chrome-extension" / "website-intelligence" / "popup.html").read_text(encoding="utf-8")
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        for token in (
            "后台负责页面发现、任务创建、排队、去重、重试和进度",
            "扩展只访问后台派发的指定 URL",
            "页面树、任务状态和采集记录统一保存在 MySQL",
            "启动后台派发采集",
            "停止后台采集会话",
        ):
            self.assertIn(token, html)
        self.assertIn("后台将决定下一页面任务", popup)
        self.assertNotIn("自动发现站内链接与 SPA 路由", html)
        self.assertNotIn("断点状态保存在扩展本地", html)


    def test_popup_does_not_report_local_queue_as_backend_pending_count(self):
        popup = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        self.assertIn("页面队列由后台 MySQL 管理", popup)
        self.assertNotIn("state.queue_count", popup)


    def test_wsi_worker_image_grants_non_root_user_access_to_source_tree(self):
        dockerfile = (ROOT / "Dockerfile.wsi-worker").read_text(encoding="utf-8")
        copy_index = dockerfile.index("COPY . /app")
        ownership_index = dockerfile.index("chown -R zhixu:zhixu /app")
        self.assertLess(copy_index, ownership_index)
        self.assertIn("useradd --create-home --uid 10001", dockerfile)
        self.assertIn("chown -R zhixu:zhixu /app /home/zhixu /data/wsi", dockerfile)


    def test_wsi_worker_image_normalizes_restrictive_staged_source_modes(self):
        dockerfile = (ROOT / "Dockerfile.wsi-worker").read_text(encoding="utf-8")
        copy_index = dockerfile.index("COPY . /app")
        chmod_index = dockerfile.index("chmod -R a+rX /app")
        ownership_index = dockerfile.index("chown -R zhixu:zhixu /app")
        self.assertLess(copy_index, chmod_index)
        self.assertLess(chmod_index, ownership_index)

    def test_url_intake_supports_browser_extension_dispatch_and_auto_claim_mode(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        intake_start = source.index("def website_intelligence_url_intake_api(")
        intake_end = source.index("def website_intelligence_jobs_api(", intake_start)
        intake_block = source[intake_start:intake_end]
        for token in (
            "execution_mode",
            "browser_extension",
            "invalid_execution_mode",
            "X' + crawl_group + '-ROOT00'",
            "trigger_type=target_trigger_type",
        ):
            self.assertIn(token, intake_block)

        next_start = source.index("def website_intelligence_browser_capture_task_next_api(")
        next_end = source.index("@app.route('/api/admin/website-intelligence/browser-capture-tasks/<string:job_key>/renew'", next_start)
        next_block = source[next_start:next_end]
        for token in (
            "auto_mode = mode == 'auto' or crawl_group == 'AUTO'",
            "if job.parent_job_id is None:",
            "resolved_group",
        ):
            self.assertIn(token, next_block)

        template = (ROOT / "templates" / "zhixu" / "website_intelligence.html").read_text(encoding="utf-8")
        self.assertIn('name="execution_mode"', template)
        self.assertIn('value="browser_extension"', template)
        self.assertIn("execution_mode:executionMode", template)

    def test_extension_supports_auto_dispatch_listener_and_passive_prefetch_discovery(self):
        background = (ROOT / "chrome-extension" / "website-intelligence" / "background.js").read_text(encoding="utf-8")
        popup_html = (ROOT / "chrome-extension" / "website-intelligence" / "popup.html").read_text(encoding="utf-8")
        popup_js = (ROOT / "chrome-extension" / "website-intelligence" / "popup.js").read_text(encoding="utf-8")
        for token in (
            "WSI_AUTO_DISPATCH_KEY",
            "WSI_AUTO_DISPATCH_ALARM",
            "wsiPollAutoDispatch",
            "wsiEnableAutoDispatch",
            "wsiDisableAutoDispatch",
            "browser-capture-tasks/next?mode=auto",
            "zhixu-wsi-auto-dispatch-start",
            "zhixu-wsi-auto-dispatch-stop",
            "zhixu-wsi-auto-dispatch-status",
            "link_prefetch",
        ):
            self.assertIn(token, background)
        self.assertIn("开启系统自动接单采集", popup_html)
        self.assertIn("关闭系统自动接单", popup_html)
        self.assertIn("zhixu-wsi-auto-dispatch-start", popup_js)
        self.assertIn("zhixu-wsi-auto-dispatch-stop", popup_js)


if __name__ == "__main__":
    unittest.main()
