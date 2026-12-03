import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class TeacherWorkbenchQueueContractTests(unittest.TestCase):
    def test_dashboard_draft_queries_are_scoped_to_current_teacher(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def zhixu_teacher_workbench():")
        end = source.index("\n\n@app.route('/teacher/lesson-planner'", start)
        route = source[start:end]
        self.assertIn("if current_user.has_perm('teaching.plan'):", route)
        self.assertIn("if current_user.has_perm('teaching.assignments'):", route)
        self.assertIn("TeacherLessonPlan.query.filter_by(\n            owner_id=owner_id, status='draft'", route)
        self.assertIn("TeacherAssignment.query.filter_by(\n            owner_id=owner_id, status='draft'", route)
        self.assertIn("recent_lesson_plans=recent_lesson_plans", route)
        self.assertIn("recent_assignments=recent_assignments", route)

    def test_dashboard_renders_real_draft_queues_with_permission_gates(self):
        template = (ROOT / "templates" / "teacher_workbench.html").read_text(encoding="utf-8")
        self.assertIn("aria-label=\"教师备课与作业草稿\"", template)
        self.assertIn("{% if current_user.has_perm('teaching.plan') %}", template)
        self.assertIn("{% if current_user.has_perm('teaching.assignments') %}", template)
        self.assertIn("{% for plan in recent_lesson_plans %}", template)
        self.assertIn("{% for assignment in recent_assignments %}", template)
        self.assertIn("teacher_lesson_plan_detail", template)
        self.assertIn("teacher_assignment_center", template)

    def test_dashboard_uses_bounded_recent_lists(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        self.assertIn(".order_by(TeacherLessonPlan.updated_at.desc(), TeacherLessonPlan.id.desc()).limit(5)", source)
        self.assertIn(".order_by(TeacherAssignment.updated_at.desc(), TeacherAssignment.id.desc()).limit(5)", source)


if __name__ == "__main__":
    unittest.main()
