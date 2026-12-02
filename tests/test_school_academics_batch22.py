import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchoolAcademicsBatch22Tests(unittest.TestCase):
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

    def test_school_academic_models_are_mysql_backed_and_tenant_scoped(self):
        expected = {
            "ZhixuSchoolTerm": "zhixu_school_term",
            "ZhixuSchoolSubject": "zhixu_school_subject",
            "ZhixuSchoolCourse": "zhixu_school_course",
            "ZhixuSchoolTimetableSlot": "zhixu_school_timetable_slot",
        }
        for class_name, table_name in expected.items():
            source = ast.get_source_segment(self.model_source, self.classes[class_name])
            self.assertIn("__tablename__ = '" + table_name + "'", source)
            self.assertIn("school_id", source)
            self.assertIn("db.ForeignKey('zhixu_school.id')", source)

    def test_course_offering_unique_per_school_class_term_subject(self):
        source = ast.get_source_segment(self.model_source, self.classes["ZhixuSchoolCourse"])
        self.assertIn("UniqueConstraint('school_id', 'class_id', 'term_id', 'subject_id'", source)

    def test_timetable_prevents_class_and_teacher_double_booking(self):
        source = ast.get_source_segment(self.model_source, self.classes["ZhixuSchoolTimetableSlot"])
        self.assertIn("uq_school_class_timetable_period", source)
        self.assertIn("active_slot_key", source)
        self.assertIn("term_id", source)
        self.assertIn("uq_school_teacher_timetable_period", source)
        route = self.source("school_academics")
        self.assertIn("ZhixuSchoolTimetableSlot.class_id == course.class_id", route)
        self.assertIn("ZhixuSchoolTimetableSlot.teacher_id == course.teacher_id", route)
        self.assertIn("weekday not in range(1, 8)", route)
        self.assertIn("term_id=course.term_id", route)
        self.assertIn("scheduled_count >= course.weekly_periods", route)
        self.assertIn("period_no not in range(1, 13)", route)

    def test_academic_term_date_range_and_overlap_are_validated(self):
        route = self.source("school_academics")
        self.assertIn("start_date > end_date", route)
        self.assertIn("ZhixuSchoolTerm.start_date <= end_date", route)
        self.assertIn("ZhixuSchoolTerm.end_date >= start_date", route)

    def test_course_teacher_class_term_and_subject_must_belong_to_same_school(self):
        route = self.source("school_academics")
        self.assertIn("id=class_id, school_id=school.id, status='active'", route)
        self.assertIn("id=term_id, school_id=school.id, status='active'", route)
        self.assertIn("id=subject_id, school_id=school.id, status='active'", route)
        self.assertIn("ZhixuSchoolMembership.school_id == school.id", route)
        self.assertIn("ZhixuSchoolMembership.status == 'active'", route)

    def test_academics_page_is_school_admin_write_teacher_read(self):
        route = self.source("school_academics")
        self.assertIn("current_user.role in ('student', 'parent')", route)
        self.assertIn("_school_access(school_id)", route)
        self.assertIn("if not is_admin:", route)
        self.assertIn("courses_q = courses_q.filter_by(teacher_id=current_user.id)", route)
        self.assertIn("slots_q = slots_q.filter_by(teacher_id=current_user.id)", route)

    def test_deactivating_course_disables_its_active_timetable_slots(self):
        route = self.source("school_academics")
        self.assertIn("action == 'deactivate_course'", route)
        self.assertIn("course.status = 'inactive'", route)
        self.assertIn("'status': 'inactive'", route)
        self.assertIn("'active_slot_key': None", route)

    def test_page_uses_csrf_protected_school_scoped_forms(self):
        template = (ROOT / "templates" / "school_academics.html").read_text(encoding="utf-8")
        self.assertIn("url_for('school_academics', school_id=school.id)", template)
        self.assertIn('name="_csrf_token"', template)
        for action in ("create_term", "create_subject", "create_course", "create_slot"):
            self.assertIn(action, template)
