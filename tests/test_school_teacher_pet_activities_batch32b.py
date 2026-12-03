import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchoolTeacherPetActivitiesBatch32BTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.model_source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.template_source = (ROOT / "templates" / "school_pets.html").read_text(encoding="utf-8")
        cls.school_template = (ROOT / "templates" / "school_detail.html").read_text(encoding="utf-8")
        cls.workflow_source = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        cls.sys_tree = ast.parse(cls.sys_source)
        cls.model_tree = ast.parse(cls.model_source)
        cls.functions = {n.name: n for n in ast.walk(cls.sys_tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        cls.classes = {n.name: n for n in cls.model_tree.body if isinstance(n, ast.ClassDef)}

    def source(self, name):
        return ast.get_source_segment(self.sys_source, self.functions[name])

    def test_teacher_activity_model_is_tenant_scoped_idempotent_and_bounded(self):
        node = self.classes["ZhixuStudentPetActivity"]
        rendered = ast.get_source_segment(self.model_source, node)
        self.assertIn("__tablename__ = 'zhixu_student_pet_activity'", rendered)
        self.assertIn("UniqueConstraint('idempotency_key'", rendered)
        self.assertIn("experience_reward >= 1 AND experience_reward <= 3", rendered)
        self.assertIn("student_count >= 1 AND student_count <= 100", rendered)
        for field in ("school_id", "class_id", "teacher_id", "title", "experience_reward", "idempotency_key"):
            self.assertIn(field, rendered)

    def test_teacher_class_scope_is_homeroom_or_assigned_course_only(self):
        source = self.source("_school_pet_visible_classes")
        self.assertIn("membership.role == 'school_admin'", source)
        self.assertIn("ZhixuSchoolClass.homeroom_teacher_id == current_user.id", source)
        self.assertIn("ZhixuSchoolCourse.teacher_id == current_user.id", source)
        self.assertIn("ZhixuSchoolCourse.status == 'active'", source)
        self.assertIn("school_id=school.id", source)

    def test_route_requires_active_school_membership_and_visible_class(self):
        source = self.source("school_pets")
        self.assertIn("_school_access(school_id, roles=('teacher', 'school_admin'))", source)
        self.assertIn("_school_pet_visible_classes(school, membership)", source)
        self.assertIn("if classroom is None:", source)
        self.assertIn("abort(403)", source)

    def test_activity_form_nonce_is_session_bound_and_database_idempotent(self):
        source = self.source("school_pets")
        self.assertIn("zhixu_student_pet_activity_nonces", source)
        self.assertIn("hmac.compare_digest(nonce, expected_nonce)", source)
        self.assertIn("idempotency_key=idempotency_key", source)
        self.assertIn("existing_activity", source)
        self.assertIn("UniqueConstraint", ast.get_source_segment(self.model_source, self.classes["ZhixuStudentPetActivity"]))

    def test_student_selection_is_restricted_to_active_consented_students_in_class(self):
        source = self.source("school_pets")
        self.assertIn("ZhixuSchoolStudent.school_id == school.id", source)
        self.assertIn("ZhixuSchoolStudent.class_id == classroom.id", source)
        self.assertIn("ZhixuSchoolStudent.status == 'active'", source)
        self.assertIn("guardian_consent_revoked_at.is_(None)", source)
        self.assertIn("if len(students) != len(student_ids):", source)
        self.assertIn("abort(403)", source)

    def test_only_positive_bounded_experience_is_awarded_in_one_transaction(self):
        source = self.source("school_pets")
        self.assertIn("if reward not in (1, 2, 3):", source)
        self.assertIn("pet.experience = max(0, int(pet.experience or 0)) + reward", source)
        self.assertIn("event_type='teacher_encouragement'", source)
        self.assertIn("experience_delta=reward", source)
        self.assertIn("db.session.commit()", source)
        self.assertNotIn("pet.experience -=", source)
        self.assertNotIn("experience_delta=-", source)

    def test_school_workspace_links_to_teacher_pet_activity_dashboard(self):
        self.assertIn("url_for('school_pets', school_id=school.id)", self.school_template)
        self.assertIn("AI 宠物活动", self.school_template)
        self.assertIn('name="_csrf_token"', self.template_source)
        self.assertIn('name="activity_nonce"', self.template_source)
        self.assertIn('name="student_ids"', self.template_source)
        self.assertIn("不扣分、不设排名", self.template_source)

    def test_ci_checks_teacher_pet_template_and_mysql_table(self):
        self.assertIn('Path("templates/school_pets.html")', self.workflow_source)
        self.assertIn('"zhixu_student_pet_activity"', self.workflow_source)


if __name__ == "__main__":
    unittest.main()
