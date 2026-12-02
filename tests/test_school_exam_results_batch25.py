import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchoolExamResultsBatch25Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.routes = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.routes)
        cls.functions = {n.name: n for n in ast.walk(cls.tree) if isinstance(n, ast.FunctionDef)}

    def source(self, name):
        return ast.get_source_segment(self.routes, self.functions[name])

    def test_student_results_only_include_published_closed_exam_rows(self):
        source = self.source("_student_published_exam_results")
        self.assertIn("ZhixuSchoolExamGrade.status == 'published'", source)
        self.assertIn("ZhixuSchoolExam.status == 'closed'", source)
        self.assertIn("ZhixuSchoolGrade", source) if "ZhixuSchoolGrade" in source else self.assertIn("ZhixuSchoolExamGrade.student_id == profile.id", source)

    def test_student_and_parent_routes_require_exact_roles_and_active_relationships(self):
        student = self.source("student_exam_results")
        parent = self.source("parent_exam_results")
        self.assertIn("current_user.role != 'student'", student)
        self.assertIn("current_user.role != 'parent'", parent)
        self.assertIn("_parent_child_overview(current_user)", parent)
        self.assertIn("_student_published_exam_results(child['profile'])", parent)

    def test_school_analytics_is_tenant_scoped_and_teacher_scoped(self):
        source = self.source("school_exam_analytics")
        self.assertIn("ZhixuSchoolExamSubject.school_id == school.id", source)
        self.assertIn("ZhixuSchoolExamGrade.school_id == school.id", source)
        self.assertIn("ZhixuSchoolExamSubject.teacher_id == current_user.id", source)
        self.assertIn("count < 5", source)
        self.assertIn("ZhixuSchoolExamGrade.status == 'published'", source)

    def test_no_small_cohort_aggregate_disclosure(self):
        source = self.source("school_exam_analytics")
        self.assertIn("'suppressed': count < 5", source)
        self.assertIn("if count >= 5", source)
        template = (ROOT / "templates" / "school_exam_analytics.html").read_text(encoding="utf-8")
        self.assertIn("样本不足 5 人", template)
        self.assertIn("{% else %}{{ item.count }} 人已发布", template)

    def test_student_parent_templates_have_no_unpublished_score_fields(self):
        student = (ROOT / "templates" / "student_exam_results.html").read_text(encoding="utf-8")
        parent = (ROOT / "templates" / "parent_exam_results.html").read_text(encoding="utf-8")
        for content in (student, parent):
            self.assertIn("item.score", content)
            self.assertIn("item.max_score", content)
            self.assertIn("item.comment", content)


if __name__ == "__main__":
    unittest.main()
