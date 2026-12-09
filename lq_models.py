"""家庭答题（独立系统）· 数据表。

★ 2026-10-26「路由器监控、家庭答题拆成两个独立系统，域名 aikstar.cn」：家庭答题从 CRM 拆出来单独运行（lq.aikstar.cn）。
  Lq* / Pet* / Shop* 等业务表原样沿用 CRM 里的定义（表名、字段一个不改 → 迁移就是整表搬运）；
  User / Setting / AuditLog / AiCallLog / AiTokenUsage 是本系统自己的精简版（账号从 CRM 迁过来，id 保持不变，owner_id 不用改）。
本文件开头这段是手写的；「从 CRM models.py 抽出」那段由拆分工具生成，之后就是本系统自己的代码，直接改。
"""
import json
import os
import zoneinfo
from datetime import datetime, date, timedelta  # noqa: F401

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import event as _sa_event, inspect as _sa_inspect, select as _sa_select
from sqlalchemy.ext.compiler import compiles as _compiles
from sqlalchemy.types import DateTime as _SaDT, Float as _SaFloat, LargeBinary as _SaBin, Text as _SaText

db = SQLAlchemy()


@_compiles(_SaText, 'mysql')
def _mysql_longtext(type_, compiler, **kw):
    return 'LONGTEXT'


@_compiles(_SaBin, 'mysql')
def _mysql_longblob(type_, compiler, **kw):
    return 'LONGBLOB'


@_compiles(_SaDT, 'mysql')
def _mysql_datetime6(type_, compiler, **kw):
    return 'DATETIME(6)'


@_compiles(_SaFloat, 'mysql')
def _mysql_double(type_, compiler, **kw):
    return 'DOUBLE'


_local_now_provider = None


def set_local_now_provider(fn):
    global _local_now_provider
    _local_now_provider = fn


def local_now():
    if _local_now_provider is not None:
        try:
            return _local_now_provider()
        except Exception:                                      # noqa: BLE001
            pass
    try:
        return datetime.now(zoneinfo.ZoneInfo(os.environ.get('APP_TZ', 'Asia/Shanghai'))).replace(tzinfo=None)
    except Exception:                                          # noqa: BLE001
        return datetime.now()


# ═══════ 用户协议 / 隐私政策同意记录 ═══════
class UserConsent(db.Model):
    """记录用户在登录时对指定版本协议与隐私政策的明确同意。"""
    __tablename__ = 'user_consent'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, index=True, nullable=False)
    username = db.Column(db.String(50), index=True, nullable=False)
    terms_version = db.Column(db.String(30), nullable=False)
    privacy_version = db.Column(db.String(30), nullable=False)
    accepted_at = db.Column(db.DateTime, default=local_now, nullable=False, index=True)
    ip = db.Column(db.String(50), default='')
    user_agent = db.Column(db.String(300), default='')


# ═══════ 本系统自己的账号 / 设置 / 日志 ═══════
LQ_PERMS = [
    ('lockquiz.view', '家庭答题 · 查看'), ('lockquiz.edit', '家庭答题 · 设置 / 设备'), ('lockquiz.reward', '家庭答题 · 奖励设置'),
    ('lockquiz.redeem', '家庭答题 · 兑换'), ('lockquiz.face_review', '家庭答题 · 人脸复核'), ('lockquiz.global_cfg', '家庭答题 · 全局设置'),
    ('lockquiz.all_family', '家庭答题 · 查看全部家庭'), ('lqfam.view', '家庭打卡 · 查看'), ('lqfam.report', '家庭打卡 · 报表'),
    ('lqfam.pet', '家庭打卡 · 宠物设置'), ('lqfam.shop', '家庭打卡 · 商城'), ('netmon.view', '远程开机 · 选路由器'), ('grading.use', 'AI 智能阅卷 · 使用'), ('grading.review', 'AI 智能阅卷 · 复核'), ('grading.export', 'AI 智能阅卷 · 导出'), ('teaching.plan', 'AI 智能备课 · 生成教案'), ('teaching.questions', 'AI 智能出题 · 生成试题'), ('teaching.analytics', '教学数据 · 学情分析'), ('teaching.assignments', '教师作业 · 创建与管理'), ('teaching.question_bank', '教师题库 · 管理题目'), ('school.manage', '学校管理 · 租户与成员管理'), ('student.portal', '学生端 · 学习门户'), ('parent.portal', '家长中心 · 授权子女信息查看'),
]


class User(db.Model, UserMixin):
    """本系统账号。从 CRM 迁过来的保持原 id（业务表里的 owner_id 不用改）；crm_uid = CRM 里的账号 id（CRM 一键进入时按它对上）。"""
    __tablename__ = 'user'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    display_name = db.Column(db.String(80), default='')
    password_hash = db.Column(db.String(255), nullable=False, default='')
    role = db.Column(db.String(20), default='user')            # admin / user
    permissions = db.Column(db.Text, default='')                # 逗号分隔的权限 code（见 LQ_PERMS）
    login_totp_secret = db.Column(db.String(64))                # 登录二次验证（和 CRM 同一套 TOTP）
    is_active_employee = db.Column(db.Boolean, default=True)    # False = 停用（沿用 CRM 字段名，业务代码里有用到）
    login_disabled = db.Column(db.Boolean, default=False)
    login_fail_count = db.Column(db.Integer, default=0)
    locked_until = db.Column(db.DateTime)
    phone = db.Column(db.String(30))
    email = db.Column(db.String(120))
    crm_uid = db.Column(db.Integer, index=True)
    is_initial_password = db.Column(db.Boolean, default=False)   # 沿用 CRM 字段（迁移 / 回归用例里有）
    employee_id = db.Column(db.String(30))
    created_at = db.Column(db.DateTime, default=local_now)
    last_login = db.Column(db.DateTime)
    password_changed_at = db.Column(db.DateTime, default=local_now)
    sync_revision = db.Column(db.Integer, nullable=False, default=1, server_default='1')
    security_revision = db.Column(db.Integer, nullable=False, default=1, server_default='1')

    @property
    def is_active(self):
        return bool(self.is_active_employee) and not self.login_disabled

    def perm_set(self):
        return {p.strip() for p in (self.permissions or '').split(',') if p.strip()}

    def has_perm(self, code):
        if self.role == 'admin':
            return True
        ps = self.perm_set()
        if code in ps:
            return True
        mod = code.split('.')[0]
        if (mod + '.*') in ps:
            return True
        # 家庭打卡（宠物 / 商城 / 报表）：还没按新权限配过的家长跟着家庭答题的权限走 ——
        #   能看家庭答题 = 能看三个页面和报表；能设奖励 / 远程管理 = 能管宠物；能处理兑换 / 设奖励 = 能管商城。勾过任何 lqfam.* 就只认勾的。
        if mod == 'lqfam' and not any(c.startswith('lqfam.') for c in ps):
            need = {'lqfam.view': ('lockquiz.view',), 'lqfam.report': ('lockquiz.view',), 'lqfam.pet': ('lockquiz.reward', 'lockquiz.edit'),
                    'lqfam.shop': ('lockquiz.redeem', 'lockquiz.reward')}.get(code, ())
            return any(x in ps for x in need)
        return False

    @property
    def label(self):
        return self.display_name or self.username


class Setting(db.Model):
    __tablename__ = 'setting'
    id = db.Column(db.Integer, primary_key=True)
    key = db.Column(db.String(120), unique=True, nullable=False)
    value = db.Column(db.Text)


class AuditLog(db.Model):
    __tablename__ = 'audit_log'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, index=True)
    username = db.Column(db.String(50))
    action = db.Column(db.String(20))
    module = db.Column(db.String(30))
    target = db.Column(db.String(200))
    detail = db.Column(db.Text)
    ip = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class ZhixuEngineeringTask(db.Model):
    """Auditable engineering task; operational state is stored in MySQL."""
    __tablename__ = 'zhixu_engineering_task'
    id = db.Column(db.BigInteger, primary_key=True)
    task_key = db.Column(db.String(40), unique=True, nullable=False)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False, default='')
    module_id = db.Column(db.String(64), nullable=False, default='platform')
    priority = db.Column(db.String(8), nullable=False, default='P2')
    status = db.Column(db.String(24), nullable=False, default='proposed', index=True)
    owner_user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True, index=True)
    due_at = db.Column(db.DateTime)
    acceptance_criteria = db.Column(db.Text, nullable=False, default='')
    evidence_url = db.Column(db.String(512))
    blocked_reason = db.Column(db.String(1000), nullable=False, default='')
    github_repo = db.Column(db.String(120))
    github_pr_number = db.Column(db.Integer)
    github_ci_url = db.Column(db.String(512))
    github_ci_status = db.Column(db.String(24), nullable=False, default='unknown')
    github_pr_state = db.Column(db.String(24), nullable=False, default='unknown')
    github_head_sha = db.Column(db.String(64))
    github_pr_updated_at = db.Column(db.DateTime)
    github_synced_at = db.Column(db.DateTime)
    github_sync_failures = db.Column(db.Integer, nullable=False, default=0)
    github_sync_next_retry_at = db.Column(db.DateTime)
    created_by = db.Column(db.Integer, nullable=False)
    updated_by = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    __table_args__ = (
        db.Index('ix_zhixu_eng_task_status_priority', 'status', 'priority'),
        db.Index('ix_zhixu_eng_task_module_status', 'module_id', 'status'),
        db.Index('ix_zhixu_eng_task_owner_status', 'owner_user_id', 'status'),
        db.Index('ix_zhixu_eng_task_due_at', 'due_at'),
    )


class ZhixuEngineeringRisk(db.Model):
    """Engineering risk register; risk score is derived server-side."""
    __tablename__ = 'zhixu_engineering_risk'
    id = db.Column(db.BigInteger, primary_key=True)
    risk_key = db.Column(db.String(40), unique=True, nullable=False)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=False, default='')
    probability = db.Column(db.SmallInteger, nullable=False)
    impact = db.Column(db.SmallInteger, nullable=False)
    mitigation = db.Column(db.Text, nullable=False, default='')
    trigger_condition = db.Column(db.Text, nullable=False, default='')
    owner_user_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True, index=True)
    status = db.Column(db.String(24), nullable=False, default='open', index=True)
    linked_task_key = db.Column(db.String(40), db.ForeignKey('zhixu_engineering_task.task_key', ondelete='SET NULL'), nullable=True)
    resolution = db.Column(db.Text, nullable=True, default='')
    resolved_at = db.Column(db.DateTime)
    resolved_by = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='SET NULL'), nullable=True)
    created_by = db.Column(db.Integer, nullable=False)
    updated_by = db.Column(db.Integer, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    __table_args__ = (
        db.CheckConstraint('probability >= 1 AND probability <= 5', name='ck_zhixu_eng_risk_probability'),
        db.CheckConstraint('impact >= 1 AND impact <= 5', name='ck_zhixu_eng_risk_impact'),
        db.Index('ix_zhixu_eng_risk_status_score', 'status', 'probability', 'impact'),
    )

    @property
    def risk_score(self):
        return int(self.probability or 0) * int(self.impact or 0)


class ZhixuJobLease(db.Model):
    """MySQL-backed distributed lease for cross-process and cross-host jobs."""
    __tablename__ = 'zhixu_job_lease'
    lease_key = db.Column(db.String(100), primary_key=True)
    owner_token = db.Column(db.String(64), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, nullable=False)


class ZhixuWebsiteCaptureTarget(db.Model):
    """Admin-approved public HTTPS origin and its explicit path allowlist."""
    __tablename__ = 'zhixu_website_capture_target'
    id = db.Column(db.BigInteger, primary_key=True)
    origin = db.Column(db.String(255), nullable=False, unique=True)
    path_prefixes_json = db.Column(db.Text, nullable=False)
    authorization_note = db.Column(db.String(500), nullable=False)
    authorization_expires_at = db.Column(db.DateTime)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    monitor_enabled = db.Column(db.Boolean, nullable=False, default=False, index=True)
    monitor_interval_hours = db.Column(db.SmallInteger, nullable=False, default=24)
    monitor_next_at = db.Column(db.DateTime)
    monitor_last_at = db.Column(db.DateTime)
    monitor_last_job_id = db.Column(db.BigInteger)
    monitor_last_change_detected = db.Column(db.Boolean, nullable=False, default=False)
    monitor_last_change_summary = db.Column(db.String(500), nullable=False, default='')
    is_deleted = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='RESTRICT'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    created_by = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuWebsiteCaptureJob(db.Model):
    """MySQL-backed authorized capture queue; browser execution is performed by a separate worker."""
    __tablename__ = 'zhixu_website_capture_job'
    __table_args__ = (
        db.CheckConstraint('max_pages >= 1 AND max_pages <= 100', name='ck_zhixu_wsi_job_pages'),
        db.CheckConstraint('max_depth >= 0 AND max_depth <= 5', name='ck_zhixu_wsi_job_depth'),
        db.CheckConstraint(
            "status IN ('queued','running','succeeded','failed','cancelled')",
            name='ck_zhixu_wsi_job_status'
        ),
        db.Index('ix_zhixu_wsi_job_status_created', 'status', 'created_at'),
        db.Index('ix_zhixu_wsi_job_target_created', 'target_id', 'created_at'),
        db.Index('ix_zhixu_wsi_job_queue_ready', 'status', 'next_attempt_at', 'created_at'),
        db.Index('ix_zhixu_wsi_job_parent', 'parent_job_id', 'created_at'),
    )
    id = db.Column(db.BigInteger, primary_key=True)
    job_key = db.Column(db.String(40), nullable=False, unique=True)
    target_id = db.Column(db.BigInteger, db.ForeignKey(
        'zhixu_website_capture_target.id', ondelete='RESTRICT'), nullable=False, index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='RESTRICT'), nullable=False)
    start_url = db.Column(db.Text, nullable=False)
    path_prefixes_json = db.Column(db.Text, nullable=False)
    max_pages = db.Column(db.SmallInteger, nullable=False, default=30)
    max_depth = db.Column(db.SmallInteger, nullable=False, default=2)
    probe_interactions = db.Column(db.Boolean, nullable=False, default=False)
    screenshots_enabled = db.Column(db.Boolean, nullable=False, default=False)
    demo_data_confirmed = db.Column(db.Boolean, nullable=False, default=False)
    capture_modules_json = db.Column(db.Text, nullable=False, default='["auto"]')
    trigger_type = db.Column(db.String(20), nullable=False, default='manual', index=True)
    parent_job_id = db.Column(
        db.BigInteger, db.ForeignKey('zhixu_website_capture_job.id', ondelete='SET NULL'),
        nullable=True
    )
    parent_job = db.relationship(
        'ZhixuWebsiteCaptureJob', remote_side='ZhixuWebsiteCaptureJob.id',
        foreign_keys=[parent_job_id], backref=db.backref('child_jobs', lazy='dynamic')
    )
    status = db.Column(db.String(24), nullable=False, default='queued', index=True)
    progress_total = db.Column(db.SmallInteger, nullable=False, default=0)
    progress_completed = db.Column(db.SmallInteger, nullable=False, default=0)
    current_url = db.Column(db.Text)
    attempt_count = db.Column(db.SmallInteger, nullable=False, default=0)
    worker_id = db.Column(db.String(80))
    lease_expires_at = db.Column(db.DateTime)
    next_attempt_at = db.Column(db.DateTime)
    manifest_key = db.Column(db.String(512))
    error_code = db.Column(db.String(64))
    error_summary = db.Column(db.String(1000), nullable=False, default='')
    cancel_requested_at = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)
    finished_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now, index=True)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    target = db.relationship('ZhixuWebsiteCaptureTarget', foreign_keys=[target_id])
    created_by = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuWebsiteCapturePage(db.Model):
    """A redacted page inventory record; never stores credentials or copied third-party source."""
    __tablename__ = 'zhixu_website_capture_page'
    __table_args__ = (
        db.UniqueConstraint('job_id', 'source_url_hash', name='uq_zhixu_wsi_page_url'),
        db.Index('ix_zhixu_wsi_page_job_status', 'job_id', 'access_status'),
    )
    id = db.Column(db.BigInteger, primary_key=True)
    job_id = db.Column(db.BigInteger, db.ForeignKey(
        'zhixu_website_capture_job.id', ondelete='CASCADE'), nullable=False, index=True)
    source_url = db.Column(db.Text, nullable=False)
    source_url_hash = db.Column(db.String(64), nullable=False)
    page_title = db.Column(db.String(255), nullable=False, default='')
    access_status = db.Column(db.String(32), nullable=False, default='pending')
    fingerprint = db.Column(db.String(64))
    metadata_json = db.Column(db.Text, nullable=False, default='{}')
    screenshot_key = db.Column(db.String(512))
    captured_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    job = db.relationship('ZhixuWebsiteCaptureJob', foreign_keys=[job_id])


class ZhixuWebsiteCaptureMapping(db.Model):
    """Administrator-confirmed one-to-one page mapping between two completed capture jobs."""
    __tablename__ = 'zhixu_website_capture_mapping'
    __table_args__ = (
        db.CheckConstraint('source_job_id <> target_job_id', name='ck_zhixu_wsi_mapping_distinct_jobs'),
        db.UniqueConstraint(
            'source_job_id', 'target_job_id', 'source_page_id',
            name='uq_zhixu_wsi_mapping_source_page'
        ),
        db.UniqueConstraint(
            'source_job_id', 'target_job_id', 'target_page_id',
            name='uq_zhixu_wsi_mapping_target_page'
        ),
        db.Index('ix_zhixu_wsi_mapping_jobs', 'source_job_id', 'target_job_id'),
    )
    id = db.Column(db.BigInteger, primary_key=True)
    source_job_id = db.Column(
        db.BigInteger, db.ForeignKey('zhixu_website_capture_job.id', ondelete='CASCADE'),
        nullable=False
    )
    target_job_id = db.Column(
        db.BigInteger, db.ForeignKey('zhixu_website_capture_job.id', ondelete='CASCADE'),
        nullable=False
    )
    source_page_id = db.Column(
        db.BigInteger, db.ForeignKey('zhixu_website_capture_page.id', ondelete='CASCADE'),
        nullable=False
    )
    target_page_id = db.Column(
        db.BigInteger, db.ForeignKey('zhixu_website_capture_page.id', ondelete='CASCADE'),
        nullable=False
    )
    note = db.Column(db.String(500), nullable=False, default='')
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='RESTRICT'), nullable=False)
    updated_by_id = db.Column(db.Integer, db.ForeignKey('user.id', ondelete='RESTRICT'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    source_job = db.relationship('ZhixuWebsiteCaptureJob', foreign_keys=[source_job_id])
    target_job = db.relationship('ZhixuWebsiteCaptureJob', foreign_keys=[target_job_id])
    source_page = db.relationship('ZhixuWebsiteCapturePage', foreign_keys=[source_page_id])
    target_page = db.relationship('ZhixuWebsiteCapturePage', foreign_keys=[target_page_id])
    created_by = db.relationship('User', foreign_keys=[created_by_id])
    updated_by = db.relationship('User', foreign_keys=[updated_by_id])


class LoginTicket(db.Model):
    """CRM 一键进入的一次性票据（5 分钟、用一次就作废）。"""
    __tablename__ = 'lq_login_ticket'
    id = db.Column(db.Integer, primary_key=True)
    token_hash = db.Column(db.String(64), unique=True, index=True)
    user_id = db.Column(db.Integer)
    next_url = db.Column(db.String(300), default='')
    expires_at = db.Column(db.DateTime)
    used_at = db.Column(db.DateTime)


class TrustDevice(db.Model):
    """登录「信任此设备」（N 天内这台浏览器免动态码；浏览器只放随机令牌，库里存哈希）。"""
    __tablename__ = 'lq_trust_device'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, index=True)
    token_hash = db.Column(db.String(64), index=True)
    ua = db.Column(db.String(200), default='')
    created_at = db.Column(db.DateTime, default=local_now)
    expires_at = db.Column(db.DateTime)


class LoginFailLog(db.Model):
    __tablename__ = 'lq_login_fail'
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), index=True)
    ip = db.Column(db.String(50), index=True)
    at = db.Column(db.DateTime, default=local_now, index=True)


class LqNotice(db.Model):
    """家长提醒（原来进 CRM 提醒中心；独立后本系统自己存一份，同时经签名接口推给 CRM 提醒中心 / 小程序）。"""
    __tablename__ = 'lq_notice'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    title = db.Column(db.String(200))
    detail = db.Column(db.Text)
    target_type = db.Column(db.String(30), index=True)
    target_id = db.Column(db.Integer, index=True)
    status = db.Column(db.String(10), default='待办', index=True)   # 待办 / 已完成
    source = db.Column(db.String(30), default='lockquiz', index=True)
    category = db.Column(db.String(30), default='家庭答题')
    priority = db.Column(db.String(10), default='中')
    due_date = db.Column(db.Date)
    done_by_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=local_now, index=True)
    done_at = db.Column(db.DateTime)


# ═══════ 从 CRM models.py 抽出的家庭答题 / 家庭打卡业务表（表名、字段原样）═══════


class AiCallLog(db.Model):
    """AI 调用审计日志。每次经 _ai_call 调用大模型都记录一条，供「AI智能体 → 日志审计」查看。
    从统一入口记录，所以系统里所有 AI 调用(助手/询盘解析/网页提取/自动翻译等)都会自动入库。"""
    __tablename__ = 'ai_call_log'

    id             = db.Column(db.Integer, primary_key=True)
    user_id        = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)   # 可空: 定时任务等无用户
    source         = db.Column(db.String(40), index=True)   # 来源: assistant / inquiry_parse / translate ...
    user_input     = db.Column(db.Text)      # 用户原始输入(发送内容)
    prompt_sent    = db.Column(db.Text)      # 实际发给 AI 的内容(system + messages 摘要)
    ai_reply       = db.Column(db.Text)      # AI 回复内容
    error          = db.Column(db.Text)      # 异常信息(失败时)
    duration_ms    = db.Column(db.Integer)   # 耗时(毫秒)
    feedback       = db.Column(db.String(8), default='')     # ''/up(赞同)/down(不赞同)
    feedback_reason= db.Column(db.Text)      # 不赞同的原因
    # ★ 2026-09-25 现场："模型用了多少 token、哪个人、查了什么、哪个模块，按模型价格列出费用"
    provider       = db.Column(db.String(40))    # 服务商
    model          = db.Column(db.String(80), index=True)
    prompt_tokens  = db.Column(db.Integer)       # 输入 token
    completion_tokens = db.Column(db.Integer)    # 输出 token
    cost_usd       = db.Column(db.Float)         # 按当时价目表算出的费用（美元），价目表改了不回改历史
    tokens_estimated = db.Column(db.Boolean, default=False)   # 服务商没返回用量时按字数估算
    created_at     = db.Column(db.DateTime, default=local_now, index=True)

    user = db.relationship('User', foreign_keys=[user_id])


class AiTokenUsage(db.Model):
    """AI token 用量流水（2026-09-11 现场："装柜AI、AI智能体、数字员工的剩余 token
    也对接到对应模块上，跟客户资料查询一样展示总额度与剩余"）。

    ★ 先记账才谈得上展示：查下来这套系统**从来没记过 token** ——
      `_ai_call` 拿到接口返回的 usage 之后只在报错时读一次，成功路径直接丢掉。
      所以第一步是把每次调用的用量落下来，按**模块**归集（source）。
    ★ 只记聚合量，不记提示词与产出内容：那些可能含客户信息与报价，
      为了一个用量看板把它们长期留在库里不划算。
    """
    __tablename__ = 'ai_token_usage'
    id = db.Column(db.Integer, primary_key=True)
    source = db.Column(db.String(40), index=True)   # packing / agent / ds / ...
    model = db.Column(db.String(60))
    prompt_tokens = db.Column(db.Integer, default=0)
    completion_tokens = db.Column(db.Integer, default=0)
    total_tokens = db.Column(db.Integer, default=0)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    cost_usd = db.Column(db.Float)                 # 2026-09-25：按模型价目表折算
    created_at = db.Column(db.DateTime, default=local_now, index=True)


# ═══════════════ 货代产品中心：运价（2026-09-12）═══════════════
# 现场按截图要求做「产品中心」：出口整箱/拼箱/空运/铁路/FBA/集港…
# ★ 现场明确"分开"：五条业务线**各用各的运价表**。
#   理由在计价单位上：整箱按箱型、拼箱按立方与重量取大、空运按计费重
#   （体积重 vs 实重取大）、铁路按箱+段、FBA 按件+尾程 —— 共用一张表，
#   每条线都要塞一堆用不上的字段，而且改一条线的字段会牵动其余四条。
# ★ 共性抽到 FfRateBase 里（起止港、承运人、有效期、币种、状态、成本/销售）：
#   「运价查询」要跨线搜，没有共性就得查五处再手工合并。
#   分表 + 共性基类 = 查询统一、计价各管各的。


class LqDevice(db.Model):
    """一台装了锁屏答题的电脑。配置以网页这边为准（config_version 递增），电脑每 30 秒同步一次。"""
    __tablename__ = 'lq_device'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    name = db.Column(db.String(60))                     # 家长起的名字，如「书房电脑」
    hostname = db.Column(db.String(80))
    key_hash = db.Column(db.String(64), index=True)     # 设备密钥只存哈希（明文只在配对那一刻下发一次）
    prev_key_hash = db.Column(db.String(64))            # 2026-10-15：重新配对后旧密钥先留着，电脑第一次用上新密钥才作废（新密钥没存进电脑也不掉线）
    pair_code = db.Column(db.String(12), index=True)    # 配对码：生成后 30 分钟内有效，用过即清
    pair_expires = db.Column(db.DateTime)
    config_json = db.Column(db.Text)                    # 电脑端 config.json 的内容（不含本机专属项）
    config_version = db.Column(db.Integer, default=0)
    client_version = db.Column(db.String(20))
    status_json = db.Column(db.Text)                    # 最近一次心跳：各 Windows 账户当日状态
    last_seen = db.Column(db.DateTime)
    last_ip = db.Column(db.String(60))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=local_now)
    # 网页版答题（iPad/手机，2026-09-25）：kind=web 的「设备」没有电脑程序，孩子用浏览器打开带 web_token 的链接答题。
    # 老库的这两列由 app.py 迁移段补。
    kind = db.Column(db.String(10), default='pc')          # pc / web
    web_token = db.Column(db.String(64), index=True)        # 网页答题链接里的口令（重置即作废旧链接）
    owner_security_revision = db.Column(db.Integer, nullable=False, default=1, server_default='1')
    owner = db.relationship('User', foreign_keys=[owner_id])


class LqRecord(db.Model):
    """一次答题（电脑上传）。score/points 由服务端按 lockquiz_rules 算，不信电脑端报的数。"""
    __tablename__ = 'lq_record'
    __table_args__ = (db.UniqueConstraint('device_id', 'rec_time', 'win_user', 'member', name='uq_lq_record'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    device_id = db.Column(db.Integer, db.ForeignKey('lq_device.id'), index=True)
    rec_time = db.Column(db.String(19), index=True)     # 电脑本地时间 ISO（不转时区：家长看的就是孩子那边的钟点）
    win_user = db.Column(db.String(60))
    member = db.Column(db.String(40), index=True)
    grade = db.Column(db.String(20))
    reason = db.Column(db.String(60))
    result = db.Column(db.String(20))                   # 通过 / 家长解锁
    correct = db.Column(db.Integer, default=0)
    wrong = db.Column(db.Integer, default=0)
    score = db.Column(db.Integer)                       # 0~100；没作答为空
    tier_label = db.Column(db.String(20))
    points = db.Column(db.Integer, default=0)           # 本次奖励积分
    reward_note = db.Column(db.String(120))             # 为什么没奖励 / 奖了什么
    wrongs_json = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=local_now)
    # 摄像头人脸核验（2026-09-25；老库的列由 app.py 迁移段补）
    face_mode = db.Column(db.String(10))                # off / photo / verify
    face_verdict = db.Column(db.String(12))             # 见 lockquiz_rules.FACE_VERDICTS
    face_review = db.Column(db.String(10))              # 空 / 待复核 / 是本人 / 不是本人 / 自动作废
    points_held = db.Column(db.Integer, default=0)      # 暂扣的积分：复核「是本人」后补发
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    reviewed_at = db.Column(db.DateTime)
    subj_json = db.Column(db.Text)                      # 分科统计 {科目: [对, 错]}（报表用；2026-09-25 起有）
    device = db.relationship('LqDevice', foreign_keys=[device_id])


class LqKid(db.Model):
    """孩子（按 家庭+姓名 唯一）—— 积分挂在孩子身上，同一个孩子在几台电脑上答题积分合在一起。"""
    __tablename__ = 'lq_kid'
    __table_args__ = (db.UniqueConstraint('owner_id', 'name', name='uq_lq_kid'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    name = db.Column(db.String(40))
    school = db.Column(db.String(40))                   # 学校、班级：报表按它分组（答题成员里填）
    class_name = db.Column(db.String(20))
    points = db.Column(db.Integer, default=0)           # 当前可用积分（= 流水合计，流水是依据）
    debt = db.Column(db.Integer, default=0)             # 欠分：扣分时积分不够的部分，以后得分先抵扣（2026-09-27）
    created_at = db.Column(db.DateTime, default=local_now)


class LqPointLog(db.Model):
    """积分流水：每一分从哪来、到哪去。余额对不上时以流水为准重算。"""
    __tablename__ = 'lq_point_log'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    kid_id = db.Column(db.Integer, db.ForeignKey('lq_kid.id'), index=True)
    delta = db.Column(db.Integer)
    balance = db.Column(db.Integer)                     # 记这笔之后的余额
    kind = db.Column(db.String(12))                     # quiz / redeem / refund / manual
    note = db.Column(db.String(200))
    ref_id = db.Column(db.Integer)                      # quiz→LqRecord.id；redeem/refund→LqRedeem.id
    created_at = db.Column(db.DateTime, default=local_now)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))


class LqPrize(db.Model):
    """可兑换的奖品：礼品 / 零食 / 电脑时间 / 其他。家长自己设价（积分）和库存。"""
    __tablename__ = 'lq_prize'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    name = db.Column(db.String(60))
    kind = db.Column(db.String(10), default='gift')     # gift / snack / screen / other
    cost = db.Column(db.Integer, default=0)
    stock = db.Column(db.Integer)                       # 空 = 不限量
    minutes = db.Column(db.Integer)                     # kind=screen：兑现时给多少分钟电脑时间
    note = db.Column(db.String(200))
    is_active = db.Column(db.Boolean, default=True)
    sort = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=local_now)


class LqRedeem(db.Model):
    """兑换单：孩子在电脑上申请或家长代兑 → 扣积分、待兑现 → 家长兑现（或拒绝退积分）。"""
    __tablename__ = 'lq_redeem'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    kid_id = db.Column(db.Integer, db.ForeignKey('lq_kid.id'), index=True)
    prize_id = db.Column(db.Integer, db.ForeignKey('lq_prize.id'))
    prize_name = db.Column(db.String(60))               # 快照：奖品改名/删了，历史单据照样看得懂
    kind = db.Column(db.String(10))
    cost = db.Column(db.Integer, default=0)
    source = db.Column(db.String(10), default='web')    # pc=孩子在电脑上申请 / web=家长代兑 / tier=分数档直接奖励
    status = db.Column(db.String(10), default='待兑现', index=True)   # 待兑现 / 已兑现 / 已拒绝
    client_ref = db.Column(db.String(40), index=True)   # 电脑端申请单号（重复上传不重复扣分）
    note = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=local_now)
    done_at = db.Column(db.DateTime)
    done_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    kid = db.relationship('LqKid', foreign_keys=[kid_id])


class LqFamilySetting(db.Model):
    """每个家庭自己的奖励设置；没设过就用系统默认（家庭答题 → 全局设置）。"""
    __tablename__ = 'lq_family_setting'
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), primary_key=True)
    reward_json = db.Column(db.Text)
    updated_at = db.Column(db.DateTime, default=local_now)


class LqPhoto(db.Model):
    """答题时摄像头拍的照片（2026-09-25）。文件在 instance/lq_media/photos/（不在公开的 static 下），
    只有本家庭家长和有「人脸复核」权限的人能看，每次查看记操作日志；超过保留天数自动删除。"""
    __tablename__ = 'lq_photo'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    record_id = db.Column(db.Integer, db.ForeignKey('lq_record.id'), index=True)
    taken_at = db.Column(db.String(19))
    verdict = db.Column(db.String(12))
    conf = db.Column(db.Float)                          # 人脸相似度距离（越小越像），仅供参考
    path = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class LqVideo(db.Model):
    """家长上传的教学视频（2026-09-25）：同步到孩子电脑，在锁屏里用受控播放器看。
    ★ 只收家长自己有权使用的视频（学校发的、自己买的课）—— 页面上写明。"""
    __tablename__ = 'lq_video'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    title = db.Column(db.String(80))
    subject = db.Column(db.String(10), default='英语')
    lesson_key = db.Column(db.String(60))               # 挂到哪一节拼读课，或课本单元「书键:单元键」（答错自动播放）
    grades = db.Column(db.String(200))                  # 逗号分隔；空 = 所有年级
    path = db.Column(db.String(200))
    size = db.Column(db.Integer)
    sha256 = db.Column(db.String(64))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=local_now)


class LqUpdate(db.Model):
    """电脑端远程更新包（2026-09-25）：发布后，已配对电脑的同步服务自动下载、校验、换新代码。"""
    __tablename__ = 'lq_update'
    id = db.Column(db.Integer, primary_key=True)
    version = db.Column(db.String(20), index=True)
    notes = db.Column(db.String(500))
    path = db.Column(db.String(200))
    size = db.Column(db.Integer)
    sha256 = db.Column(db.String(64))
    files = db.Column(db.Integer)
    is_active = db.Column(db.Boolean, default=False)       # 同一时间只有一个「已发布」
    published_at = db.Column(db.DateTime)                   # 第一次发布的时间（被新版本取代后，据此显示「已被 X 取代」而不是「未发布」）
    created_at = db.Column(db.DateTime, default=local_now)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))


class LqWebSession(db.Model):
    """网页版答题的一轮（2026-09-25）。题目和答案都存在服务端 —— 页面上只拿题面，孩子在浏览器里看不到答案。"""
    __tablename__ = 'lq_web_session'
    id = db.Column(db.String(32), primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey('lq_device.id'), index=True)
    member = db.Column(db.String(40))
    state_json = db.Column(db.Text)
    finished = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=local_now, index=True)
    updated_at = db.Column(db.DateTime, default=local_now)


class LqBook(db.Model):
    """后台导入的课本目录（2026-09-25）：其他省市县用的版本。结构同 lq_textbooks.BOOKS（data_json）。
    全系统共用（有「全局设置」权限的人维护），家长在答题成员里按年级科目选。"""
    __tablename__ = 'lq_book'
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(80))
    subject = db.Column(db.String(10))
    grade = db.Column(db.String(10))
    term = db.Column(db.String(4))
    data_json = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=local_now)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'))


class LqWrong(db.Model):
    """错题本（2026-09-25）：每个孩子一本，电脑与 iPad 共用。整道题存下来（重练要原样出），规则见 lockquiz_rules。"""
    __tablename__ = 'lq_wrong'
    __table_args__ = (db.Index('ix_lq_wrong_om_q', 'owner_id', 'member', 'qkey'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    member = db.Column(db.String(40), index=True)
    qkey = db.Column(db.String(16), index=True)
    subject = db.Column(db.String(10))
    grade = db.Column(db.String(10))
    unit = db.Column(db.String(80))
    q_json = db.Column(db.Text)
    wrong_times = db.Column(db.Integer, default=0)
    right_streak = db.Column(db.Integer, default=0)
    mastered = db.Column(db.Boolean, default=False)
    last_wrong_at = db.Column(db.DateTime)
    updated_at = db.Column(db.DateTime, default=local_now)
    # ★ 2026-10-16 间隔复习：答对后按 1→2→4→7→15 天再出；掌握后 30 天抽查一次（答错退回错题本）
    due_at = db.Column(db.DateTime, index=True)
    interval_d = db.Column(db.Integer, default=0)
    last_right_at = db.Column(db.DateTime)


class LqHomework(db.Model):
    """AI 改作业 / 作业打卡（2026-09-26）：孩子拍的作业照片 + AI 逐题批改结果（计算题程序重算）。"""
    __tablename__ = 'lq_homework'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    member = db.Column(db.String(40), index=True)
    day = db.Column(db.String(10), index=True)               # 打卡日期 YYYY-MM-DD
    subject = db.Column(db.String(10))
    images_json = db.Column(db.Text)                          # 照片文件路径（instance/lq_media/homework/，不公开）
    status = db.Column(db.String(10), default='grading')      # grading / done / failed
    error = db.Column(db.String(300))
    result_json = db.Column(db.Text)                          # [{no, question, student_answer, correct_answer, is_correct, verified, explain, override}]
    topics = db.Column(db.String(300))
    n_items = db.Column(db.Integer, default=0)
    n_right = db.Column(db.Integer, default=0)
    today_json = db.Column(db.Text)                           # 按今天作业生成的同类练习题（今晚优先出）
    points = db.Column(db.Integer, default=0)                 # 这次打卡发了多少积分
    grade_by = db.Column(db.String(10), default='')           # 2026-10-22 local 本机批改（免费）/ ai / local_ai
    grade_note = db.Column(db.String(300), default='')        # 本机没认出的题怎么处理的（给孩子 / 家长看）
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class LqTask(db.Model):
    """每日打卡任务（家长布置）：朗读/英语/运动/其他；朗读类带原文，运动带目标次数，其他带目标分钟。"""
    __tablename__ = 'lq_task'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    member = db.Column(db.String(40), index=True)
    kind = db.Column(db.String(10))
    title = db.Column(db.String(60))
    target_text = db.Column(db.Text)
    target_num = db.Column(db.Integer, default=0)
    points = db.Column(db.Integer, default=5)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=local_now)
    # 2026-10-22「每日打卡系统根据书本知识自动生成及发布…也可以家长布置，正常默认是系统」
    source = db.Column(db.String(10), default='parent')       # parent 家长布置（每天都做）/ system 系统按课本当天生成
    day = db.Column(db.String(10), default='')                # system：哪一天的（过了这天自动停用）；parent 空


class LqCheckin(db.Model):
    """一次视频打卡：视频存 instance/lq_media/checkin/（不公开），AI 识别打分，家长可看、可下载、可改分。"""
    __tablename__ = 'lq_checkin'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    member = db.Column(db.String(40), index=True)
    task_id = db.Column(db.Integer, index=True)
    day = db.Column(db.String(10), index=True)
    kind = db.Column(db.String(10))
    title = db.Column(db.String(60))
    video_path = db.Column(db.String(200))
    size = db.Column(db.Integer, default=0)
    duration = db.Column(db.Integer, default=0)                # 秒（浏览器读的）
    frames_json = db.Column(db.Text)                           # 运动/其他：浏览器截的几帧
    self_count = db.Column(db.Integer)                         # 运动：孩子自己报的次数
    status = db.Column(db.String(10), default='uploading')     # uploading / scoring / done / failed
    error = db.Column(db.String(300))
    transcript = db.Column(db.Text)
    detail_json = db.Column(db.Text)
    score = db.Column(db.Integer)
    parent_score = db.Column(db.Integer)
    points = db.Column(db.Integer, default=0)
    base_url = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class LqGroupPush(db.Model):
    """打卡 / 作业自动发群（2026-10-22 现场：「打卡作业需要可以自动发的微信群，比如视频，照片等等」）。
    企业微信群机器人：文字 + 照片 + 视频文件都能直接发；钉钉 / 飞书群机器人：发图文卡片 + 观看链接；
    个人微信群没有官方接口（第三方外挂会封号），走「分享页」：打卡页一键复制链接转发，群里点开就能看视频 / 照片。"""
    __tablename__ = 'lq_group_push'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    name = db.Column(db.String(60))
    kind = db.Column(db.String(12), default='wecom')         # wecom / dingtalk / feishu
    webhook_enc = db.Column(db.String(600))                  # 机器人地址（加密存）
    secret_enc = db.Column(db.String(300))                   # 钉钉 / 飞书「加签」密钥（加密存）
    members = db.Column(db.String(300), default='')          # 只发这些孩子（逗号分隔，空 = 全部）
    send_checkin = db.Column(db.Boolean, default=True)       # 视频打卡
    send_homework = db.Column(db.Boolean, default=True)      # 作业照片
    only_pass = db.Column(db.Boolean, default=False)         # 只发达标的
    with_media = db.Column(db.Boolean, default=True)         # 带视频 / 照片本身（企业微信）；关了只发文字 + 链接
    enabled = db.Column(db.Boolean, default=True)
    last_at = db.Column(db.DateTime)
    last_msg = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=local_now)


class LqGroupPushLog(db.Model):
    """每条打卡 / 作业往每个群只发一次（重发要家长点）。"""
    __tablename__ = 'lq_group_push_log'
    id = db.Column(db.Integer, primary_key=True)
    push_id = db.Column(db.Integer, index=True)
    owner_id = db.Column(db.Integer, index=True)
    ref_type = db.Column(db.String(10))                      # checkin / homework
    ref_id = db.Column(db.Integer, index=True)
    ok = db.Column(db.Boolean, default=False)
    msg = db.Column(db.String(300))
    created_at = db.Column(db.DateTime, default=local_now)


class LqBoot(db.Model):
    """孩子电脑开机记录（2026-09-27 现场：「需要记录重启次数，一天重启超过 3 次扣除每次 10 积分」）。"""
    __tablename__ = 'lq_boot'
    __table_args__ = (db.UniqueConstraint('device_id', 'boot_at', name='uq_lq_boot'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    device_id = db.Column(db.Integer, index=True)
    boot_at = db.Column(db.String(19), index=True)           # 电脑本地时间 ISO（和答题记录同一口径）
    day = db.Column(db.String(10), index=True)
    nth = db.Column(db.Integer)                              # 当天第几次开机
    member = db.Column(db.String(40))                        # 扣分扣的是谁（重启前最后用这台电脑的孩子）
    penalty = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=local_now)


# ═══════ CRM ↔ 微信小程序（PRD v2.0 第一期，2026-09-28）═══════
# 多租户沿用「一家一库」：这些表只在本租户自己的库里，不加 tenant_id（盘问 Q1）。


class LqDone(db.Model):
    """孩子做过的按课本出的题（网页答题逐题记；单元测把「做过的题」和新题整合成一张卷）。只留近 90 天。"""
    __tablename__ = 'lq_done'
    __table_args__ = (db.Index('ix_lq_done_om_unit', 'owner_id', 'member', 'unit_key'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    member = db.Column(db.String(40), index=True)
    unit_key = db.Column(db.String(80), index=True)            # 书键:单元键
    topic = db.Column(db.String(30))                           # 知识点（题型键）
    qkey = db.Column(db.String(16), index=True)
    q_json = db.Column(db.Text)
    ok = db.Column(db.Boolean)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class LqExam(db.Model):
    """一次单元测：卷子（含答案，只在服务端）、作答、得分、评级、诊断报告。"""
    __tablename__ = 'lq_exam'
    id = db.Column(db.String(32), primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    device_id = db.Column(db.Integer, index=True)
    member = db.Column(db.String(40), index=True)
    book_key = db.Column(db.String(40))
    unit_key = db.Column(db.String(80), index=True)
    unit_title = db.Column(db.String(120))
    paper_json = db.Column(db.Text)
    answers_json = db.Column(db.Text)
    score = db.Column(db.Float)
    total = db.Column(db.Integer, default=100)
    level = db.Column(db.String(2))                            # A / B / C / D
    report_json = db.Column(db.Text)
    status = db.Column(db.String(10), default='testing')       # testing / completed
    cheat_count = db.Column(db.Integer, default=0)
    minutes = db.Column(db.Integer)
    points = db.Column(db.Integer, default=0)
    started_at = db.Column(db.DateTime, default=local_now, index=True)
    finished_at = db.Column(db.DateTime)


class LqMaterial(db.Model):
    """家庭作业资料（2026-10-07「家庭作业还需要做比如画画参考图的上传，展示在前端；图片、PDF、Excel 都要能看，能上下滑动」）。
    家长在后台传，孩子在答题页「📎 作业资料」里看。文件放 instance/lq_media/materials/（不公开，经答题口令取）。"""
    __tablename__ = 'lq_material'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    member = db.Column(db.String(40), default='')              # 给哪个孩子；空 = 家里所有孩子
    subject = db.Column(db.String(20), default='')             # 美术 / 语文 / 数学 …
    title = db.Column(db.String(120), nullable=False)
    note = db.Column(db.String(500), default='')               # 要求，比如「照着画，涂上颜色」
    kind = db.Column(db.String(10), default='other')           # image / pdf / excel / word / other
    file_path = db.Column(db.String(300), nullable=False)
    file_name = db.Column(db.String(200), default='')
    size = db.Column(db.Integer, default=0)
    show_until = db.Column(db.String(10), default='')          # 到哪天为止给孩子看（空 = 一直）
    sort_order = db.Column(db.Integer, default=0)             # ★ 2026-10-22 家长拖动排的顺序（小的在前；电脑上按这个顺序显示 / 播放）
    duration = db.Column(db.Integer, default=0)               # ★ 2026-10-22 音频 / 视频时长（秒）
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=local_now)


class LqMatPush(db.Model):
    """★ 2026-10-15「作业资料加个按钮，上传了可以点击马上展示到电脑端，避免孩子不看」：
    家长点「推送到电脑」→ 每台该看的电脑一行；电脑心跳（20 秒）带走 → 锁屏程序全屏弹出（没锁屏也弹）→ 报回弹出 / 看了多久。
    state：pending 等电脑接收 / deferred 孩子正在答题，答完再弹 / shown 已弹出正在看 / done 看完关了 / canceled 取消 / expired 24 小时没接收。"""
    __tablename__ = 'lq_mat_push'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    material_id = db.Column(db.Integer, index=True)
    device_id = db.Column(db.Integer, index=True)
    member = db.Column(db.String(40), default='')
    min_seconds = db.Column(db.Integer, default=0)                # 至少看多久才能关
    state = db.Column(db.String(12), default='pending', index=True)
    msg = db.Column(db.String(200), default='')
    by = db.Column(db.String(60), default='')
    created_at = db.Column(db.DateTime, default=local_now)
    shown_at = db.Column(db.DateTime)
    closed_at = db.Column(db.DateTime)
    seconds = db.Column(db.Integer, default=0)                    # 实际看了多少秒


class PetConfig(db.Model):
    """每个家庭的宠物与商城设置（pet_config）：没设过的项一律按默认（lqpet）。"""
    __tablename__ = 'pet_config'
    owner_id = db.Column(db.Integer, primary_key=True)
    cfg_json = db.Column(db.Text)
    ver = db.Column(db.Integer, default=0)                  # 改一次 +1（电脑端 / 网页 / 宠物墙据此马上刷新）
    updated_at = db.Column(db.DateTime, default=local_now)


class Pet(db.Model):
    """孩子拥有的一只宠物（pet + pet_owned 合一：is_main = 主宠，unlocked_by = 怎么得来的）。"""
    __tablename__ = 'pet'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    species = db.Column(db.String(20))
    name = db.Column(db.String(20))
    level = db.Column(db.Integer, default=1)
    exp = db.Column(db.Integer, default=0)
    satiety = db.Column(db.Integer, default=80)
    mood = db.Column(db.Integer, default=80)
    wisdom = db.Column(db.Integer, default=80)
    clean = db.Column(db.Integer, default=80)
    hatched = db.Column(db.Boolean, default=False)
    hatched_at = db.Column(db.DateTime)
    evolved = db.Column(db.Boolean, default=False)
    evo_dir = db.Column(db.String(10), default='')
    state = db.Column(db.String(10), default='normal')       # normal / hungry / sick / stunted
    is_main = db.Column(db.Boolean, default=False)
    unlocked_by = db.Column(db.String(10), default='choose') # choose / streak / level / points / myth
    equip_json = db.Column(db.Text)                          # {slot: 装扮编码}（每只各穿各的）
    toy_day = db.Column(db.String(200), default='')          # 收藏玩具今天陪玩过的（每个每天 1 次）
    created_at = db.Column(db.DateTime, default=local_now)


class PetInventory(db.Model):
    """背包（pet_inventory）：粮食 / 大餐 / 玩具 / 书本 / 肥皂 / 进化石 / 补签卡。"""
    __tablename__ = 'pet_inventory'
    __table_args__ = (db.UniqueConstraint('kid_id', 'item', name='uq_pet_inv'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    item = db.Column(db.String(12))
    qty = db.Column(db.Integer, default=0)


class PetEvent(db.Model):
    """打卡事件流水（pet_event）：source_id 唯一 = 幂等依据（重复提交、离线补发都不重复发）。"""
    __tablename__ = 'pet_event'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    source = db.Column(db.String(12), index=True)            # quiz / exam / sport / english / lesson / homework / custom / praise / gift / bonus
    source_id = db.Column(db.String(64), unique=True)
    day = db.Column(db.String(10), index=True)
    score = db.Column(db.Integer)
    items_json = db.Column(db.Text)                          # 这次实际发的物资（同来源同日补差后的）
    exp = db.Column(db.Integer, default=0)                   # 这次加到宠物身上的经验（生病减半、停止成长为 0）
    exp_base = db.Column(db.Integer, default=0)              # 按规则该得的经验（补差用）
    status = db.Column(db.String(10), default='granted')     # granted / revoked
    note = db.Column(db.String(200))
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class PetActionLog(db.Model):
    """喂食 / 陪玩 / 读书 / 洗澡 / 升级 / 解锁 / 状态变化记录（pet_action_log）。"""
    __tablename__ = 'pet_action_log'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    pet_id = db.Column(db.Integer, index=True)
    action = db.Column(db.String(12))                        # feed / play / read / bath / toy / levelup / hatch / unlock / state / evolve / equip
    item = db.Column(db.String(20))
    delta_json = db.Column(db.Text)
    day = db.Column(db.String(10), index=True)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class PetStreak(db.Model):
    """连续打卡 + 衰减结算 + 电脑停用（pet_streak，每个孩子一行）。"""
    __tablename__ = 'pet_streak'
    kid_id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    current = db.Column(db.Integer, default=0)
    best = db.Column(db.Integer, default=0)
    last_day = db.Column(db.String(10), default='')          # 最近一个有效打卡日
    missed = db.Column(db.Integer, default=0)                # 连续未有效打卡的开放日数
    makeup_cards = db.Column(db.Integer, default=0)
    makeup_month = db.Column(db.String(7), default='')       # 每月自动发卡记到哪个月
    settled_day = db.Column(db.String(10), default='')       # 0 点结算做到哪一天了（幂等）
    ban_left = db.Column(db.Integer, default=0)              # 电脑还要停用几个开放日
    ban_given = db.Column(db.Integer, default=0)             # 这一轮连续未打卡已经判了几天停用（判过的不重复判）
    recover = db.Column(db.Integer, default=0)               # 停止成长后的恢复进度（连续 2 天打卡恢复）
    stunt_days = db.Column(db.Integer, default=0)            # 停止成长了几天（允许降级时用）
    tokens_json = db.Column(db.Text)                         # 可领养名额 {normal, rare, myth} 与已发放计数
    milestones = db.Column(db.String(200), default='')       # 本轮已领过的里程碑
    gift7 = db.Column(db.String(40), default='')             # 7 天礼包领到第几天（含日期）
    ver = db.Column(db.Integer, default=0)                   # 这个孩子的宠物数据版本（页面轮询：变了才重画）
    voice_n = db.Column(db.String(20), default='')           # 幼儿模式今天说了几句（日期:次数）
    updated_at = db.Column(db.DateTime, default=local_now)


class PetCalendar(db.Model):
    """请假与不衰减日（pet_calendar）：kid_id=0 = 全家（家长关闭日）。"""
    __tablename__ = 'pet_calendar'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, default=0, index=True)
    day = db.Column(db.String(10), index=True)
    kind = db.Column(db.String(10), default='leave')         # leave 请假 / off 家长关闭 / holiday 节假日
    note = db.Column(db.String(100))
    created_by_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=local_now)


class PetCoopGoal(db.Model):
    """兄妹合作目标（pet_coop_goal）：每周一个，只显示合计。"""
    __tablename__ = 'pet_coop_goal'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    week = db.Column(db.String(10), index=True)              # 周一日期
    kind = db.Column(db.String(10))
    title = db.Column(db.String(60))
    target = db.Column(db.Integer, default=10)
    progress = db.Column(db.Integer, default=0)
    done = db.Column(db.Boolean, default=False)


class PetWardrobe(db.Model):
    """已拥有的装扮 / 房间 / 收藏玩具 / 声音（pet_wardrobe）：孩子拥有，主宠各自穿（Pet.equip_json）。"""
    __tablename__ = 'pet_wardrobe'
    __table_args__ = (db.UniqueConstraint('kid_id', 'code', name='uq_pet_wardrobe'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    code = db.Column(db.String(30))
    kind = db.Column(db.String(10))                          # deco / room / toy
    source = db.Column(db.String(10), default='shop')        # shop / gift / level / milestone
    order_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=local_now)


class ShopItem(db.Model):
    """积分商城商品（shop_item）：预置 preset=1；实物有库存，电脑时长券 / 装扮不限。"""
    __tablename__ = 'shop_item'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    category = db.Column(db.String(12), index=True)          # stationery / snack / privilege / book / gift / toy / pc_time
    name = db.Column(db.String(60))
    image = db.Column(db.String(200), default='')            # 家长上传的实物照片（instance/lq_media/shop/）；空 = 用内置插图
    icon = db.Column(db.String(16), default='🎁')
    price = db.Column(db.Integer, default=0)
    stock = db.Column(db.Integer)                            # 空 = 不限
    stock_initial = db.Column(db.Integer)
    limited = db.Column(db.Boolean, default=False)           # 限量款：兑完不补、自动下架
    auto_restock = db.Column(db.Boolean, default=False)      # 每周一自动补货
    want_count = db.Column(db.Integer, default=0)            # 已兑完时孩子点「我还想要」的次数
    out_count = db.Column(db.Integer, default=0)             # 缺货次数
    weekly_limit = db.Column(db.Integer)                     # 每人每周限兑
    repeat_days = db.Column(db.Integer)                      # 同一孩子几天内不能重复兑（空 = 默认 7 天）
    level_req = db.Column(db.Integer, default=0)
    minutes = db.Column(db.Integer)                          # 电脑时长券分钟数
    health = db.Column(db.String(6), default='')             # 零食健康标签
    preset = db.Column(db.Boolean, default=False)
    on_sale = db.Column(db.Boolean, default=True)
    sort = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=local_now)


class ShopOrder(db.Model):
    """兑换单（shop_order）：实物 pending → delivered / rejected；心愿 to_buy → bought → received；虚拟 done（马上到账）。"""
    __tablename__ = 'shop_order'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    item_id = db.Column(db.Integer, index=True)
    name = db.Column(db.String(60))
    category = db.Column(db.String(12), index=True)          # 同 ShopItem；装扮 pet_decor；心愿 wish；稀有宠物 pet
    points = db.Column(db.Integer, default=0)
    type = db.Column(db.String(8), default='normal')         # normal / wish / virtual
    status = db.Column(db.String(10), default='pending', index=True)   # pending / delivered / rejected / to_buy / bought / received / cancelled / done / revoked
    wish_item_id = db.Column(db.Integer)
    ref = db.Column(db.String(30))                           # 虚拟商品编码（装扮 / 玩具 / 房间 / 时长券编号）
    note = db.Column(db.String(200))
    handled_by_id = db.Column(db.Integer)
    handled_at = db.Column(db.DateTime)
    bought_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class PcTimeVoucher(db.Model):
    """电脑时长券（pc_time_voucher）：以服务器心跳累计的已用秒数为准。"""
    __tablename__ = 'pc_time_voucher'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    order_id = db.Column(db.Integer)
    minutes = db.Column(db.Integer, default=10)
    status = db.Column(db.String(16), default='unused', index=True)   # unused / in_use / paused / used / expired_refunded / revoked
    expires_at = db.Column(db.DateTime)
    started_at = db.Column(db.DateTime)                      # 第一次开始用
    session_at = db.Column(db.DateTime)                      # 这一段开始的时间
    used_seconds = db.Column(db.Integer, default=0)
    last_heartbeat_at = db.Column(db.DateTime)
    device_id = db.Column(db.Integer)
    extended_minutes = db.Column(db.Integer, default=0)
    cmd = db.Column(db.String(20), default='')               # 家长远程命令：end
    created_at = db.Column(db.DateTime, default=local_now)


class PcTimeLog(db.Model):
    __tablename__ = 'pc_time_log'
    id = db.Column(db.Integer, primary_key=True)
    voucher_id = db.Column(db.Integer, index=True)
    owner_id = db.Column(db.Integer, index=True)
    event = db.Column(db.String(12))                         # start / heartbeat / warn / lock / remote_end / extend / anomaly / finish / pause
    at = db.Column(db.DateTime, default=local_now, index=True)
    detail = db.Column(db.String(200))


class PraiseDef(db.Model):
    """好表现点评项（praise_def）：预置 7 项 + 家长自定义。"""
    __tablename__ = 'praise_def'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    code = db.Column(db.String(20))
    name = db.Column(db.String(40))
    icon = db.Column(db.String(16), default='⭐')
    items_json = db.Column(db.Text)
    exp = db.Column(db.Integer, default=5)
    on = db.Column(db.Boolean, default=True)
    need_confirm = db.Column(db.Boolean, default=False)      # 被撤销 2 次后自动改为要家长确认
    revoked_n = db.Column(db.Integer, default=0)
    sort = db.Column(db.Integer, default=0)


class PraiseLog(db.Model):
    """点评与孩子申请（praise_log）。"""
    __tablename__ = 'praise_log'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    praise_id = db.Column(db.Integer)
    name = db.Column(db.String(40))
    note = db.Column(db.String(100))
    status = db.Column(db.String(10), default='approved')    # requested / approved / rejected / revoked / care（需改进提醒）
    by_kid = db.Column(db.Boolean, default=False)
    by_id = db.Column(db.Integer)
    event_id = db.Column(db.Integer)
    day = db.Column(db.String(10), index=True)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class WallDevice(db.Model):
    """家庭宠物墙绑定设备（wall_device）：客厅电视 / 闲置 iPad 用绑定码打开，只读。"""
    __tablename__ = 'wall_device'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    bind_code = db.Column(db.String(8), index=True)
    token = db.Column(db.String(40), index=True)
    name = db.Column(db.String(40))
    last_seen = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=local_now)


class ShopItemDraft(db.Model):
    """待上架（shop_item_draft）：素材库勾选 / 批量上传图片 / Excel 导入 → 核对 → 一键上架。"""
    __tablename__ = 'shop_item_draft'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    source = db.Column(db.String(10))                        # library / upload / excel
    name = db.Column(db.String(60))
    category = db.Column(db.String(12))
    image = db.Column(db.String(200), default='')
    icon = db.Column(db.String(16), default='🎁')
    price = db.Column(db.Integer, default=0)
    stock = db.Column(db.Integer)
    weekly_limit = db.Column(db.Integer)
    health = db.Column(db.String(6), default='')
    ai_confidence = db.Column(db.Float, default=0)
    created_at = db.Column(db.DateTime, default=local_now)


class WishItem(db.Model):
    """心愿商品（wish_item）：只对这个孩子可见；锁进心愿的积分不会被别的兑换花掉。"""
    __tablename__ = 'wish_item'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    name = db.Column(db.String(60))
    image = db.Column(db.String(200), default='')
    icon = db.Column(db.String(16), default='🎁')
    source = db.Column(db.String(6), default='child')        # child / shop
    shop_item_id = db.Column(db.Integer)
    price = db.Column(db.Integer, default=0)
    price_by = db.Column(db.String(8), default='auto')       # auto / ai / parent
    locked_points = db.Column(db.Integer, default=0)
    status = db.Column(db.String(10), default='active', index=True)   # active / achieved / removed
    need_confirm = db.Column(db.Boolean, default=False)      # 超过 3000 分要家长确认一次
    reminded = db.Column(db.Boolean, default=False)          # 80% 提醒过家长
    created_at = db.Column(db.DateTime, default=local_now)
    achieved_at = db.Column(db.DateTime)


class PetSaving(db.Model):
    """积分储蓄罐（每笔存入一行；存满 7 天才能取；每周日按 5% 发利息，上限 50 分 / 周）。"""
    __tablename__ = 'pet_saving'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    amount = db.Column(db.Integer, default=0)
    kind = db.Column(db.String(8), default='deposit')        # deposit / interest
    deposited_at = db.Column(db.DateTime, default=local_now)
    withdrawn_at = db.Column(db.DateTime)


class PetDailyStat(db.Model):
    """每天 00:05 生成的日汇总（pet_daily_stat）：报表、日报、周报共用，打开速度不随数据量变慢。"""
    __tablename__ = 'pet_daily_stat'
    __table_args__ = (db.UniqueConstraint('kid_id', 'day', name='uq_pet_daily'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    day = db.Column(db.String(10), index=True)
    checkin_json = db.Column(db.Text)                        # {来源: 次数}
    valid_day = db.Column(db.Boolean, default=False)
    leave_day = db.Column(db.Boolean, default=False)
    points_in = db.Column(db.Integer, default=0)
    points_out_json = db.Column(db.Text)                     # {去向: 积分}
    balance = db.Column(db.Integer, default=0)
    savings = db.Column(db.Integer, default=0)
    pc_minutes = db.Column(db.Integer, default=0)
    pet_level = db.Column(db.Integer, default=0)
    pet_exp = db.Column(db.Integer, default=0)
    pet_state = db.Column(db.String(10), default='')
    pc_banned = db.Column(db.Boolean, default=False)
    feed_n = db.Column(db.Integer, default=0)
    play_n = db.Column(db.Integer, default=0)
    items_in_json = db.Column(db.Text)
    items_used_json = db.Column(db.Text)
    orders_n = db.Column(db.Integer, default=0)
    updated_at = db.Column(db.DateTime, default=local_now)


class PetBadge(db.Model):
    """成就徽章墙（二期 2026-10-23）：自动颁发，一枚一行。"""
    __tablename__ = 'pet_badge'
    __table_args__ = (db.UniqueConstraint('kid_id', 'code', name='uq_pet_badge'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    code = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=local_now)


class PetWeekly(db.Model):
    """每周成长报告（二期）：周日晚自动生成；孩子端是宠物写的「日记」，家长端进提醒。"""
    __tablename__ = 'pet_weekly'
    __table_args__ = (db.UniqueConstraint('kid_id', 'week', name='uq_pet_weekly'),)
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True)
    kid_id = db.Column(db.Integer, index=True)
    week = db.Column(db.String(10), index=True)              # 周一日期
    data_json = db.Column(db.Text)
    diary = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=local_now)

# ── 知序 AI 班级宠物积分中心（全新业务表；不导入 LockQuiz 旧业务数据） ──
class ZhixuClass(db.Model):
    __tablename__ = 'zhixu_class'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True, nullable=False)
    name = db.Column(db.String(60), nullable=False)
    grade = db.Column(db.String(30), default='')
    school = db.Column(db.String(100), default='')
    created_at = db.Column(db.DateTime, default=local_now)


class ZhixuStudent(db.Model):
    __tablename__ = 'zhixu_student'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False)
    name = db.Column(db.String(60), nullable=False)
    student_no = db.Column(db.String(40), default='')
    points = db.Column(db.Integer, default=0, nullable=False)
    pet_code = db.Column(db.String(40), default='')
    pet_name = db.Column(db.String(60), default='')
    created_at = db.Column(db.DateTime, default=local_now)


class ZhixuPointLedger(db.Model):
    __tablename__ = 'zhixu_point_ledger'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, index=True, nullable=False)
    student_id = db.Column(db.Integer, index=True, nullable=False)
    delta = db.Column(db.Integer, nullable=False)
    balance_after = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(24), default='evaluation')
    note = db.Column(db.String(240), default='')
    ref_id = db.Column(db.Integer)
    reversed_by_id = db.Column(db.Integer)
    created_by_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class ZhixuEvaluation(db.Model):
    __tablename__ = 'zhixu_evaluation'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, index=True, nullable=False)
    student_id = db.Column(db.Integer, index=True, nullable=False)
    title = db.Column(db.String(100), nullable=False)
    note = db.Column(db.String(240), default='')
    delta = db.Column(db.Integer, nullable=False)
    ledger_id = db.Column(db.Integer)
    status = db.Column(db.String(16), default='active')
    created_by_id = db.Column(db.Integer)
    revoked_by_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=local_now, index=True)
    revoked_at = db.Column(db.DateTime)


class ZhixuShopItem(db.Model):
    __tablename__ = 'zhixu_shop_item'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, index=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    category = db.Column(db.String(30), default='privilege')
    icon = db.Column(db.String(16), default='🎁')
    description = db.Column(db.String(240), default='')
    price = db.Column(db.Integer, default=1, nullable=False)
    stock = db.Column(db.Integer, default=20)
    enabled = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=local_now)


class ZhixuShopOrder(db.Model):
    __tablename__ = 'zhixu_shop_order'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, index=True, nullable=False)
    student_id = db.Column(db.Integer, index=True, nullable=False)
    item_id = db.Column(db.Integer, index=True, nullable=False)
    item_name = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Integer, default=1, nullable=False)
    points = db.Column(db.Integer, default=0, nullable=False)
    status = db.Column(db.String(16), default='pending')
    created_at = db.Column(db.DateTime, default=local_now, index=True)
    handled_by_id = db.Column(db.Integer)
    handled_at = db.Column(db.DateTime)


class ZhixuClassGroup(db.Model):
    __tablename__ = 'zhixu_class_group'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False)
    name = db.Column(db.String(60), nullable=False)
    color = db.Column(db.String(24), default='#4f46e5')
    member_ids_json = db.Column(db.Text, default='[]')
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=local_now)


class ZhixuClassRule(db.Model):
    __tablename__ = 'zhixu_class_rule'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False)
    title = db.Column(db.String(80), nullable=False)
    delta = db.Column(db.Integer, default=1, nullable=False)
    category = db.Column(db.String(20), default='positive')
    icon = db.Column(db.String(16), default='⭐')
    sort_order = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, default=local_now)


class ZhixuClassCadre(db.Model):
    __tablename__ = 'zhixu_class_cadre'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False)
    role_key = db.Column(db.String(60), nullable=False, index=True)
    category = db.Column(db.String(30), default='常规班委')
    student_ids_json = db.Column(db.Text, default='[]')
    duty_note = db.Column(db.String(240), default='')
    updated_at = db.Column(db.DateTime, default=local_now)


class ZhixuClassSeatPlan(db.Model):
    __tablename__ = 'zhixu_class_seat_plan'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False, unique=True)
    rows_count = db.Column(db.Integer, default=6, nullable=False)
    cols_count = db.Column(db.Integer, default=8, nullable=False)
    seats_json = db.Column(db.Text, default='{}')
    updated_at = db.Column(db.DateTime, default=local_now)


class ZhixuClassBoardConfig(db.Model):
    __tablename__ = 'zhixu_class_board_config'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False, unique=True)
    theme = db.Column(db.String(20), default='indigo', nullable=False)
    shoutout = db.Column(db.String(240), default='')
    timetable_text = db.Column(db.Text, default='')
    homework_text = db.Column(db.Text, default='')
    duty_text = db.Column(db.Text, default='')
    model_student_ids_json = db.Column(db.Text, default='[]')
    exam_title = db.Column(db.String(120), default='')
    exam_notice = db.Column(db.String(300), default='')
    updated_at = db.Column(db.DateTime, default=local_now)


class ZhixuClassPoll(db.Model):
    __tablename__ = 'zhixu_class_poll'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False)
    title = db.Column(db.String(120), nullable=False)
    options_json = db.Column(db.Text, default='[]')
    status = db.Column(db.String(16), default='open', nullable=False)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class ZhixuClassCycleReward(db.Model):
    __tablename__ = 'zhixu_class_cycle_reward'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False)
    cycle_type = db.Column(db.String(16), default='week', nullable=False)
    title = db.Column(db.String(120), nullable=False)
    top_n = db.Column(db.Integer, default=3, nullable=False)
    reward_points = db.Column(db.Integer, default=5, nullable=False)
    settled_count = db.Column(db.Integer, default=0, nullable=False)
    summary_json = db.Column(db.Text, default='[]')
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class ZhixuCustomPet(db.Model):
    __tablename__ = 'zhixu_custom_pet'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, index=True)
    code = db.Column(db.String(40), unique=True, nullable=False, index=True)
    name = db.Column(db.String(60), nullable=False)
    theme_tag = db.Column(db.String(24), default='custom', nullable=False)
    style_key = db.Column(db.String(24), default='plush3d', nullable=False)
    prompt_text = db.Column(db.String(500), default='')
    fig_key = db.Column(db.String(80), default='')
    status = db.Column(db.String(20), default='generating', nullable=False)
    error_msg = db.Column(db.String(240), default='')
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class ZhixuClassPetExtension(db.Model):
    """Stores per-class JSON state for pet dressing, graduation honors, community buildings, and daily check-in."""
    __tablename__ = 'zhixu_class_pet_extension'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True, nullable=False, unique=True)
    data_json = db.Column(db.Text, default='{}', nullable=False)
    updated_at = db.Column(db.DateTime, default=local_now)


class ZhixuAiAppHistory(db.Model):
    """Stores teacher AI App Plaza (370+ OurTeacher apps) generation history, tenant-isolated by owner_id."""
    __tablename__ = 'zhixu_ai_app_history'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, index=True, nullable=False)
    app_id = db.Column(db.String(64), default='', nullable=False, index=True)
    app_name = db.Column(db.String(120), default='', nullable=False)
    scene_name = db.Column(db.String(80), default='', nullable=False)
    grade = db.Column(db.String(40), default='', nullable=False)
    subject = db.Column(db.String(40), default='', nullable=False)
    prompt_text = db.Column(db.Text, default='', nullable=False)
    response_md = db.Column(db.Text, default='', nullable=False)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class ZhixuTenantLicense(db.Model):
    """CRM-grade tenant (school) authorization, module quota, expiry, and permission template binding."""
    __tablename__ = 'zhixu_tenant_license'
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, unique=True, index=True)
    plan_name = db.Column(db.String(60), default='标准校园版', nullable=False)
    template_id = db.Column(db.String(64), default='builtin_homeroom', nullable=False)
    modules_json = db.Column(db.Text, default='["ai_apps","class_pets","teacher_workbench","grading","learning_lock","voice_assistant"]', nullable=False)
    max_teachers = db.Column(db.Integer, default=50, nullable=False)
    max_students = db.Column(db.Integer, default=1000, nullable=False)
    expire_at = db.Column(db.DateTime, nullable=True)
    contact_name = db.Column(db.String(80), default='', nullable=False)
    contact_email = db.Column(db.String(160), default='', nullable=False)
    status = db.Column(db.String(20), default='active', nullable=False, index=True)
    notes = db.Column(db.Text, default='', nullable=False)
    created_at = db.Column(db.DateTime, default=local_now)
    updated_at = db.Column(db.DateTime, default=local_now)


class ZhixuEmailTemplate(db.Model):
    """Admin-editable email notification templates (account opened, tenant opened, password reset, etc.)."""
    __tablename__ = 'zhixu_email_template'
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(64), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    subject = db.Column(db.String(200), nullable=False)
    body_html = db.Column(db.Text, nullable=False)
    variables_hint = db.Column(db.String(255), default='', nullable=False)
    enabled = db.Column(db.Boolean, default=True, nullable=False)
    updated_at = db.Column(db.DateTime, default=local_now)


class ZhixuEmailLog(db.Model):
    """Audit log of sent notification emails."""
    __tablename__ = 'zhixu_email_log'
    id = db.Column(db.Integer, primary_key=True)
    template_code = db.Column(db.String(64), default='', nullable=False, index=True)
    to_email = db.Column(db.String(160), default='', nullable=False, index=True)
    subject = db.Column(db.String(200), default='', nullable=False)
    status = db.Column(db.String(20), default='sent', nullable=False)
    error_msg = db.Column(db.Text, default='', nullable=False)
    operator_id = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


class ZhixuVoiceChatMessage(db.Model):
    """Doubao-style AI voice & text learning companion messages, isolated per user."""
    __tablename__ = 'zhixu_voice_chat_message'
    __table_args__ = (
        db.Index('ix_voice_chat_owner_mode_id', 'owner_id', 'mode', 'id'),
    )
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, nullable=False, index=True)
    mode = db.Column(db.String(24), default='homework', nullable=False, index=True)
    role = db.Column(db.String(16), default='user', nullable=False)
    content = db.Column(db.Text, default='', nullable=False)
    created_at = db.Column(db.DateTime, default=local_now, index=True)


# ═══════ 知序 AI · 教师教案库 ═══════
class TeacherLessonPlan(db.Model):
    """Teacher-owned lesson plan content and review status, persisted in MySQL."""
    __tablename__ = 'teacher_lesson_plan'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    grade = db.Column(db.String(80), default='')
    subject = db.Column(db.String(80), default='')
    topic = db.Column(db.String(300), default='')
    duration = db.Column(db.Integer, default=40)
    class_context = db.Column(db.String(500), default='')
    objectives = db.Column(db.Text, default='')
    content = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(16), nullable=False, default='draft', index=True)
    created_at = db.Column(db.DateTime, default=local_now, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=local_now, nullable=False)


# ═══════ 知序 AI · 教师个人题库 ═══════
class TeacherQuestionBank(db.Model):
    """One reusable, teacher-owned question in the MySQL question bank."""
    __tablename__ = 'teacher_question_bank'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    grade = db.Column(db.String(80), default='', index=True)
    subject = db.Column(db.String(80), default='', index=True)
    topic = db.Column(db.String(300), default='', index=True)
    question_type = db.Column(db.String(32), default='')
    difficulty = db.Column(db.String(20), default='中等')
    stem = db.Column(db.Text, nullable=False)
    options_json = db.Column(db.Text, nullable=False, default='[]')
    answer = db.Column(db.Text, nullable=False, default='')
    explanation = db.Column(db.Text, nullable=False, default='')
    points = db.Column(db.Float, nullable=False, default=1)
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    created_at = db.Column(db.DateTime, default=local_now, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=local_now, nullable=False)


# ═══════ 知序 AI · 教师作业中心 ═══════
class TeacherAssignment(db.Model):
    """Teacher-owned assignment draft; student delivery/submission is a separate future interface."""
    __tablename__ = 'teacher_assignment'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_class.id'), index=True)
    title = db.Column(db.String(160), nullable=False)
    grade = db.Column(db.String(80), default='')
    subject = db.Column(db.String(80), default='')
    topic = db.Column(db.String(300), default='')
    instructions = db.Column(db.String(1000), default='')
    due_date = db.Column(db.String(10), default='')
    questions_json = db.Column(db.Text, nullable=False, default='[]')
    status = db.Column(db.String(16), nullable=False, default='draft', index=True)
    created_at = db.Column(db.DateTime, default=local_now, nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=local_now, nullable=False)


# ═══════ 知序 AI V1 · 学校租户与学生门户真实业务 ═══════
class ZhixuSchool(db.Model):
    __tablename__ = 'zhixu_school'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, index=True)
    code = db.Column(db.String(24), nullable=False, unique=True, index=True)
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)


class ZhixuSchoolMembership(db.Model):
    __tablename__ = 'zhixu_school_membership'
    __table_args__ = (db.UniqueConstraint('school_id', 'user_id', name='uq_school_member'),)
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False, default='teacher')
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    user = db.relationship('User', foreign_keys=[user_id])
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])


class ZhixuSchoolClass(db.Model):
    __tablename__ = 'zhixu_school_class'
    __table_args__ = (db.UniqueConstraint('school_id', 'name', name='uq_school_class_name'),)
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    grade = db.Column(db.String(40), nullable=False, default='')
    homeroom_teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    homeroom_teacher = db.relationship('User', foreign_keys=[homeroom_teacher_id])


class ZhixuSchoolStudent(db.Model):
    __tablename__ = 'zhixu_school_student'
    __table_args__ = (
        db.UniqueConstraint('school_id', 'student_no', name='uq_school_student_no'),
        db.UniqueConstraint('user_id', name='uq_school_student_user'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    student_no = db.Column(db.String(40), nullable=False)
    display_name = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    guardian_consent_verified_at = db.Column(db.DateTime, nullable=False)
    guardian_consent_verified_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    guardian_consent_reference = db.Column(db.String(80), nullable=False)
    guardian_consent_revoked_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    user = db.relationship('User', foreign_keys=[user_id])
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    consent_verifier = db.relationship('User', foreign_keys=[guardian_consent_verified_by_id])




# ═══════ 知序 AI · 学校学生宠物中心（Batch 32-A）═══════
class ZhixuStudentPetProfile(db.Model):
    """One school-scoped companion profile per verified school student."""
    __tablename__ = 'zhixu_student_pet_profile'
    __table_args__ = (
        db.UniqueConstraint('student_id', name='uq_zhixu_student_pet_profile_student'),
        db.CheckConstraint('level >= 1 AND level <= 50', name='ck_zhixu_student_pet_level'),
        db.CheckConstraint('experience >= 0', name='ck_zhixu_student_pet_experience'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    pet_code = db.Column(db.String(24), nullable=False, default='cat')
    pet_name = db.Column(db.String(40), nullable=False, default='小伙伴')
    level = db.Column(db.Integer, nullable=False, default=1)
    experience = db.Column(db.Integer, nullable=False, default=0)
    appearance_json = db.Column(db.Text, nullable=False, default='{}')
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])




class ZhixuStudentPetActivity(db.Model):
    """Teacher-created positive class activity that awards bounded, auditable pet experience."""
    __tablename__ = 'zhixu_student_pet_activity'
    __table_args__ = (
        db.UniqueConstraint('idempotency_key', name='uq_zhixu_student_pet_activity_request'),
        db.CheckConstraint('experience_reward >= 1 AND experience_reward <= 3',
                           name='ck_zhixu_student_pet_activity_reward'),
        db.CheckConstraint('student_count >= 1 AND student_count <= 100',
                           name='ck_zhixu_student_pet_activity_count'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(240), nullable=False, default='')
    experience_reward = db.Column(db.Integer, nullable=False, default=1)
    student_count = db.Column(db.Integer, nullable=False, default=1)
    idempotency_key = db.Column(db.String(64), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now, index=True)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    teacher = db.relationship('User', foreign_keys=[teacher_id])


class ZhixuStudentPetEvent(db.Model):
    """Append-only, idempotent school pet activity ledger; no punitive decay events."""
    __tablename__ = 'zhixu_student_pet_event'
    __table_args__ = (
        db.UniqueConstraint('student_id', 'source_type', 'source_id',
                            name='uq_zhixu_student_pet_event_source'),
        db.CheckConstraint('experience_delta >= 0', name='ck_zhixu_student_pet_event_exp_nonnegative'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    source_type = db.Column(db.String(32), nullable=False)
    source_id = db.Column(db.String(80), nullable=False)
    event_type = db.Column(db.String(32), nullable=False)
    experience_delta = db.Column(db.Integer, nullable=False, default=0)
    description = db.Column(db.String(160), nullable=False, default='')
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now, index=True)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    created_by = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuStudentPetDeviceBinding(db.Model):
    """A parent-authorized mapping from one configured LockQuiz PC member to one school student."""
    __tablename__ = 'zhixu_student_pet_device_binding'
    __table_args__ = (
        db.UniqueConstraint('device_id', 'member_name', name='uq_pet_device_member'),
        db.UniqueConstraint('device_id', 'student_id', name='uq_pet_device_student'),
        db.CheckConstraint('length(member_name) >= 1', name='ck_pet_device_member_nonempty'),
    )
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.Integer, db.ForeignKey('lq_device.id'), nullable=False, index=True)
    owner_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    member_name = db.Column(db.String(40), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    device = db.relationship('LqDevice', foreign_keys=[device_id])
    owner = db.relationship('User', foreign_keys=[owner_user_id])
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])


class ZhixuSchoolAssignment(db.Model):
    __tablename__ = 'zhixu_school_assignment'
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    source_assignment_id = db.Column(db.Integer, db.ForeignKey('teacher_assignment.id'), index=True)
    title = db.Column(db.String(160), nullable=False)
    subject = db.Column(db.String(80), default='')
    instructions = db.Column(db.String(1000), default='')
    questions_json = db.Column(db.Text, nullable=False, default='[]')
    answer_key_json = db.Column(db.Text, nullable=False, default='{}')
    due_at = db.Column(db.DateTime, index=True)
    status = db.Column(db.String(16), nullable=False, default='published', index=True)
    published_at = db.Column(db.DateTime, nullable=False, default=local_now)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    teacher = db.relationship('User', foreign_keys=[teacher_id])




class ZhixuStudentMistake(db.Model):
    """Persistent student-owned mistake book generated only from reviewed objective answers."""
    __tablename__ = 'zhixu_student_mistake'
    __table_args__ = (
        db.UniqueConstraint('student_id', 'assignment_id', 'question_index',
                            name='uq_student_assignment_question_mistake'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_assignment.id'), nullable=False, index=True)
    question_index = db.Column(db.Integer, nullable=False)
    subject = db.Column(db.String(80), nullable=False, default='')
    assignment_title = db.Column(db.String(160), nullable=False, default='')
    question_text = db.Column(db.Text, nullable=False, default='')
    options_json = db.Column(db.Text, nullable=False, default='[]')
    student_answer_json = db.Column(db.Text, nullable=False, default='null')
    correct_answer_json = db.Column(db.Text, nullable=False, default='null')
    explanation = db.Column(db.Text, nullable=False, default='')
    status = db.Column(db.String(16), nullable=False, default='new', index=True)
    review_count = db.Column(db.Integer, nullable=False, default=0)
    note = db.Column(db.String(1000), nullable=False, default='')
    first_seen_at = db.Column(db.DateTime, nullable=False, default=local_now)
    last_seen_at = db.Column(db.DateTime, nullable=False, default=local_now)
    last_reviewed_at = db.Column(db.DateTime, index=True)
    next_review_at = db.Column(db.DateTime, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    assignment = db.relationship('ZhixuSchoolAssignment', foreign_keys=[assignment_id])




class ZhixuStudentLearningPlanItem(db.Model):
    """A student's weekly, reproducible learning-plan task with explicit completion state."""
    __tablename__ = 'zhixu_student_learning_plan_item'
    __table_args__ = (
        db.UniqueConstraint('student_id', 'plan_week', 'source_key',
                            name='uq_student_learning_plan_week_source'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    plan_week = db.Column(db.String(10), nullable=False, index=True)
    source_key = db.Column(db.String(64), nullable=False)
    subject = db.Column(db.String(80), nullable=False, default='')
    knowledge_point = db.Column(db.String(120), nullable=False, default='')
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.String(1000), nullable=False, default='')
    target_minutes = db.Column(db.Integer, nullable=False, default=20)
    priority = db.Column(db.Integer, nullable=False, default=3, index=True)
    status = db.Column(db.String(16), nullable=False, default='todo', index=True)
    source_accuracy = db.Column(db.Float)
    source_attempts = db.Column(db.Integer, nullable=False, default=0)
    due_date = db.Column(db.Date, nullable=False, index=True)
    completed_at = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])


class ZhixuSchoolSubmission(db.Model):
    __tablename__ = 'zhixu_school_submission'
    __table_args__ = (db.UniqueConstraint('assignment_id', 'student_id', name='uq_assignment_student_submission'),)
    id = db.Column(db.Integer, primary_key=True)
    assignment_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_assignment.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    answers_json = db.Column(db.Text, nullable=False, default='{}')
    status = db.Column(db.String(16), nullable=False, default='submitted', index=True)
    submitted_at = db.Column(db.DateTime, nullable=False, default=local_now, index=True)
    score = db.Column(db.Float)
    feedback = db.Column(db.String(1000), default='')
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    reviewed_at = db.Column(db.DateTime)
    assignment = db.relationship('ZhixuSchoolAssignment', foreign_keys=[assignment_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    reviewer = db.relationship('User', foreign_keys=[reviewed_by_id])


# ═══════ 知序 AI · AI 阅卷中心 ═══════
class GradingApiToken(db.Model):
    __tablename__ = 'grading_api_token'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    token_hash = db.Column(db.String(64), unique=True, nullable=False, index=True)
    label = db.Column(db.String(100), default='Chrome 阅卷插件')
    created_at = db.Column(db.DateTime, default=local_now, nullable=False)
    last_used_at = db.Column(db.DateTime)
    revoked_at = db.Column(db.DateTime)
    user = db.relationship('User', foreign_keys=[user_id])


class GradingRecord(db.Model):
    __tablename__ = 'grading_record'
    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    exam = db.Column(db.String(160), default='', index=True)
    subject = db.Column(db.String(100), default='')
    exam_no = db.Column(db.String(80), default='', index=True)
    student_name = db.Column(db.String(100), default='')
    total = db.Column(db.Float, nullable=False, default=0)
    full = db.Column(db.Float, nullable=False, default=0)
    status = db.Column(db.String(30), default='manual', index=True)
    confidence = db.Column(db.Float)
    ai_score = db.Column(db.Float)
    points_json = db.Column(db.Text, default='[]')
    source = db.Column(db.String(30), default='chrome')
    created_at = db.Column(db.DateTime, default=local_now, nullable=False, index=True)
    owner = db.relationship('User', foreign_keys=[owner_id])


class ZhixuParentStudentLink(db.Model):
    """A school-issued, parent-accepted, school-approved guardian relationship."""
    __tablename__ = 'zhixu_parent_student_link'
    __table_args__ = (
        db.UniqueConstraint('parent_user_id', 'student_id', name='uq_parent_student_link'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    parent_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    invite_token_hash = db.Column(db.String(64), unique=True, index=True)
    status = db.Column(db.String(20), nullable=False, default='invited', index=True)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    requested_at = db.Column(db.DateTime)
    approved_at = db.Column(db.DateTime)
    approved_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    parent = db.relationship('User', foreign_keys=[parent_user_id])
    approver = db.relationship('User', foreign_keys=[approved_by_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuSchoolNotice(db.Model):
    """A published school-wide or class-specific message for approved guardians."""
    __tablename__ = 'zhixu_school_notice'
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), index=True)
    author_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    content = db.Column(db.String(3000), nullable=False)
    category = db.Column(db.String(24), nullable=False, default='general')
    status = db.Column(db.String(16), nullable=False, default='published', index=True)
    published_at = db.Column(db.DateTime, nullable=False, default=local_now, index=True)
    expires_at = db.Column(db.DateTime, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    author = db.relationship('User', foreign_keys=[author_id])


class ZhixuSchoolNoticeRead(db.Model):
    """Per-parent read receipt; one receipt per notice and guardian account."""
    __tablename__ = 'zhixu_school_notice_read'
    __table_args__ = (
        db.UniqueConstraint('notice_id', 'parent_user_id', name='uq_school_notice_parent_read'),
    )
    id = db.Column(db.Integer, primary_key=True)
    notice_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_notice.id'), nullable=False, index=True)
    parent_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    read_at = db.Column(db.DateTime, nullable=False, default=local_now)
    notice = db.relationship('ZhixuSchoolNotice', foreign_keys=[notice_id])
    parent = db.relationship('User', foreign_keys=[parent_user_id])


class ZhixuSchoolLeaveRequest(db.Model):
    """Guardian leave request with a teacher review trail and school tenancy scope."""
    __tablename__ = 'zhixu_school_leave_request'
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    parent_user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    start_date = db.Column(db.Date, nullable=False, index=True)
    end_date = db.Column(db.Date, nullable=False, index=True)
    session_name = db.Column(db.String(16), nullable=False, default='full_day')
    leave_type = db.Column(db.String(24), nullable=False, default='other')
    reason = db.Column(db.String(500), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='pending', index=True)
    requested_at = db.Column(db.DateTime, nullable=False, default=local_now, index=True)
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    reviewed_at = db.Column(db.DateTime)
    review_note = db.Column(db.String(500), nullable=False, default='')
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    parent = db.relationship('User', foreign_keys=[parent_user_id])
    reviewer = db.relationship('User', foreign_keys=[reviewed_by_id])


class ZhixuSchoolAttendance(db.Model):
    """School-recorded daily attendance, visible only to approved guardians of that student."""
    __tablename__ = 'zhixu_school_attendance'
    __table_args__ = (
        db.UniqueConstraint('student_id', 'attendance_date', 'session_name',
                            name='uq_school_student_attendance_session'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    attendance_date = db.Column(db.Date, nullable=False, index=True)
    session_name = db.Column(db.String(16), nullable=False, default='full_day')
    status = db.Column(db.String(16), nullable=False, index=True)
    remark = db.Column(db.String(500), nullable=False, default='')
    marked_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    marked_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    marker = db.relationship('User', foreign_keys=[marked_by_id])


class ZhixuSchoolTerm(db.Model):
    """School-owned academic term with bounded dates."""
    __tablename__ = 'zhixu_school_term'
    __table_args__ = (db.UniqueConstraint('school_id', 'name', name='uq_school_term_name'),)
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    academic_year = db.Column(db.String(24), nullable=False, default='')
    start_date = db.Column(db.Date, nullable=False, index=True)
    end_date = db.Column(db.Date, nullable=False, index=True)
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuSchoolSubject(db.Model):
    """School-specific subject catalog."""
    __tablename__ = 'zhixu_school_subject'
    __table_args__ = (db.UniqueConstraint('school_id', 'code', name='uq_school_subject_code'),)
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    code = db.Column(db.String(24), nullable=False)
    name = db.Column(db.String(80), nullable=False)
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuSchoolCourse(db.Model):
    """A subject offering assigned to one class, term and teacher."""
    __tablename__ = 'zhixu_school_course'
    __table_args__ = (
        db.UniqueConstraint('school_id', 'class_id', 'term_id', 'subject_id', name='uq_school_course_offering'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    term_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_term.id'), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_subject.id'), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    course_name = db.Column(db.String(120), nullable=False, default='')
    weekly_periods = db.Column(db.Integer, nullable=False, default=1)
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    term = db.relationship('ZhixuSchoolTerm', foreign_keys=[term_id])
    subject = db.relationship('ZhixuSchoolSubject', foreign_keys=[subject_id])
    teacher = db.relationship('User', foreign_keys=[teacher_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuSchoolTimetableSlot(db.Model):
    """A weekly timetable slot; class and teacher cannot be double-booked."""
    __tablename__ = 'zhixu_school_timetable_slot'
    __table_args__ = (
        db.UniqueConstraint('school_id', 'term_id', 'class_id', 'weekday', 'period_no', 'active_slot_key', name='uq_school_class_timetable_period'),
        db.UniqueConstraint('school_id', 'term_id', 'teacher_id', 'weekday', 'period_no', 'active_slot_key', name='uq_school_teacher_timetable_period'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    course_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_course.id'), nullable=False, index=True)
    term_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_term.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    weekday = db.Column(db.Integer, nullable=False)
    period_no = db.Column(db.Integer, nullable=False)
    starts_at = db.Column(db.String(5), nullable=False)
    ends_at = db.Column(db.String(5), nullable=False)
    room = db.Column(db.String(60), nullable=False, default='')
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    active_slot_key = db.Column(db.Integer, nullable=True, default=1)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    course = db.relationship('ZhixuSchoolCourse', foreign_keys=[course_id])
    term = db.relationship('ZhixuSchoolTerm', foreign_keys=[term_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    teacher = db.relationship('User', foreign_keys=[teacher_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])




class ZhixuSchoolExam(db.Model):
    """A school-owned examination event."""
    __tablename__ = 'zhixu_school_exam'
    __table_args__ = (db.UniqueConstraint('school_id', 'title', 'starts_at', name='uq_school_exam_title_start'),)
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    term_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_term.id'), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False)
    exam_type = db.Column(db.String(40), nullable=False, default='期中考试')
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    ends_at = db.Column(db.DateTime, nullable=False, index=True)
    status = db.Column(db.String(16), nullable=False, default='draft', index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    term = db.relationship('ZhixuSchoolTerm', foreign_keys=[term_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuSchoolExamSubject(db.Model):
    """A scheduled subject paper for a class within an exam."""
    __tablename__ = 'zhixu_school_exam_subject'
    __table_args__ = (
        db.UniqueConstraint('exam_id', 'class_id', 'subject_id', name='uq_school_exam_class_subject'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    subject_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_subject.id'), nullable=False, index=True)
    teacher_id = db.Column(db.Integer, db.ForeignKey('user.id'), index=True)
    starts_at = db.Column(db.DateTime, nullable=False, index=True)
    ends_at = db.Column(db.DateTime, nullable=False)
    duration_minutes = db.Column(db.Integer, nullable=False, default=60)
    max_score = db.Column(db.Float, nullable=False, default=100)
    status = db.Column(db.String(16), nullable=False, default='scheduled', index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    exam = db.relationship('ZhixuSchoolExam', foreign_keys=[exam_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    subject = db.relationship('ZhixuSchoolSubject', foreign_keys=[subject_id])
    teacher = db.relationship('User', foreign_keys=[teacher_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuSchoolExamRoom(db.Model):
    """An examination room and its seat capacity for one exam."""
    __tablename__ = 'zhixu_school_exam_room'
    __table_args__ = (db.UniqueConstraint('exam_id', 'room_name', name='uq_school_exam_room_name'),)
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam.id'), nullable=False, index=True)
    room_name = db.Column(db.String(80), nullable=False)
    location = db.Column(db.String(160), nullable=False, default='')
    capacity = db.Column(db.Integer, nullable=False, default=30)
    status = db.Column(db.String(16), nullable=False, default='active', index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    exam = db.relationship('ZhixuSchoolExam', foreign_keys=[exam_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])


class ZhixuSchoolExamCandidate(db.Model):
    """A student roster and seat assignment scoped to an exam."""
    __tablename__ = 'zhixu_school_exam_candidate'
    __table_args__ = (
        db.UniqueConstraint('exam_id', 'student_id', name='uq_school_exam_candidate'),
        db.UniqueConstraint('exam_id', 'room_id', 'seat_number', name='uq_school_exam_seat'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    class_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_class.id'), nullable=False, index=True)
    room_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam_room.id'), nullable=False, index=True)
    seat_number = db.Column(db.Integer, nullable=False)
    status = db.Column(db.String(16), nullable=False, default='assigned', index=True)
    created_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    exam = db.relationship('ZhixuSchoolExam', foreign_keys=[exam_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    classroom = db.relationship('ZhixuSchoolClass', foreign_keys=[class_id])
    room = db.relationship('ZhixuSchoolExamRoom', foreign_keys=[room_id])
    creator = db.relationship('User', foreign_keys=[created_by_id])




class ZhixuSchoolExamGrade(db.Model):
    """One student's score for one scheduled exam subject."""
    __tablename__ = 'zhixu_school_exam_grade'
    __table_args__ = (
        db.UniqueConstraint('exam_subject_id', 'student_id', name='uq_school_exam_grade_student'),
    )
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam.id'), nullable=False, index=True)
    exam_subject_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam_subject.id'), nullable=False, index=True)
    candidate_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam_candidate.id'), nullable=False, index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    score = db.Column(db.Float, nullable=False)
    max_score = db.Column(db.Float, nullable=False)
    comment = db.Column(db.String(1000), nullable=False, default='')
    status = db.Column(db.String(16), nullable=False, default='draft', index=True)
    entered_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    updated_by_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    published_at = db.Column(db.DateTime, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    updated_at = db.Column(db.DateTime, nullable=False, default=local_now, onupdate=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    exam = db.relationship('ZhixuSchoolExam', foreign_keys=[exam_id])
    exam_subject = db.relationship('ZhixuSchoolExamSubject', foreign_keys=[exam_subject_id])
    candidate = db.relationship('ZhixuSchoolExamCandidate', foreign_keys=[candidate_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    entered_by = db.relationship('User', foreign_keys=[entered_by_id])
    updated_by = db.relationship('User', foreign_keys=[updated_by_id])


class ZhixuSchoolExamGradeAudit(db.Model):
    """Append-only before/after history for grade entry, imports and publication."""
    __tablename__ = 'zhixu_school_exam_grade_audit'
    id = db.Column(db.Integer, primary_key=True)
    school_id = db.Column(db.Integer, db.ForeignKey('zhixu_school.id'), nullable=False, index=True)
    exam_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam.id'), nullable=False, index=True)
    exam_subject_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam_subject.id'), nullable=False, index=True)
    grade_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_exam_grade.id'), index=True)
    student_id = db.Column(db.Integer, db.ForeignKey('zhixu_school_student.id'), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, index=True)
    action = db.Column(db.String(24), nullable=False)
    before_json = db.Column(db.Text, nullable=False, default='{}')
    after_json = db.Column(db.Text, nullable=False, default='{}')
    reason = db.Column(db.String(500), nullable=False, default='')
    created_at = db.Column(db.DateTime, nullable=False, default=local_now)
    school = db.relationship('ZhixuSchool', foreign_keys=[school_id])
    exam = db.relationship('ZhixuSchoolExam', foreign_keys=[exam_id])
    exam_subject = db.relationship('ZhixuSchoolExamSubject', foreign_keys=[exam_subject_id])
    grade = db.relationship('ZhixuSchoolExamGrade', foreign_keys=[grade_id])
    student = db.relationship('ZhixuSchoolStudent', foreign_keys=[student_id])
    actor = db.relationship('User', foreign_keys=[actor_id])


class ZhixuSchemaMigration(db.Model):
    """Version ledger for controlled MySQL schema and one-time data migrations."""
    __tablename__ = 'zhixu_schema_migration'
    revision = db.Column(db.String(128), primary_key=True)
    description = db.Column(db.String(255), nullable=False, default='')
    applied_at = db.Column(db.DateTime, nullable=False, default=local_now)
    source_sha256 = db.Column(db.String(64))


# ═══════ Cross-client account/data synchronization revisions ═══════
def _sync_changed_fields(target):
    state = _sa_inspect(target)
    return {attr.key for attr in state.attrs if attr.history.has_changes()}


def _bump_account_sync(connection, user_ids, security=False):
    ids = {int(value) for value in user_ids if value}
    if not ids:
        return
    values = {'sync_revision': User.sync_revision + 1}
    if security:
        values['security_revision'] = User.security_revision + 1
    connection.execute(User.__table__.update().where(User.id.in_(ids)).values(**values))
    if security:
        now = local_now()
        connection.execute(TrustDevice.__table__.delete().where(TrustDevice.user_id.in_(ids)))
        connection.execute(
            GradingApiToken.__table__.update()
            .where(GradingApiToken.user_id.in_(ids), GradingApiToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )


@_sa_event.listens_for(User, 'before_update')
def _track_user_sync_revision(mapper, connection, target):
    changed = _sync_changed_fields(target)
    ignored = {'last_login', 'login_fail_count', 'locked_until', 'sync_revision', 'security_revision'}
    if not (changed - ignored):
        return
    target.sync_revision = int(target.sync_revision or 1) + 1
    security_fields = {
        'username', 'password_hash', 'password_changed_at', 'role', 'permissions',
        'login_disabled', 'is_active_employee', 'login_totp_secret', 'is_initial_password',
    }
    if changed & security_fields:
        target.security_revision = int(target.security_revision or 1) + 1
        now = local_now()
        connection.execute(TrustDevice.__table__.delete().where(TrustDevice.user_id == target.id))
        connection.execute(
            GradingApiToken.__table__.update()
            .where(GradingApiToken.user_id == target.id, GradingApiToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )


def _student_account_ids(connection, student_ids):
    ids = {int(value) for value in student_ids if value}
    if not ids:
        return set()
    return set(connection.execute(
        _sa_select(ZhixuSchoolStudent.user_id).where(ZhixuSchoolStudent.id.in_(ids))
    ).scalars().all())


def _parent_account_ids(connection, student_ids):
    ids = {int(value) for value in student_ids if value}
    if not ids:
        return set()
    return set(connection.execute(
        _sa_select(ZhixuParentStudentLink.parent_user_id).where(
            ZhixuParentStudentLink.student_id.in_(ids),
            ZhixuParentStudentLink.status == 'active',
        )
    ).scalars().all())


@_sa_event.listens_for(ZhixuSchoolStudent, 'after_insert')
@_sa_event.listens_for(ZhixuSchoolStudent, 'after_delete')
def _sync_student_profile_insert_delete(mapper, connection, target):
    parent_users = _parent_account_ids(connection, [target.id])
    _bump_account_sync(connection, [target.user_id], security=True)
    _bump_account_sync(connection, parent_users, security=True)


@_sa_event.listens_for(ZhixuSchoolStudent, 'after_update')
def _sync_student_profile_update(mapper, connection, target):
    changed = _sync_changed_fields(target)
    if not changed.intersection({
        'school_id', 'class_id', 'user_id', 'student_no', 'display_name', 'status',
        'guardian_consent_verified_at', 'guardian_consent_revoked_at',
    }):
        return
    history = _sa_inspect(target).attrs.user_id.history
    ids = {target.user_id, *history.deleted, *history.added}
    security = bool(changed.intersection({
        'school_id', 'class_id', 'user_id', 'status',
        'guardian_consent_verified_at', 'guardian_consent_revoked_at',
    }))
    _bump_account_sync(connection, ids, security=security)
    parent_security = bool(changed.intersection({'school_id', 'status', 'guardian_consent_verified_at', 'guardian_consent_revoked_at'}))
    _bump_account_sync(connection, _parent_account_ids(connection, [target.id]), security=parent_security)


@_sa_event.listens_for(ZhixuSchoolMembership, 'after_insert')
@_sa_event.listens_for(ZhixuSchoolMembership, 'after_delete')
def _sync_school_membership_insert_delete(mapper, connection, target):
    _bump_account_sync(connection, [target.user_id], security=True)


@_sa_event.listens_for(ZhixuSchoolMembership, 'after_update')
def _sync_school_membership_update(mapper, connection, target):
    changed = _sync_changed_fields(target)
    if not changed.intersection({'school_id', 'user_id', 'role', 'status'}):
        return
    history = _sa_inspect(target).attrs.user_id.history
    ids = {target.user_id, *history.deleted, *history.added}
    _bump_account_sync(connection, ids, security=bool(changed.intersection({'role', 'status'})))


@_sa_event.listens_for(ZhixuParentStudentLink, 'after_insert')
@_sa_event.listens_for(ZhixuParentStudentLink, 'after_delete')
def _sync_parent_link_insert_delete(mapper, connection, target):
    student_users = _student_account_ids(connection, [target.student_id])
    _bump_account_sync(connection, [target.parent_user_id], security=True)
    _bump_account_sync(connection, student_users, security=False)


@_sa_event.listens_for(ZhixuParentStudentLink, 'after_update')
def _sync_parent_link_update(mapper, connection, target):
    changed = _sync_changed_fields(target)
    if not changed.intersection({'school_id', 'student_id', 'parent_user_id', 'status'}):
        return
    state = _sa_inspect(target)
    parent_ids = {target.parent_user_id, *state.attrs.parent_user_id.history.deleted,
                  *state.attrs.parent_user_id.history.added}
    student_ids = {target.student_id, *state.attrs.student_id.history.deleted,
                   *state.attrs.student_id.history.added}
    student_users = _student_account_ids(connection, student_ids)
    _bump_account_sync(connection, parent_ids, security=bool('status' in changed))
    _bump_account_sync(connection, student_users, security=False)


@_sa_event.listens_for(ZhixuSchoolClass, 'after_update')
def _sync_school_class_update(mapper, connection, target):
    changed = _sync_changed_fields(target)
    if not changed.intersection({'name', 'grade', 'status', 'school_id', 'homeroom_teacher_id'}):
        return
    student_ids = connection.execute(
        _sa_select(ZhixuSchoolStudent.id).where(
            ZhixuSchoolStudent.class_id == target.id,
            ZhixuSchoolStudent.school_id == target.school_id,
        )
    ).scalars().all()
    ids = _student_account_ids(connection, student_ids)
    teacher_history = _sa_inspect(target).attrs.homeroom_teacher_id.history
    teacher_ids = {target.homeroom_teacher_id, *teacher_history.deleted, *teacher_history.added}
    ids.update(teacher_ids)
    security = bool(changed.intersection({'status', 'homeroom_teacher_id', 'school_id'}))
    _bump_account_sync(connection, ids, security=security)
    _bump_account_sync(connection, _parent_account_ids(connection, student_ids), security=False)


@_sa_event.listens_for(ZhixuSchool, 'after_update')
def _sync_school_update(mapper, connection, target):
    changed = _sync_changed_fields(target)
    if not changed.intersection({'name', 'status'}):
        return
    member_ids = connection.execute(
        _sa_select(ZhixuSchoolMembership.user_id).where(
            ZhixuSchoolMembership.school_id == target.id,
            ZhixuSchoolMembership.status == 'active',
        )
    ).scalars().all()
    student_ids = connection.execute(
        _sa_select(ZhixuSchoolStudent.id).where(
            ZhixuSchoolStudent.school_id == target.id,
        )
    ).scalars().all()
    student_users = _student_account_ids(connection, student_ids)
    parent_users = _parent_account_ids(connection, student_ids)
    security = 'status' in changed
    _bump_account_sync(connection, {*member_ids, *student_users}, security=security)
    _bump_account_sync(connection, parent_users, security=security)


@_sa_event.listens_for(ZhixuStudentPetProfile, 'after_insert')
@_sa_event.listens_for(ZhixuStudentPetProfile, 'after_update')
@_sa_event.listens_for(ZhixuStudentPetProfile, 'after_delete')
def _sync_pet_profile_change(mapper, connection, target):
    student_users = _student_account_ids(connection, [target.student_id])
    parent_users = _parent_account_ids(connection, [target.student_id])
    _bump_account_sync(connection, {*student_users, *parent_users}, security=False)


@_sa_event.listens_for(ZhixuStudentLearningPlanItem, 'after_insert')
@_sa_event.listens_for(ZhixuStudentLearningPlanItem, 'after_update')
@_sa_event.listens_for(ZhixuStudentLearningPlanItem, 'after_delete')
def _sync_learning_plan_change(mapper, connection, target):
    student_users = _student_account_ids(connection, [target.student_id])
    parent_users = _parent_account_ids(connection, [target.student_id])
    _bump_account_sync(connection, student_users, security=False)
    _bump_account_sync(connection, parent_users, security=False)
