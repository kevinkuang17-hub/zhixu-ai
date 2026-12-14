import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class SchoolStudentBusinessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sys_source = (ROOT / "lq_sys.py").read_text(encoding="utf-8")
        cls.model_source = (ROOT / "lq_models.py").read_text(encoding="utf-8")
        cls.tree = ast.parse(cls.sys_source)
        cls.functions = {n.name: n for n in ast.walk(cls.tree)
                         if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}
        cls.model_tree = ast.parse(cls.model_source)
        cls.classes = {n.name: n for n in cls.model_tree.body if isinstance(n, ast.ClassDef)}

    def source(self, name):
        return ast.get_source_segment(self.sys_source, self.functions[name])

    def test_school_tenant_models_are_independent_mysql_tables(self):
        expected = {
            "ZhixuParentStudentLink": "zhixu_parent_student_link",
            "ZhixuSchool": "zhixu_school",
            "ZhixuSchoolMembership": "zhixu_school_membership",
            "ZhixuSchoolClass": "zhixu_school_class",
            "ZhixuSchoolStudent": "zhixu_school_student",
            "ZhixuSchoolAssignment": "zhixu_school_assignment",
            "ZhixuSchoolSubmission": "zhixu_school_submission",
            "ZhixuSchoolLeaveRequest": "zhixu_school_leave_request",
        }
        for class_name, table_name in expected.items():
            node = self.classes[class_name]
            rendered = ast.get_source_segment(self.model_source, node)
            self.assertIn("__tablename__ = '" + table_name + "'", rendered)

    def test_student_account_is_separate_role_and_requires_guardian_consent_record(self):
        rendered = self.source("school_detail")
        self.assertIn("role='student'", rendered)
        self.assertIn("permissions='student.portal'", rendered)
        self.assertIn("guardian_consent", rendered)
        self.assertIn("consent_reference", rendered)
        self.assertIn("guardian_consent_verified_by_id=current_user.id", rendered)
        student_model = ast.get_source_segment(self.model_source, self.classes["ZhixuSchoolStudent"])
        self.assertIn("guardian_consent_verified_at", student_model)
        self.assertIn("guardian_consent_reference", student_model)
        self.assertIn("guardian_consent_revoked_at", student_model)

    def test_student_first_login_requires_password_rotation(self):
        self.assertIn("if u.role == 'student':", self.source("_finish_login"))
        self.assertIn("redirect(url_for('student_portal'))", self.source("_finish_login"))
        change = self.source("student_change_password")
        self.assertIn("len(new) < 12", change)
        self.assertIn("current_user.is_initial_password = False", change)
        self.assertIn("generate_password_hash(new)", change)

    def test_school_membership_can_be_reactivated_without_duplicate_row(self):
        detail = self.source("school_detail")
        self.assertIn("action in ('deactivate_member', 'reactivate_member')", detail)
        self.assertIn("status=expected_status", detail)
        self.assertIn("not member.user.is_active", detail)
        self.assertIn("member.status = 'active'", detail)
        self.assertIn("ZhixuSchoolMembership.query.filter_by(school_id=school.id).order_by(", detail)

    def test_student_learning_report_is_scoped_and_never_reads_answer_key(self):
        report = self.source("_student_learning_report")
        self.assertIn("school_id=profile.school_id, class_id=profile.class_id", report)
        self.assertIn("ZhixuSchoolSubmission.student_id == profile.id", report)
        self.assertIn("row.status != 'reviewed'", report)
        self.assertIn("assignment.questions_json", report)
        self.assertNotIn("answer_key_json", report)
        self.assertIn("'average_percentage'", report)

    def test_student_knowledge_analysis_uses_reviewed_objective_items_and_tagged_topics(self):
        analysis = self.source("_student_knowledge_analysis")
        self.assertIn("ZhixuSchoolSubmission.student_id == profile.id", analysis)
        self.assertIn("ZhixuSchoolSubmission.status == 'reviewed'", analysis)
        self.assertIn("_school_objective_grading_suggestion(questions, answer_key, answers)", analysis)
        self.assertIn("question.get('knowledge_points') or question.get('knowledge_point') or question.get('topic')", analysis)
        self.assertIn("bucket['accuracy']", analysis)
        self.assertIn("bucket['needs_review']", analysis)
        self.assertIn("bucket['attempts'] >= 2", analysis)


    def test_student_knowledge_analysis_adds_conservative_mastery_and_trend_rules(self):
        analysis = self.source("_student_knowledge_analysis")
        self.assertIn("bucket['mastery_level'] = '数据积累中'", analysis)
        self.assertIn("bucket['mastery_level'] = '掌握较好'", analysis)
        self.assertIn("bucket['mastery_level'] = '基本掌握'", analysis)
        self.assertIn("bucket['mastery_level'] = '需要巩固'", analysis)
        self.assertIn("if len(history) >= 6", analysis)
        self.assertIn("'action_plan': action_plan", analysis)
        self.assertIn("ZhixuSchoolSubmission.student_id == profile.id", analysis)
        self.assertIn("ZhixuSchoolSubmission.status == 'reviewed'", analysis)

    def test_student_learning_report_includes_knowledge_analysis(self):
        report = self.source("_student_learning_report")
        self.assertIn("'knowledge_analysis': _student_knowledge_analysis(profile)", report)

    def test_school_assignment_publish_preserves_safe_knowledge_tags(self):
        publish = self.source("teacher_assignment_publish")
        self.assertIn("'knowledge_point', 'knowledge_points'", publish)
        self.assertIn("'topic'", publish)

    def test_student_mistake_review_only_uses_reviewed_own_school_class_submissions(self):
        review = self.source("_student_mistake_review")
        self.assertIn("school_id=profile.school_id, class_id=profile.class_id", review)
        self.assertIn("ZhixuSchoolSubmission.student_id == profile.id", review)
        self.assertIn("ZhixuSchoolSubmission.status == 'reviewed'", review)
        self.assertIn("assignment.answer_key_json", review)
        self.assertIn("question.get('type') == '多项选择题'", review)
        self.assertIn("'correct_answer': expected_value", review)

    def test_student_mistakes_api_requires_student_role_and_active_school(self):
        api = self.source("student_api_mistakes")
        self.assertIn("current_user.role != 'student'", api)
        self.assertIn("current_user.is_initial_password", api)
        self.assertIn("profile.school.status != 'active'", api)
        self.assertIn("_student_mistake_review(profile)", api)

    def test_student_learning_report_api_requires_student_role_and_changed_password(self):
        api = self.source("student_api_learning_report")
        self.assertIn("current_user.role != 'student'", api)
        self.assertIn("current_user.is_initial_password", api)
        self.assertIn("profile.school.status != 'active'", api)
        self.assertIn("_student_learning_report(profile)", api)

    def test_school_objective_grading_suggestion_scores_only_supported_choice_questions(self):
        grading = self.source("_school_objective_grading_suggestion")
        self.assertIn("question.get('type') == '多项选择题'", grading)
        self.assertIn("set(expected_value) == set(actual_value)", grading)
        self.assertIn("result['manual_count'] += 1", grading)
        self.assertIn("'auto_score'", grading)
        self.assertIn("'objective_max'", grading)
        self.assertIn("'correct_answer': expected_value", grading)

    def test_school_review_page_keeps_teacher_final_score_manual(self):
        review = self.source("school_assignment_review")
        self.assertIn("_school_objective_grading_suggestion", review)
        self.assertIn("grading_suggestions_by_id=grading_suggestions", review)
        self.assertIn("submission.score = score", review)
        self.assertIn("submission.status = 'reviewed'", review)

    def test_school_class_knowledge_analytics_is_reviewed_tenant_scoped_and_privacy_thresholded(self):
        analysis = self.source("_school_class_knowledge_analytics")
        self.assertIn("ZhixuSchoolSubmission.status == 'reviewed'", analysis)
        self.assertIn("ZhixuSchoolStudent.school_id == school_id", analysis)
        self.assertIn("ZhixuSchoolStudent.class_id == ZhixuSchoolAssignment.class_id", analysis)
        self.assertIn("student_count < max(3, int(minimum_students))", analysis)
        self.assertIn("bucket['students_seen'].add(submission.student_id)", analysis)
        self.assertIn("question.get('knowledge_points') or question.get('knowledge_point') or question.get('topic')", analysis)
        self.assertIn("'needs_review': attempts >= 3 and accuracy < 60", analysis)

    def test_school_class_analytics_exposes_only_aggregated_knowledge_points(self):
        analytics = self.source("_school_class_analytics")
        self.assertIn("'knowledge_points': _school_class_knowledge_analytics(school_id, classes)", analytics)
        self.assertIn("ZhixuSchoolStudent.class_id == ZhixuSchoolAssignment.class_id", analytics)

    def test_school_class_analytics_aggregates_only_visible_school_classes(self):
        analytics = self.source("_school_class_analytics")
        self.assertIn("ZhixuSchoolStudent.school_id == school_id", analytics)
        self.assertIn("ZhixuSchoolAssignment.school_id == school_id", analytics)
        self.assertIn("ZhixuSchoolStudent.status == 'active'", analytics)
        self.assertIn("ZhixuSchoolAssignment.status == 'published'", analytics)
        self.assertIn("completion_percentage", analytics)
        self.assertIn("review_percentage", analytics)

    def test_school_analytics_api_respects_school_membership_and_homeroom_scope(self):
        api = self.source("school_api_analytics")
        self.assertIn("_school_access(school_id)", api)
        self.assertIn("membership.role != 'school_admin'", api)
        self.assertIn("homeroom_teacher_id=current_user.id", api)
        self.assertIn("_school_class_analytics(school.id, classes)", api)
        self.assertIn("current_user.role == 'student'", api)

    def test_school_membership_and_class_access_are_tenant_scoped(self):
        access = self.source("_school_access")
        self.assertIn("school_id=school.id, user_id=current_user.id", access)
        self.assertIn("status='active'", access)
        detail = self.source("school_detail")
        self.assertIn("ZhixuSchoolClass.query.filter_by(school_id=school.id", detail)
        self.assertIn("filter_by(homeroom_teacher_id=current_user.id)", detail)

    def test_publishing_separates_student_questions_from_answer_key(self):
        publish = self.source("teacher_assignment_publish")
        self.assertIn("class_id=classroom.id", publish)
        self.assertIn("('number', 'type', 'stem', 'options', 'points', 'topic', 'knowledge_point', 'knowledge_points')", publish)
        self.assertIn("answer_key_json=json.dumps", publish)
        self.assertNotIn("question.items() if k not in", publish)
        self.assertNotIn("'answer'", publish.split('visible.append', 1)[1].split('points =', 1)[0])
        self.assertNotIn("'explanation'", publish.split('visible.append', 1)[1].split('points =', 1)[0])
        self.assertIn("homeroom_teacher_id=current_user.id", publish)

    def test_published_student_questions_use_strict_allowlist(self):
        publish = self.source("teacher_assignment_publish")
        self.assertIn("('number', 'type', 'stem', 'options', 'points', 'topic', 'knowledge_point', 'knowledge_points')", publish)
        self.assertIn("Allowlist student-facing fields", publish)
        self.assertNotIn("question.items() if k not in", publish)

    def test_student_assignment_reads_and_writes_only_own_class_records(self):
        page = self.source("student_assignment")
        self.assertIn("school_id=profile.school_id", page)
        self.assertIn("class_id=profile.class_id", page)
        self.assertIn("student_id=profile.id", page)
        self.assertIn("existing.status == 'reviewed'", page)
        api = self.source("student_api_submit")
        self.assertIn("school_id=profile.school_id", api)
        self.assertIn("class_id=profile.class_id", api)
        self.assertIn("student_id=profile.id", api)

    def test_student_assignment_api_exposes_only_released_review_results(self):
        api = self.source("student_api_assignments")
        self.assertIn("'score': submitted[x.id].score", api)
        self.assertIn("'feedback': submitted[x.id].feedback", api)
        self.assertIn("submitted[x.id].status == 'reviewed'", api)
        self.assertNotIn("answer_key_json", api)

    def test_teacher_review_reads_and_updates_only_students_in_assignment_tenant_and_class(self):
        review = self.source("school_assignment_review")
        self.assertIn("ZhixuSchoolStudent.school_id == row.school_id", review)
        self.assertIn("ZhixuSchoolStudent.class_id == row.class_id", review)
        self.assertIn("ZhixuSchoolSubmission.id == submission_id", review)

    def test_student_assignment_page_never_loads_teacher_answer_key(self):
        page = self.source("student_assignment")
        self.assertNotIn("answer_key_json", page)
        self.assertIn("total_points = sum", page)

    def test_student_response_does_not_expose_answer_key_or_other_students(self):
        api = self.source("student_api_assignments")
        self.assertNotIn("answer_key_json", api)
        self.assertNotIn("student_name", api)
        page = self.source("student_portal")
        self.assertIn("student_id == profile.id", page)
        self.assertIn("class_id=profile.class_id", page)

    def test_teacher_workbench_grading_queue_is_scoped_to_owned_active_school_assignments(self):
        workbench = self.source("zhixu_teacher_workbench")
        self.assertIn("ZhixuSchoolAssignment.teacher_id == owner_id", workbench)
        self.assertIn("ZhixuSchoolAssignment.status == 'published'", workbench)
        self.assertIn("ZhixuSchool.status == 'active'", workbench)
        self.assertIn("ZhixuSchoolClass.status == 'active'", workbench)
        self.assertIn("ZhixuSchoolSubmission.assignment_id.in_(school_assignment_ids)", workbench)
        self.assertIn("ZhixuSchoolStudent.school_id == ZhixuSchoolAssignment.school_id", workbench)
        self.assertIn("ZhixuSchoolStudent.class_id == ZhixuSchoolAssignment.class_id", workbench)
        self.assertIn("counts.get('submitted', 0)", workbench)
        self.assertIn("counts.get('reviewed', 0)", workbench)
        self.assertIn("school_assignment_queue.append", workbench)
        self.assertIn("school_pending_grading=school_pending_grading", workbench)

    def test_teacher_and_student_workspaces_are_role_separated(self):
        self.assertIn("if current_user.role in ('student', 'parent'):", self.source("zhixu_teacher_workbench"))
        self.assertIn("if current_user.role == 'student':", self.source("school_center"))
        self.assertIn("current_user.role != 'student'", self.source("student_portal"))

    def test_parent_link_model_enforces_one_relationship_per_parent_and_student(self):
        node = self.classes["ZhixuParentStudentLink"]
        rendered = ast.get_source_segment(self.model_source, node)
        self.assertIn("__tablename__ = 'zhixu_parent_student_link'", rendered)
        self.assertIn("UniqueConstraint('parent_user_id', 'student_id'", rendered)
        self.assertIn("invite_token_hash", rendered)
        self.assertIn("approved_by_id", rendered)
        self.assertIn("expires_at", rendered)

    def test_parent_portal_only_uses_active_approved_guardian_links(self):
        overview = self.source("_parent_child_overview")
        self.assertIn("parent_user_id=parent_user.id, status='active'", overview)
        self.assertIn("profile.guardian_consent_revoked_at is not None", overview)
        self.assertIn("link.student_id", overview)
        self.assertIn("_student_learning_report(profile)", overview)
        self.assertNotIn("answer_key_json", overview)
        self.assertIn("reviewed = bool(submission and submission.status == 'reviewed')", overview)
        self.assertIn("'score': submission.score if reviewed else None", overview)
        self.assertIn("'feedback': (submission.feedback or '') if reviewed else ''", overview)
        self.assertNotIn("answers_json", overview)

    def test_parent_invite_is_hashed_scoped_single_use_and_requires_school_approval(self):
        bind = self.source("parent_bind_invite")
        self.assertIn("hashlib.sha256(token.encode('utf-8')).hexdigest()", bind)
        self.assertIn("parent_user_id=current_user.id", bind)
        self.assertIn("status='invited'", bind)
        self.assertIn("link.invite_token_hash = None", bind)
        self.assertIn("link.status = 'pending'", bind)
        self.assertNotIn("link.status = 'active'", bind)
        detail = self.source("school_detail")
        self.assertIn("action == 'approve_parent_link'", detail)
        self.assertIn("link.status = 'active'", detail)
        self.assertIn("link.approved_by_id = current_user.id", detail)

    def test_school_notice_models_use_mysql_tables_and_parent_read_receipts_are_unique(self):
        expected = {
            "ZhixuSchoolNotice": "zhixu_school_notice",
            "ZhixuSchoolNoticeRead": "zhixu_school_notice_read",
        }
        for class_name, table_name in expected.items():
            rendered = ast.get_source_segment(self.model_source, self.classes[class_name])
            self.assertIn("__tablename__ = '" + table_name + "'", rendered)
        receipt = ast.get_source_segment(self.model_source, self.classes["ZhixuSchoolNoticeRead"])
        self.assertIn("UniqueConstraint('notice_id', 'parent_user_id'", receipt)

    def test_parent_notice_feed_is_scoped_to_approved_child_school_and_class(self):
        feed = self.source("_parent_notice_feed")
        self.assertIn("child['school'].id", feed)
        self.assertIn("child['classroom'].id", feed)
        self.assertIn("ZhixuSchoolNotice.status == 'published'", feed)
        self.assertIn("ZhixuSchoolNoticeRead.parent_user_id == parent_user.id", feed)
        self.assertIn("'is_read': notice.id in receipts", feed)
        access = self.source("_parent_can_read_notice")
        self.assertIn("parent_user_id=parent_user.id, school_id=notice.school_id, status='active'", access)
        self.assertIn("profile.guardian_consent_revoked_at is not None", access)
        self.assertIn("profile.class_id != notice.class_id", access)
        self.assertIn("classroom = ZhixuSchoolClass.query.filter_by(", access)

    def test_teacher_assignment_publish_automatically_creates_class_homework_notice(self):
        publish = self.source("teacher_assignment_publish")
        self.assertIn("homework_notice = ZhixuSchoolNotice(", publish)
        self.assertIn("school_id=classroom.school_id, class_id=classroom.id", publish)
        self.assertIn("category='homework', status='published'", publish)
        self.assertIn("db.session.add(homework_notice)", publish)
        self.assertIn("A.audit('publish', 'school_parent_notice'", publish)
        self.assertIn("expires_at=due_at if due_at and due_at > now else now + timedelta(days=30)", publish)
        self.assertLess(publish.index("db.session.add(homework_notice)"), publish.index("db.session.commit()"))

    def test_school_parent_notice_stats_counts_only_active_linked_parent_accounts(self):
        stats = self.source("_school_parent_notice_stats")
        self.assertIn("ZhixuParentStudentLink.status == 'active'", stats)
        self.assertIn("ZhixuSchoolStudent.guardian_consent_revoked_at.is_(None)", stats)
        self.assertIn("User.role == 'parent'", stats)
        self.assertIn("User.login_disabled.is_(False)", stats)
        self.assertIn("notice.class_id is None", stats)
        self.assertIn("read_by_notice.get(notice.id, set())", stats)
        self.assertIn("'read_percentage'", stats)
        detail = self.source("school_detail")
        self.assertIn("_school_parent_notice_stats(school.id, school_notices)", detail)

    def test_school_attendance_model_has_unique_student_date_session_constraint(self):
        node = self.classes["ZhixuSchoolAttendance"]
        rendered = ast.get_source_segment(self.model_source, node)
        self.assertIn("__tablename__ = 'zhixu_school_attendance'", rendered)
        self.assertIn("UniqueConstraint('student_id', 'attendance_date', 'session_name'", rendered)
        self.assertIn("status = db.Column(db.String(16)", rendered)
        self.assertIn("marked_by_id", rendered)

    def test_school_attendance_marking_is_school_and_homeroom_scoped_and_date_limited(self):
        detail = self.source("school_detail")
        self.assertIn("action == 'mark_attendance'", detail)
        self.assertIn("attendance_date < today - timedelta(days=90)", detail)
        self.assertIn("status not in ('present', 'late', 'absent', 'leave')", detail)
        self.assertIn("id=student_id, school_id=school.id, status='active'", detail)
        self.assertIn("classroom.homeroom_teacher_id != current_user.id", detail)
        self.assertIn("ZhixuSchoolAttendance.query.filter_by(", detail)
        self.assertIn("A.audit(action_name, 'school_attendance'", detail)

    def test_manual_attendance_cannot_overwrite_or_conflict_with_approved_parent_leave(self):
        detail = self.source("school_detail")
        self.assertIn("row.status == 'leave' and row.remark.startswith('家长请假申请 #')", detail)
        self.assertIn("approved_leave.session_name == 'full_day'", detail)
        self.assertIn("session_name == 'full_day'", detail)
        self.assertIn("approved_leave.session_name == session_name", detail)

    def test_parent_attendance_summary_uses_only_the_linked_child_profile(self):
        overview = self.source("_parent_child_overview")
        self.assertIn("school_id=link.school_id, student_id=profile.id", overview)
        self.assertIn("ZhixuSchoolAttendance.attendance_date >= attendance_since", overview)
        self.assertIn("'attendance_summary': attendance_summary", overview)
        self.assertIn("'attendance_records': attendance_rows[:10]", overview)
        self.assertNotIn("answers_json", overview)

    def test_parent_leave_request_model_is_mysql_backed_and_keeps_review_audit_fields(self):
        node = self.classes["ZhixuSchoolLeaveRequest"]
        rendered = ast.get_source_segment(self.model_source, node)
        self.assertIn("__tablename__ = 'zhixu_school_leave_request'", rendered)
        for field in ("school_id", "class_id", "student_id", "parent_user_id",
                      "start_date", "end_date", "session_name", "leave_type",
                      "status", "reviewed_by_id", "reviewed_at", "review_note"):
            self.assertIn(field, rendered)

    def test_parent_leave_submission_requires_active_guardian_link_and_bounded_dates(self):
        route = self.source("parent_leave_request_submit")
        self.assertIn("current_user.role != 'parent'", route)
        self.assertIn("status='active'", route)
        self.assertIn("guardian_consent_revoked_at is not None", route)
        self.assertIn("start_date > today + timedelta(days=180)", route)
        self.assertIn("end_date > today + timedelta(days=180)", route)
        self.assertIn("(end_date - start_date).days > 29", route)
        self.assertIn("status.in_(('pending', 'approved'))", route)
        self.assertIn(".with_for_update().first()", route)
        self.assertIn("A.audit('request', 'school_parent_leave'", route)

    def test_parent_leave_history_is_scoped_to_the_linked_child_and_parent(self):
        overview = self.source("_parent_child_overview")
        self.assertIn("school_id=link.school_id, student_id=profile.id", overview)
        self.assertIn("parent_user_id=parent_user.id", overview)
        self.assertIn("'leave_requests': leave_requests", overview)

    def test_parent_can_only_cancel_own_pending_leave_request(self):
        route = self.source("parent_leave_request_cancel")
        self.assertIn("id=request_id, parent_user_id=current_user.id", route)
        self.assertIn("leave_request.status != 'pending'", route)
        self.assertIn(".with_for_update().first_or_404()", route)
        self.assertIn("leave_request.status = 'cancelled'", route)

    def test_teacher_leave_approval_is_class_scoped_and_generates_attendance_without_overwrite(self):
        detail = self.source("school_detail")
        self.assertIn("action == 'review_parent_leave'", detail)
        review = detail[detail.index("if action == 'review_parent_leave':"):detail.index("if action == 'mark_attendance':")]
        self.assertIn("if is_admin:", review)
        self.assertIn("homeroom_teacher_id=current_user.id", review)
        self.assertIn(".with_for_update().first_or_404()", review)
        self.assertIn("leave_request.status != 'pending'", review)
        self.assertIn("if existing:", review)
        conflict_query = review[review.index("existing ="):review.index("if existing:")]
        self.assertNotIn("session_name=", conflict_query)
        self.assertIn("session_name=leave_request.session_name", review)
        self.assertIn("status='leave'", review)
        self.assertIn("leave_request.status = 'approved'", review)
        self.assertIn("leave_request.status = 'rejected'", review)
        self.assertIn("except IntegrityError:", review)
        self.assertIn("A.audit(audit_action, 'school_parent_leave'", review)

    def test_parent_leave_routes_are_allowed_only_inside_parent_role_gate(self):
        gate = self.source("_parent_role_gate")
        self.assertIn("'parent_leave_request_submit'", gate)
        self.assertIn("'parent_leave_request_cancel'", gate)
        self.assertIn("request.endpoint not in allowed", gate)

    def test_parent_notice_read_route_verifies_visibility_and_records_per_parent_receipt(self):
        route = self.source("parent_notice_read")
        self.assertIn("_parent_can_read_notice(current_user, notice)", route)
        self.assertIn("notice_id=notice.id, parent_user_id=current_user.id", route)
        self.assertIn("ZhixuSchoolNoticeRead(", route)
        self.assertIn("A.audit('read', 'school_parent_notice'", route)

    def test_school_notice_publishing_is_admin_or_homeroom_class_scoped(self):
        detail = self.source("school_detail")
        self.assertIn("action == 'create_parent_notice'", detail)
        self.assertIn("query.filter_by(homeroom_teacher_id=current_user.id)", detail)
        self.assertIn("elif not is_admin:", detail)
        self.assertIn("status='published'", detail)
        self.assertIn("A.audit('publish', 'school_parent_notice'", detail)

    def test_parent_role_gate_isolated_and_password_change_revokes_old_session_stamp(self):
        gate = self.source("_parent_role_gate")
        self.assertIn("current_user.role != 'parent'", gate)
        self.assertIn("zhixu_parent_auth_stamp", gate)
        self.assertIn("'parent_portal', 'parent_pets', 'parent_change_password', 'parent_bind_invite'", gate)
        self.assertIn("abort(403)", gate)
        self.assertIn("'app_portal'", gate)
        self.assertIn("'std_js'", gate)
        self.assertIn("'std_css'", gate)
        change = self.source("parent_change_password")
        self.assertIn("session['zhixu_parent_auth_stamp']", change)
        self.assertIn("current_user.password_changed_at = A.get_local_now()", change)

    def test_school_student_deactivation_revokes_parent_relationships(self):
        detail = self.source("school_detail")
        self.assertIn("ZhixuParentStudentLink.query.filter_by(", detail)
        self.assertIn("guardian_link.status = 'revoked'", detail)

    def test_parent_private_pages_disable_shared_caching(self):
        self.assertIn("current_user.role in ('student', 'parent')", self.sys_source)
        self.assertIn("path.startswith('/parent')", self.sys_source)

    def test_student_role_gate_blocks_all_non_student_routes(self):
        source = self.sys_source
        self.assertIn("def _student_role_gate():", source)
        gate = self.source("_student_role_gate")
        self.assertIn("current_user.role != 'student'", gate)
        self.assertIn("zhixu_student_auth_stamp", gate)
        self.assertIn("password_changed_at.isoformat()", gate)
        self.assertIn("abort(403)", gate)
        self.assertIn("'std_js'", gate)
        self.assertIn("'std_css'", gate)

    def test_school_and_student_pages_disable_shared_caching(self):
        self.assertIn("def _private_education_cache_headers(response):", self.sys_source)
        fn = self.source("_private_education_cache_headers")
        self.assertIn("private, no-store", fn)
        self.assertIn("Vary", fn)

    def test_student_password_reset_revokes_old_login_stamp(self):
        detail = self.source("school_detail")
        self.assertIn("student.user.password_changed_at = A.get_local_now()", detail)
        change = self.source("student_change_password")
        self.assertIn("session['zhixu_student_auth_stamp']", change)

    def test_student_role_cannot_open_teacher_pet_management(self):
        source = (ROOT / "routes" / "class_pets_routes.py").read_text(encoding="utf-8")
        start = source.index("def zhixu_class_pets():")
        rendered = source[start:start + 500]
        self.assertIn("if current_user.role == 'student':", rendered)
        self.assertIn("abort(403)", rendered)

    def test_school_assignment_can_be_withdrawn_without_deleting_history(self):
        withdraw = self.source("school_assignment_withdraw")
        self.assertIn("row.status = 'withdrawn'", withdraw)
        self.assertIn("历史提交和评分保留", withdraw)

    def test_assignment_submission_unique_constraint(self):
        node = self.classes["ZhixuSchoolSubmission"]
        rendered = ast.get_source_segment(self.model_source, node)
        self.assertIn("UniqueConstraint('assignment_id', 'student_id'", rendered)


    def test_account_gate_revokes_sessions_after_deactivation_or_global_role_change(self):
        gate = self.source("_idle_gate")
        finish = self.source("_finish_login")
        self.assertIn("not current_user.is_active", gate)
        self.assertIn("session.get('zhixu_account_role')", gate)
        self.assertIn("hmac.compare_digest(str(expected_role), actual_role)", gate)
        self.assertIn("logout_user()", gate)
        self.assertIn("session.clear()", gate)
        self.assertIn("session['zhixu_account_role'] = str(u.role or '')", finish)
        self.assertIn("response.status_code = 401", gate)
        self.assertIn("redirect(url_for('login'))", gate)

    def test_school_access_requires_active_membership_in_requested_tenant(self):
        access = self.source("_school_access")
        self.assertIn("school.status != 'active'", access)
        self.assertIn("school_id=school.id, user_id=current_user.id, status='active'", access)
        self.assertIn("if current_user.role in ('student', 'parent'):", access)
        self.assertIn("membership.role not in ('teacher', 'school_admin')", access)
        self.assertIn("if roles and membership.role not in roles:", access)
        self.assertIn("return school, membership", access)



if __name__ == "__main__":
    unittest.main()

    def test_bulk_attendance_is_class_scoped_bounded_and_all_or_nothing(self):
        detail = self.source("school_detail")
        self.assertIn("action == 'mark_attendance_bulk'", detail)
        bulk = detail[detail.index("if action == 'mark_attendance_bulk':"):
                      detail.index("if action == 'mark_attendance':")]
        self.assertIn("homeroom_teacher_id=current_user.id", bulk)
        self.assertIn(".limit(101).all()", bulk)
        self.assertIn("len(roster) > 100", bulk)
        self.assertIn("approved_leave.session_name == session_name", bulk)
        self.assertIn("row.remark.startswith('家长请假申请 #')", bulk)
        self.assertIn("db.session.rollback()", bulk)
        self.assertIn("db.session.commit()", bulk)
        self.assertIn("A.audit('bulk_upsert', 'school_attendance'", bulk)

    def test_bulk_attendance_ui_posts_csrf_and_one_status_per_roster_student(self):
        template = (ROOT / "templates/school_detail.html").read_text(encoding="utf-8")
        self.assertIn('name="action" value="mark_attendance_bulk"', template)
        self.assertIn('name="attendance_class_id"', template)
        self.assertIn('name="attendance_status_{{ student.id }}"', template)
        self.assertIn('name="_csrf_token"', template)
