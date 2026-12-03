import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools import apply_brand


class ApplyBrandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        ext = self.root / "chrome-extension" / "ai-grading-extension"
        (ext / "_locales" / "zh_CN").mkdir(parents=True)
        (ext / "_locales" / "en").mkdir(parents=True)
        (self.root / "desktop").mkdir()
        (self.root / "branding.json").write_text(json.dumps({
            "name": "知序 AI",
            "englishName": "Zhixu AI",
            "extensionSuffix": "智能阅卷助手",
            "appId": "cc.zhixu.ai"
        }, ensure_ascii=False), encoding="utf-8")
        (self.root / "desktop" / "package.json").write_text(json.dumps({
            "build": {"nsis": {}}
        }), encoding="utf-8")
        (self.root / "chrome-extension" / "ai-grading-extension" / "manifest.json").write_text(
            json.dumps({
                "manifest_version": 3,
                "name": "__MSG_extName__",
                "short_name": "__MSG_extShortName__",
                "description": "__MSG_extDescription__",
                "version": "1.1.0",
                "default_locale": "zh_CN"
            }), encoding="utf-8"
        )
        for locale in ("zh_CN", "en"):
            (ext / "_locales" / locale / "messages.json").write_text(json.dumps({
                "extName": {"message": "old name"},
                "extDescription": {"message": "old description"},
                "extShortName": {"message": "old short name"},
                "actionTitle": {"message": "Keep this translation"}
            }), encoding="utf-8")
        (ext / "README.txt").write_text("知序 AI 智能阅卷助手 v1.1.0\n后台地址：https://portal.aikstar.com\n", encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def read_json(self, path):
        return json.loads(path.read_text(encoding="utf-8"))

    def test_brand_build_preserves_manifest_localization_and_updates_both_locales(self):
        with patch.object(apply_brand, "ROOT", self.root):
            apply_brand.apply_brand(root=self.root, build_number=123)

        ext = self.root / "chrome-extension" / "ai-grading-extension"
        manifest = self.read_json(ext / "manifest.json")
        zh = self.read_json(ext / "_locales" / "zh_CN" / "messages.json")
        en = self.read_json(ext / "_locales" / "en" / "messages.json")
        self.assertEqual(manifest["name"], "__MSG_extName__")
        self.assertEqual(manifest["short_name"], "__MSG_extShortName__")
        self.assertEqual(manifest["description"], "__MSG_extDescription__")
        self.assertEqual(manifest["version"], "1.1.123")
        self.assertEqual(zh["extName"]["message"], "知序 AI 智能阅卷助手")
        self.assertEqual(en["extName"]["message"], "Zhixu AI Grading Assistant")
        self.assertIn("知序 AI", zh["extDescription"]["message"])
        self.assertIn("Zhixu AI", en["extDescription"]["message"])
        self.assertEqual(zh["actionTitle"]["message"], "Keep this translation")
        self.assertEqual(en["actionTitle"]["message"], "Keep this translation")

    def test_custom_brand_name_is_validated_and_synced(self):
        with patch.object(apply_brand, "ROOT", self.root):
            apply_brand.apply_brand(root=self.root, name="知序教育")
        desktop = self.read_json(self.root / "desktop" / "brand-config.json")
        zh = self.read_json(
            self.root / "chrome-extension" / "ai-grading-extension" / "_locales" / "zh_CN" / "messages.json"
        )
        self.assertEqual(desktop["name"], "知序教育")
        self.assertEqual(zh["extName"]["message"], "知序教育 智能阅卷助手")

    def test_invalid_build_number_is_rejected(self):
        with patch.object(apply_brand, "ROOT", self.root):
            with self.assertRaises(ValueError):
                apply_brand.apply_brand(root=self.root, build_number=-1)


if __name__ == "__main__":
    unittest.main()
