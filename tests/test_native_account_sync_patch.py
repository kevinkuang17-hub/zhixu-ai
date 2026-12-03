import ast
import hashlib
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import patch_lockquiz_native_account_sync as native_patch


REMOTE = '''def make_view(js):
    return {
            "pet": js.get("pet") or {},
            "school_pets": js.get("school_pets") or {},
            "school_pet_url": {k: (v or {}).get("view_url") for k, v in (js.get("school_pets") or {}).items()
                               if isinstance(v, dict) and (v or {}).get("view_url")},
    }
'''
LOCKSCREEN = 'def draw(self):\n    return True\n'


class NativeAccountSyncPatchTests(unittest.TestCase):
    def make_bundle(self, root, *, corrupt=False):
        files = {
            "remote.py": REMOTE.encode("utf-8"),
            "lockscreen.py": LOCKSCREEN.encode("utf-8"),
            "config.py": b'APP_VERSION = "2.99"\n',
            "lqmain.py": b'APP_NAME = "LockQuiz"\n',
        }
        manifest = {
            "version": "2.99",
            "min_bootstrap": 1,
            "files": {name: hashlib.sha256(data).hexdigest() for name, data in files.items()},
        }
        if corrupt:
            manifest["files"]["remote.py"] = "0" * 64
        source = root / "LockQuiz-update-2.99.zip"
        with zipfile.ZipFile(source, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
            archive.writestr("manifest.json", json.dumps(manifest))
        return source

    def test_remote_persists_server_account_snapshot_without_credentials(self):
        patched = native_patch.patch_remote(REMOTE)
        self.assertIn('"account_sync": js.get("account_sync") or {}', patched)
        self.assertIn('"account_sync_revision": int(', patched)
        self.assertIn('"school_pets": js.get("school_pets") or {}', patched)
        self.assertNotIn("password_hash", patched)
        self.assertNotIn("login_totp_secret", patched)
        self.assertNotIn("token_hash", patched)

    def test_patch_builds_verified_2_100_bundle_from_2_99(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.make_bundle(root)
            output = root / "LockQuiz-update-2.100.zip"
            result = native_patch.build(source, output)
            self.assertEqual(result["version"], "2.100")
            self.assertEqual(result["file_count"], 4)
            with zipfile.ZipFile(output) as archive:
                manifest = json.loads(archive.read("manifest.json"))
                self.assertEqual(manifest["version"], "2.100")
                self.assertIn('"account_sync": js.get("account_sync") or {}',
                              archive.read("remote.py").decode("utf-8"))
                self.assertEqual(archive.read("config.py").decode("utf-8"),
                                 'APP_VERSION = "2.100"\n')

    def test_patch_rejects_corrupt_source_manifest_before_writing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.make_bundle(root, corrupt=True)
            with self.assertRaisesRegex(RuntimeError, "Source checksum mismatch"):
                native_patch.build(source, root / "should-not-exist.zip")
            self.assertFalse((root / "should-not-exist.zip").exists())

    def test_patch_rejects_wrong_source_version(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = self.make_bundle(root)
            with zipfile.ZipFile(source, "r") as archive:
                files = {name: archive.read(name) for name in archive.namelist()}
            manifest = json.loads(files["manifest.json"])
            manifest["version"] = "2.98"
            files["manifest.json"] = json.dumps(manifest).encode("utf-8")
            with zipfile.ZipFile(source, "w", zipfile.ZIP_DEFLATED) as archive:
                for name, data in files.items():
                    archive.writestr(name, data)
            with self.assertRaisesRegex(RuntimeError, "version 2.99"):
                native_patch.build(source, root / "should-not-exist.zip")

    def test_device_auth_returns_machine_readable_repair_reason_after_security_change(self):
        app_source = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        tree = ast.parse(app_source)
        functions = {node.name: node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef)}
        auth = ast.get_source_segment(app_source, functions["_lq_device_auth"])
        api_error = ast.get_source_segment(app_source, functions["_lq_api_err"])
        self.assertIn("owner_security_revision", auth)
        self.assertIn("g.lq_reauth_required = True", auth)
        self.assertIn("account_security_changed", auth)
        self.assertIn("reauth_required", api_error)
        self.assertIn("next_action", api_error)
        self.assertIn("contact_admin", api_error)
        self.assertNotIn("key_hash", api_error)


if __name__ == "__main__":
    unittest.main()
