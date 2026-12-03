import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchoolStudentPetBatch32ATests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.model_source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.template_source = (ROOT / "templates" / "student_pet.html").read_text(encoding="utf-8")
        cls.portal_source = (ROOT / "templates" / "student_portal.html").read_text(encoding="utf-8")
        cls.sys_tree = ast.parse(cls.sys_source)
        cls.model_tree = ast.parse(cls.model_source)
        cls.functions = {n.name: n for n in ast.walk(cls.sys_tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        cls.classes = {n.name: n for n in cls.model_tree.body if isinstance(n, ast.ClassDef)}

    def source(self, name):
        return ast.get_source_segment(self.sys_source, self.functions[name])

    def test_pet_profile_is_school_tenant_scoped_and_one_per_student(self):
        node = self.classes["ZhixuStudentPetProfile"]
        rendered = ast.get_source_segment(self.model_source, node)
        self.assertIn("__tablename__ = 'zhixu_student_pet_profile'", rendered)
        self.assertIn("UniqueConstraint('student_id'", rendered)
        self.assertIn("CheckConstraint('experience >= 0'", rendered)
        self.assertIn("CheckConstraint('level >= 1 AND level <= 50'", rendered)
        for field in ("school_id", "class_id", "student_id", "pet_code",
                      "pet_name", "level", "experience", "appearance_json"):
            self.assertIn(field, rendered)
        self.assertIn("ForeignKey('zhixu_school.id')", rendered)
        self.assertIn("ForeignKey('zhixu_school_class.id')", rendered)
        self.assertIn("ForeignKey('zhixu_school_student.id')", rendered)

    def test_pet_event_ledger_has_idempotent_source_key(self):
        node = self.classes["ZhixuStudentPetEvent"]
        rendered = ast.get_source_segment(self.model_source, node)
        self.assertIn("__tablename__ = 'zhixu_student_pet_event'", rendered)
        self.assertIn("UniqueConstraint('student_id', 'source_type', 'source_id'", rendered)
        self.assertIn("experience_delta = db.Column(db.Integer, nullable=False, default=0)", rendered)
        self.assertIn("CheckConstraint('experience_delta >= 0'", rendered)
        self.assertIn("created_by_id = db.Column(db.Integer", rendered)

    def test_student_pet_context_checks_identity_school_class_and_consent(self):
        source = self.source("_student_pet_context")
        self.assertIn("current_user.role != 'student'", source)
        self.assertIn("current_user.has_perm('student.portal')", source)
        self.assertIn("user_id=current_user.id, status='active'", source)
        self.assertIn("profile.guardian_consent_revoked_at is not None", source)
        self.assertIn("id=profile.school_id, status='active'", source)
        self.assertIn("id=profile.class_id, school_id=profile.school_id, status='active'", source)

    def test_default_pet_creation_is_unique_race_safe_and_keeps_class_transfer(self):
        source = self.source("_student_pet_ensure_profile")
        self.assertIn("student_id=student.id).first()", source)
        self.assertIn("pet.school_id, pet.class_id = student.school_id, student.class_id", source)
        self.assertIn("except IntegrityError:", source)
        self.assertIn("db.session.rollback()", source)
        self.assertIn("pet_code='cat'", source)

    def test_student_pet_route_uses_session_identity_and_csrf_protected_post(self):
        source = self.source("student_pet")
        self.assertIn("_student_pet_context()", source)
        self.assertIn("_student_pet_ensure_profile(student)", source)
        self.assertIn("request.form.get('action')", source)
        self.assertIn("student_id=student.id", source)
        self.assertIn("school_id=school.id", source)
        self.assertNotIn("request.form.get('student_id')", source)
        self.assertNotIn("request.form.get('school_id')", source)

    def test_care_is_optional_daily_idempotent_and_non_punitive(self):
        source = self.source("student_pet")
        self.assertIn("source_type='student_daily_care'", source)
        self.assertIn("source_id=day_key", source)
        self.assertIn(".with_for_update()", source)
        self.assertIn("experience_delta=1", source)
        self.assertIn("locked.experience = max(0, int(locked.experience or 0)) + 1", source)
        self.assertIn("except IntegrityError:", source)
        self.assertNotIn("locked.experience -=", source)

    def test_pet_customization_uses_server_allowlist_and_bounded_name(self):
        source = self.source("student_pet")
        self.assertIn("code not in STUDENT_PET_CHOICES", source)
        self.assertIn("len(name) > 20", source)
        self.assertIn("locked.pet_code = code", source)
        self.assertIn("locked.pet_name = name", source)
        self.assertIn("A.LQP2.look3d", source)

    def test_student_route_is_allowed_by_student_role_gate_and_nav(self):
        gate = self.source("_student_role_gate")
        self.assertIn("'student_pet'", gate)
        nav = self.source("_nav")
        self.assertIn("it('student_pet', '我的 AI 宠物'", nav)

    def test_student_portal_links_to_pet_center_and_pet_page_has_csrf(self):
        self.assertIn("url_for('student_pet')", self.portal_source)
        self.assertIn('name="_csrf_token"', self.template_source)
        self.assertIn('name="action" value="care"', self.template_source)
        self.assertIn('name="action" value="customize"', self.template_source)
        self.assertIn("今天已经打过招呼啦", self.template_source)
        self.assertIn("Pet3D.mount", self.template_source)
        title_block = self.template_source.split("{% block title %}", 1)[1].split("{% endblock %}", 1)[0]
        self.assertNotIn("<script", title_block)
        content_start = self.template_source.index("{% block content %}")
        pet_element = self.template_source.index('id="student-pet-3d"', content_start)
        renderer_script = self.template_source.index("Pet3D.mount", content_start)
        self.assertGreater(renderer_script, pet_element)
        self.assertGreater(self.template_source.index("vendor/three/three.min.js", content_start), pet_element)
        self.assertIn("vendor/three/three.min.js", self.template_source)
        self.assertIn("不会因休息、请假或未完成任务而衰减", self.template_source)


if __name__ == "__main__":
    unittest.main()
