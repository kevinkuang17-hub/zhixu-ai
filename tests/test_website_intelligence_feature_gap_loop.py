import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WebsiteIntelligenceFeatureGapLoopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.worker = (ROOT / "tools" / "zhixu_website_worker.py").read_text(encoding="utf-8")
        cls.template = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")

    def test_comparison_persists_gap_task_file_and_exposes_download_and_import(self):
        self.assertIn("generate_feature_gap_tasks", self.source)
        self.assertIn("feature_gap_tasks_", self.source)
        self.assertIn("website_intelligence_feature_gap_tasks_download", self.source)
        self.assertIn("website_intelligence_sync_feature_gap_tasks", self.source)
        self.assertIn("目标采集任务：", self.source)
        self.assertIn("requires_mapping_confirmation", self.source)
        self.assertIn("预期差异：", self.source)
        self.assertIn("同步差异任务到工程任务中心", self.template)

    def test_deployment_verification_uses_target_capture_and_target_page(self):
        start = self.source.index("def engineering_task_transition_api(")
        end = self.source.index("\n\n@app.route('/api/admin/engineering/risks'", start)
        block = self.source[start:end]
        for token in (
            "目标采集任务：",
            "目标页面：",
            "baseline_job",
            "wsi_target_page_mapping_required",
            "wsi_page_mapping_review_required",
            "baseline_job.path_prefixes_json",
            "max_pages=1 if target_job_match",
            "max_depth=0 if target_job_match",
            "verification_screenshots_enabled",
            "source_target.origin",
        ):
            self.assertIn(token, block)

    def test_verification_report_classifies_gap_and_never_auto_accepts(self):
        start = self.worker.index("def evaluate_feature_gap_resolution(")
        end = self.worker.index("\n\ndef run_job(", start)
        block = self.worker[start:end]
        self.assertIn("evaluate_feature_gap_resolution", block)
        self.assertIn("evaluate_page_mapping_resolution", block)
        self.assertIn("worker_id", block)
        self.assertIn("chrome-extension", block)
        self.assertIn("zhixu_website_capture_page", block)
        self.assertIn("candidate_resolved", block)
        self.assertIn("partially_resolved", block)
        self.assertIn("still_missing", block)
        self.assertIn("inconclusive", block)
        self.assertIn('"automated_acceptance": False', block)
        self.assertIn('"review_required": True', block)

    def test_feature_gap_tasks_are_not_marked_accepted_on_import(self):
        start = self.source.index("def website_intelligence_sync_feature_gap_tasks(")
        end = self.source.index("\n\n@app.route", start)
        block = self.source[start:end]
        self.assertIn("status='proposed'", block)
        self.assertIn("IntegrityError", block)


if __name__ == "__main__":
    unittest.main()
