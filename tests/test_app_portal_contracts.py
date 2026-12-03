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


    def test_parent_login_enters_only_parent_center_not_general_app_launcher(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        portal_start = source.index("def app_portal():")
        portal_end = source.index("\n\n@app.route('/')", portal_start)
        portal_route = source[portal_start:portal_end]
        self.assertIn("if current_user.role == 'parent':", portal_route)
        self.assertIn("return redirect(url_for('parent_portal'))", portal_route)
        parent_start = source.index("def parent_portal():")
        parent_end = source.index("\n\n@app.route('/parent/bind'", parent_start)
        parent_route = source[parent_start:parent_end]
        self.assertIn("current_user.role != 'parent'", parent_route)
        self.assertIn("render_template('parent_portal.html'", parent_route)
        template = (ROOT / "templates" / "parent_portal.html").read_text(encoding="utf-8")
        self.assertIn("教师评语", template)
        self.assertNotIn("进入教师工作台", template)
        self.assertNotIn("AI 智能阅卷", template)

    def test_parent_and_student_cannot_open_teacher_workspace_or_grading_center(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        teacher_start = source.index("def zhixu_teacher_workbench():")
        teacher_end = source.index("\n\n@app.route(", teacher_start)
        teacher_route = source[teacher_start:teacher_end]
        self.assertIn("if current_user.role in ('student', 'parent'):", teacher_route)
        grading_start = source.index("def grading_center():")
        grading_end = source.index("\n\n@app.route(", grading_start)
        grading_route = source[grading_start:grading_end]
        self.assertIn("if current_user.role in ('student', 'parent'):", grading_route)

    def test_app_launcher_hides_teacher_workspace_from_parent_and_student(self):
        template = (ROOT / "templates" / "app_portal.html").read_text(encoding="utf-8")
        self.assertIn("{% if current_user.role not in ('parent', 'student') %}", template)
        self.assertIn("{% endif %}", template)


    def test_unified_login_branding_is_role_neutral(self):
        template = (ROOT / "templates" / "login.html").read_text(encoding="utf-8")
        self.assertIn("{% block title %}统一登录{% endblock %}", template)
        self.assertIn("<h1 id=\"loginTitle\">统一登录</h1>", template)
        self.assertIn("登录知序 AI", template)
        self.assertIn("系统将根据账号角色自动进入对应工作空间", template)
        self.assertIn("ZHIXU AI · SMART EDUCATION PLATFORM", template)
        self.assertNotIn("家长登录", template)
        self.assertNotIn("进入家长中心", template)
        self.assertNotIn("家长账号", template)

    def test_mysql_is_the_only_runtime_database(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("生产数据库要求：MySQL 8.0", readme)
        self.assertIn("应用运行时不支持 SQLite", readme)


if __name__ == "__main__":
    unittest.main()
