import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DesktopPackagingTests(unittest.TestCase):
    def test_runtime_icon_is_included_in_electron_package(self):
        package = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8"))
        files = package["build"]["files"]
        self.assertIn("build/icon.png", files)
        self.assertIn("build/icon.ico", files)
        self.assertTrue((ROOT / "desktop/build/icon.ico").is_file())
        self.assertTrue((ROOT / "desktop/build/icon.png").is_file())

    def test_nsis_uses_unicode_rtf_license(self):
        package = json.loads((ROOT / "desktop/package.json").read_text(encoding="utf-8"))
        license_path = package["build"]["nsis"]["license"]
        self.assertEqual(license_path, "build/license.rtf")
        rtf = (ROOT / "desktop" / license_path).read_text(encoding="ascii")
        self.assertTrue(rtf.startswith(r"{\rtf1"))
        self.assertIn(r"\u", rtf)
        self.assertIn(r"\fcharset134", rtf)
        self.assertNotRegex(rtf, r"[\x80-\uffff]")

    def test_optional_icon_failure_does_not_crash_consent_window(self):
        source = (ROOT / "desktop/main.js").read_text(encoding="utf-8")
        self.assertIn("if (fs.existsSync(ICON_PNG))", source)
        self.assertIn("const logoMarkup = logo ?", source)
        self.assertIn("brand-fallback", source)
        self.assertIn("dialog.showErrorBox('知序 AI 启动失败'", source)

    def test_all_desktop_platform_builds_are_in_release_workflow(self):
        workflow = (ROOT / ".github/workflows/ci-cd.yml").read_text(encoding="utf-8")
        self.assertIn("build-desktop-other:", workflow)
        self.assertIn("platform: mac", workflow)
        self.assertIn("platform: linux", workflow)
        self.assertIn("release/macos/*", workflow)
        self.assertIn("release/linux/*", workflow)


if __name__ == "__main__":
    unittest.main()
