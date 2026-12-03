import ast
import hashlib
import io
import json
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import patch_lockquiz_native_school_pet as native_patch


class NativeSchoolPetBridgeBatch32FTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app_source = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        cls.template_source = (ROOT / "templates" / "lockquiz_school_pet_view.html").read_text(encoding="utf-8")
        cls.app_tree = ast.parse(cls.app_source)
        cls.functions = {n.name: n for n in ast.walk(cls.app_tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def test_school_pet_sync_issues_short_lived_signed_view_url(self):
        snapshot = ast.get_source_segment(self.app_source, self.functions["_lq_school_pet_snapshot"])
        self.assertIn("_school_pet_view_serializer().dumps", snapshot)
        self.assertIn("'view_url': url_for('lq_api_school_pet_view'", snapshot)
        self.assertIn("guardian_consent_revoked_at is not None", snapshot)
        self.assertIn("owner_user_id=dev.owner_id", snapshot)

    def test_signed_view_revalidates_device_guardian_student_and_school_scope(self):
        route = self.functions["lq_api_school_pet_view"]
        source = ast.get_source_segment(self.app_source, route)
        self.assertIn("@app.route('/api/lockquiz/pet-view/<token>'", self.app_source)
        self.assertIn("max_age=900", source)
        for required in ("dev.is_active", "dev.kind != 'pc'", "owner.role != 'parent'",
                         "owner_user_id=owner.id", "status='active'",
                         "guardian_consent_revoked_at is not None",
                         "ZhixuSchoolClass.query.filter_by",
                         "ZhixuStudentPetProfile.query.filter_by"):
            self.assertIn(required, source)
        self.assertNotIn("request.form", source)
        self.assertNotIn("db.session.commit()", source)
        self.assertNotIn("experience =", source)

    def test_read_only_page_uses_same_pet3d_renderer_without_mutation_controls(self):
        self.assertIn("pet3d.js", self.template_source)
        self.assertIn("Pet3D.mount", self.template_source)
        self.assertIn("pet_look3d|tojson", self.template_source)
        self.assertIn("电脑端只读展示", self.template_source)
        self.assertNotIn("<form", self.template_source)
        self.assertNotIn("name=\"action\"", self.template_source)

    def test_native_patch_preserves_old_family_pet_and_adds_school_pet_separately(self):
        remote = native_patch.patch_remote('            "pet": js.get("pet") or {},')
        self.assertIn('"school_pets": js.get("school_pets") or {}', remote)
        self.assertIn('"school_pet_url"', remote)
        lockscreen = '''            pk = (view_.get("pet") or {}).get(m["name"]) or {}
            tk.Label(nm, text=m.get("grade") or "", bg=CARD2, fg=SUB, font=(FONT, self.fs - 2), anchor="w").pack(fill="x")
            if has_mat:                                  # ★ 2.45 点开在受控窗口里看（翻页 / 放大 / 横竖版自动排），不下载'''
        patched = native_patch.patch_lockscreen(lockscreen)
        self.assertIn('view_.get("school_pets")', patched)
        self.assertIn("学校伙伴", patched)
        self.assertIn('key="school_pet_url"', patched)
        self.assertIn('view_.get("pet")', patched)

    def test_native_patch_builds_valid_manifest_and_compilable_2_99_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            files = {
                "remote.py": 'def make_view(js):\\n    return {\\n            "pet": js.get("pet") or {},\\n    }\\n',
                "lockscreen.py": '''def draw(self, cands, view_):
    for m in cands:
            pk = (view_.get("pet") or {}).get(m["name"]) or {}
            tk.Label(nm, text=m.get("grade") or "", bg=CARD2, fg=SUB, font=(FONT, self.fs - 2), anchor="w").pack(fill="x")
            if has_mat:                                  # ★ 2.45 点开在受控窗口里看（翻页 / 放大 / 横竖版自动排），不下载
                pass''',
                "config.py": 'APP_VERSION = "2.98"\\n',
                "lqmain.py": 'APP_NAME = "LockQuiz"\\n',
            }
            manifest = {"version": "2.98", "min_bootstrap": 1,
                        "files": {n: hashlib.sha256(v.encode()).hexdigest() for n, v in files.items()}}
            inner_path = tmp / "inner.zip"
            with zipfile.ZipFile(inner_path, "w", zipfile.ZIP_DEFLATED) as z:
                for name, content in files.items():
                    z.writestr(name, content)
                z.writestr("manifest.json", json.dumps(manifest))
            outer_path = tmp / "source.zip"
            with zipfile.ZipFile(outer_path, "w", zipfile.ZIP_DEFLATED) as z:
                z.writestr(native_patch.INNER_CANDIDATES[0], inner_path.read_bytes())
            output = tmp / "LockQuiz-update-2.99.zip"
            result = native_patch.build(outer_path, output)
            self.assertEqual(result["file_count"], 4)
            with zipfile.ZipFile(output) as z:
                m = json.loads(z.read("manifest.json"))
                self.assertEqual(m["version"], "2.99")
                self.assertEqual(z.read("config.py").decode(), 'APP_VERSION = "2.99"\n')
                self.assertIn("school_pets", z.read("remote.py").decode())


if __name__ == "__main__":
    unittest.main()
