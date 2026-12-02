import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchoolExamBatch23Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.models = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.routes = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.model_tree = ast.parse(cls.models)
        cls.route_tree = ast.parse(cls.routes)
        cls.classes = {node.name: node for node in cls.model_tree.body if isinstance(node, ast.ClassDef)}
        cls.functions = {node.name: node for node in ast.walk(cls.route_tree) if isinstance(node, ast.FunctionDef)}

    def model_source(self, name):
        return ast.get_source_segment(self.models, self.classes[name])

    def route_source(self):
        return ast.get_source_segment(self.routes, self.functions["school_exams"])

    def test_mysql_exam_tables_are_tenant_scoped(self):
        expected = {
            "ZhixuSchoolExam": "zhixu_school_exam",
            "ZhixuSchoolExamSubject": "zhixu_school_exam_subject",
            "ZhixuSchoolExamRoom": "zhixu_school_exam_room",
            "ZhixuSchoolExamCandidate": "zhixu_school_exam_candidate",
        }
        for name, table in expected.items():
            source = self.model_source(name)
            self.assertIn("__tablename__ = '" + table + "'", source)
            self.assertIn("school_id", source)
            self.assertIn("db.ForeignKey('zhixu_school.id')", source)

    def test_exam_subject_and_seat_uniqueness(self):
        subject = self.model_source("ZhixuSchoolExamSubject")
        candidate = self.model_source("ZhixuSchoolExamCandidate")
        self.assertIn("uq_school_exam_class_subject", subject)
        self.assertIn("uq_school_exam_candidate", candidate)
        self.assertIn("uq_school_exam_seat", candidate)

    def test_exam_schedule_must_fit_term_and_parent_exam_window(self):
        route = self.route_source()
        self.assertIn("starts_at.date() < term.start_date", route)
        self.assertIn("ends_at.date() > term.end_date", route)
        self.assertIn("starts_at < exam.starts_at", route)
        self.assertIn("ends_at > exam.ends_at", route)
        self.assertIn("duration_minutes", route)
        self.assertIn("schedule_conflict", route)
        self.assertIn("ZhixuSchoolExamSubject.ends_at > starts_at", route)

    def test_subject_teacher_and_student_must_belong_to_same_school(self):
        route = self.route_source()
        self.assertIn("school_id=school.id, status='active'", route)
        self.assertIn("ZhixuSchoolMembership.role.in_(('teacher', 'school_admin'))", route)
        self.assertIn("id=student_id, school_id=school.id, status='active'", route)
        self.assertIn("eligible", route)

    def test_exam_room_capacity_and_seat_conflicts_are_checked(self):
        route = self.route_source()
        self.assertIn("capacity < 1 or capacity > 500", route)
        self.assertIn("seat_number > room.capacity", route)
        self.assertIn("uq_school_exam_seat", self.model_source("ZhixuSchoolExamCandidate"))
        self.assertIn("occupied", route)
        self.assertIn(".with_for_update().first()", route)

    def test_exam_publication_requires_subject_schedule(self):
        route = self.route_source()
        self.assertIn("subject_count < 1", route)
        self.assertIn("exam.status = 'published'", route)

    def test_teacher_can_only_view_assigned_exam_subjects(self):
        route = self.route_source()
        self.assertIn("ZhixuSchoolExamSubject.teacher_id == current_user.id", route)
        self.assertIn("exam_subjects_q = exam_subjects_q.filter_by(teacher_id=current_user.id)", route)
        self.assertIn("if not is_admin:", route)

    def test_students_and_parents_cannot_access_admin_exam_page(self):
        route = self.route_source()
        self.assertIn("current_user.role in ('student', 'parent')", route)

    def test_all_exam_write_forms_are_csrf_protected_and_tenant_scoped(self):
        template = (ROOT / "templates" / "school_exams.html").read_text(encoding="utf-8")
        self.assertIn("url_for('school_exams', school_id=school.id)", template)
        self.assertGreaterEqual(template.count('name="_csrf_token"'), 6)
        for action in ("create_exam", "add_exam_subject", "create_exam_room", "assign_candidate", "publish_exam", "close_exam"):
            self.assertIn(action, template)
