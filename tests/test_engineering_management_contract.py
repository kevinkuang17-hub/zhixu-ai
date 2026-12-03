import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class EngineeringManagementContractTests(unittest.TestCase):
    def test_mysql_models_define_task_and_risk_registers(self):
        source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        self.assertIn("class ZhixuEngineeringTask(db.Model):", source)
        self.assertIn("class ZhixuEngineeringRisk(db.Model):", source)
        self.assertIn("__tablename__ = 'zhixu_engineering_task'", source)
        self.assertIn("__tablename__ = 'zhixu_engineering_risk'", source)
        self.assertIn("unique=True", source)
        self.assertIn("def risk_score(self):", source)
        self.assertIn("db.CheckConstraint('probability >= 1 AND probability <= 5'", source)
        self.assertIn("db.CheckConstraint('impact >= 1 AND impact <= 5'", source)

    def test_task_and_risk_apis_are_admin_only_and_csrf_protected(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        for route in ("engineering_tasks_api", "engineering_task_transition_api", "engineering_risks_api"):
            start = source.index("def " + route + "(")
            end = source.find("\n\n@app.route", start)
            block = source[start:end if end >= 0 else len(source)]
            self.assertIn("@login_required", source[max(0, start - 100):start])
            self.assertIn("if current_user.role != 'admin':", block)
        self.assertIn("def _zhixu_csrf_guard():", source)
        self.assertIn("X-CSRF-Token", source)
        self.assertIn("request.form.get('_csrf_token')", source)

    def test_task_transition_requires_evidence_for_deployment_and_acceptance(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def engineering_task_transition_api(")
        end = source.index("\n\n@app.route", start)
        block = source[start:end]
        self.assertIn("allowed = {", block)
        self.assertIn("'accepted': set()", block)
        self.assertIn("target in ('accepted', 'deployed')", block)
        self.assertIn("evidence_required", block)
        self.assertIn("invalid_state_transition", block)

    def test_duplicate_task_and_risk_creation_is_idempotent(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("duplicate=True", source)
        self.assertIn("filter_by(task_key=task_key)", source)
        self.assertIn("filter_by(risk_key=risk_key)", source)

    def test_dashboard_uses_live_database_counts_and_never_fabricates_on_error(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        template = (ROOT / "templates" / "zhixu" / "engineering_governance.html").read_text(encoding="utf-8")
        self.assertIn("ZhixuEngineeringTask.query.count()", source)
        self.assertIn("ZhixuEngineeringRisk.query.filter(", source)
        self.assertIn("operational_data_available", source)
        self.assertIn("不会以演示数字代替真实数据", template)
        self.assertIn("task_total", template)
        self.assertIn("high_risks", template)


    def test_task_and_risk_lifecycle_updates_validate_owners_dates_and_github_links(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        models = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        for marker in ("engineering_task_update_api", "engineering_risk_update_api"):
            self.assertIn("def " + marker + "(", source)
        for field in ("github_repo", "github_pr_number", "github_ci_url", "github_ci_status", "blocked_reason"):
            self.assertIn(field, models)
            self.assertIn(field, source)
        self.assertIn("owner_not_active", source)
        self.assertIn("invalid_due_at", source)
        self.assertIn("invalid_github_ci_url", source)

    def test_risk_close_and_reopen_require_auditable_reasons(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("resolution_required", source)
        self.assertIn("reopen_reason_required", source)
        self.assertIn("resolved_at", source)
        self.assertIn("resolved_by", source)
        self.assertIn("invalid_risk_transition", source)

    def test_governance_dashboard_has_csrf_protected_operational_forms(self):
        template = (ROOT / "templates" / "zhixu" / "engineering_governance.html").read_text(encoding="utf-8")
        self.assertIn("eg-task-create", template)
        self.assertIn("eg-risk-create", template)
        self.assertIn("X-CSRF-Token", template)
        self.assertIn("api('/api/admin/engineering/tasks'", template)
        self.assertIn("api('/api/admin/engineering/risks'", template)
        self.assertIn("GitHub 关联字段由管理员登记，不代表自动同步", template)
        for element_id in ("eg-workbench", "eg-sync-linked", "eg-sync-enabled", "eg-sync-waiting",
                           "eg-sync-failed", "eg-sync-batch", "eg-task-rows", "eg-risk-rows",
                           "eg-task-create", "eg-risk-create"):
            self.assertIn('id="' + element_id + '"', template)
        self.assertIn("retry-github-sync", template)
        self.assertIn("/api/admin/engineering/github-sync/status", template)


    def test_blocked_task_requires_a_reason_and_reopening_clears_it(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def engineering_task_transition_api(")
        end = source.index("\n\n@app.route", start)
        block = source[start:end]
        self.assertIn("blocked_reason_required", block)
        self.assertIn("row.blocked_reason = ''", block)



    def test_github_sync_is_admin_only_bounded_and_does_not_advance_task_state(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        models = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        template = (ROOT / "templates" / "zhixu" / "engineering_governance.html").read_text(encoding="utf-8")
        start = source.index("def engineering_task_sync_github_api(")
        end = source.index("\n\n@app.route", start)
        block = source[start:end]
        self.assertIn("@login_required", source[max(0, start - 120):start])
        self.assertIn("if current_user.role != 'admin':", block)
        helper = (ROOT / "zhixu_github_sync.py").read_text(encoding="utf-8")
        self.assertIn("ZGS.sync_task_metadata", block)
        self.assertIn("REQUEST_TIMEOUT_SECONDS = 8", helper)
        self.assertIn("https://api.github.com/repos/", helper)
        self.assertIn("ZHIXU_GITHUB_TOKEN", block)
        self.assertNotIn("row.status =", block)
        for field in ("github_pr_state", "github_head_sha", "github_pr_updated_at", "github_synced_at"):
            self.assertIn(field, models)
            self.assertIn(field, source)
        self.assertIn("data-task-sync", template)
        self.assertIn("sync-github", template)



    def test_github_sync_endpoint_uses_validated_helper_and_preserves_task_state(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        helper = (ROOT / "zhixu_github_sync.py").read_text(encoding="utf-8")
        start = source.index("def engineering_task_sync_github_api(")
        end = source.index("\n\n@app.route", start)
        route = source[start:end]
        self.assertIn("ZGS.sync_task_metadata", route)
        self.assertIn("def sync_task_metadata(", helper)
        self.assertIn("github_ci_status", helper)
        self.assertNotIn("row.status =", route)
        self.assertIn("REQUEST_TIMEOUT_SECONDS = 8", helper)
        self.assertIn("MAX_RESPONSE_BYTES = 1024 * 1024", helper)
        self.assertIn("parsed_url.hostname != \"github.com\"", helper)



    def test_github_batch_sync_is_admin_only_bounded_and_failure_isolated(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def engineering_github_sync_batch_api(")
        end = source.index("\n\n@app.route", start)
        route = source[start:end]
        self.assertIn("if current_user.role != 'admin':", route)
        self.assertIn("if limit < 1 or limit > 20:", route)
        self.assertIn("ZGS.sync_task_metadata", route)
        self.assertIn("github_rate_limited_or_forbidden", route)
        self.assertIn("db.session.rollback()", route)
        self.assertIn("skipped=remaining", route)
        self.assertNotIn("row.status =", route)



    def test_mysql_lease_scheduler_is_opt_in_and_uses_distributed_lock(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        helper = (ROOT / "zhixu_job_lease.py").read_text(encoding="utf-8")
        migration = (ROOT / "ops" / "migrations" / "20261203_engineering_management_v3.py").read_text(encoding="utf-8")
        self.assertIn("ZHIXU_GITHUB_SYNC_ENABLED') == '1'", source)
        self.assertIn("ZJL.acquire_lease", source)
        self.assertIn("ZJL.renew_lease", source)
        self.assertIn("ZJL.release_lease", source)
        self.assertIn("github_sync_failures", source)
        self.assertIn("github_sync_next_retry_at", source)
        self.assertIn("min(3600, 60 * (2 ** min", source)
        self.assertIn("CREATE TABLE IF NOT EXISTS zhixu_job_lease", migration)
        self.assertIn("expires_at <= :now OR owner_token = :owner_token", helper)

    def test_github_sync_status_and_manual_retry_are_admin_only(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        for name in ("engineering_github_sync_status_api", "engineering_task_retry_github_sync_api"):
            start = source.index("def " + name + "(")
            end = source.index("\n\n@app.route", start)
            route = source[start:end]
            self.assertIn("if current_user.role != 'admin':", route)
        self.assertIn("retry_queued=True", source)
        self.assertIn("last_successful_sync", source)



if __name__ == "__main__":
    unittest.main()
