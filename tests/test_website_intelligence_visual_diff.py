import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class WebsiteIntelligenceVisualDiffTests(unittest.TestCase):
    def test_visual_diff_route_is_admin_only_and_scoped_to_same_target_and_page_hash(self):
        source = (ROOT / 'lq_sys.py').read_text(encoding='utf-8')
        start = source.index('def website_intelligence_visual_diff_api(')
        end = source.index("\n\n@app.route", start)
        block = source[start:end]
        for token in (
            "current_user.role != 'admin'",
            'ZhixuWebsiteCaptureJob.target_id == current_job.target_id',
            'ZhixuWebsiteCapturePage.source_url_hash == current_page.source_url_hash',
            "ZhixuWebsiteCaptureJob.status == 'succeeded'",
            '_wsi_artifact_file', 'ImageChops.difference',
            "response.headers['Cache-Control'] = 'private, no-store'",
            "response.headers['X-Content-Type-Options'] = 'nosniff'",
        ):
            self.assertIn(token, block)
        self.assertIn('@login_required', source[max(0, start - 140):start])

    def test_visual_diff_reports_change_metrics_and_baseline_job(self):
        source = (ROOT / 'lq_sys.py').read_text(encoding='utf-8')
        for token in ('X-Visual-Changed-Percent', 'X-Visual-Mean-Delta', 'X-Visual-Baseline-Job'):
            self.assertIn(token, source)

    def test_results_template_exposes_visual_diff_review_link(self):
        html = (ROOT / 'templates' / 'zhixu' / 'website_intelligence_results.html').read_text(encoding='utf-8')
        self.assertIn('website_intelligence_visual_diff_api', html)
        self.assertIn('查看与上次采集的视觉差异', html)

    def test_application_already_declares_pillow_dependency(self):
        requirements = (ROOT / 'requirements.txt').read_text(encoding='utf-8').lower()
        self.assertIn('pillow', requirements)

if __name__ == '__main__':
    unittest.main()
