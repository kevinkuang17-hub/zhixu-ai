import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class TeacherInterventionInsightsBatch29Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source_text = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.source_text)
        cls.functions = {n.name: n for n in ast.walk(cls.tree) if isinstance(n, ast.FunctionDef)}

    def source(self, name):
        return ast.get_source_segment(self.source_text, self.functions[name])

    def test_aggregation_is_scoped_to_current_teacher_and_active_tenant_records(self):
        source = self.source("_teacher_intervention_insights")
        self.assertIn("ZhixuSchoolAssignment.teacher_id == current_user.id", source)
        self.assertIn("ZhixuSchool.status == 'active'", source)
        self.assertIn("ZhixuSchoolClass.status == 'active'", source)
        self.assertIn("student.school_id != assignment.school_id", source)
        self.assertIn("student.class_id != assignment.class_id", source)

    def test_student_and_tenant_labels_are_prefetched_without_personal_output(self):
        source = self.source("_teacher_intervention_insights")
        self.assertIn("student_by_id", source)
        self.assertIn("school_names", source)
        self.assertIn("class_names", source)
        self.assertIn("ZhixuSchoolStudent.id.in_(student_ids or {-1})", source)

    def test_small_cohorts_are_suppressed(self):
        source = self.source("_teacher_intervention_insights")
        self.assertIn("cohort_size < 5", source)
        self.assertIn("'cohort_minimum': 5", source)
        self.assertNotIn("'student_name'", source)
        self.assertNotIn("'student_id'", source)

    def test_only_reviewed_scores_contribute_to_average(self):
        source = self.source("_teacher_intervention_insights")
        self.assertIn("submission.status == 'submitted'", source)
        self.assertIn("if submission.score is None:", source)
        self.assertIn("bucket['scores'].append", source)
        self.assertIn("ZhixuSchoolSubmission.status.in_(('submitted', 'reviewed'))", source)

    def test_route_and_api_require_teacher_analytics_permission(self):
        page = self.source("teacher_intervention_insights")
        api = self.source("teacher_api_intervention_insights")
        self.assertIn("current_user.has_perm('teaching.analytics')", page)
        self.assertIn("current_user.has_perm('teaching.analytics')", api)
        self.assertIn("_teacher_intervention_insights(days)", page)
        self.assertIn("_teacher_intervention_insights(days)", api)

    def test_workbench_has_entry_to_intervention_dashboard(self):
        template = (ROOT / "templates/teacher_workbench.html").read_text(encoding="utf-8")
        self.assertIn("teacher_intervention_insights", template)


if __name__ == "__main__":
    unittest.main()
