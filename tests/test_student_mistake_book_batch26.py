import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class StudentMistakeBookBatch26Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.routes = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.model_tree = ast.parse(cls.models)
        cls.route_tree = ast.parse(cls.routes)
        cls.classes = {n.name: n for n in cls.model_tree.body if isinstance(n, ast.ClassDef)}
        cls.functions = {n.name: n for n in ast.walk(cls.route_tree) if isinstance(n, ast.FunctionDef)}

    def test_persistent_model_has_tenant_and_unique_question_identity(self):
        source = ast.get_source_segment(self.models, self.classes["ZhixuStudentMistake"])
        self.assertIn("__tablename__ = 'zhixu_student_mistake'", source)
        self.assertIn("school_id", source)
        self.assertIn("class_id", source)
        self.assertIn("student_id", source)
        self.assertIn("uq_student_assignment_question_mistake", source)

    def test_sync_uses_existing_reviewed_objective_mistakes_and_preserves_status(self):
        source = ast.get_source_segment(self.routes, self.functions["_sync_student_mistake_book"])
        self.assertIn("_student_mistake_review(profile", source)
        self.assertIn("question_index=item['question_index'], status='new'", source)
        self.assertIn("last_seen_at", source)
        self.assertNotIn("row.status = 'reviewing'", source)

    def test_student_route_enforces_role_and_own_school_student_scope(self):
        source = ast.get_source_segment(self.routes, self.functions["student_mistakes"])
        self.assertIn("current_user.role != 'student'", source)
        self.assertIn("current_user.has_perm('student.portal')", source)
        self.assertIn("user_id=current_user.id", source)
        self.assertIn("school_id=school.id, student_id=profile.id", source)
        self.assertIn("status='active'", source)

    def test_review_workflow_and_note_limits(self):
        source = ast.get_source_segment(self.routes, self.functions["student_mistakes"])
        for action in ("save_note", "start_review", "review_again", "mark_mastered", "reset_review"):
            self.assertIn(action, source)
        self.assertIn("[:1000]", source)
        self.assertIn("timedelta(days=1)", source)
        self.assertIn("review_count += 1", source)

    def test_page_has_csrf_and_review_controls(self):
        page = (ROOT / "templates" / "student_mistakes.html").read_text(encoding="utf-8")
        self.assertIn('name="_csrf_token"', page)
        self.assertIn("mark_mastered", page)
        self.assertIn("save_note", page)
        self.assertIn("今日待复习", page)


if __name__ == "__main__":
    unittest.main()
