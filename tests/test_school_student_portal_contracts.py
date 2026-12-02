import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchoolStudentPortalContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "school_portal.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree) if isinstance(n, ast.FunctionDef)}

    def test_real_school_and_student_routes_are_registered(self):
        routes = set()
        for node in ast.walk(self.tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call) and isinstance(dec.func, ast.Attribute) and dec.func.attr == "route":
                        routes.add(ast.literal_eval(dec.args[0]))
        expected = {
            "/school/manage", "/school/health", "/teacher/school-delivery",
            "/teacher/school-delivery/<int:publication_id>/submissions",
            "/student/login", "/student/logout", "/student/change-password",
            "/student", "/student/assignment/<int:publication_id>",
        }
        self.assertTrue(expected.issubset(routes))

    def test_student_auth_is_separate_consent_gated_and_revocable(self):
        src = self.source
        for token in ("STUDENT_SESSION_KEY", "STUDENT_VERSION_KEY", "STUDENT_LOGIN_AT",
                      "guardian_consent_at", "session_version", "generate_password_hash",
                      "check_password_hash", "timedelta(minutes=15)", "4 * 60 * 60"):
            self.assertIn(token, src)
        self.assertIn("STUDENT_CSRF_KEY", src)
        self.assertIn("abort(400", src)
        self.assertIn("account.guardian_consent_revoked_at = _now()", src)

    def test_school_scope_and_teacher_ownership_are_checked(self):
        manage = ast.get_source_segment(self.source, self.functions["zhixu_school_manage"])
        publish = ast.get_source_segment(self.source, self.functions["zhixu_teacher_school_delivery"])
        submissions = ast.get_source_segment(self.source, self.functions["zhixu_teacher_school_submissions"])
        self.assertIn("_school_role(school_id)", manage)
        self.assertIn("owner_id=teacher_id", manage)
        self.assertIn("owner_id=current_user.id", publish)
        self.assertIn("teacher_id=current_user.id", publish)
        self.assertIn("teacher_id=current_user.id", submissions)

    def test_student_sees_only_class_assignments_and_no_answer_key(self):
        fn = ast.get_source_segment(self.source, self.functions["_student_questions"])
        self.assertIn("'answer'", fn)
        self.assertIn("'explanation'", fn)
        home = ast.get_source_segment(self.source, self.functions["zhixu_student_home"])
        assignment = ast.get_source_segment(self.source, self.functions["zhixu_student_assignment"])
        self.assertIn("school_class_id == student.school_class_id", home)
        self.assertIn("student_account_id=student.id", home)
        self.assertIn("school_class_id=student.school_class_id", assignment)
        self.assertIn("if existing:", assignment)
        self.assertIn("due_at < _now()", assignment)

    def test_submission_and_grading_are_bounded(self):
        fn = ast.get_source_segment(self.source, self.functions["zhixu_teacher_school_submissions"])
        self.assertIn("publication_id=publication.id", fn)
        self.assertIn("math.isfinite(score)", fn)
        self.assertIn("score > max_score", fn)
        self.assertIn("teacher_feedback", fn)

    def test_student_ui_does_not_render_answer_key(self):
        template = (ROOT / "templates" / "student_assignment.html").read_text(encoding="utf-8")
        self.assertNotIn("q.get('answer'", template)
        self.assertNotIn("q.get('explanation'", template)
        self.assertIn("student_csrf", template)


if __name__ == "__main__":
    unittest.main()
