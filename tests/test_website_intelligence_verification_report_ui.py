import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WebsiteIntelligenceVerificationReportUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.worker = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        cls.results = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        cls.verification_template = (ROOT / "templates" / "zhixu" / "engineering_task_wsi_verification_report.html").read_text(encoding="utf-8")
        cls.acceptance_template = (ROOT / "templates" / "zhixu" / "website_intelligence_acceptance_report.html").read_text(encoding="utf-8")

    def test_html_verification_report_is_admin_only_and_keeps_json_download(self):
        start = self.source.index("def engineering_task_wsi_verification_report_view(")
        end = self.source.index("@app.route('/admin/engineering/tasks/<task_key>/wsi-verification-report')", start)
        block = self.source[start:end]
        self.assertIn("@login_required", self.source[max(0, start - 140):start])
        self.assertIn("current_user.role != 'admin'", block)
        self.assertIn("private, no-store", block)
        self.assertIn("_wsi_artifact_file", block)
        self.assertIn("engineering_task_wsi_verification_report", block)
        self.assertIn("website_intelligence_visual_compare_page", block)
        self.assertIn("source_page_id=source_page.id", block)
        self.assertIn("target_page_id=verification_page.id", block)
        self.assertIn("private, no-store", block)

    def test_acceptance_report_is_scoped_to_both_capture_job_keys(self):
        start = self.source.index("def website_intelligence_final_acceptance_report(")
        end = self.source.index("@app.route('/admin/website-intelligence/jobs/<int:source_job_id>/visual-compare'", start)
        block = self.source[start:end]
        self.assertIn("source_marker", block)
        self.assertIn("target_marker", block)
        self.assertIn("human_acceptance_required", block)
        self.assertIn("overall_status = 'accepted'", block)
        self.assertIn("format') == 'json'", block)
        self.assertIn("current_user.role != 'admin'", block)

    def test_acceptance_report_is_linked_from_comparison_results(self):
        self.assertIn("website_intelligence_final_acceptance_report", self.results)
        self.assertIn("查看最终验收复核报告", self.results)

    def test_verification_view_exposes_gap_evidence_and_human_review_warning(self):
        for token in (
            "gap_resolution.expected_count",
            "gap_resolution.found_count",
            "gap_resolution.remaining_count",
            "gap_resolution.found_features",
            "gap_resolution.remaining_features",
            "候选已解决",
            "管理员人工验收",
        ):
            self.assertIn(token, self.verification_template)

    def test_results_show_unique_asset_component_association_coverage(self):
        for token in (
            "asset_reference_count",
            "associated_unique_asset_count",
            "unique_asset_count",
            "unique_association_rate",
            "unassociated_unique_asset_count",
            "assets_without_url_count",
        ):
            self.assertIn(token, self.results)

    def test_results_show_link_discovery_and_missing_page_evidence(self):
        for token in (
            "页面发现与漏页诊断证据",
            "visible_link_candidate_count",
            "authorized_internal_link_count",
            "out_of_scope_link_count",
            "external_link_count",
            "router_attribute_candidate_count",
            "pagination_candidate_count",
            "pages_with_visible_dialogs",
            "pages_with_tabs",
            "link_records_truncated",
        ):
            self.assertIn(token, self.results)

    def test_captured_ui_state_categories_are_rendered_separately(self):
        for field in (
            "captured_dialogs", "captured_popup_panels",
            "captured_tab_panels", "captured_pagination_snapshots",
            "pages_with_dialog_states", "pages_with_popup_states",
            "pages_with_pagination_states",
        ):
            with self.subTest(field=field):
                self.assertIn(field, self.results)

    def test_site_wide_tab_state_coverage_is_rendered(self):
        self.assertIn("tab_candidates", self.results)
        self.assertIn("tab_captured", self.results)
        self.assertIn("pages_with_tab_states", self.results)

    def test_site_wide_pagination_coverage_is_rendered(self):
        self.assertIn("interaction_evidence.get('pagination_candidates', 0)", self.results)
        self.assertIn("interaction_evidence.get('pagination_attempted', 0)", self.results)
        self.assertIn("interaction_evidence.get('pagination_discovered_pages', 0)", self.results)
        self.assertIn("全站分页探测覆盖", self.results)

    def test_page_pagination_probe_evidence_is_rendered(self):
        self.assertIn("page.metadata.get('pagination_probe_summary')", self.results)
        self.assertIn("分页发现与探测", self.results)
        self.assertIn("pagination.get('discovered_pages', [])", self.results)

    def test_site_wide_interaction_coverage_exposes_unattempted_candidates(self):
        for token in (
            "interaction_evidence.get('skipped_candidates', 0)",
            "interaction_evidence.get('unattempted_safe_candidates', 0)",
            "interaction_evidence.get('probe_coverage_ratio', 0)",
            "interaction_evidence.get('pages_at_probe_limit', 0)",
        ):
            self.assertIn(token, self.results)

    def test_interaction_probe_coverage_is_persisted_and_visible(self):
        self.assertIn('"interaction_probe_summary"', self.worker)
        self.assertIn("page.metadata.get('interaction_probe_summary')", self.results)
        self.assertIn("交互状态自动探测结果", self.results)
        self.assertIn("达到探测上限", self.results)

    def test_initially_visible_dialogs_and_link_audit_are_persisted_and_rendered(self):
        for token in ('"dialogs"', '"link_discovery_audit"'):
            self.assertIn(token, self.worker)
        self.assertIn("page.metadata.get('dialogs')", self.results)
        self.assertIn("页面初始可见弹窗", self.results)
        self.assertIn("弹窗内链接", self.results)

    def test_capture_content_validation_is_persisted_and_visible_to_admin(self):
        self.assertIn('"content_validation", "response_content_type"', self.worker)
        self.assertIn("page.metadata.get('content_validation', {})", self.results)
        self.assertIn("page.metadata.get('response_content_type')", self.results)
        self.assertIn("source_payload_suspected", self.results)
        self.assertIn("html_document", self.results)

    def test_final_report_shows_per_task_status_and_never_confuses_candidate_with_acceptance(self):
        for token in (
            "report.task_summary.total",
            "report.task_summary.accepted",
            "report.task_summary.candidate_resolved",
            "report.tasks",
            "report.comparison_summary.matched_pages",
            "report.comparison_summary.feature_coverage.items()",
            "item.gap_status",
            "item.task_status",
            "人工验收",
        ):
            self.assertIn(token, self.acceptance_template)

    def test_worker_links_to_html_report_while_json_download_remains_available(self):
        self.assertIn('"comparison_scope": "target_page" if target_row and target_url else "full_manifest"', self.worker)
        self.assertIn("baseline_page_records", self.worker)
        self.assertIn("verification_page_records", self.worker)
        self.assertIn("/wsi-verification-report/view", self.worker)
        self.assertIn("engineering_task_wsi_verification_report", self.source)


if __name__ == "__main__":
    unittest.main()
