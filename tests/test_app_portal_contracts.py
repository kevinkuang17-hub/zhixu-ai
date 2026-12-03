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
        self.assertIn("if current_user.role == 'parent':", source)
        self.assertIn("return redirect(url_for('parent_portal'))", source)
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

    def test_engineering_governance_dashboard_is_admin_only_and_evidence_first(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def engineering_governance_dashboard():")
        end = source.index("@app.route", start)
        route = source[start:end]
        self.assertIn("@app.route('/admin/engineering-governance')", source)
        self.assertIn("if current_user.role != 'admin':", route)
        self.assertIn("module-maturity-register.json", route)
        self.assertIn("metric-catalog.json", route)
        self.assertIn("Cache-Control", route)
        template = (ROOT / "templates" / "zhixu" / "engineering_governance.html").read_text(encoding="utf-8")
        self.assertIn("未评估", template)
        self.assertIn("暂无真实数据", template)
        self.assertIn("六化", template)
        self.assertIn("七级", template)

    def test_mysql_is_the_only_runtime_database(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("生产数据库要求：MySQL 8.0", readme)
        self.assertIn("应用运行时不支持 SQLite", readme)


    def test_admin_permission_editor_preserves_student_and_parent_roles(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        models = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        template = (ROOT / "templates" / "admin_permissions.html").read_text(encoding="utf-8")
        self.assertIn("allowed_roles = {'admin', 'user', 'student', 'parent'}", source)
        self.assertIn("if role not in allowed_roles:", source)
        self.assertIn("target.role = role", source)
        self.assertIn("('parent.portal', '家长中心 · 授权子女信息查看')", models)
        for role in ("user", "student", "parent", "admin"):
            self.assertIn('value="' + role + '"', template)

    def test_parent_and_student_are_explicitly_denied_teacher_and_grading_routes(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        teacher_start = source.index("def zhixu_teacher_workbench():")
        teacher_end = source.index("@app.route", teacher_start)
        teacher = source[teacher_start:teacher_end]
        self.assertIn("current_user.role in ('student', 'parent')", teacher)
        grading_start = source.index("def grading_center():")
        grading_end = source.index("@app.route", grading_start)
        grading = source[grading_start:grading_end]
        self.assertIn("current_user.role in ('student', 'parent')", grading)

    def test_parent_portal_permission_is_assignable_from_permission_catalog(self):
        source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        route = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn("('parent.portal', '家长中心 · 授权子女信息查看')", source)
        self.assertIn("current_user.role != 'parent' or not current_user.has_perm('parent.portal')", route)


    def test_two_factor_login_rechecks_account_is_active_after_password_step(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def login_2fa():")
        end = source.index("\n\n@app.route('/logout')", start)
        route = source[start:end]
        self.assertIn("u = db.session.get(User, uid)", route)
        self.assertIn("if not u or not u.is_active:", route)
        self.assertIn("session.pop('lq_pre2fa', None)", route)
        self.assertIn("session.pop('lq_pre2fa_at', None)", route)
        self.assertLess(route.index("if not u or not u.is_active:"), route.index("_finish_login(u)"))

    def test_two_factor_challenge_is_invalidated_when_password_changes_mid_flow(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        login_start = source.index("def login():")
        login_end = source.index("def login_2fa():", login_start)
        login = source[login_start:login_end]
        self.assertIn("session['lq_pre2fa_password_stamp'] = u.password_changed_at.isoformat() if u.password_changed_at else ''", login)
        start = source.index("def login_2fa():")
        end = source.index("\n\n@app.route('/logout')", start)
        route = source[start:end]
        self.assertIn("password_stamp = u.password_changed_at.isoformat() if u.password_changed_at else ''", route)
        self.assertIn("session.get('lq_pre2fa_password_stamp', '') != password_stamp", route)
        self.assertLess(route.index("session.get('lq_pre2fa_password_stamp', '') != password_stamp"), route.index("_finish_login(u)"))
        self.assertIn("session.pop('lq_pre2fa_password_stamp', None)", route)

    def test_unified_login_branding_is_role_neutral(self):
        template = (ROOT / "templates" / "login.html").read_text(encoding="utf-8")
        self.assertIn("{% block title %}统一登录{% endblock %}", template)
        self.assertIn("统一登录", template)
        self.assertIn("登录知序 AI", template)
        self.assertIn("根据您的身份进入教师工作台、学校管理中心、学生学习中心或家长中心", template)
        self.assertNotIn("家长登录", template)
        self.assertNotIn("进入家长中心", template)
        self.assertNotIn("家长账号", template)


if __name__ == "__main__":
    unittest.main()
