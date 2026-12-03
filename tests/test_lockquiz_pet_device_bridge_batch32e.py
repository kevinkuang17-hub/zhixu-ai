import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LockQuizPetDeviceBridgeBatch32ETests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model_source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.app_source = (ROOT / "lq_app.py").read_text(encoding="utf-8")
        cls.template_source = (ROOT / "templates" / "parent_pets.html").read_text(encoding="utf-8")
        cls.workflow_source = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        cls.model_tree = ast.parse(cls.model_source)
        cls.sys_tree = ast.parse(cls.sys_source)
        cls.app_tree = ast.parse(cls.app_source)
        cls.models = {n.name: n for n in ast.walk(cls.model_tree) if isinstance(n, ast.ClassDef)}
        cls.sys_functions = {n.name: n for n in ast.walk(cls.sys_tree)
                             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        cls.app_functions = {n.name: n for n in ast.walk(cls.app_tree)
                             if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def source(self, tree_source, functions, name):
        return ast.get_source_segment(tree_source, functions[name])

    def test_binding_model_is_unique_and_school_scoped(self):
        self.assertIn("ZhixuStudentPetDeviceBinding", self.models)
        node = self.models["ZhixuStudentPetDeviceBinding"]
        source = ast.get_source_segment(self.model_source, node)
        self.assertIn("__tablename__ = 'zhixu_student_pet_device_binding'", source)
        self.assertIn("UniqueConstraint('device_id', 'member_name'", source)
        self.assertIn("UniqueConstraint('device_id', 'student_id'", source)
        self.assertIn("ForeignKey('lq_device.id')", source)
        self.assertIn("ForeignKey('zhixu_school_student.id')", source)
        self.assertIn("owner_user_id", source)
        self.assertIn("school_id", source)

    def test_parent_can_bind_only_own_pc_configured_member_to_approved_child(self):
        route = self.source(self.sys_source, self.sys_functions, "parent_pets")
        self.assertIn("@app.route('/parent/pets', methods=['GET', 'POST'])", self.sys_source)
        self.assertIn("current_user.role != 'parent'", route)
        self.assertIn("owner_id=current_user.id, is_active=True, kind='pc'", route)
        self.assertIn("_parent_child_overview(current_user)", route)
        self.assertIn("status='active'", route)
        self.assertIn("guardian_consent_revoked_at is not None", route)
        self.assertIn("member_name not in configured_names", route)
        self.assertIn("db.session.commit()", route)
        self.assertNotIn("pet.experience =", route)
        self.assertNotIn("ZhixuStudentPetEvent(", route)

    def test_parent_device_picker_uses_configured_member_names_and_owned_devices(self):
        helper = self.source(self.sys_source, self.sys_functions, "_parent_pet_device_options")
        self.assertIn("owner_id=parent_user.id, is_active=True, kind='pc'", helper)
        self.assertIn("json.loads(device.config_json", helper)
        self.assertIn("config.get('members')", helper)
        self.assertIn("owner_user_id=parent_user.id", helper)
        self.assertIn("child_ids", helper)

    def test_lockquiz_sync_revalidates_guardian_consent_and_returns_read_only_snapshot(self):
        helper = self.source(self.app_source, self.app_functions, "_lq_school_pet_snapshot")
        sync = self.source(self.app_source, self.app_functions, "lq_api_sync")
        self.assertIn("dev.kind != 'pc'", helper)
        self.assertIn("owner.role != 'parent'", helper)
        self.assertIn("owner_user_id=dev.owner_id", helper)
        self.assertIn("status='active'", helper)
        self.assertIn("guardian_consent_revoked_at is not None", helper)
        self.assertIn("school_id=binding.school_id, status='active'", helper)
        self.assertIn("school_pets", sync)
        self.assertIn("_lq_school_pet_snapshot(dev)", sync)
        self.assertNotIn("pet.experience =", helper)
        self.assertNotIn("db.session.add(", helper)
        self.assertNotIn("db.session.commit()", helper)

    def test_parent_ui_exposes_bind_and_unbind_without_pet_edit_controls(self):
        self.assertIn('name="action" value="bind_device"', self.template_source)
        self.assertIn('name="action" value="unbind_device"', self.template_source)
        self.assertIn('name="student_id"', self.template_source)
        self.assertIn('name="member_name"', self.template_source)
        self.assertIn("家长授权", self.template_source)
        self.assertIn("只读同步", self.template_source)
        self.assertNotIn('name="experience"', self.template_source)
        self.assertNotIn('name="pet_code"', self.template_source)

    def test_lockquiz_app_imports_binding_model_and_ci_checks_parent_template(self):
        self.assertIn("ZhixuStudentPetDeviceBinding", self.app_source)
        self.assertIn("Path(\"templates/parent_pets.html\")", self.workflow_source)


if __name__ == "__main__":
    unittest.main()
