import base64
import hashlib
import json
import tempfile
import subprocess
import sys
import unittest
import zipfile
from pathlib import Path

from tools.release_manifest import generate, verify


class ReleaseManifestTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "windows").mkdir()
        (self.root / "chrome").mkdir()
        self.exe = self.root / "windows" / "ZhixuAI-Setup-0.8.9-x64.exe"
        self.exe.write_bytes(b"fake-installer-binary-for-unit-test")
        sha512 = base64.b64encode(hashlib.sha512(self.exe.read_bytes()).digest()).decode()
        (self.root / "windows" / "latest.yml").write_text(
            "version: 0.8.9\nfiles:\n  - url: ZhixuAI-Setup-0.8.9-x64.exe\n    sha512: nested-file-hash\npath: ZhixuAI-Setup-0.8.9-x64.exe\nsha512: " + sha512 + "\n",
            encoding="utf-8",
        )
        self.zip_path = self.root / "chrome" / "zhixu-ai-chrome-extension-v1.1.9.zip"
        self.wsi_zip_path = self.root / "chrome" / "zhixu-ai-website-intelligence-extension-v1.0.0.zip"
        for archive, version in ((self.zip_path, "1.1.9"), (self.wsi_zip_path, "1.0.0")):
            with zipfile.ZipFile(archive, "w") as z:
                z.writestr("manifest.json", json.dumps({"manifest_version": 3, "version": version}))
                z.writestr("background.js", "/* test */")

    def tearDown(self):
        self.tmp.cleanup()

    def test_generate_and_verify(self):
        report = generate(self.root)
        (self.root / "release.json").write_text(json.dumps(report), encoding="utf-8")
        self.assertTrue(verify(self.root))
        self.assertEqual("1.0.0", report["website_intelligence"]["version"])

    def test_cli_writes_parseable_manifest(self):
        subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parents[1] / "tools" / "release_manifest.py"), str(self.root)],
            check=True,
        )
        stored = json.loads((self.root / "release.json").read_text(encoding="utf-8"))
        self.assertEqual("1.0.0", stored["website_intelligence"]["version"])
        self.assertTrue(verify(self.root))

    def test_missing_installer_error_includes_exact_directory_inventory(self):
        self.exe.unlink()
        with self.assertRaisesRegex(ValueError, "Expected exactly one.*windows.*found 0 matches") as caught:
            generate(self.root)
        self.assertIn("latest.yml", str(caught.exception))

    def test_reject_tampered_windows_installer(self):
        report = generate(self.root)
        (self.root / "release.json").write_text(json.dumps(report), encoding="utf-8")
        self.exe.write_bytes(b"tampered")
        with self.assertRaises(ValueError):
            verify(self.root)


if __name__ == "__main__":
    unittest.main()
