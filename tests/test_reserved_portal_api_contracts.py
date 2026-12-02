import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class LivePortalApiContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}

    def test_school_and_student_routes_are_live_and_not_501_stubs(self):
        for name in ("school_api_overview", "school_api_create_class", "student_api_me",
                     "student_api_assignments", "student_api_submit"):
            self.assertIn(name, self.functions)
            rendered = ast.get_source_segment(self.source, self.functions[name])
            self.assertNotIn("_reserved_portal_api", rendered)
            self.assertNotIn("501", rendered)

    def test_student_api_scopes_data_to_authenticated_student_profile(self):
        for name in ("student_api_me", "student_api_assignments", "student_api_submit"):
            rendered = ast.get_source_segment(self.source, self.functions[name])
            self.assertIn("current_user.role != 'student'", rendered)
            self.assertIn("current_user.is_initial_password", rendered)
            self.assertIn("ZhixuSchoolStudent.query.filter_by(user_id=current_user.id", rendered)
        assignments = ast.get_source_segment(self.source, self.functions["student_api_assignments"])
        self.assertIn("school_id=profile.school_id", assignments)
        self.assertIn("class_id=profile.class_id", assignments)
        self.assertNotIn("answer_key_json", assignments)

    def test_submission_api_rejects_out_of_range_question_indexes(self):
        rendered = ast.get_source_segment(self.source, self.functions["student_api_submit"])
        self.assertIn("int(k) >= question_count", rendered)
        self.assertIn("assignment.due_at", rendered)
        self.assertIn("submission_locked", rendered)

    def test_csrf_bearer_exception_remains_grading_only(self):
        rendered = ast.get_source_segment(self.source, self.functions["_zhixu_csrf_guard"])
        self.assertIn("{'grading_score', 'grading_scores_upload'}", rendered)
        self.assertIn("request.endpoint in bearer_endpoints", rendered)
        self.assertNotIn("if (request.headers.get('Authorization') or '').lower().startswith('bearer '):", rendered)


if __name__ == "__main__":
    unittest.main()
