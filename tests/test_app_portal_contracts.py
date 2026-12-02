import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AppPortalContractTests(unittest.TestCase):
    def test_authenticated_home_routes_to_unified_portal(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("@app.route('/apps')", source)
        self.assertIn("def app_portal():", source)
        self.assertIn("return redirect(url_for('app_portal'))", source)

    def test_school_and_student_business_apps_are_live(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("def _reserved_portal_api(permission, capability):", source)
        self.assertIn("error='capability_not_enabled'", source)
        self.assertIn("), 501,", source)
        template = (ROOT / "templates" / "app_portal.html").read_text(encoding="utf-8")
        self.assertIn("学校管理中心", template)
        self.assertIn("学生学习门户", template)
        self.assertIn("zhixu_school_manage", source)
        self.assertIn("zhixu_student_login", (ROOT / "school_portal.py").read_text(encoding="utf-8"))
        self.assertIn("学校租户", template)
        self.assertIn("学生登录", template)

    def test_application_navigation_is_contextual(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("def _nav():", source)
        for group in ("teacher", "learning", "pets", "grading", "school", "system"):
            self.assertIn("'key':'" + group + "'", source)
        self.assertIn("it('app_portal', '应用门户'", source)

    def test_system_center_is_admin_only_and_uses_existing_protected_routes(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("@app.route('/admin/system-center')", source)
        self.assertIn("def admin_system_center():", source)
        self.assertIn("if current_user.role != 'admin':", source)
        template = (ROOT / "templates" / "admin_system_center.html").read_text(encoding="utf-8")
        for endpoint in ("sys_settings", "admin_system_settings", "admin_permissions",
                         "admin_downloads", "zhixu_release_status", "zhixu_system_health", "aiusage_page", "oplog"):
            self.assertIn("url_for('" + endpoint + "')", template)

    def test_mysql_is_the_only_runtime_database(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("生产数据库要求：MySQL 8.0", readme)
        self.assertIn("应用运行时不支持 SQLite", readme)


if __name__ == "__main__":
    unittest.main()
