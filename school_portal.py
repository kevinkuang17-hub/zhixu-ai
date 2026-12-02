"""School tenancy, school operations and isolated student portal for Zhixu AI.

Student identities are separate from Flask-Login teacher/admin identities. Student data is
tenant-scoped, consent-gated and served through minimal student-facing DTOs.
"""
import json
import math
import secrets
import string
from datetime import timedelta

from flask import abort, flash, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required
from sqlalchemy import func
from werkzeug.security import check_password_hash, generate_password_hash

import lq_app as A
from lq_models import (
    db, User, ZhixuClass, ZhixuStudent, TeacherAssignment,
    ZhixuSchool, ZhixuSchoolMembership, ZhixuSchoolClass,
    ZhixuStudentAccount, ZhixuSchoolPublication, ZhixuStudentSubmission,
)

CONSENT_VERSION = 'zhixu-student-privacy-v1'
STUDENT_SESSION_KEY = '_zhixu_student_id'
STUDENT_VERSION_KEY = '_zhixu_student_version'
STUDENT_CSRF_KEY = '_zhixu_student_csrf'
STUDENT_LOGIN_AT = '_zhixu_student_login_at'


def _now():
    return A.get_local_now()


def _audit(action, module, target='', detail=''):
    try:
        A.audit(action, module, target=target, detail=detail, user=current_user)
    except Exception:
        A.log.exception('school portal audit failed')


def _csrf():
    token = session.get(STUDENT_CSRF_KEY)
    if not token:
        token = secrets.token_urlsafe(32)
        session[STUDENT_CSRF_KEY] = token
    return token


def _student():
    sid = session.get(STUDENT_SESSION_KEY)
    version = session.get(STUDENT_VERSION_KEY)
    if not sid or not version:
        return None
    row = db.session.get(ZhixuStudentAccount, sid)
    login_at = session.get(STUDENT_LOGIN_AT, 0)
    if login_at and (_now().timestamp() - float(login_at)) > 4 * 60 * 60:
        session.pop(STUDENT_SESSION_KEY, None)
        session.pop(STUDENT_VERSION_KEY, None)
        session.pop(STUDENT_LOGIN_AT, None)
        return None
    if (not row or row.status != 'active' or not row.guardian_consent_at
            or row.session_version != version):
        session.pop(STUDENT_SESSION_KEY, None)
        session.pop(STUDENT_VERSION_KEY, None)
        return None
    return row


def _school_role(school_id, roles=('owner', 'admin')):
    if getattr(current_user, 'role', '') == 'admin':
        return 'system_admin'
    member = ZhixuSchoolMembership.query.filter_by(
        school_id=school_id, user_id=current_user.id, status='active'
    ).first()
    if not member or member.role not in roles:
        abort(403)
    return member.role


def _teacher_school_memberships():
    return ZhixuSchoolMembership.query.filter_by(
        user_id=current_user.id, status='active'
    ).all()


def _clean_questions(raw):
    try:
        values = json.loads(raw or '[]')
    except (TypeError, ValueError):
        return []
    if not isinstance(values, list):
        return []
    return [q for q in values if isinstance(q, dict)]


def _student_questions(raw):
    hidden = {'answer', 'correct_answer', 'explanation', 'solution', 'rubric', 'grading_criteria'}
    result = []
    for q in _clean_questions(raw):
        item = {k: v for k, v in q.items() if k not in hidden}
        result.append(item)
    return result


def _password():
    alphabet = string.ascii_letters + string.digits + '!@#$%&*'
    return ''.join(secrets.choice(alphabet) for _ in range(14))


def _student_template(name, **kwargs):
    return render_template(name, brand=A.get_setting('lq_brand', '') or '知序 AI',
                           student=_student(), student_csrf=_csrf(), **kwargs)


def register_school_routes(app):
    @app.before_request
    def _student_csrf_guard():
        if request.method in ('GET', 'HEAD', 'OPTIONS', 'TRACE'):
            return None
        # Flask-Login requests use the existing global CSRF guard in lq_sys.py.
        if getattr(current_user, 'is_authenticated', False):
            return None
        if request.endpoint in {'zhixu_student_login'}:
            expected = session.get(STUDENT_CSRF_KEY, '')
            supplied = request.form.get('_student_csrf') or request.headers.get('X-Student-CSRF') or ''
            if not expected or not secrets.compare_digest(str(expected), str(supplied)):
                abort(400, description='CSRF 校验失败，请刷新页面后重试')
            return None
        if session.get(STUDENT_SESSION_KEY):
            expected = session.get(STUDENT_CSRF_KEY, '')
            supplied = request.form.get('_student_csrf') or request.headers.get('X-Student-CSRF') or ''
            if not expected or not secrets.compare_digest(str(expected), str(supplied)):
                abort(400, description='CSRF 校验失败，请刷新页面后重试')
        return None

    @app.route('/school/manage', methods=['GET', 'POST'])
    @login_required
    def zhixu_school_manage():
        if not current_user.has_perm('school.manage') and not ZhixuSchoolMembership.query.filter_by(user_id=current_user.id, status='active', role='owner').first() and not ZhixuSchoolMembership.query.filter_by(user_id=current_user.id, status='active', role='admin').first():
            abort(403)
        message = ''
        issued_credentials = None
        if request.method == 'POST':
            action = (request.form.get('action') or '').strip()
            try:
                if action == 'create_school':
                    if not current_user.has_perm('school.manage'):
                        abort(403)
                    name = (request.form.get('name') or '').strip()[:160]
                    if len(name) < 2:
                        raise ValueError('学校名称至少需要 2 个字符。')
                    code = 'ZX' + secrets.token_hex(4).upper()
                    school = ZhixuSchool(name=name, code=code, created_by_id=current_user.id)
                    db.session.add(school)
                    db.session.flush()
                    db.session.add(ZhixuSchoolMembership(
                        school_id=school.id, user_id=current_user.id, role='owner'
                    ))
                    db.session.commit()
                    _audit('create', 'school', school.name, '创建学校租户 %s' % school.code)
                    flash('学校已创建。请继续添加教师并关联班级。', 'success')
                    return redirect(url_for('zhixu_school_manage', school_id=school.id))
                school_id = int(request.form.get('school_id') or 0)
                _school_role(school_id)
                school = db.session.get(ZhixuSchool, school_id)
                if not school or school.status != 'active':
                    abort(404)
                if action == 'add_teacher':
                    username = (request.form.get('username') or '').strip()
                    teacher = User.query.filter_by(username=username).first()
                    if not teacher or not teacher.is_active:
                        raise ValueError('找不到可用的教师账号。')
                    if ZhixuSchoolMembership.query.filter_by(school_id=school_id, user_id=teacher.id).first():
                        raise ValueError('该账号已加入学校。')
                    db.session.add(ZhixuSchoolMembership(
                        school_id=school_id, user_id=teacher.id, role='teacher'
                    ))
                    db.session.commit()
                    _audit('create', 'school_membership', school.name, '添加教师账号 %s' % teacher.username)
                    flash('教师已加入学校。', 'success')
                elif action == 'link_class':
                    teacher_id = int(request.form.get('teacher_id') or 0)
                    class_id = int(request.form.get('teacher_class_id') or 0)
                    member = ZhixuSchoolMembership.query.filter_by(
                        school_id=school_id, user_id=teacher_id, status='active'
                    ).first()
                    cls = ZhixuClass.query.filter_by(id=class_id, owner_id=teacher_id).first()
                    if not member or member.role not in ('owner', 'admin', 'teacher') or not cls:
                        raise ValueError('教师或教师班级不属于该学校授权范围。')
                    if ZhixuSchoolClass.query.filter_by(teacher_class_id=class_id).first():
                        raise ValueError('该教师班级已关联到学校，不能跨学校重复关联。')
                    db.session.add(ZhixuSchoolClass(
                        school_id=school_id, teacher_class_id=cls.id, teacher_id=teacher_id,
                        grade=cls.grade or '', name=cls.name
                    ))
                    db.session.commit()
                    _audit('create', 'school_class', school.name, '关联教师班级 %s' % cls.name)
                    flash('班级已关联到学校。', 'success')
                elif action == 'create_student':
                    school_class_id = int(request.form.get('school_class_id') or 0)
                    link = ZhixuSchoolClass.query.filter_by(
                        id=school_class_id, school_id=school_id, status='active'
                    ).first()
                    if not link:
                        raise ValueError('请选择本校有效班级。')
                    roster_id = int(request.form.get('roster_student_id') or 0)
                    roster = ZhixuStudent.query.filter_by(
                        id=roster_id, class_id=link.teacher_class_id, owner_id=link.teacher_id
                    ).first()
                    if not roster or (roster.name or '').startswith('（已移除）'):
                        raise ValueError('学生不属于所选班级。')
                    if not request.form.get('guardian_consent'):
                        raise ValueError('必须确认已取得监护人对学生账号和在线学习功能的有效授权。')
                    if ZhixuStudentAccount.query.filter_by(roster_student_id=roster.id).first():
                        raise ValueError('该学生已拥有独立学生账号。')
                    username = (school.code.lower() + '-' + str(roster.id))
                    password = _password()
                    account = ZhixuStudentAccount(
                        username=username, password_hash=generate_password_hash(password),
                        school_id=school.id, school_class_id=link.id, roster_student_id=roster.id,
                        display_name=roster.name, guardian_consent_at=_now(),
                        guardian_consent_version=CONSENT_VERSION, must_change_password=True,
                    )
                    db.session.add(account)
                    db.session.commit()
                    _audit('create', 'student_account', school.name, '创建学生账号 ID %s；监护人授权版本 %s' % (account.id, CONSENT_VERSION))
                    issued_credentials = {'username': username, 'password': password, 'name': roster.name}
                    flash('学生账号已创建。初始密码只显示这一次，请通过学校认可的安全渠道交付。', 'success')
                elif action == 'reset_student_password':
                    account = ZhixuStudentAccount.query.filter_by(
                        id=int(request.form.get('account_id') or 0), school_id=school_id
                    ).first_or_404()
                    password = _password()
                    account.password_hash = generate_password_hash(password)
                    account.must_change_password = True
                    account.session_version += 1
                    account.login_fail_count = 0
                    account.locked_until = None
                    db.session.commit()
                    issued_credentials = {'username': account.username, 'password': password, 'name': account.display_name}
                    _audit('reset', 'student_account', school.name, '重置学生账号 %s 密码并撤销旧会话' % account.username)
                    flash('新初始密码只显示这一次。', 'success')
                elif action == 'revoke_consent':
                    account = ZhixuStudentAccount.query.filter_by(
                        id=int(request.form.get('account_id') or 0), school_id=school_id
                    ).first_or_404()
                    account.guardian_consent_at = None
                    account.guardian_consent_revoked_at = _now()
                    account.status = 'suspended'
                    account.session_version += 1
                    db.session.commit()
                    _audit('revoke', 'student_consent', school.name, '撤销学生账号授权 %s' % account.username)
                    flash('账号已停用并撤销所有现有会话。', 'success')
                else:
                    raise ValueError('不支持的操作。')
            except (ValueError, TypeError) as exc:
                db.session.rollback()
                message = str(exc)
            except Exception:
                db.session.rollback()
                A.log.exception('school management action failed')
                message = '操作失败，请检查输入或稍后重试。'
        memberships = _teacher_school_memberships()
        schools = []
        selected_id = request.args.get('school_id', type=int)
        if selected_id:
            _school_role(selected_id)
            selected = db.session.get(ZhixuSchool, selected_id)
            if not selected:
                abort(404)
        else:
            selected = None
        if getattr(current_user, 'role', '') == 'admin':
            schools = ZhixuSchool.query.order_by(ZhixuSchool.created_at.desc()).all()
        else:
            ids = [m.school_id for m in memberships if m.role in ('owner', 'admin')]
            schools = ZhixuSchool.query.filter(ZhixuSchool.id.in_(ids)).order_by(ZhixuSchool.name).all() if ids else []
        if selected:
            _school_role(selected.id)
            teachers = db.session.query(ZhixuSchoolMembership, User).join(
                User, User.id == ZhixuSchoolMembership.user_id
            ).filter(ZhixuSchoolMembership.school_id == selected.id).all()
            classes = db.session.query(ZhixuSchoolClass, User).join(
                User, User.id == ZhixuSchoolClass.teacher_id
            ).filter(ZhixuSchoolClass.school_id == selected.id).all()
            accounts = ZhixuStudentAccount.query.filter_by(school_id=selected.id).order_by(
                ZhixuStudentAccount.created_at.desc()
            ).all()
            available_teachers = User.query.filter_by(is_active_employee=True, login_disabled=False).order_by(User.username).limit(500).all()
            teacher_ids = [user.id for member, user in teachers if member.status == 'active' and member.role in ('owner', 'admin', 'teacher')]
            available_teacher_classes = ZhixuClass.query.filter(ZhixuClass.owner_id.in_(teacher_ids)).order_by(ZhixuClass.name).all() if teacher_ids else []
            roster_rows = []
            for link, teacher in classes:
                students = ZhixuStudent.query.filter_by(
                    class_id=link.teacher_class_id, owner_id=link.teacher_id
                ).filter(~ZhixuStudent.name.like('（已移除）%')).all()
                roster_rows.extend((link, student) for student in students)
            student_rows = [(link, student) for link, student in roster_rows
                            if not ZhixuStudentAccount.query.filter_by(roster_student_id=student.id).first()]
        else:
            teachers, classes, accounts, available_teachers, available_teacher_classes, student_rows = [], [], [], [], [], []
        return render_template(
            'school_manage.html', brand=A.get_setting('lq_brand', '') or '知序 AI',
            schools=schools, selected=selected, teachers=teachers, classes=classes,
            accounts=accounts, available_teachers=available_teachers, available_teacher_classes=available_teacher_classes, student_rows=student_rows,
            issued_credentials=issued_credentials, error=message,
        )

    @app.route('/teacher/school-delivery', methods=['GET', 'POST'])
    @login_required
    def zhixu_teacher_school_delivery():
        if not current_user.has_perm('teaching.assignments'):
            abort(403)
        memberships = _teacher_school_memberships()
        school_ids = [m.school_id for m in memberships]
        school_classes = ZhixuSchoolClass.query.filter(
            ZhixuSchoolClass.school_id.in_(school_ids),
            ZhixuSchoolClass.teacher_id == current_user.id,
            ZhixuSchoolClass.status == 'active',
        ).all() if school_ids else []
        error = ''
        if request.method == 'POST':
            try:
                assignment = TeacherAssignment.query.filter_by(
                    id=int(request.form.get('assignment_id') or 0), owner_id=current_user.id
                ).first_or_404()
                class_link = ZhixuSchoolClass.query.filter_by(
                    id=int(request.form.get('school_class_id') or 0),
                    teacher_id=current_user.id, status='active'
                ).first_or_404()
                if assignment.class_id != class_link.teacher_class_id:
                    raise ValueError('作业关联的教师班级与学校班级不一致。')
                if assignment.status not in ('draft', 'published'):
                    raise ValueError('只有未归档的作业可以发布；请先确认题目和答案。')
                existing = ZhixuSchoolPublication.query.filter_by(
                    assignment_id=assignment.id, school_class_id=class_link.id
                ).first()
                if existing:
                    raise ValueError('该作业已发布到此班级。')
                due = (request.form.get('due_at') or '').strip()
                due_at = None
                if due:
                    from datetime import datetime
                    due_at = datetime.strptime(due, '%Y-%m-%dT%H:%M')
                    if due_at <= _now():
                        raise ValueError('截止时间必须晚于当前时间。')
                db.session.add(ZhixuSchoolPublication(
                    school_id=class_link.school_id, school_class_id=class_link.id,
                    assignment_id=assignment.id, teacher_id=current_user.id,
                    status='published', due_at=due_at
                ))
                assignment.status = 'published'
                assignment.updated_at = _now()
                db.session.commit()
                _audit('publish', 'school_assignment', assignment.title,
                       '发布到学校班级 %s（%s）' % (class_link.name, class_link.id))
                flash('作业已发布，班级学生可在学生门户查看。', 'success')
                return redirect(url_for('zhixu_teacher_school_delivery'))
            except (ValueError, TypeError) as exc:
                db.session.rollback()
                error = str(exc)
        assignments = TeacherAssignment.query.filter(
            TeacherAssignment.owner_id == current_user.id,
            TeacherAssignment.status.in_(('draft', 'published'))
        ).order_by(TeacherAssignment.created_at.desc()).all()
        published = db.session.query(ZhixuSchoolPublication, TeacherAssignment, ZhixuSchoolClass).join(
            TeacherAssignment, TeacherAssignment.id == ZhixuSchoolPublication.assignment_id
        ).join(ZhixuSchoolClass, ZhixuSchoolClass.id == ZhixuSchoolPublication.school_class_id).filter(
            ZhixuSchoolPublication.teacher_id == current_user.id
        ).order_by(ZhixuSchoolPublication.published_at.desc()).limit(100).all()
        return render_template('teacher_school_delivery.html', assignments=assignments,
                               school_classes=school_classes, published=published, error=error,
                               brand=A.get_setting('lq_brand', '') or '知序 AI')

    @app.route('/teacher/school-delivery/<int:publication_id>/submissions', methods=['GET', 'POST'])
    @login_required
    def zhixu_teacher_school_submissions(publication_id):
        if not current_user.has_perm('teaching.assignments'):
            abort(403)
        publication = ZhixuSchoolPublication.query.filter_by(
            id=publication_id, teacher_id=current_user.id
        ).first_or_404()
        assignment = TeacherAssignment.query.filter_by(
            id=publication.assignment_id, owner_id=current_user.id
        ).first_or_404()
        questions = _clean_questions(assignment.questions_json)
        max_score = sum(max(0, float(q.get('points', 1) or 1)) for q in questions)
        if request.method == 'POST':
            try:
                submission = ZhixuStudentSubmission.query.filter_by(
                    id=int(request.form.get('submission_id') or 0), publication_id=publication.id
                ).first_or_404()
                score = float(request.form.get('score') or 0)
                feedback = (request.form.get('feedback') or '').strip()[:1000]
                if not math.isfinite(score) or score < 0 or score > max_score:
                    raise ValueError('评分必须在 0 到 %.2f 之间。' % max_score)
                submission.score = score
                submission.teacher_feedback = feedback
                submission.graded_by_id = current_user.id
                submission.graded_at = _now()
                submission.status = 'graded'
                db.session.commit()
                _audit('grade', 'student_submission', assignment.title,
                       '提交记录 %s；评分 %.2f/%.2f' % (submission.id, score, max_score))
                flash('评分已保存。', 'success')
                return redirect(url_for('zhixu_teacher_school_submissions', publication_id=publication.id))
            except (ValueError, TypeError) as exc:
                db.session.rollback()
                flash(str(exc), 'danger')
        rows = db.session.query(ZhixuStudentSubmission, ZhixuStudentAccount).join(
            ZhixuStudentAccount, ZhixuStudentAccount.id == ZhixuStudentSubmission.student_account_id
        ).filter(ZhixuStudentSubmission.publication_id == publication.id).order_by(
            ZhixuStudentSubmission.submitted_at.desc()
        ).all()
        views = []
        for submission, student_account in rows:
            try:
                answers = json.loads(submission.answers_json or '{}')
                if not isinstance(answers, dict):
                    answers = {}
            except (TypeError, ValueError):
                answers = {}
            views.append({'submission': submission, 'student': student_account, 'answers': answers})
        return render_template('teacher_school_submissions.html', publication=publication,
                               assignment=assignment, submissions=views, questions=questions,
                               max_score=max_score, brand=A.get_setting('lq_brand', '') or '知序 AI')

    @app.route('/student/login', methods=['GET', 'POST'])
    def zhixu_student_login():
        error = ''
        if request.method == 'POST':
            username = (request.form.get('username') or '').strip().lower()[:80]
            password = request.form.get('password') or ''
            account = ZhixuStudentAccount.query.filter(func.lower(ZhixuStudentAccount.username) == username).first()
            if (not account or account.status != 'active' or not account.guardian_consent_at
                    or (account.locked_until and account.locked_until > _now())
                    or not check_password_hash(account.password_hash, password)):
                if account and account.status == 'active':
                    account.login_fail_count = (account.login_fail_count or 0) + 1
                    if account.login_fail_count >= 8:
                        account.locked_until = _now() + timedelta(minutes=15)
                        account.login_fail_count = 0
                    db.session.commit()
                error = '账号、密码或授权状态不正确。请联系学校管理员。'
            else:
                account.login_fail_count = 0
                account.locked_until = None
                session.clear()
                session.permanent = True
                session[STUDENT_SESSION_KEY] = account.id
                session[STUDENT_VERSION_KEY] = account.session_version
                session[STUDENT_LOGIN_AT] = _now().timestamp()
                session[STUDENT_CSRF_KEY] = secrets.token_urlsafe(32)
                account.last_login_at = _now()
                db.session.commit()
                if account.must_change_password:
                    return redirect(url_for('zhixu_student_change_password'))
                return redirect(url_for('zhixu_student_home'))
        return render_template('student_login.html', brand=A.get_setting('lq_brand', '') or '知序 AI',
                               error=error, student_csrf=_csrf())

    @app.route('/student/logout', methods=['POST'])
    def zhixu_student_logout():
        if _student():
            session.pop(STUDENT_SESSION_KEY, None)
            session.pop(STUDENT_VERSION_KEY, None)
            session.pop(STUDENT_LOGIN_AT, None)
            session.pop(STUDENT_CSRF_KEY, None)
        return redirect(url_for('zhixu_student_login'))

    @app.route('/student/change-password', methods=['GET', 'POST'])
    def zhixu_student_change_password():
        student = _student()
        if not student:
            return redirect(url_for('zhixu_student_login'))
        error = ''
        if request.method == 'POST':
            password = request.form.get('new_password') or ''
            confirm = request.form.get('confirm_password') or ''
            if len(password) < 12 or len(password) > 128:
                error = '新密码长度必须为 12 至 128 个字符。'
            elif password != confirm:
                error = '两次输入的密码不一致。'
            else:
                student.password_hash = generate_password_hash(password)
                student.must_change_password = False
                student.session_version += 1
                session[STUDENT_VERSION_KEY] = student.session_version
                db.session.commit()
                return redirect(url_for('zhixu_student_home'))
        return render_template('student_change_password.html', brand='知序 AI', student=student,
                               error=error, student_csrf=_csrf())

    @app.route('/student')
    def zhixu_student_home():
        student = _student()
        if not student:
            return redirect(url_for('zhixu_student_login'))
        if student.must_change_password:
            return redirect(url_for('zhixu_student_change_password'))
        rows = db.session.query(ZhixuSchoolPublication, TeacherAssignment).join(
            TeacherAssignment, TeacherAssignment.id == ZhixuSchoolPublication.assignment_id
        ).filter(
            ZhixuSchoolPublication.school_class_id == student.school_class_id,
            ZhixuSchoolPublication.school_id == student.school_id,
            ZhixuSchoolPublication.status == 'published'
        ).order_by(ZhixuSchoolPublication.published_at.desc()).all()
        items = []
        for publication, assignment in rows:
            submission = ZhixuStudentSubmission.query.filter_by(
                publication_id=publication.id, student_account_id=student.id
            ).first()
            items.append({'publication': publication, 'assignment': assignment, 'submission': submission})
        return render_template('student_home.html', brand='知序 AI', student=student,
                               assignments=items, student_csrf=_csrf())

    @app.route('/student/assignment/<int:publication_id>', methods=['GET', 'POST'])
    def zhixu_student_assignment(publication_id):
        student = _student()
        if not student:
            return redirect(url_for('zhixu_student_login'))
        if student.must_change_password:
            return redirect(url_for('zhixu_student_change_password'))
        publication = ZhixuSchoolPublication.query.filter_by(
            id=publication_id, school_class_id=student.school_class_id, school_id=student.school_id, status='published'
        ).first_or_404()
        assignment = db.session.get(TeacherAssignment, publication.assignment_id)
        if not assignment:
            abort(404)
        questions = _student_questions(assignment.questions_json)
        existing = ZhixuStudentSubmission.query.filter_by(
            publication_id=publication.id, student_account_id=student.id
        ).first()
        if request.method == 'POST':
            if existing:
                abort(409, description='作业已提交，不能重复修改。')
            if publication.due_at and publication.due_at < _now():
                abort(403, description='作业已超过截止时间。')
            answers = {}
            for i, question in enumerate(questions):
                key = 'answer_%s' % i
                values = request.form.getlist(key)
                value = ', '.join(v.strip() for v in values if v.strip())
                if len(value) > 4000:
                    abort(400, description='单题答案过长。')
                if value:
                    answers[str(i)] = value
            if not answers:
                abort(400, description='请至少完成一道题后提交。')
            row = ZhixuStudentSubmission(
                publication_id=publication.id, student_account_id=student.id,
                answers_json=json.dumps(answers, ensure_ascii=False),
                status='submitted', submitted_at=_now()
            )
            db.session.add(row)
            db.session.commit()
            A.log.info('student assignment submitted: student_account_id=%s publication_id=%s submission_id=%s', student.id, publication.id, row.id)
            return redirect(url_for('zhixu_student_home'))
        return render_template('student_assignment.html', brand='知序 AI', student=student,
                               assignment=assignment, publication=publication,
                               questions=questions, submission=existing, student_csrf=_csrf())

    @app.route('/school/health')
    @login_required
    def zhixu_school_health():
        member_rows = ZhixuSchoolMembership.query.filter_by(user_id=current_user.id, status='active').all()
        if not current_user.has_perm('school.manage') and not any(m.role in ('owner', 'admin') for m in member_rows):
            abort(403)
        school_ids = [m.school_id for m in member_rows if m.role in ('owner', 'admin')]
        if current_user.role == 'admin' or current_user.has_perm('school.manage'):
            school_ids = [s.id for s in ZhixuSchool.query.all()]
        counts = {
            'schools': len(school_ids),
            'members': ZhixuSchoolMembership.query.filter(ZhixuSchoolMembership.school_id.in_(school_ids), ZhixuSchoolMembership.status == 'active').count() if school_ids else 0,
            'classes': ZhixuSchoolClass.query.filter(ZhixuSchoolClass.school_id.in_(school_ids), ZhixuSchoolClass.status == 'active').count() if school_ids else 0,
            'student_accounts': ZhixuStudentAccount.query.filter(ZhixuStudentAccount.school_id.in_(school_ids)).count() if school_ids else 0,
            'published_assignments': ZhixuSchoolPublication.query.filter(ZhixuSchoolPublication.school_id.in_(school_ids), ZhixuSchoolPublication.status == 'published').count() if school_ids else 0,
            'submissions': db.session.query(ZhixuStudentSubmission.id).join(ZhixuSchoolPublication, ZhixuSchoolPublication.id == ZhixuStudentSubmission.publication_id).filter(ZhixuSchoolPublication.school_id.in_(school_ids)).count() if school_ids else 0,
        }
        return jsonify(ok=True, counts=counts, database='mysql', privacy_consent_required=True)
