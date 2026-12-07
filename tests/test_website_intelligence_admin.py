import ast
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def function_source(source, name):
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name:
            return ast.get_source_segment(source, node)
    raise AssertionError("missing function: " + name)


class WebsiteIntelligenceAdminContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.model_source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.template = (ROOT / "templates" / "zhixu" / "website_intelligence.html").read_text(encoding="utf-8")
        cls.admin_home = (ROOT / "templates" / "admin_system_center.html").read_text(encoding="utf-8")
        cls.migration = (ROOT / "ops" / "migrations" / "20261203_website_intelligence_v4.py").read_text(encoding="utf-8")
        cls.workflow = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")

    def test_mysql_models_define_target_job_and_page_snapshot_tables(self):
        for name, table in (
            ("ZhixuWebsiteCaptureTarget", "zhixu_website_capture_target"),
            ("ZhixuWebsiteCaptureJob", "zhixu_website_capture_job"),
            ("ZhixuWebsiteCapturePage", "zhixu_website_capture_page"),
        ):
            self.assertIn("class " + name + "(db.Model):", self.model_source)
            self.assertIn("__tablename__ = '" + table + "'", self.model_source)
        self.assertIn("UniqueConstraint('job_id', 'source_url_hash'", self.model_source)
        self.assertIn("ck_zhixu_wsi_job_pages", self.model_source)
        self.assertIn("ck_zhixu_wsi_job_depth", self.model_source)
        self.assertIn("ck_zhixu_wsi_job_status", self.model_source)
        self.assertIn("ix_zhixu_wsi_job_queue_ready", self.model_source)
        self.assertIn("next_attempt_at", self.migration)

    def test_all_admin_page_and_api_routes_require_platform_admin(self):
        for name in (
            "zhixu_website_intelligence_center",
            "website_intelligence_targets_api",
            "website_intelligence_deactivate_target_api",
            "website_intelligence_jobs_api",
            "website_intelligence_recapture_gap_api",
            "website_intelligence_cancel_job_api",
            "website_intelligence_results_page",
            "website_intelligence_manifest_download",
            "website_intelligence_artifact_api",
            "website_intelligence_browser_capture_api",
        ):
            block = function_source(self.sys_source, name)
            self.assertIn("if current_user.role != 'admin':", block)
            marker = "def " + name + "("
            start = self.sys_source.index(marker)
            self.assertIn("@login_required", self.sys_source[max(0, start - 120):start])

    def test_page_evidence_gap_recapture_is_admin_only_scoped_and_single_page(self):
        block = function_source(self.sys_source, "website_intelligence_recapture_gap_api")
        for token in (
            "if current_user.role != 'admin':",
            "source_job.status != 'succeeded'",
            "evidence_gap_pages",
            "redact_route_url",
            "capture_manifest_unavailable",
            "gap_source_page_not_found",
            "url_not_in_evidence_gap_inventory",
            "target.authorization_expires_at",
            "target.is_active",
            "normalize_capture_url",
            "normalize_path_prefixes",
            "max_pages=1, max_depth=0",
            "probe_interactions=False, screenshots_enabled=False",
            "status='queued'",
            "trigger_type='recapture'",
            "parent_job_id=source_job.id",
            "db.session.commit()",
            "A.audit(",
        ):
            self.assertIn(token, block)
        self.assertNotIn("allowed_gap_urls", block)
        payload = function_source(self.sys_source, "_wsi_job_payload")
        self.assertIn("'parent_job_id'", payload)
        self.assertIn("'parent_job_id'", payload)
        results = function_source(self.sys_source, "website_intelligence_results_page")
        self.assertIn("parent_job_id=job.id", results)
        self.assertIn("child_jobs=", results)
        self.assertIn("recapture_evidence_summary", results)
        self.assertIn("merged_metadata", results)
        self.assertIn("source_url_hash", results)
        results_template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("wsi-recapture-lineage", results_template)
        self.assertIn("wsi-recapture-evidence", results_template)
        self.assertIn("不覆盖历史数据", results_template)
        self.assertIn("def website_intelligence_recapture_gap_api", self.sys_source)
        self.assertIn("wsi-gap-recapture", (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8"))
        results_template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("website_intelligence_recapture_gap_api", results_template)
        self.assertIn("X-CSRF-Token", results_template)
        self.assertIn("url_not_in_evidence_gap_inventory", block)

    def test_first_authorized_capture_uses_configured_crawl_limits_not_single_page_probe(self):
        self.assertIn('name="initial_max_pages" type="number" min="1" max="100" value="30"', self.template)
        self.assertIn('name="initial_max_depth" type="number" min="0" max="5" value="3"', self.template)
        self.assertIn("max_pages:plan?plan.max_pages:data.get('initial_max_pages'),max_depth:plan?plan.max_depth:data.get('initial_max_depth')", self.template)
        self.assertNotIn("max_pages:1,max_depth:0", self.template)
        self.assertIn("demo_data_confirmed", self.template)

    def test_job_creation_allows_structural_capture_and_gates_screenshots_on_demo_confirmation(self):
        block = function_source(self.sys_source, "website_intelligence_jobs_api")
        for token in (
            "target.is_active", "target.authorization_expires_at",
            "normalize_capture_url", "validate_job_limits",
            "screenshots_enabled", "demo_data_confirmed",
            "screenshots_require_demo_data_confirmation", "status='queued'",
            "ZhixuWebsiteCaptureJob",
        ):
            self.assertIn(token, block)
        self.assertIn("notice='任务已进入 MySQL 队列；独立浏览器 Worker 将按授权范围领取并执行。'", block)
        self.assertIn("if screenshots_enabled and not demo_data_confirmed:", block)
        self.assertEqual(self.template.count('<input name="demo_data_confirmed" type="checkbox" required>'), 0)
        self.assertEqual(self.template.count('<input name="demo_data_confirmed" type="checkbox">'), 3)
        self.assertIn("demo_data_confirmed:data.get('demo_data_confirmed')==='on'", self.template)
        self.assertIn("if(screenshots&&!demo)", self.template)

    def test_revoked_or_expired_target_requires_renewed_authorization_before_reactivation(self):
        block = function_source(self.sys_source, "website_intelligence_targets_api")
        self.assertIn("was_expired", block)
        self.assertIn("not existing.is_active", block)
        self.assertIn("existing.authorization_note = authorization_note", block)
        self.assertIn("existing.is_active = True", block)
        self.assertIn("reactivate", block)

    def test_revocation_cancels_queued_jobs_and_requests_running_job_stop(self):
        block = function_source(self.sys_source, "website_intelligence_deactivate_target_api")
        self.assertIn("status='running'", block)
        self.assertIn("status='queued'", block)
        self.assertIn("job.status = 'cancelled'", block)
        self.assertIn("job.cancel_requested_at = now", block)
        self.assertIn("target.is_active = False", block)
        cancel_block = function_source(self.sys_source, "website_intelligence_cancel_job_api")
        self.assertIn("row.cancel_requested_at = now", cancel_block)
        self.assertIn("row.status == 'running'", cancel_block)

    def test_admin_ui_exposes_target_registration_queue_and_worker_limitation(self):
        for token in (
            "wsi-target-form", "wsi-job-form", "wsi-target-rows", "wsi-job-rows",
            "X-CSRF-Token", "/api/admin/website-intelligence/targets",
            "/api/admin/website-intelligence/jobs", "data-disable-target",
            "demo_data_confirmed", "screenshots_enabled", "结构采集不需要此确认", "真实个人信息",
            "扩展只读取后台指定页面", "取消排队",
        ):
            self.assertIn(token, self.template)
        self.assertIn("zhixu_website_intelligence_center", self.admin_home)
        self.assertIn("网站智能采集中心", self.admin_home)
        self.assertIn("查看结果", self.template)
        results_template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertIn("下载采集清单", results_template)
        self.assertIn("页面截图", results_template)
        self.assertIn("不下载或复制第三方资源文件", results_template)

    def test_results_page_renders_evidence_based_next_capture_plan(self):
        page = function_source(self.sys_source, "website_intelligence_results_page")
        for token in (
            "capture_report_key", "capture_report_artifact",
            "candidate_report.get('next_capture_plan')",
            "capture_report=capture_report",
        ):
            self.assertIn(token, page)
        for token in (
            "下一轮采集建议", "next_plan.get('recommendations')",
            "suggested_next_run", "不会自动重试、扩大授权路径",
        ):
            self.assertIn(token, (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8"))

    def test_results_forms_use_registered_csrf_context_value(self):
        page = function_source(self.sys_source, "website_intelligence_results_page")
        self.assertIn("@app.context_processor", self.sys_source)
        self.assertIn("def _csrf_template_context():", self.sys_source)
        self.assertIn("return {'csrf_token_value': _csrf_value()}", self.sys_source)
        results_template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        self.assertNotIn("csrf_token()", results_template)
        self.assertIn('name="_csrf_token" value="{{ csrf_token_value }}"', results_template)
        self.assertIn("website_intelligence_results.html", page)

    def test_artifact_routes_are_admin_only_and_path_confined(self):
        helper = function_source(self.sys_source, "_wsi_artifact_file")
        self.assertIn("os.path.commonpath", helper)
        self.assertIn("part in ('', '.', '..')", helper)
        for name in ("website_intelligence_manifest_download", "website_intelligence_artifact_api"):
            block = function_source(self.sys_source, name)
            self.assertIn("if current_user.role != 'admin':", block)
            self.assertIn("private, no-store", block)
        page = function_source(self.sys_source, "website_intelligence_results_page")
        self.assertIn("ZhixuWebsiteCapturePage.query", page)
        self.assertIn("manifest_available", page)

    def test_recapture_lineage_migration_is_mysql_only_idempotent_and_deployed(self):
        migration = (ROOT / "ops" / "migrations" / "20261206_website_intelligence_v7.py").read_text(encoding="utf-8")
        for token in (
            "parent_job_id",
            "ix_zhixu_wsi_job_parent",
            "fk_zhixu_wsi_job_parent",
            "ON DELETE SET NULL",
            'engine.dialect.name != "mysql"',
            'not version.startswith("8.")',
        ):
            self.assertIn(token, migration)
        self.assertIn("20261206_website_intelligence_v7.py", (ROOT / "ops" / "zhixu-deploy-root.sh").read_text(encoding="utf-8"))
        self.assertIn("20261206_website_intelligence_v7.py", (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8"))

    def test_mysql_v4_migration_is_mysql_only_idempotent_and_checked_in_ci(self):
        self.assertIn('engine.dialect.name != "mysql"', self.migration)
        self.assertIn('not version.startswith("8.")', self.migration)
        self.assertIn("CREATE TABLE IF NOT EXISTS", self.migration)
        self.assertIn("REQUIRED_COLUMNS", self.migration)
        self.assertIn("20261203_website_intelligence_v4.py", self.workflow)
        self.assertIn("Website Intelligence MySQL 8 v4 migration OK", self.workflow)
        for table in (
            "zhixu_website_capture_target",
            "zhixu_website_capture_job",
            "zhixu_website_capture_page",
        ):
            self.assertIn(table, self.workflow)



    def test_server_url_intake_matches_authorization_and_creates_idempotent_jobs(self):
        block = function_source(self.sys_source, "website_intelligence_url_intake_api")
        for token in (
            "if current_user.role != 'admin':",
            "url_parts = urllib.parse.urlsplit(raw_url)",
            "normalize_origin(url_parts.scheme + '://' + url_parts.netloc)",
            "origin=origin, is_deleted=False",
            "with_for_update().first()",
            "target_authorization_required",
            "target.is_active",
            "target.authorization_expires_at",
            "normalize_path_prefixes",
            "normalize_capture_url(raw_url, target.origin, prefixes)",
            "validate_job_limits",
            "screenshots_require_demo_data_confirmation",
            "status.in_(('queued', 'running'))",
            "duplicate=True",
            "status='queued'",
            "db.session.commit()",
            "A.audit(",
        ):
            self.assertIn(token, block)
        self.assertIn("website_intelligence_url_intake_api", self.sys_source)
        self.assertIn("/api/admin/website-intelligence/url-intake", self.template)
        self.assertNotIn("target_id:target.id,start_url:url.href", self.template)

if __name__ == "__main__":
    unittest.main()
