import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StudentLearningPlanBatch28Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.model_source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.sys_source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree) if isinstance(n, ast.FunctionDef)}
        cls.model_tree = ast.parse(cls.model_source)
        cls.classes = {n.name: n for n in cls.model_tree.body if isinstance(n, ast.ClassDef)}

    def source(self, name):
        return ast.get_source_segment(self.sys_source, self.functions[name])

    def test_plan_model_is_mysql_tenant_scoped_and_idempotent(self):
        node = self.classes["ZhixuStudentLearningPlanItem"]
        rendered = ast.get_source_segment(self.model_source, node)
        self.assertIn("__tablename__ = 'zhixu_student_learning_plan_item'", rendered)
        self.assertIn("UniqueConstraint('student_id', 'plan_week', 'source_key'", rendered)
        for field in ("school_id", "class_id", "student_id", "status", "due_date"):
            self.assertIn(field, rendered)

    def test_plan_generation_uses_only_student_knowledge_and_own_due_mistakes(self):
        source = self.source("_sync_student_learning_plan")
        self.assertIn("_student_knowledge_analysis(profile", source)
        self.assertIn("ZhixuStudentMistake.student_id == profile.id", source)
        self.assertIn("ZhixuStudentMistake.school_id == profile.school_id", source)
        self.assertIn("ZhixuSchoolAssignment.query.filter_by(", source)
        self.assertIn("candidates[:8]", source)
        self.assertIn("candidates.sort(key=lambda item: (item['priority']", source)
        self.assertIn("except IntegrityError:", source)

    def test_plan_generation_preserves_completed_state_on_repeat(self):
        source = self.source("_sync_student_learning_plan")
        self.assertIn("if row is None:", source)
        self.assertIn("status='todo'", source)
        self.assertNotIn("row.status = 'todo'", source)

    def test_student_route_scopes_task_mutations_to_current_student(self):
        source = self.source("student_learning_plan")
        self.assertIn("current_user.role != 'student'", source)
        self.assertIn("current_user.has_perm('student.portal')", source)
        self.assertIn("user_id=current_user.id", source)
        self.assertIn("id=task_id, school_id=school.id, student_id=profile.id", source)
        self.assertIn("action == 'complete'", source)
        self.assertIn("action == 'reopen'", source)
        self.assertIn("A.audit('update', 'student_learning_plan'", source)

    def test_student_role_gate_allows_new_student_plan_and_existing_learning_pages(self):
        gate = self.source("_student_role_gate")
        for endpoint in ("student_learning_plan", "student_api_learning_plan",
                         "student_mistakes", "student_exam_results",
                         "student_api_learning_report", "student_api_mistakes"):
            self.assertIn("'" + endpoint + "'", gate)

    def test_plan_api_is_student_only(self):
        source = self.source("student_api_learning_plan")
        self.assertIn("current_user.role != 'student'", source)
        self.assertIn("current_user.has_perm('student.portal')", source)
        self.assertIn("_sync_student_learning_plan(profile)", source)


if __name__ == "__main__":
    unittest.main()
