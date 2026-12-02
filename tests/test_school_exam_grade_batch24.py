import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchoolExamGradeBatch24Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.routes = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.model_tree = ast.parse(cls.models)
        cls.route_tree = ast.parse(cls.routes)
        cls.classes = {n.name: n for n in cls.model_tree.body if isinstance(n, ast.ClassDef)}
        cls.functions = {n.name: n for n in ast.walk(cls.route_tree) if isinstance(n, ast.FunctionDef)}

    def model_source(self, name):
        return ast.get_source_segment(self.models, self.classes[name])

    def route_source(self, name):
        return ast.get_source_segment(self.routes, self.functions[name])

    def test_grade_and_audit_tables_are_school_scoped(self):
        for name, table in (("ZhixuSchoolExamGrade", "zhixu_school_exam_grade"),
                            ("ZhixuSchoolExamGradeAudit", "zhixu_school_exam_grade_audit")):
            source = self.model_source(name)
            self.assertIn("__tablename__ = '" + table + "'", source)
            self.assertIn("school_id", source)
            self.assertIn("db.ForeignKey('zhixu_school.id')", source)
        self.assertIn("uq_school_exam_grade_student", self.model_source("ZhixuSchoolExamGrade"))

    def test_only_assigned_teacher_or_school_admin_can_access(self):
        source = self.route_source("_school_exam_grade_access")
        self.assertIn("row.teacher_id != current_user.id", source)
        self.assertIn("membership.role != 'teacher'", source)
        self.assertIn("abort(403)", source)

    def test_grade_range_and_candidate_class_are_validated(self):
        source = self.route_source("school_exam_grades")
        self.assertIn("score > subject.max_score", source)
        self.assertIn("class_id=subject.class_id", source)
        self.assertIn("status='assigned'", source)

    def test_csv_import_is_bounded_and_all_or_nothing(self):
        source = self.route_source("school_exam_grades")
        self.assertIn("2 * 1024 * 1024 + 1", source)
        self.assertIn("line_no > 1002", source)
        self.assertIn("student_no", source)
        self.assertIn("if not staged", source)
        self.assertIn("CSV 批量导入", source)

    def test_published_scores_are_protected_and_complete_before_publish(self):
        source = self.route_source("school_exam_grades")
        self.assertIn("grade.status == 'published'", source)
        self.assertIn("if missing:", source)
        self.assertIn("grade.status = 'published'", source)
        self.assertIn("if not is_admin:", source)

    def test_every_grade_mutation_creates_before_after_audit(self):
        source = self.route_source("school_exam_grades")
        self.assertIn("_school_grade_audit", source)
        self.assertIn("before_json", self.model_source("ZhixuSchoolExamGradeAudit"))
        self.assertIn("after_json", self.model_source("ZhixuSchoolExamGradeAudit"))

    def test_grade_page_forms_are_csrf_protected(self):
        template = (ROOT / "templates" / "school_exam_grades.html").read_text(encoding="utf-8")
        self.assertGreaterEqual(template.count('name="_csrf_token"'), 3)
        for action in ("save_grade", "import_csv", "publish_grades"):
            self.assertIn(action, template)


if __name__ == "__main__":
    unittest.main()
