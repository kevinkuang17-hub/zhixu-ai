import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DesktopAssistantDownloadPageTests(unittest.TestCase):
    def test_download_center_is_public_and_uses_official_template(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("@app.route('/downloads')")
        end = source.index("\ndef _download_published", start)
        route = source[start:end]
        self.assertNotIn("@login_required", route)
        self.assertIn("render_template('zhixu/downloads.html'", route)
        self.assertIn("win_ready", route)
        self.assertIn("chrome_ready", route)

    def test_official_download_endpoints_do_not_require_login(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        for endpoint, next_endpoint in [
            ("@app.route('/downloads/windows')", "@app.route('/downloads/chrome-extension')"),
            ("@app.route('/downloads/chrome-extension')", "@app.route('/admin/downloads'"),
        ]:
            start = source.index(endpoint)
            end = source.index(next_endpoint, start)
            self.assertNotIn("@login_required", source[start:end])

    def test_download_page_uses_existing_brand_asset_and_truthful_platform_status(self):
        template = (ROOT / "templates" / "zhixu" / "downloads.html").read_text(encoding="utf-8")
        self.assertIn("filename='zhixu-logo.svg'", template)
        self.assertIn("知序 AI 电脑学习助手", template)
        self.assertIn("暂未开放下载", template)
        self.assertIn("win_ready", template)

    def test_desktop_installer_product_identity(self):
        import json
        package = json.loads((ROOT / "desktop" / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(package["build"]["productName"], "知序 AI 电脑学习助手")
        self.assertEqual(package["build"]["nsis"]["shortcutName"], "知序 AI 电脑学习助手")


if __name__ == "__main__":
    unittest.main()
