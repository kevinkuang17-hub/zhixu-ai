import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class SchoolAttendanceBatch52ContractTests(unittest.TestCase):
    def test_attendance_route_scopes_staff_and_students_to_school_classes(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def school_attendance(school_id):")
        end = source.index("\n\n@app.route('/school/<int:school_id>/pets'", start)
        route = source[start:end]
        self.assertIn("if current_user.role in ('student', 'parent'):", route)
        self.assertIn("_school_access(school_id)", route)
        self.assertIn("classes_query.filter_by(homeroom_teacher_id=current_user.id)", route)
        self.assertIn("ZhixuSchoolStudent.query.filter_by(\n                school_id=school.id, class_id=class_id, status='active'", route)
        self.assertIn("ZhixuSchoolAttendance.query.filter_by(\n                school_id=school.id, class_id=class_id", route)
        self.assertIn("with_for_update().first_or_404()", route)

    def test_attendance_validates_dates_sessions_and_statuses(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def school_attendance(school_id):")
        end = source.index("\n\n@app.route('/school/<int:school_id>/pets'", start)
        route = source[start:end]
        for value in ("morning", "afternoon", "full_day", "present", "absent", "late", "excused"):
            self.assertIn(value, route)
        self.assertIn("31 天内", route)
        self.assertIn("approved_leave_keys", route)
        self.assertIn("只有存在覆盖所选日期和时段的已批准请假申请", route)
        self.assertIn("IntegrityError", route)
        self.assertIn("A.audit('upsert', 'school_attendance'", route)

    def test_leave_rejection_requires_note_and_records_reviewer(self):
        source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        start = source.index("def school_attendance(school_id):")
        end = source.index("\n\n@app.route('/school/<int:school_id>/pets'", start)
        route = source[start:end]
        self.assertIn("decision not in ('approved', 'rejected')", route)
        self.assertIn("decision == 'rejected' and len(review_note) < 2", route)
        self.assertIn("leave.reviewed_by_id = current_user.id", route)
        self.assertIn("leave.reviewed_at = A.get_local_now()", route)
        self.assertIn("leave.review_note = review_note", route)

    def test_school_workspace_and_parent_portal_show_workflow(self):
        school = (ROOT / "templates" / "school_detail.html").read_text(encoding="utf-8")
        page = (ROOT / "templates" / "school_attendance.html").read_text(encoding="utf-8")
        parent = (ROOT / "templates" / "parent_portal.html").read_text(encoding="utf-8")
        self.assertIn("url_for('school_attendance'", school)
        self.assertIn('name="action" value="mark_attendance"', page)
        self.assertIn('name="action" value="review_leave"', page)
        self.assertIn('name="_csrf_token"', page)
        self.assertIn("'excused':'已批准请假'", parent)


if __name__ == "__main__":
    unittest.main()
