import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ParentPetReadOnlyBatch32CTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.portal_source = (ROOT / "templates" / "parent_portal.html").read_text(encoding="utf-8")
        cls.template_source = (ROOT / "templates" / "parent_pets.html").read_text(encoding="utf-8")
        cls.workflow_source = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        cls.desktop_source = (ROOT / "desktop" / "main.js").read_text(encoding="utf-8")
        cls.desktop_readme = (ROOT / "desktop" / "README.md").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.sys_source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def source(self, name):
        return ast.get_source_segment(self.sys_source, self.functions[name])

    def test_parent_route_is_authenticated_role_scoped_get_only(self):
        node = self.functions["parent_pets"]
        rendered = ast.get_source_segment(self.sys_source, node)
        self.assertIn("@app.route('/parent/pets', methods=['GET', 'POST'])", self.sys_source)
        self.assertIn("current_user.role != 'parent'", rendered)
        self.assertIn("current_user.has_perm('parent.portal')", rendered)
        self.assertIn("_parent_child_overview(current_user)", rendered)
        self.assertIn("ZhixuStudentPetDeviceBinding", rendered)
        self.assertNotIn("pet.experience =", rendered)
        self.assertNotIn("pet.level =", rendered)
        self.assertNotIn("pet.pet_code =", rendered)
        self.assertNotIn("pet.pet_name =", rendered)
        self.assertNotIn("ZhixuStudentPetEvent(", rendered)

    def test_only_approved_active_consent_valid_guardians_are_in_parent_overview(self):
        source = self.source("_parent_child_overview")
        self.assertIn("parent_user_id=parent_user.id, status='active'", source)
        self.assertIn("id=link.student_id, school_id=link.school_id, status='active'", source)
        self.assertIn("profile.guardian_consent_revoked_at is not None", source)
        self.assertIn("link.parent.role != 'parent'", source)
        self.assertIn("not link.parent.is_active", source)
        self.assertIn("id=link.school_id, status='active'", source)
        self.assertIn("id=profile.class_id, school_id=link.school_id, status='active'", source)

    def test_pet_and_event_queries_are_scoped_to_approved_child_and_school(self):
        source = self.source("parent_pets")
        self.assertIn("student_id=profile.id, school_id=child['school'].id", source)
        self.assertIn("student_id=profile.id, school_id=child['school'].id", source)
        self.assertIn("ZhixuStudentPetEvent.created_at.desc()", source)
        self.assertIn(".limit(12)", source)
        self.assertIn("if pet:", source)
        self.assertIn("A.LQP2.look3d", source)

    def test_parent_route_is_in_role_gate_and_navigation(self):
        gate = self.source("_parent_role_gate")
        nav = self.source("_nav")
        self.assertIn("'parent_pets'", gate)
        self.assertIn("'parent_pets'", nav)
        self.assertIn("it('parent_pets', '孩子的 AI 宠物'", nav)

    def test_parent_portal_link_and_read_only_page_render_pet_progress(self):
        self.assertIn("url_for('parent_pets')", self.portal_source)
        self.assertIn("学校已审核", self.portal_source)
        self.assertIn("data-look=", self.template_source)
        self.assertIn("Pet3D.mount", self.template_source)
        self.assertIn("只读查看", self.template_source)
        self.assertIn("不会扣除经验或降低等级", self.template_source)
        self.assertIn("最近成长记录", self.template_source)
        self.assertIn('name="action" value="bind_device"', self.template_source)
        self.assertIn('name="action" value="unbind_device"', self.template_source)
        self.assertNotIn('name="experience"', self.template_source)
        self.assertNotIn('name="pet_code"', self.template_source)

    def test_desktop_uses_shared_authenticated_web_session_and_safe_renderer(self):
        self.assertIn("win.loadURL(desktopHomeUrl(url))", self.desktop_source)
        self.assertIn("win.webContents.session.cookies", self.desktop_source)
        self.assertIn("contextIsolation: true", self.desktop_source)
        self.assertIn("nodeIntegration: false", self.desktop_source)
        self.assertIn("sandbox: true", self.desktop_source)
        self.assertIn("MySQL", self.desktop_readme)
        self.assertIn("不保存独立的宠物等级", self.desktop_readme)
        self.assertIn("家长端只读取", self.desktop_readme)
        self.assertIn("不得把家长/学生账号密码", self.desktop_readme)

    def test_ci_validates_parent_pet_template(self):
        self.assertIn('Path("templates/parent_pets.html")', self.workflow_source)


if __name__ == "__main__":
    unittest.main()
