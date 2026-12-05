import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WebsiteIntelligenceVisualCompareTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.results = (ROOT / "templates" / "zhixu" / "website_intelligence_results.html").read_text(encoding="utf-8")
        cls.template = (ROOT / "templates" / "zhixu" / "website_intelligence_visual_compare.html").read_text(encoding="utf-8")

    def test_visual_compare_page_is_admin_only_and_requires_successful_demo_screenshot_jobs(self):
        start = self.source.index("def website_intelligence_visual_compare_page(")
        end = self.source.index("@app.route('/admin/website-intelligence/jobs/<int:source_job_id>/visual-compare/", start)
        block = self.source[start:end]
        for token in (
            "current_user.role != 'admin'",
            "source_job.status != 'succeeded'",
            "source_job.screenshots_enabled",
            "source_job.demo_data_confirmed",
            "target_job.status != 'succeeded'",
            "target_job.screenshots_enabled",
            "target_job.demo_data_confirmed",
            "ZhixuWebsiteCapturePage.access_status == 'captured'",
            "ZhixuWebsiteCapturePage.screenshot_key.isnot(None)",
            "_wsi_artifact_file",
            "website_intelligence_artifact_api",
        ):
            self.assertIn(token, block)
        self.assertIn("@login_required", self.source[max(0, start - 140):start])

    def test_visual_diff_api_scopes_each_page_to_its_own_job_and_confines_image_artifacts(self):
        start = self.source.index("def website_intelligence_visual_compare_diff_api(")
        end = self.source.index("\n\n@app.route", start)
        block = self.source[start:end]
        for token in (
            "current_user.role != 'admin'",
            "id=source_page_id, job_id=source_job.id",
            "id=target_page_id, job_id=target_job.id",
            "source_job.demo_data_confirmed",
            "target_job.demo_data_confirmed",
            "_wsi_artifact_file",
            "ImageChops.difference",
            "ImageStat.Stat(difference).mean",
            "20000000",
            "25 * 1024 * 1024",
            "X-Visual-Changed-Percent",
            "X-Visual-Mean-Delta",
            "Cache-Control",
            "private, no-store",
            "X-Content-Type-Options",
        ):
            self.assertIn(token, block)
        self.assertIn("@login_required", self.source[max(0, start - 140):start])

    def test_capture_results_exposes_visual_comparison_only_when_demo_screenshots_exist(self):
        start = self.source.index("def website_intelligence_results_page(")
        end = self.source.index("@app.route('/admin/website-intelligence/jobs/<int:job_id>/capture-report')", start)
        block = self.source[start:end]
        self.assertIn("visual_compare_available", block)
        self.assertIn("visual_comparison_jobs", block)
        self.assertIn("job.screenshots_enabled", block)
        self.assertIn("job.demo_data_confirmed", block)
        self.assertIn("跨网站页面截图对照", self.results)
        self.assertIn("website_intelligence_visual_compare_page", self.results)

    def test_visual_compare_template_has_explicit_page_pairing_and_side_by_side_images(self):
        for token in (
            "source_page_id",
            "target_page_id",
            "selected_source_page.screenshot_url",
            "selected_target_page.screenshot_url",
            "visual_diff_url",
            "像素差异图",
            "手动配对",
        ):
            self.assertIn(token, self.template)

    def test_pillow_dependency_is_declared(self):
        requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8").lower()
        self.assertIn("pillow", requirements)


if __name__ == "__main__":
    unittest.main()
