import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class ParentPetReadOnlyBatch32CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / 'lq_sys.py').read_text(encoding='utf-8')
        cls.portal_source = (ROOT / 'templates' / 'parent_portal.html').read_text(encoding='utf-8')
        cls.template_source = (ROOT / 'templates' / 'parent_pets.html').read_text(encoding='utf-8')
        cls.workflow_source = (ROOT / '.github' / 'workflows' / 'ci-cd.yml').read_text(encoding='utf-8')
        cls.desktop_source = (ROOT / 'desktop' / 'main.js').read_text(encoding='utf-8')
        cls.desktop_readme = (ROOT / 'desktop' / 'README.md').read_text(encoding='utf-8')
        cls.tree = ast.parse(cls.sys_source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
    def source(self, name):
        return ast.get_source_segment(self.sys_source, self.functions[name])
    def test_parent_route_is_authenticated_role_scoped_and_read_only(self):
        rendered = self.source('parent_pets')
        self.assertIn("@app.route('/parent/pets', methods=['GET', 'POST'])", self.sys_source)
        self.assertIn("current_user.role != 'parent'", rendered)
        self.assertIn("current_user.has_perm('parent.portal')", rendered)
        self.assertIn('_parent_child_overview(current_user)', rendered)
        self.assertIn('ZhixuStudentPetDeviceBinding', rendered)
        self.assertNotIn('pet.experience =', rendered)
        self.assertNotIn('ZhixuStudentPetEvent(', rendered)
    def test_parent_growth_reports_are_scoped_to_verified_child_and_school(self):
        rendered = self.source('parent_pets')
        for token in ('student_id=profile.id, school_id=child[\'school\'].id', 'pet_daily_rows(start_dt, end_dt)', 'pet_event_type_counts(start_dt, end_dt)', 'build_growth_report(', 'child[\'pet_weekly_report\']', 'child[\'pet_monthly_report\']'):
            self.assertIn(token, rendered)
        self.assertIn("profile.guardian_consent_revoked_at is not None", self.source('_parent_child_overview'))
    def test_parent_growth_reports_use_bounded_week_and_month_ranges(self):
        rendered = self.source('parent_pets')
        for token in ('week_start = today - timedelta(days=today.weekday())', 'week_end = today + timedelta(days=1)', 'month_start = today.replace(day=1)', 'next_month_start_dt', 'ZhixuStudentPetEvent.created_at >= start_dt', 'ZhixuStudentPetEvent.created_at < end_dt'):
            self.assertIn(token, rendered)
    def test_parent_growth_report_ui_is_read_only_and_noncompetitive(self):
        for token in ('宠物成长周报和月报', 'report.label', 'report.range_label', 'report.event_count', 'report.active_days', 'report.experience', 'report.greeting_count', 'report.teacher_encouragement_count', '不进行排名', '不要求连续互动'):
            self.assertIn(token, self.template_source)
        self.assertNotIn('排行榜', self.template_source)
    def test_only_approved_active_consent_valid_guardians_are_in_parent_overview(self):
        source = self.source('_parent_child_overview')
        self.assertIn("parent_user_id=parent_user.id, status='active'", source)
        self.assertIn('profile.guardian_consent_revoked_at is not None', source)
        self.assertIn("link.parent.role != 'parent'", source)
    def test_parent_route_is_in_role_gate_and_navigation(self):
        self.assertIn("'parent_pets'", self.source('_parent_role_gate'))
        self.assertIn("'parent_pets'", self.source('_nav'))
    def test_parent_portal_link_and_read_only_page_render_pet_progress(self):
        self.assertIn("url_for('parent_pets')", self.portal_source)
        self.assertIn('Pet3D.mount', self.template_source)
        self.assertIn('只读查看', self.template_source)
        self.assertIn('不会扣除经验或降低等级', self.template_source)
        self.assertIn('最近成长记录', self.template_source)
        self.assertIn('name="action" value="bind_device"', self.template_source)
        self.assertIn('name="action" value="unbind_device"', self.template_source)
        self.assertNotIn('name="experience"', self.template_source)
    def test_desktop_uses_shared_authenticated_web_session_and_safe_renderer(self):
        self.assertIn('win.loadURL(desktopHomeUrl(url))', self.desktop_source)
        self.assertIn('win.webContents.session.cookies', self.desktop_source)
        self.assertIn('contextIsolation: true', self.desktop_source)
        self.assertIn('nodeIntegration: false', self.desktop_source)
        self.assertIn('sandbox: true', self.desktop_source)
        self.assertIn('MySQL', self.desktop_readme)
    def test_ci_validates_parent_pet_template(self):
        self.assertIn('Path("templates/parent_pets.html")', self.workflow_source)
if __name__ == '__main__':
    unittest.main()
