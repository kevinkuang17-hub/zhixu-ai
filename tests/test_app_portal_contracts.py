import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class AppPortalContractTests(unittest.TestCase):
    def test_authenticated_home_routes_to_role_aware_portal(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("@app.route('/apps')", source)
        self.assertIn("def app_portal():", source)
        self.assertIn("if current_user.role == 'student':", source)
        self.assertIn("return redirect(url_for('student_portal'))", source)
        self.assertIn("return redirect(url_for('app_portal'))", source)

    def test_school_and_student_apps_are_real_business_routes(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        for route in ("school_center", "school_detail", "student_portal", "student_assignment",
                      "student_change_password", "teacher_assignment_publish"):
            self.assertIn("def " + route + "(", source)
        template = (ROOT / "templates" / "app_portal.html").read_text(encoding="utf-8")
        self.assertIn("真实业务已启用", template)
        self.assertIn("url_for('school_center')", template)
        self.assertNotIn("接口预留", template)
        self.assertNotIn("尚未启用", template)

    def test_application_navigation_is_contextual(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("def _nav():", source)
        for group in ("teacher", "learning", "pets", "grading", "system", "school", "student"):
            self.assertIn("'key':'" + group + "'", source)
        self.assertIn("it('app_portal', '应用门户'", source)

    def test_system_center_links_to_school_operations(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("@app.route('/admin/system-center')", source)
        self.assertIn("if current_user.role != 'admin':", source)
        template = (ROOT / "templates" / "admin_system_center.html").read_text(encoding="utf-8")
        self.assertIn("url_for('school_center')", template)

    def test_mysql_is_the_only_runtime_database(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("生产数据库要求：MySQL 8.0", readme)
        self.assertIn("应用运行时不支持 SQLite", readme)


if __name__ == "__main__":
    unittest.main()
