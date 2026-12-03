import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class DesktopLearningHubBatch32DTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.template_source = (ROOT / "templates" / "desktop_home.html").read_text(encoding="utf-8")
        cls.desktop_source = (ROOT / "desktop" / "main.js").read_text(encoding="utf-8")
        cls.preload_source = (ROOT / "desktop" / "preload.js").read_text(encoding="utf-8")
        cls.workflow_source = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.sys_source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def source(self, name):
        return ast.get_source_segment(self.sys_source, self.functions[name])

    def test_desktop_home_is_login_protected_and_role_aware(self):
        node = self.functions["desktop_home"]
        rendered = ast.get_source_segment(self.sys_source, node)
        self.assertIn("@app.route('/desktop', methods=['GET'])", self.sys_source)
        self.assertIn("@login_required", self.sys_source[self.sys_source.index("@app.route('/desktop'"):self.sys_source.index("def desktop_home")])
        self.assertIn("current_user.role == 'student'", rendered)
        self.assertIn("current_user.role == 'parent'", rendered)
        self.assertIn("ZhixuSchoolMembership.query.filter_by", rendered)
        self.assertIn("_parent_child_overview(current_user)", rendered)
        self.assertIn("guardian_consent_revoked_at is None", rendered)
        self.assertIn("school_pets", rendered)
        self.assertIn("lq_home", rendered)
        self.assertIn("render_template('desktop_home.html'", rendered)
        self.assertNotIn("url_for('change_password')", rendered)
        self.assertNotIn("request.form", rendered)
        self.assertNotIn("db.session.commit()", rendered)

    def test_desktop_hub_never_bypasses_destination_authorization(self):
        rendered = self.source("desktop_home")
        self.assertIn("url_for(endpoint, **kwargs)", rendered)
        self.assertIn("_school_pet_visible_classes(school, membership)", rendered)
        self.assertIn("ZhixuSchoolStudent.query.filter_by", rendered)
        self.assertIn("status='active'", rendered)
        self.assertIn("school_id=student.school_id, status='active'", rendered)

    def test_electron_uses_persistent_partition_and_role_aware_home_path(self):
        self.assertIn("persist:zhixu-ai-desktop", self.desktop_source)
        self.assertIn("partition: DESKTOP_SESSION_PARTITION", self.desktop_source)
        self.assertIn("function desktopHomeUrl(baseUrl)", self.desktop_source)
        self.assertIn("target.pathname = '/desktop'", self.desktop_source)
        self.assertIn("win.loadURL(desktopHomeUrl(url))", self.desktop_source)
        self.assertIn("contextIsolation: true", self.desktop_source)
        self.assertIn("nodeIntegration: false", self.desktop_source)
        self.assertIn("sandbox: true", self.desktop_source)

    def test_preload_exposes_only_non_sensitive_runtime_metadata(self):
        self.assertIn("contextBridge.exposeInMainWorld('zhixuDesktop'", self.preload_source)
        self.assertIn("platform: process.platform", self.preload_source)
        self.assertIn("version: process.versions.electron", self.preload_source)
        self.assertNotIn("ipcRenderer", self.preload_source)
        self.assertNotIn("process.env", self.preload_source)

    def test_template_documents_shared_server_data_and_uses_safe_links(self):
        self.assertIn("服务端数据", self.template_source)
        self.assertIn("服务端 MySQL", self.template_source)
        self.assertIn("window.zhixuDesktop", self.template_source)
        self.assertIn("card.url", self.template_source)
        self.assertIn("电脑客户端", self.template_source)
        self.assertIn("url_for('app_portal')", self.template_source)

    def test_ci_validates_desktop_template(self):
        self.assertIn('Path("templates/desktop_home.html")', self.workflow_source)


if __name__ == "__main__":
    unittest.main()
