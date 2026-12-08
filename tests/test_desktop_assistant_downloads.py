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

    def test_website_intelligence_extension_is_published_from_verified_release_manifest(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("('website_intelligence', '.zip', 'chrome')", source)
        self.assertIn("@app.route('/downloads/website-intelligence-extension')", source)
        self.assertIn("_download_published('website_intelligence')", source)
        self.assertIn("directory = 'chrome' if kind == 'website_intelligence' else kind", source)
        template = (ROOT / "templates" / "zhixu" / "downloads.html").read_text(encoding="utf-8")
        self.assertIn("网站智能采集助手", template)
        self.assertIn("website_intelligence_ready", template)
        self.assertIn("download_website_intelligence_extension", template)

    def test_release_sync_requires_website_intelligence_zip(self):
        source = (ROOT / "ops" / "sync-github-release.py").read_text(encoding="utf-8")
        self.assertIn('manifest["website_intelligence"]["file"]', source)

    def test_independent_wsi_release_uses_manifest_version(self):
        workflow = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        self.assertIn("WSI_BASE_VERSION", workflow)
        self.assertIn('WSI_VERSION="$WSI_BASE_VERSION"', workflow)
        self.assertIn('manifest["version"] = version', workflow)
        readme = (ROOT / "chrome-extension" / "website-intelligence" / "README.md").read_text(encoding="utf-8")
        self.assertIn("官方 ZIP 安装与手动更新", readme)
        self.assertIn("点击扩展卡片上的“重新加载”", readme)

    def test_independent_distribution_does_not_require_web_store_credentials(self):
        docs = (ROOT / "ops" / "CICD.md").read_text(encoding="utf-8")
        self.assertIn("Chrome 扩展独立分发（方案 A）", docs)
        self.assertNotIn("CHROME_CLIENT_ID", docs)
        self.assertNotIn("CHROME_REFRESH_TOKEN", docs)
        self.assertNotIn("ENABLE_CHROME_STORE_PUBLISH", docs)
        template = (ROOT / "templates" / "zhixu" / "downloads.html").read_text(encoding="utf-8")
        self.assertIn("点击扩展卡片的“重新加载”", template)

    def test_desktop_installer_product_identity(self):
        import json
        package = json.loads((ROOT / "desktop" / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(package["build"]["productName"], "知序 AI 电脑学习助手")
        self.assertEqual(package["build"]["nsis"]["shortcutName"], "知序 AI 电脑学习助手")


if __name__ == "__main__":
    unittest.main()
