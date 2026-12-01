# -*- coding: utf-8 -*-
"""家庭答题（锁屏答题 LockQuiz 的网页后台）—— 纯逻辑，不碰数据库、不依赖 Flask。

放在单独文件的理由（与 redemption_rules / budget_rules 同一个做法）：
  · 奖励档位、分数口径、配置校验这几件事**只许有一份实现**：网页保存、电脑同步上来、
    回归用例都调这里，不在路由里各写一遍；
  · 不依赖数据库，回归可以直接喂数字验口径（秒级）。

★ 分数口径（2026-09-25 现场）：「90 分的奖励跟 80 分不一样，跟 70 分又不一样；
  低于 70 分（含 69 分）没有奖励，必须达到 70 分」。
  · 分数 = 答对题数 ÷ 作答题数 × 100，**小数一律舍去**（69.9 按 69 算）——
    四舍五入会把 69.5 抬成 70，正好踩在「69 分不给」这条线上；
  · 档位按「最低分」从高到低匹配，分数 ≥ 档位最低分才算进这一档；
  · 家长解锁、休息时间解锁的记录不算分、不给奖励（没答题）。
"""
import hashlib
import hmac
import secrets

GRADES = ["幼儿园小班", "幼儿园中班", "幼儿园大班",
          "一年级", "二年级", "三年级", "四年级", "五年级", "六年级",
          "七年级", "八年级", "九年级"]
ALL_SUBJECTS = ["语文", "数学", "英语", "科学", "道德与法治", "生物", "地理", "历史", "物理", "化学", "语言", "常识"]
DAYS = "一二三四五六日"


def subjects_for(grade):
    """该年级开设、且题库里有题的科目。★ 与电脑端 questions.subjects_for 同一口径（回归比对；见那边的注释）。"""
    try:
        gi = GRADES.index(grade)
    except ValueError:
        return []
    if gi <= 2:
        return ["数学", "语言", "常识"]
    if gi <= 4:
        return ["语文", "数学", "道德与法治", "科学"]
    if gi <= 8:
        return ["语文", "数学", "英语", "科学", "道德与法治"]
    if gi == 9:
        return ["语文", "数学", "英语", "道德与法治", "历史", "地理", "生物"]
    if gi == 10:
        return ["语文", "数学", "英语", "道德与法治", "历史", "地理", "生物", "物理"]
    return ["语文", "数学", "英语", "道德与法治", "历史", "物理", "化学"]


# ═══════════════ 学习进度（2026-09-25） ═══════════════
# 现场：「学习答题根据目前学习情况出题，不出后续没有做的题目」。
# 每个成员一个进度；电脑端按它只出学到的内容（数学题型按教材单元顺序、生字/古诗/单词/拼读课按比例截取）。
# ★ 与电脑端 questions.PROGRESS_CHOICES / progress_value 同一口径（两边各带一份，回归比对）。
PROGRESS_CHOICES = [("auto", "自动（按日期）"), ("s1_start", "上学期·刚开学"), ("s1_mid", "上学期·期中"),
                    ("s1_end", "上学期·期末"), ("s2_start", "下学期·刚开学"), ("s2_mid", "下学期·期中"),
                    ("s2_end", "下学期·期末 / 暑假")]
_PROGRESS_FIXED = {"s1_start": 0.1, "s1_mid": 0.25, "s1_end": 0.5, "s2_start": 0.6, "s2_mid": 0.75, "s2_end": 1.0}


def progress_value(key="auto", today=None):
    """学习进度 → 0~1（整学年）。自动：9/1~1/20 走完上学期，寒假停在 0.5，2/20~6/30 走完下学期，暑假按全年复习。"""
    import datetime as _dt
    if key in _PROGRESS_FIXED:
        return _PROGRESS_FIXED[key]
    d = today or _dt.date.today()
    y = d.year if d.month >= 9 else d.year - 1
    s1, s1e = _dt.date(y, 9, 1), _dt.date(y + 1, 1, 20)
    s2, s2e = _dt.date(y + 1, 2, 20), _dt.date(y + 1, 6, 30)
    if d.month in (7, 8):
        return 1.0
    if d <= s1e:
        p = 0.5 * (d - s1).days / (s1e - s1).days
    elif d < s2:
        p = 0.5
    else:
        p = 0.5 + 0.5 * min(1.0, (d - s2).days / (s2e - s2).days)
    return max(0.05, min(1.0, p))


# ═══════════════ 分数与奖励档位 ═══════════════
DEFAULT_REWARD = {
    "enabled": True,
    "tiers": [
        {"min": 90, "points": 30, "label": "优秀", "prize_id": None},
        {"min": 80, "points": 20, "label": "良好", "prize_id": None},
        {"min": 70, "points": 10, "label": "达标", "prize_id": None},
    ],
    "daily_cap": 3,          # 每个孩子每天最多奖励几次（防止反复答题刷分）
}


def score_of(correct, wrong):
    """一次答题的得分（0~100 整数）。没作答 = None（不是 0 分：0 分是答了全错）。"""
    try:
        c, w = int(correct or 0), int(wrong or 0)
    except (TypeError, ValueError):
        return None
    total = c + w
    if total <= 0 or c < 0 or w < 0:
        return None
    return (c * 100) // total          # 小数舍去：69.9 → 69（见文件头）


def tier_for(score, tiers):
    """分数命中哪一档；没命中（低于最低一档）返回 None。"""
    if score is None:
        return None
    for t in sorted(tiers or [], key=lambda x: -int(x.get("min", 0))):
        if score >= int(t.get("min", 0)):
            return t
    return None


def _int(v, default=None, lo=None, hi=None):
    try:
        n = int(str(v).strip())
    except (TypeError, ValueError):
        return default
    if lo is not None and n < lo:
        return default
    if hi is not None and n > hi:
        return default
    return n


def normalize_reward(raw):
    """校验奖励设置。返回 (干净的设置, 错误列表)。有错误时调用方不保存。"""
    raw = raw or {}
    errs, tiers, seen = [], [], set()
    for i, t in enumerate(raw.get("tiers") or [], 1):
        mn = _int(t.get("min"), None, 0, 100)
        pts = _int(t.get("points"), None, 0, 100000)
        if mn is None:
            errs.append("第 %d 档：最低分要填 0~100 的整数" % i)
            continue
        if pts is None:
            errs.append("第 %d 档：积分要填不小于 0 的整数" % i)
            continue
        if mn in seen:
            errs.append("第 %d 档：最低分 %d 和别的档重复了" % (i, mn))
            continue
        seen.add(mn)
        pid = _int(t.get("prize_id"), None, 1)
        tiers.append({"min": mn, "points": pts, "label": (str(t.get("label") or "").strip() or "%d分以上" % mn)[:20],
                      "prize_id": pid})
    tiers.sort(key=lambda x: -x["min"])
    out = {"enabled": bool(raw.get("enabled", True)), "tiers": tiers,
           "daily_cap": _int(raw.get("daily_cap"), 3, 0, 50),
           # ★ 2026-09-27 现场：「一天重启超过 3 次扣除每次 10 积分」—— 第 (reboot_limit+1) 次起每次扣 reboot_penalty；0 = 不扣
           "reboot_limit": _int(raw.get("reboot_limit"), 3, 0, 20),
           "reboot_penalty": _int(raw.get("reboot_penalty"), 10, 0, 1000)}
    return out, errs


def describe_tiers(tiers):
    """「90~100 分：30 积分；80~89 分：20 积分；70~79 分：10 积分；69 分及以下：无奖励」"""
    ts = sorted(tiers or [], key=lambda x: -x["min"])
    parts, upper = [], 100
    for t in ts:
        rng = "%d~%d 分" % (t["min"], upper) if t["min"] < upper else "%d 分" % upper
        parts.append("%s：%s" % (rng, ("%d 积分" % t["points"]) if t["points"] else "不加积分"))
        upper = t["min"] - 1
    if upper >= 0:
        parts.append("%d 分及以下：无奖励" % upper)
    return "；".join(parts)


PRIZE_KINDS = [("gift", "礼品"), ("snack", "零食"), ("screen", "电脑时间"), ("other", "其他")]


# ═══════════════ 电脑端配置校验（网页改设置时用） ═══════════════
CLIENT_KEYS = ("members", "lock_on_login", "login_mode", "slots", "unlock_minutes", "pass_mode", "pass_rate",
               "block_taskmgr", "block_taskmgr_always", "exempt_users", "pause_date",
               "use_periods", "periods", "lock_outside", "parent_unlock_minutes", "warn_minutes", "screen_off_min", "video_lesson_minutes",
               "holiday_mode", "holiday_start", "holiday_end", "follow_cn_holidays",   # ★ 2026-11-08 原来漏了：家长关「跟国家放假」不生效
               "admin_hash", "salt", "remote_override_until", "force_lock_at",
               "hard_lock_at", "open_now_at",                    # ★ 2026-11-08「立即锁定 / 立即开放」（电脑端 2.80）
               "face_skip_until",                                # ★ 2026-11-09 家长测试：暂时免人脸识别（电脑端 2.83）
               "face_ok_at", "face_ok_member",                   # ★ 2026-11-10 人脸复核「是本人」→ 电脑当作答题通过打开（电脑端 2.91）
               "face_mode", "face_auto", "face_strict", "phonics_on", "lesson_on_wrong", "face_gate", "show_keypad",
               "video_on_wrong",
               "question_seconds", "face_live", "face_ai",      # 2026-09-29：每题限时、活体检测、AI 核对是不是小孩
               "mat_theme",                                      # 2026-10-22 作业资料卡通底色（auto = 每天换）
               "block_video",                                    # 2026-10-24 答题解锁后也不许看视频网站 / 视频软件
               "auto_read", "voice_answer", "ask_teacher")       # 2026-11-08 电脑端 2.79：自动读题、说答案、问 AI 老师

AUTO_READ = {"auto": "按年级（幼儿园~二年级出题就读，三年级起点「朗读题目」才读）", "on": "每道题都自动读", "off": "不自动读（点了才读）"}

# 作业资料 / 听音频页的卡通底色（电脑端 kidtheme.py 画，不联网不下图）：auto = 按日期每天换一套，节日当天换专题
MAT_THEMES = {"auto": "每天自动换（蓝天 / 海底 / 星空 / 森林 / 糖果 / 恐龙 / 热气球轮着来，节日换专题）", "paper": "作业本（和后台、登录页同一个风格）", "cat": "AI 猫猫（猫爪印、小鱼干、毛线球）", "dream": "梦幻星星（星星、爱心、彩虹、小独角兽）", "sky": "蓝天白云", "ocean": "海底世界", "space": "星空",
              "forest": "森林小屋", "candy": "糖果乐园", "dino": "恐龙时代", "balloon": "彩虹热气球"}

PRESET_SCHOOL = [
    {"name": "工作日晚上", "days": [0, 1, 2, 3, 4], "start": "18:30", "end": "20:30",
     "subject_mode": "member", "subjects": [], "count": 0, "requiz_minutes": 0},
    {"name": "周末上午", "days": [5, 6], "start": "09:00", "end": "11:30",
     "subject_mode": "all", "subjects": [], "count": 0, "requiz_minutes": 60},
    {"name": "周末下午", "days": [5, 6], "start": "14:30", "end": "17:00",
     "subject_mode": "all", "subjects": [], "count": 0, "requiz_minutes": 60},
]


def _hm(s):
    try:
        h, m = str(s).strip().split(":")
        h, m = int(h), int(m)
        if 0 <= h <= 23 and 0 <= m <= 59:
            return "%02d:%02d" % (h, m)
    except (ValueError, AttributeError):
        pass
    return None


def normalize_member(m):
    errs = []
    name = str(m.get("name") or "").strip()[:20]
    grade = m.get("grade")
    if not name:
        errs.append("成员姓名不能为空")
    if grade not in GRADES:
        errs.append("「%s」的年级不对" % (name or "?"))
        grade = "三年级"
    allowed = subjects_for(grade)
    subs = [s for s in (m.get("subjects") or []) if s in allowed]
    if not subs:
        subs = ["数学", "常识"] if GRADES.index(grade) <= 2 else (["语文", "数学"] if GRADES.index(grade) <= 4
                                                                 else ["语文", "数学", "英语"])
    return {"name": name, "grade": grade, "subjects": subs,
            "count": _int(m.get("count"), 10, 1, 50),
            "windows_user": str(m.get("windows_user") or "").strip()[:40],
            "progress": m.get("progress") if m.get("progress") in dict(PROGRESS_CHOICES) else "auto",
            "region": str(m.get("region") or "").strip()[:40],
            "school": str(m.get("school") or "").strip()[:40], "class_name": str(m.get("class_name") or "").strip()[:20],
            "books": _normalize_books(m.get("books"), grade, errs)}, errs


def _normalize_books(books, grade, errs):
    """按课本页码出题的设置：{科目: {book, page, preview}}。书要在目录里、而且是这个年级的；页码 0~300、预习 0~20 页。"""
    try:
        import lq_textbooks as _TB
    except ImportError:                              # 引擎文件缺失时不拦保存（只是不能按页码出题）
        return {}
    out = {}
    _all = _TB.all_books()                           # 内置 + 后台导入的（调用方先装好 EXTRA）
    for subj, v in (books or {}).items():
        if not isinstance(v, dict) or not v.get("book"):
            continue
        if v["book"] == "-":                         # ★ 2026-09-28 明确「不按课本」（和「没选 = 跟随地区默认」区分开）
            out[subj] = {"book": "-"}
            continue
        b = _all.get(v["book"])
        if not b or b["grade"] != grade or b["subject"] != subj:
            errs.append("%s 的课本和年级/科目对不上，请重新选" % subj)
            continue
        out[subj] = {"book": v["book"], "page": _int(v.get("page"), 0, 0, 300), "preview": _int(v.get("preview"), 1, 0, 20)}
    return out


def normalize_period(p):
    errs = []
    st, en = _hm(p.get("start")), _hm(p.get("end"))
    if not st or not en:
        errs.append("时段「%s」的时间格式不对（写成 18:30）" % (p.get("name") or ""))
        st, en = st or "18:30", en or "20:30"
    elif st >= en:
        errs.append("时段「%s」的结束时间要晚于开始时间（不支持跨过半夜）" % (p.get("name") or ""))
    days = sorted({d for d in (_int(x, None, 0, 6) for x in (p.get("days") or [])) if d is not None})
    if not days:
        errs.append("时段「%s」至少选一天" % (p.get("name") or ""))
    mode = p.get("subject_mode") if p.get("subject_mode") in ("member", "all", "custom") else "member"
    subs = [s for s in (p.get("subjects") or []) if s in ALL_SUBJECTS]
    if mode == "custom" and not subs:
        errs.append("时段「%s」选了“指定科目”却没勾科目" % (p.get("name") or ""))
    return {"name": str(p.get("name") or "").strip()[:20], "days": days, "start": st, "end": en,
            "subject_mode": mode, "subjects": subs, "count": _int(p.get("count"), 0, 0, 50),
            "requiz_minutes": _int(p.get("requiz_minutes"), 0, 0, 600)}, errs


def normalize_config(raw, base=None):
    """把网页提交的设置合进 base（电脑当前的配置），返回 (新配置, 错误列表)。
    ★ 只动 CLIENT_KEYS 里的键：电脑端将来加的新键（网页还不认识的）原样保留，不会被网页一存就抹掉。"""
    cfg = dict(base or {})
    raw = raw or {}
    errs = []
    if "members" in raw:
        ms, names = [], set()
        for m in raw.get("members") or []:
            nm, e = normalize_member(m)
            errs += e
            if nm["name"] in names:
                errs.append("成员「%s」重名了" % nm["name"])
            names.add(nm["name"])
            ms.append(nm)
        cfg["members"] = ms
    if "periods" in raw:
        ps = []
        for p in raw.get("periods") or []:
            np_, e = normalize_period(p)
            errs += e
            ps.append(np_)
        cfg["periods"] = ps
    for k in ("lock_on_login", "block_taskmgr", "block_taskmgr_always", "use_periods", "lock_outside", "holiday_mode", "block_video",
              "follow_cn_holidays"):
        if k in raw:
            cfg[k] = bool(raw[k])
    if "login_mode" in raw:
        cfg["login_mode"] = raw["login_mode"] if raw["login_mode"] in ("daily", "every") else "daily"
    if "pass_mode" in raw:
        cfg["pass_mode"] = raw["pass_mode"] if raw["pass_mode"] in ("all_correct", "rate") else "all_correct"
    for k, lo, hi, dv in (("pass_rate", 10, 100, 80), ("unlock_minutes", 0, 600, 0),
                          ("parent_unlock_minutes", 5, 600, 60), ("warn_minutes", 0, 30, 5),
                          ("screen_off_min", 0, 60, 5),
                          ("video_lesson_minutes", 0, 20, 10),
                          ("question_seconds", 0, 600, 60)):     # ★ 2026-09-29 每题限时（秒，0 = 不限时）：时间到按答错算  # 英语视频课：每天第一次解锁先上几分钟（0 = 不上）     # 锁屏没人操作几分钟后关摄像头、关显示器（0 = 不关）
        if k in raw:
            cfg[k] = _int(raw[k], dv, lo, hi)
    for k in ("holiday_start", "holiday_end", "pause_date"):
        if k in raw:
            v = str(raw[k] or "").strip()
            if v and not (len(v) == 10 and v[4] == "-" and v[7] == "-"):
                errs.append("日期格式不对：%s（写成 2026-07-10）" % v)
                v = ""
            cfg[k] = v
    if "face_mode" in raw:
        cfg["face_mode"] = raw["face_mode"] if raw["face_mode"] in ("off", "photo", "verify") else "off"
    if "face_strict" in raw:
        cfg["face_strict"] = raw["face_strict"] if raw["face_strict"] in ("loose", "normal", "strict") else "normal"
    if "mat_theme" in raw:
        cfg["mat_theme"] = raw["mat_theme"] if raw["mat_theme"] in MAT_THEMES else "auto"
    if "auto_read" in raw:                             # 自动读题：auto = 二年级及以下自动读（字还认不全），三年级起点了才读
        cfg["auto_read"] = raw["auto_read"] if raw["auto_read"] in AUTO_READ else "auto"
    for k in ("face_auto", "phonics_on", "lesson_on_wrong", "face_gate", "show_keypad", "video_on_wrong", "face_live", "face_ai",
              "voice_answer", "ask_teacher"):
        if k in raw:
            cfg[k] = bool(raw[k])
    if raw.get("exempt_users") is not None:           # 表单里没有这一项（如 iPad 设备）就不动原值
        v = raw["exempt_users"]
        if isinstance(v, str):
            v = v.replace("，", ",").split(",")
        cfg["exempt_users"] = [str(u).strip() for u in v if str(u).strip()]
    return cfg, errs


# ═══════════════ 电脑配对与密钥 ═══════════════
_PAIR_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"      # 去掉 0/O、1/I 这类看错的字符


def new_pair_code():
    return "".join(secrets.choice(_PAIR_ALPHABET) for _ in range(8))


def new_device_key():
    return secrets.token_urlsafe(32)


def key_hash(raw):
    return hashlib.sha256((raw or "").encode("utf-8")).hexdigest()


def hash_parent_password(pwd):
    """与电脑端 config.set_password 同一算法（PBKDF2-SHA256，12 万次，16 字节盐）。
    网页上改「家长解锁密码」时在服务端算好哈希下发 —— 明文不落库、不下发。"""
    salt = secrets.token_hex(16)
    h = hashlib.pbkdf2_hmac("sha256", pwd.encode("utf-8"), bytes.fromhex(salt), 120000).hex()
    return salt, h


def clean_record(r):
    """电脑上传的一条答题记录 → 入库字段；不合格返回 None（不入库，也不报错卡住同步）。"""
    if not isinstance(r, dict):
        return None
    t = str(r.get("time") or "")[:19]
    if len(t) < 16:
        return None
    return {"time": t, "win_user": str(r.get("win_user") or "")[:60], "member": str(r.get("member") or "")[:40],
            "grade": str(r.get("grade") or "")[:20], "reason": str(r.get("reason") or "")[:60],
            "result": str(r.get("result") or "")[:20], "correct": _int(r.get("correct"), 0, 0, 10000),
            "wrong": _int(r.get("wrong"), 0, 0, 10000), "wrongs": (r.get("wrongs") or [])[:50]}


# ═══════════════ 摄像头人脸核验（2026-09-25） ═══════════════
# 现场：「人脸核验判为存疑（没人、多人、不像本人）时 —— 推送后台给管理员判断，或者增加开关自动判断」。
# 判定在孩子电脑本地做（离线人脸模型），电脑只上报结论；怎么处理（发分/暂扣/作废）只在这里定一次。
FACE_VERDICTS = {
    "ok": "是本人", "mismatch": "不像本人", "none": "没拍到人", "multi": "多个人",
    "ambiguous": "拿不准", "no_camera": "没有摄像头/打不开", "photo": "已拍照（未核验）", "off": "未开启",
    "unverified": "无法确认（普通识别）",
    "adult": "疑似大人代答（AI 看出不是小孩）",   # 2026-09-29 现场：「我去都能识别成本人」→ AI 核对是不是小孩   # 2026-09-27：电脑没用上深度识别时不再报「是本人」，照片留证、积分等家长确认
}
FACE_MODES = [("off", "关闭"), ("photo", "拍照留证（不核验）"), ("verify", "人脸核验")]


def face_decision(face_mode, verdict, auto):
    """一次答题的人脸结论 → 奖励怎么处理：pass 照常发 / hold 暂扣等人工复核 / void 作废。

    · 关闭、只拍照留证：一律 pass（照片只是证据，不拿来卡积分）；
    · 人脸核验 + 人工复核（auto=False，默认）：只有「是本人」直接发，其余全部 hold 推送后台；
    · 人脸核验 + 自动判断（auto=True）：是本人 → 发；明显不像/没人 → 作废（事后可改判）；
      多人、拿不准、摄像头打不开 → 仍 hold 给人看（这几种机器判不准，不能替人拍板）。
    ★ 摄像头打不开不能算「是本人」：否则拔掉摄像头就绕过去了。"""
    if face_mode != "verify":
        return "pass"
    if verdict == "ok":
        return "pass"
    if auto and verdict in ("mismatch", "none", "adult"):
        return "void"
    return "hold"


# ═══════════════ 自然拼读课目录（2026-09-25） ═══════════════
# 现场：「三年级很多英语学生无法自然拼读」。课程内容与动画在电脑端 phonics.py；
# 这里只放课目录（键 + 标题），网页上传视频时用来「挂到某一课」。★ 键与电脑端必须一致（回归比对）。
PHONICS_LESSONS = [
    ("letters_1", "字母发音 ①：a b c d e f g"),
    ("letters_2", "字母发音 ②：h i j k l m n"),
    ("letters_3", "字母发音 ③：o p q r s t u"),
    ("letters_4", "字母发音 ④：v w x y z"),
    ("short_a", "短元音 a：cat bag map"),
    ("short_e", "短元音 e：bed pen red"),
    ("short_i", "短元音 i：pig six big"),
    ("short_o", "短元音 o：dog box hot"),
    ("short_u", "短元音 u：cup bus sun"),
    ("digraphs", "字母组合 sh ch th ck"),
    ("magic_e", "不发音的 e：cake bike home cute"),
    ("vowel_teams", "元音组合 ee ea oo ai"),
]


# ═══════════════ 电脑端远程更新（2026-09-25） ═══════════════
# 现场：「每次更新都需要更改 LockQuiz 包吗？是否可以远程直接下达更新」。
# 更新包 = 平铺的 .py + manifest.json（每个文件 sha256）。★ 与电脑端 updater.check_zip 同一口径。
# ⚠ 发布更新 = 在所有已配对电脑上以 SYSTEM 身份运行这份代码 —— 只给有「全局设置」权限的人，并记操作日志。
import io as _io
import json as _json
import re as _re
import zipfile as _zipfile

_UPD_NAME = _re.compile(r"^[A-Za-z0-9_]+\.(py|json)$")
_UPD_VER = _re.compile(r"^[0-9A-Za-z][0-9A-Za-z._-]{0,19}$")


def check_update_zip(data):
    """返回 (版本, 文件数, 错误说明)；有错误说明就不能发布。"""
    try:
        zf = _zipfile.ZipFile(_io.BytesIO(data))
    except _zipfile.BadZipFile:
        return None, 0, "不是 zip 文件"
    names = zf.namelist()
    bad = [n for n in names if not _UPD_NAME.match(n)]
    if bad:
        return None, 0, "包里有不允许的文件/路径：%s" % "、".join(bad[:5])
    if "manifest.json" not in names or "lqmain.py" not in names:
        return None, 0, "缺 manifest.json 或 lqmain.py（不是锁屏答题的更新包）"
    try:
        man = _json.loads(zf.read("manifest.json").decode("utf-8"))
    except ValueError:
        return None, 0, "manifest.json 不是合法 JSON"
    ver = str(man.get("version") or "")
    if not _UPD_VER.match(ver):
        return None, 0, "版本号不合法：%r" % ver
    files = man.get("files") or {}
    for fn in names:
        if fn != "manifest.json" and files.get(fn) != hashlib.sha256(zf.read(fn)).hexdigest():
            return None, 0, "文件 %s 的校验值和 manifest 对不上" % fn
    if set(files) != set(n for n in names if n != "manifest.json"):
        return None, 0, "manifest 列的文件和包里的不一致"
    return ver, len(files), ""


def version_tuple(v):
    return tuple(int(x) if x.isdigit() else 0 for x in _re.split(r"[.-]", str(v or "0")))


def version_newer(a, b):
    """a 比 b 新吗（按点分数字比）。"""
    return version_tuple(a) > version_tuple(b)


# ═══════════════ 其他地区教材目录导入（2026-09-25） ═══════════════
# 现场：「题库需要可以切换别的省份、市区、县来出题目」。内置只有家长拍过目录的三本；别的版本用 CSV 导入：
#   目录 CSV：课本名称,科目,年级,册,单元名称,起始页,内置题型（多个用 | 分隔，可空）
#   题目 CSV：课本名称,单元名称,题目,答案,选项（用 | 分隔；填空题留空）,解析
BOOK_CSV_HEAD = ["课本名称", "科目", "年级", "册", "单元名称", "起始页", "内置题型"]
ITEM_CSV_HEAD = ["课本名称", "单元名称", "题目", "答案", "选项", "解析"]


def decode_csv(raw):
    """Excel 在中文 Windows 上存的 CSV 是 GBK，WPS/新 Excel 是 UTF-8（可能带 BOM）—— 都认。"""
    for enc in ("utf-8-sig", "gbk"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return None


def _csv_rows(text, head):
    import csv as _csv
    import io as _io2
    rows = list(_csv.reader(_io2.StringIO(text)))
    if not rows or [c.strip() for c in rows[0][:len(head)]] != head:
        return None
    return [[c.strip() for c in r] + [""] * (len(head) - len(r)) for r in rows[1:] if any(c.strip() for c in r)]


def parse_book_csv(text, topic_keys):
    """目录 CSV → ({课本名称: {title,subject,grade,term,units:[...]}}, 错误列表)。单元按起始页排序。"""
    rows = _csv_rows(text or "", BOOK_CSV_HEAD)
    if rows is None:
        return {}, ["表头不对：第一行必须是 " + ",".join(BOOK_CSV_HEAD) + "（可先下载模板）"]
    books, errs = {}, []
    for n, r in enumerate(rows, start=2):
        title, subj, grade, term, unit, page, topics = r[:7]
        if not title or not unit:
            errs.append("第 %d 行：课本名称、单元名称不能空" % n)
            continue
        if subj not in ALL_SUBJECTS:
            errs.append("第 %d 行：科目「%s」不认识（可用：%s）" % (n, subj, "、".join(ALL_SUBJECTS)))
            continue
        if grade not in GRADES:
            errs.append("第 %d 行：年级「%s」不认识（写法如：三年级、幼儿园大班）" % (n, grade))
            continue
        if not page.isdigit() or not 0 < int(page) <= 400:
            errs.append("第 %d 行：起始页要写 1~400 的数字" % n)
            continue
        tks = [t.strip() for t in topics.replace("｜", "|").split("|") if t.strip()]
        bad = [t for t in tks if t not in topic_keys]
        if bad:
            errs.append("第 %d 行：内置题型「%s」不认识（见模板说明）" % (n, "、".join(bad)))
            continue
        b = books.setdefault(title, {"title": title[:80], "subject": subj, "grade": grade,
                                     "term": term if term in ("上", "下") else "上", "units": []})
        if (b["subject"], b["grade"]) != (subj, grade):
            errs.append("第 %d 行：同一本「%s」的科目/年级前后不一致" % (n, title))
            continue
        b["units"].append({"key": "u%d" % (len(b["units"]) + 1), "title": unit[:60], "page": int(page), "topics": tks})
    for b in books.values():
        b["units"].sort(key=lambda u: u["page"])
    return books, errs


def parse_item_csv(text, books):
    """题目 CSV → 按 (课本名称, 单元名称) 挂到已导入的单元上。返回 (加上的题数, 错误列表)。books 会被就地修改。"""
    rows = _csv_rows(text or "", ITEM_CSV_HEAD)
    if rows is None:
        return 0, ["表头不对：第一行必须是 " + ",".join(ITEM_CSV_HEAD) + "（可先下载模板）"]
    added, errs = 0, []
    for n, r in enumerate(rows, start=2):
        title, unit, q, a, opts, exp = r[:6]
        b = books.get(title)
        u = next((x for x in (b or {}).get("units", []) if x["title"] == unit), None)
        if u is None:
            errs.append("第 %d 行：找不到课本「%s」的单元「%s」（要先导入目录）" % (n, title, unit))
            continue
        if not q or not a:
            errs.append("第 %d 行：题目和答案不能空" % n)
            continue
        o = [x.strip() for x in opts.replace("｜", "|").split("|") if x.strip()]
        if o and a not in o:
            o.append(a)
        if o and len(o) < 2:
            errs.append("第 %d 行：选择题至少要两个选项" % n)
            continue
        u.setdefault("items", []).append({"t": q[:200], "a": a[:80], "o": o[:6], "e": exp[:300]})
        added += 1
    return added, errs


def region_book(rules, region, grade, subject, books):
    """地区默认课本：规则里地区写得越具体（县 > 市 > 省）越优先；只返回这个年级这一科的书。"""
    best, blen = None, -1
    _me = "".join((region or "").split())                  # 「江西省 南昌市」和「江西省南昌市」算同一个
    for rl in rules or []:
        rg, bk = "".join(str(rl.get("region") or "").split()), rl.get("book")
        b = books.get(bk)
        if rg and b and _me.startswith(rg) and b["grade"] == grade and b["subject"] == subject and len(rg) > blen:
            best, blen = bk, len(rg)
    return best


# ═══════════════ 错题本（2026-09-25） ═══════════════
# 现场：「学生做错了需要把错题集中起来，再给学生做；多次还是不过，可以提示几次；题目有些真的很难，可以做点提示」。
# 规则只在这里：错一次 → 错题次数 +1、连对清零；重练答对 → 连对 +1；连对 MASTER_STREAK 次 → 已掌握（移出错题本）。
# 错到 HARD_TIMES 次算「难题」：出题时直接给提示（解题方法，答案遮住 —— 遮答案在题库引擎 questions.mask_answer）。
MASTER_STREAK = 2
HARD_TIMES = 2
RETRY_SHARE = 0.3            # 每次答题里错题重练占的比例（有错题时）


def qkey(subject, text, answer):
    """一道题的身份：科目 + 题面 + 答案（同一道题再出现能认出来）。"""
    return hashlib.sha1(("%s|%s|%s" % (subject, text, answer)).encode("utf-8")).hexdigest()[:16]


SR_STEPS = (1, 2, 4, 7, 15)      # ★ 2026-10-16 间隔复习：答对后隔几天再出（天）
SR_SAME_DAY_H = 20               # 两次答对间隔不到这么多小时，不算「又一次连对」（同一天反复刷不算掌握）
SR_MASTER_RECHECK_D = 30         # 掌握后多少天抽查一次


def sr_next(interval_d, ok):
    """→ 下一次复习间隔（天）。答错归零（马上再练）；答对走到下一档。"""
    if not ok:
        return 0
    cur = int(interval_d or 0)
    for s in SR_STEPS:
        if s > cur:
            return s
    return SR_STEPS[-1]


def wrong_update(wrong_times, right_streak, ok):
    """→ (错题次数, 连对次数, 是否已掌握)。"""
    wrong_times, right_streak = int(wrong_times or 0), int(right_streak or 0)
    if ok:
        right_streak += 1
    else:
        wrong_times, right_streak = wrong_times + 1, 0
    return wrong_times, right_streak, right_streak >= MASTER_STREAK


# ═══════════════ AI 改作业（2026-09-26 现场） ═══════════════
# 「前台分区：做题、AI 智能改作业、作业打卡」。孩子拍写完的作业 → 视觉大模型逐题认出题目和孩子写的答案 →
#   · 数学计算题：AI 只负责「认」，对错由下面的 calc_value 精确重算判定（AI 算错不会误判孩子）；
#   · 其他题：用 AI 的判断，标「AI 批改」，家长可在后台一键改判。
HW_PROMPT = (
    "你是小学老师，正在批改孩子拍照上传的作业。请逐题识别，只输出一个 JSON 对象，不要任何其他文字：\n"
    '{"subject": "数学/语文/英语/其他", "topics": ["今天作业涉及的知识点，如 两位数乘一位数、第18课生字"],\n'
    ' "items": [{"no": 题号, "question": "题目原文", "student_answer": "孩子写的答案（看不清写 ?）",\n'
    '            "kind": "calc 或 fill 或 choice 或 other", "expression": "如果是纯计算题，写算式，如 16×96，否则空",\n'
    '            "correct_answer": "正确答案", "is_correct": true 或 false, "explain": "错了的话，一两句话讲怎么做"}]}\n'
    "要求：只批改照片里能看清的题；孩子没写答案的题 is_correct 为 false、student_answer 为空；"
    "计算题的 expression 只用数字和 + - × ÷ ( ) 以及小数点、分数线 /；不要编造照片里没有的题。")


def parse_ai_json(text):
    """从大模型回复里抠出 JSON（常见：包在 ```json ``` 里、前后带说明文字）。解析不了返回 None。"""
    t = str(text or "").strip()
    m = _re.search(r"```(?:json)?\s*(\{.*\})\s*```", t, _re.S)
    if m:
        t = m.group(1)
    i, j = t.find("{"), t.rfind("}")
    if i < 0 or j <= i:
        return None
    try:
        return _json.loads(t[i:j + 1])
    except ValueError:
        return None


def calc_value(expr):
    """精确计算小学算式（整数、小数、分数，+ - × ÷ 和括号），返回 Fraction；看不懂返回 None。不用 eval。"""
    from fractions import Fraction
    s = str(expr or "").replace("x", "×").replace("X", "×").replace("*", "×").replace("/", "÷") \
        .replace("（", "(").replace("）", ")").replace("＋", "+").replace("－", "-").replace(" ", "")
    s = _re.sub(r"=.*$", "", s)
    toks = _re.findall(r"\d+\.\d+|\d+|[+\-×÷()]", s)
    if not toks or "".join(toks) != s or len(toks) > 60:
        return None
    pos = [0]

    def peek():
        return toks[pos[0]] if pos[0] < len(toks) else None

    def take():
        pos[0] += 1
        return toks[pos[0] - 1]

    def atom():
        t = peek()
        if t == "(":
            take()
            v = expr_()
            if take() != ")":
                raise ValueError
            return v
        if t == "-":
            take()
            return -atom()
        if t is None or not _re.match(r"\d", t):
            raise ValueError
        return Fraction(take())

    def term():
        v = atom()
        while peek() in ("×", "÷"):
            op, r = take(), atom()
            if op == "÷" and r == 0:
                raise ValueError
            v = v * r if op == "×" else v / r
        return v

    def expr_():
        v = term()
        while peek() in ("+", "-"):
            op, r = take(), term()
            v = v + r if op == "+" else v - r
        return v
    try:
        v = expr_()
        return v if pos[0] == len(toks) else None
    except (ValueError, IndexError, ZeroDivisionError):
        return None


def num_equal(ans, value):
    """孩子写的答案和精确值相等吗（认 12、12.0、3/4、0.75；「5……2」这种有余数的不在这里判）。"""
    from fractions import Fraction
    a = str(ans or "").strip().replace(" ", "")
    if not a or value is None:
        return False
    try:
        if "/" in a:
            n, d = a.split("/", 1)
            return Fraction(int(n), int(d)) == value
        return Fraction(a) == value
    except (ValueError, ZeroDivisionError):
        return False


def fmt_value(v):
    """Fraction → 孩子习惯的写法：整数、有限小数，否则分数。"""
    if v is None:
        return ""
    if v.denominator == 1:
        return str(v.numerator)
    d = v.denominator
    for p in (2, 5):
        while d % p == 0:
            d //= p
    if d == 1:
        return ("%.10f" % float(v)).rstrip("0").rstrip(".")
    return "%d/%d" % (v.numerator, v.denominator)


def grade_items(items):
    """AI 给的逐题结果 → 最终结果：计算题用 calc_value 重算覆盖 AI 的判断（标 verified）；返回 (items, 对的题数, 总题数)。"""
    out, right = [], 0
    for it in (items or [])[:60]:
        if not isinstance(it, dict):
            continue
        q = {k: str(it.get(k) if it.get(k) is not None else "")[:300] for k in
             ("question", "student_answer", "kind", "expression", "correct_answer", "explain")}
        q["no"] = str(it.get("no") or len(out) + 1)[:8]
        q["is_correct"] = bool(it.get("is_correct"))
        q["verified"] = False
        v = calc_value(q["expression"]) if q["kind"] == "calc" or q["expression"] else None
        if v is not None:
            q["correct_answer"] = fmt_value(v)
            q["is_correct"] = num_equal(q["student_answer"], v)
            q["verified"] = True                                  # 程序重算过，不靠 AI
        right += q["is_correct"]
        out.append(q)
    return out, right, len(out)


# ═══════════════ 每日视频打卡（2026-09-26 现场第二期） ═══════════════
# 「每日打卡：朗读背诵课文古诗、英语跟读背单词、运动（跳绳、仰卧起坐）、其他（练琴、手工）；
#   打卡视频可以在网页端下载；AI 对视频打卡内容识别打分是否正确」。
CHECKIN_KINDS = [("read_cn", "朗读 / 背诵（语文）"), ("read_en", "英语跟读 / 背单词"), ("dictation", "英语听写（按课本单词）"), ("dict_cn", "语文默写（按课本生字）"), ("sport", "运动"), ("other", "其他（练琴、手工等）")]
CHECKIN_PASS = 60                        # 达标线：朗读准确率 ≥ 60 分发积分


def _read_units(text, lang):
    """朗读比对的单位：中文按字（只留汉字和数字）、英文按词（小写、去标点）。"""
    t = str(text or "")
    if lang == "en":
        return _re.findall(r"[a-z0-9']+", t.lower())
    return _re.findall(r"[\u4e00-\u9fff0-9]", t)


def read_score(target, heard, lang="zh"):
    """原文 vs 语音识别出来的文字：逐字（英文逐词）对齐。返回
    {score: 0~100 读对的比例, total, matched, missed: [原文里漏读/读错的片段], extra: [多读的片段]}。"""
    import difflib
    a, b = _read_units(target, lang), _read_units(heard, lang)
    if not a:
        return {"score": 0, "total": 0, "matched": 0, "missed": [], "extra": []}
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    matched, missed, extra = 0, [], []
    sep = " " if lang == "en" else ""
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            matched += i2 - i1
        else:
            if i2 > i1:
                missed.append(sep.join(a[i1:i2]))
            if j2 > j1:
                extra.append(sep.join(b[j1:j2]))
    return {"score": int(round(100.0 * matched / len(a))), "total": len(a), "matched": matched,
            "missed": missed[:30], "extra": extra[:30]}


def media_sig(secret, cid, expires):
    """给识别服务用的限时签名链接（视频要让阿里的服务器取得到，但不能谁都能下）。"""
    return hmac.new(str(secret).encode("utf-8"), ("ck:%s:%s" % (cid, expires)).encode("utf-8"),
                    hashlib.sha256).hexdigest()[:32]


# ═══════ 课本截图 / PDF → AI 自动生成教材目录（2026-09-27 现场：「两种方案都做吧」）═══════
# 家长在国家中小学智慧教育平台登录后看书：截目录页、书后生字表 / 单词表几页上传；或上传自己保存的整本 PDF（取前后几页）。
# AI 读出：书名 / 科目 / 年级 / 上下册、单元（标题 + 起始页 + 数学题型）、生字（字 + 拼音 + 第几单元）、单词（英 + 中 + 第几单元）。
# 生成的课本与 CSV 导入同一格式；生字 / 单词变成单元题目。家长预览后再确认导入。
def book_ai_prompt(topic_names):
    tl = "；".join("%s=%s" % (k, v) for k, v in list(topic_names.items())[:80])
    return (
        "这些是小学/初中课本的目录页、生字表（写字表/识字表）、单词表（词汇表）的截图或文字。请读出来，只输出一个 JSON，不要任何其他文字：\n"
        '{"title": "如 语文三年级上册", "subject": "语文/数学/英语/道德与法治/科学 之一", "grade": "如 三年级", "term": "上 或 下",\n'
        ' "units": [{"no": 单元序号, "title": "单元标题，如 第一单元 或 Unit 1 Hello!", "page": 起始页码数字, "topics": ["只能从下面题型键里选，数学才填"]}],\n'
        ' "chars": [{"char": "单个汉字", "pinyin": "带声调拼音", "unit": 所在单元序号}],\n'
        ' "words": [{"en": "英文单词或短语", "zh": "中文意思", "unit": 所在单元序号}]}\n'
        "要求：页码写课本上印的页码；没看到的部分给空数组；只写截图里真有的内容，不要编造。生字只收写字表 / 识字表里的字。\n"
        "数学题型键（topics 只能用这些键）：" + tl)


def _pinyin_ok(p):
    return bool(p) and len(p) <= 12 and _re.fullmatch(r"[a-zA-Züāáǎàōóǒòēéěèīíǐìūúǔùǖǘǚǜńňǹ]+", p) is not None


def build_book_from_ai(d, topic_keys):
    """AI 读出的 JSON → (课本 dict，与 parse_book_csv 同格式；提示列表)。拿不准的地方丢掉并提示，不硬塞。"""
    import random as _rb
    notes = []
    if not isinstance(d, dict):
        return None, ["AI 没读出内容"]
    title = str(d.get("title") or "").strip()[:80]
    subj = str(d.get("subject") or "").strip()
    grade = str(d.get("grade") or "").strip()
    term = str(d.get("term") or "上").strip()
    if not title or subj not in ALL_SUBJECTS or grade not in GRADES:
        return None, ["没读出书名 / 科目 / 年级（读到：%s / %s / %s）—— 请把封面或目录页一起截上" % (title or "?", subj or "?", grade or "?")]
    units, seen = [], set()
    for u in d.get("units") or []:
        try:
            no, page = int(u.get("no") or len(units) + 1), int(u.get("page"))
        except (TypeError, ValueError):
            notes.append("单元「%s」没读到起始页，跳过" % (u.get("title") or "?"))
            continue
        ut = str(u.get("title") or "").strip()[:60]
        if not ut or not 0 < page <= 400 or no in seen:
            continue
        seen.add(no)
        tks = [t for t in (u.get("topics") or []) if t in topic_keys] if subj == "数学" else []
        units.append({"key": "u%d" % no, "no": no, "title": ut, "page": page, "topics": tks})
    if not units:
        return None, ["没读出单元目录 —— 请上传目录页"]
    units.sort(key=lambda x: x["page"])
    by_no = {u["no"]: u for u in units}
    chars = [c for c in d.get("chars") or [] if isinstance(c, dict) and len(str(c.get("char") or "")) == 1
             and _re.fullmatch(r"[\u4e00-\u9fff]", str(c.get("char"))) and _pinyin_ok(str(c.get("pinyin") or "").strip())]
    words = [w for w in d.get("words") or [] if isinstance(w, dict) and _re.fullmatch(r"[A-Za-z][A-Za-z '\-.?!]{0,40}", str(w.get("en") or "").strip())
             and str(w.get("zh") or "").strip()]
    rnd = _rb.Random(title)
    pys = sorted({str(c["pinyin"]).strip() for c in chars})
    zhs = sorted({str(w["zh"]).strip()[:20] for w in words})
    ens = sorted({str(w["en"]).strip() for w in words})

    def opts(ans, pool):
        o = [x for x in pool if x != ans]
        rnd.shuffle(o)
        o = o[:3] + [ans]
        rnd.shuffle(o)
        return o if len(o) >= 2 else []
    nc = nw = 0
    for c in chars:
        u = by_no.get(_int_or_none(c.get("unit")))
        if u is None:
            continue
        ch, py = str(c["char"]), str(c["pinyin"]).strip()
        u.setdefault("items", []).append({"t": "「%s」字怎么读？" % ch, "a": py, "o": opts(py, pys), "e": "%s，读 %s" % (ch, py)})
        nc += 1
    for w in words:
        u = by_no.get(_int_or_none(w.get("unit")))
        if u is None:
            continue
        en, zh = str(w["en"]).strip(), str(w["zh"]).strip()[:20]
        u.setdefault("items", []).append({"t": "「%s」是什么意思？" % en, "a": zh, "o": opts(zh, zhs), "e": "%s：%s" % (en, zh)})
        u["items"].append({"t": "「%s」用英语怎么说？" % zh, "a": en, "o": opts(en, ens), "e": "%s：%s" % (zh, en)})
        nw += 1
    for u in units:
        u.pop("no", None)
    if len(chars) - nc or len(words) - nw:
        notes.append("有 %d 个生字 / %d 个单词没标所在单元，没加进题目" % (len(chars) - nc, len(words) - nw))
    book = {"title": title, "subject": subj, "grade": grade, "term": term if term in ("上", "下") else "上", "units": units,
            "src": "ai", "n_chars": nc, "n_words": nw}
    return book, notes


def _int_or_none(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def merge_ai_parts(parts):
    """分几批读的结果合并：书名等取第一个读到的；单元按序号去重；生字 / 单词去重合并。"""
    out = {"units": [], "chars": [], "words": []}
    su, sc, sw = set(), set(), set()
    for p in parts:
        if not isinstance(p, dict):
            continue
        for k in ("title", "subject", "grade", "term"):
            if p.get(k) and not out.get(k):
                out[k] = p[k]
        for u in p.get("units") or []:
            if isinstance(u, dict) and u.get("no") not in su:
                su.add(u.get("no"))
                out["units"].append(u)
        for c in p.get("chars") or []:
            if isinstance(c, dict) and c.get("char") not in sc:
                sc.add(c.get("char"))
                out["chars"].append(c)
        for w in p.get("words") or []:
            if isinstance(w, dict) and str(w.get("en") or "").lower() not in sw:
                sw.add(str(w.get("en") or "").lower())
                out["words"].append(w)
    return out



def face_engine_problem(face_mode, st_face):
    """电脑设成人脸核验、实际却没用上深度识别 → 返回一句原因（给总览页警告用）；没问题返回 ""。
    st_face 是电脑同步上报的 status['face']：{models, api, err, members: {名字: {photos, sf}}}。"""
    if face_mode != "verify":
        return ""
    fc = st_face if isinstance(st_face, dict) else {}
    if not fc:
        return "电脑还没上报识别方式（更新到 2.29 以上并联网同步一次）"
    if not (fc.get("models") and fc.get("api")):
        return "深度识别模型还没下载到这台电脑 —— 在「电脑端更新」页确认「人脸识别模型」已就绪，电脑联网同步后自动下载"
    if fc.get("err"):
        return "深度识别模型加载出错：%s" % str(fc.get("err"))[:80]
    miss = [n for n, m in (fc.get("members") or {}).items() if not (m or {}).get("sf") and n != "家长（防替答）"]
    if miss:
        # ★ 2026-10-07 现场：「不能这样设置防替答，很多人总不能每个人都人脸录入」—— 电脑端 2.44 起首次答题自动建档，不用家长手动拍
        return ("「%s」还没建档 —— 电脑升级到 2.44 后，孩子下次答题时会自动记住样子（自动采 3 张，像家里别的孩子就不采），"
                "不用手动拍登记照；建档前照片留证、积分等你确认" % "」「".join(miss))
    return ""


# ═══════ 整本课本按单元读正文 → 单元题目 + 课本跟读课（2026-09-28 现场：「都已经下载了教材，能不能直接用下载的教材出题目，出教材视频」
#         「教材视频做成课本页 + 朗读配音 —— 可以，全部一起做」）═══════
# 口径：
#   · 目录（单元 + 起始页）仍来自「AI 生成教材目录」或内置课本 —— 出题引擎靠「学到第几页 → 哪些单元」选题，这一步省不掉；
#   · 这里再按单元把正文页读一遍：AI 出题（选择 / 判断，每题带页码 + 原文依据）和跟读句子；家长勾选审核后才进题库；
#   · 数学不让 AI 出题（计算照旧由程序出题判分），只收跟读句子为空；
#   · 跟读课 = 课本页图 + 浏览器朗读 + 逐句高亮 + 停顿跟读，读完做「听音选句 / 听写 / 课文题」，答案只在服务端比对。
UNIT_MAX_PAGES = 16          # 一个单元最多读 16 页（语文一单元约 15～20 页，够覆盖课文；再多费用翻倍、题也够了）
UNIT_TAIL_SKIP = 16          # 最后一个单元不读书后 16 页（字表、单词表 —— 那几页目录那一步已经读过）
READ_PASS_SCORE = 60         # 跟读课读完的小测 ≥ 60 分发积分（与每日打卡同一条线）


def unit_page_ranges(units, n_pdf, offset, cap=UNIT_MAX_PAGES, tail_skip=UNIT_TAIL_SKIP):
    """单元（课本页码）→ 每单元要读的 PDF 页（从 1 开始）。
    PDF 第几页 = 课本页码 + offset（阅读器里「课本第 1 页在 PDF 第几页」存的就是这个 offset + 1）。
    单元的范围 = 本单元起始页 ~ 下一单元起始页 - 1；最后一个单元读到书后字表之前（全书倒数 16 页不读）。"""
    us = sorted([u for u in units or [] if isinstance(u, dict) and _int_ok(u.get("page"))], key=lambda u: int(u["page"]))
    out, last_pdf = [], max(1, n_pdf - tail_skip)
    for i, u in enumerate(us):
        p0 = int(u["page"])
        p1 = int(us[i + 1]["page"]) - 1 if i + 1 < len(us) else (last_pdf - offset)
        p1 = max(p0, p1)
        pdf = [p + offset for p in range(p0, p1 + 1) if 1 <= p + offset <= n_pdf][:cap]
        if pdf:
            out.append({"title": u.get("title", ""), "page": p0, "pdf": pdf})
    return out


def _int_ok(v):
    try:
        int(v)
        return True
    except (TypeError, ValueError):
        return False


def detect_offset(page_texts):
    """有文字层的 PDF：看每页首尾两行里单独的数字（课本页码），PDF 页序 - 页码 出现最多、且至少 3 页一致 → 就是 offset。
    page_texts = {PDF 页序(从1): 文字}。认不出返回 None（扫描版走 AI 看页码，或家长在阅读器里设）。"""
    from collections import Counter
    cnt = Counter()
    for no, t in (page_texts or {}).items():
        lines = [x.strip() for x in str(t or "").splitlines() if x.strip()]
        for x in lines[:2] + lines[-2:]:
            if _re.fullmatch(r"\d{1,3}", x) and 0 < int(x) <= 400:
                cnt[int(no) - int(x)] += 1
    if not cnt:
        return None
    off, n = cnt.most_common(1)[0]
    return off if n >= 3 and -5 <= off <= 60 else None


def offset_from_ai_pages(pdf_pages, printed):
    """AI 看图报出的课本页码 → offset（PDF 页序 - 页码，取多数；至少 2 页一致）。"""
    from collections import Counter
    cnt = Counter()
    for a, b in zip(pdf_pages or [], printed or []):
        if _int_ok(b) and 0 < int(b) <= 400:
            cnt[int(a) - int(b)] += 1
    if not cnt:
        return None
    off, n = cnt.most_common(1)[0]
    return off if n >= 2 and -5 <= off <= 60 else None


def unit_ai_prompt(subject, grade, unit_title, pages_desc, n_items=5):
    """一批正文页 → 跟读句子 + 单元题目。只输出 JSON。"""
    if subject == "数学":
        # ★ 2026-09-28：数学只收「应用题 + 算式」，算式由程序重新计算，和答案对不上的整题丢掉（AI 算错不会进题库）
        want_items = ("仿照这几页的例题和练习，出 %d 道适合%s孩子的应用题（纯计算题不要出，程序会出）。每题必须给出列式 expr："
                      "只用数字和 + - × ÷ ( )，题目里用到的数都要在题干里出现；答案 a 只写数字（不带单位），单位写在 unit；"
                      "结果要是整数或一位、两位小数，不要有余数；o 给空数组；p、q 同样写页码和对应的例题原文。" % (n_items, grade))
    else:
        want_items = ("出 %d 道适合%s孩子的题：单选题 4 个选项，或判断题（选项固定写 [\"对\", \"错\"]）。"
                      "题目必须只凭这几页课文就能答，答案必须和课本原文一致；不要出「在第几页」「图上有几个人」这类题；"
                      "每题写出所在课本页码 p 和课本原文依据 q（原句，40 字以内）。" % (n_items, grade))
    if subject == "英语":
        want_read = "read：课文里的对话和句子（Let's talk / Let's learn / 故事等），逐句，每句配中文 zh；不要练习指令（如 Listen and tick）。"
    elif subject == "语文":
        want_read = "read：课文正文逐句（古诗逐句），不要课后练习和泡泡提示语；zh 留空。"
    elif subject == "数学":
        want_read = "read：给空数组。"
    else:
        want_read = "read：正文里讲道理、讲知识的关键句（不要活动指令、不要图里的对话泡泡），逐句；zh 留空。"
    return (
        "这是小学/初中课本《%s》（%s，%s）单元「%s」的正文页（%s）。请读出来，只输出一个 JSON，不要任何其他文字：\n"
        '{"pages": [每张图（或每段文字）上印的课本页码，按顺序，看不到写 0],\n'
        ' "read": [{"p": 课本页码, "s": "原文一句", "zh": "中文意思"}],\n'
        ' "items": [{"t": "题干", "o": ["选项"], "a": "正确选项（原样照抄 o 里的一个）", "e": "一句话讲解", "p": 课本页码, "q": "课本原文依据"}]}\n'
        "%s\n%s\n只写页面上真有的内容，不要编造。" % (subject, grade, subject, unit_title, pages_desc, want_read, want_items))


def clean_unit_ai(d, subject, printed_pages=None):
    """AI 读出的一批 → (题目列表, 跟读句子列表, AI 报的页码列表)。拿不准的丢掉，不硬塞：
    题目要有 2～4 个不重复选项、答案在选项里、带原文依据；判断题选项统一成 对 / 错；数学一律不收题。"""
    if not isinstance(d, dict):
        return [], [], []
    allowed = set(int(p) for p in (printed_pages or []) if _int_ok(p))
    items, seen = [], set()
    for it in d.get("items") or []:
        if not isinstance(it, dict):
            continue
        if subject == "数学":
            x = verify_math_item(it)
            if x and x["t"] not in seen:
                seen.add(x["t"])
                p = int(it["p"]) if _int_ok(it.get("p")) else 0
                x["pg"] = p if not allowed or p in allowed else 0
                items.append(x)
            continue
        t = str(it.get("t") or "").strip()[:120]
        o = [str(x).strip()[:60] for x in it.get("o") or [] if str(x).strip()]
        a = str(it.get("a") or "").strip()[:60]
        q = str(it.get("q") or "").strip()[:80]
        if set(o) <= {"对", "错", "√", "×", "正确", "错误"} and a in ("对", "错", "√", "×", "正确", "错误"):
            o, a = ["对", "错"], ("对" if a in ("对", "√", "正确") else "错")
        if not t or not q or a not in o or not 2 <= len(set(o)) == len(o) <= 4 or t in seen:
            continue
        p = int(it["p"]) if _int_ok(it.get("p")) else 0
        if allowed and p and p not in allowed:
            p = 0
        seen.add(t)
        items.append({"t": t, "o": o, "a": a, "e": str(it.get("e") or "").strip()[:120] or ("课本原文：" + q), "pg": p, "q": q, "src": "ai_unit"})
    reads, rs = [], set()
    for r in d.get("read") or []:
        if not isinstance(r, dict):
            continue
        s = _re.sub(r"\s+", " ", str(r.get("s") or "")).strip()[:160]
        if len(s) < 2 or s in rs:
            continue
        if subject == "英语" and not _re.search(r"[A-Za-z]", s):
            continue
        rs.add(s)
        p = int(r["p"]) if _int_ok(r.get("p")) else 0
        reads.append({"p": p, "s": s, "zh": str(r.get("zh") or "").strip()[:80] if subject == "英语" else ""})
    pages = [int(x) if _int_ok(x) else 0 for x in d.get("pages") or []]
    return items, reads, pages


def merge_unit_extra(old, new_items, new_reads):
    """单元附加内容合并：题目按题干去重（家长以前审过的留着）；跟读句子整组换新（新读的更全）。"""
    old = old if isinstance(old, dict) else {}
    have = {it.get("t") for it in old.get("items") or []}
    items = list(old.get("items") or []) + [it for it in new_items or [] if it.get("t") not in have]
    return {"items": items, "read": list(new_reads or []) or list(old.get("read") or [])}


def apply_book_extra(book, extra):
    """课本 + 附加内容（按单元标题）→ 新课本 dict（不改原来的）：items 追加去重、read 挂到单元上。"""
    import copy
    b = copy.deepcopy(book)
    for u in b.get("units") or []:
        x = (extra or {}).get(u.get("title"))
        if not isinstance(x, dict):
            continue
        have = {it.get("t") for it in u.get("items") or []}
        add = [it for it in x.get("items") or [] if it.get("t") not in have]
        if add:
            u["items"] = list(u.get("items") or []) + add
        if x.get("read"):
            u["read"] = x["read"]
    return b


def unit_reads(unit):
    """单元的跟读句子：有 AI 读出的正文就用；没有就用内置常用句（英语）/ 古诗；都没有返回空。"""
    if unit.get("read"):
        return [r for r in unit["read"] if r.get("s")]
    out = []
    for s in unit.get("sents") or []:
        try:
            en, zh = s[0], s[1]
        except (TypeError, IndexError):
            continue
        out.append({"p": int(unit.get("page") or 0), "s": en, "zh": zh})
    for p in unit.get("poems") or []:
        try:
            body = p[2] if len(p) > 2 else ""
        except TypeError:
            continue
        out.append({"p": int(unit.get("page") or 0), "s": "《%s》 %s" % (p[0], p[1]), "zh": ""})
        for line in _re.split(r"[|，。？！；\n]", str(body)):        # 内置古诗按 | 分句
            if line.strip():
                out.append({"p": int(unit.get("page") or 0), "s": line.strip(), "zh": ""})
    return out


def unit_words(unit):
    """单元单词（英=中）：内置课本的 words 串；AI / CSV 导入课本从「「中」用英语怎么说？」题里取。"""
    out = []
    w = unit.get("words")
    if isinstance(w, str):
        for x in w.split(";"):
            if "=" in x:
                en, zh = x.split("@")[0].split("=", 1)
                out.append((en.strip(), zh.strip()))
    for it in unit.get("items") or []:
        m = _re.fullmatch(r"「(.+)」用英语怎么说？", str(it.get("t") or ""))
        if m and it.get("a"):
            out.append((str(it["a"]).strip(), m.group(1)))
    seen, res = set(), []
    for en, zh in out:
        if en and en.lower() not in seen and _re.fullmatch(r"[A-Za-z][A-Za-z '\-]{0,30}", en):
            seen.add(en.lower())
            res.append((en, zh))
    return res


def lesson_quiz(unit, subject, rnd, n_listen=3, n_dict=2, n_items=3):
    """跟读课读完的小测（带答案，存服务端；发给孩子前去掉 a）：
    · 听音选句：朗读一句，4 句里选听到的那句；
    · 听写（英语）：读一个单词，孩子拼写（不分大小写）；
    · 课文题：从单元题目里挑（AI 按正文出的优先）。"""
    reads = unit_reads(unit)
    lang = "en-US" if subject == "英语" else "zh-CN"
    qs = []
    pool = [r["s"] for r in reads if 2 <= len(r["s"]) <= 60 and not r["s"].startswith("《")]   # 古诗标题行不当选项
    for s in rnd.sample(pool, min(n_listen, len(pool))) if len(pool) >= 3 else []:
        o = [x for x in pool if x != s]
        rnd.shuffle(o)
        o = o[:3] + [s]
        rnd.shuffle(o)
        qs.append({"kind": "listen", "t": "听一听，选出你听到的那一句", "say": s, "lang": lang, "o": o, "a": s})
    if subject == "英语":
        ws = [w for w in unit_words(unit) if " " not in w[0] and len(w[0]) <= 12]
        for en, zh in rnd.sample(ws, min(n_dict, len(ws))):
            qs.append({"kind": "dict", "t": "听写：写出你听到的单词（%s）" % zh, "say": en, "lang": "en-US", "o": [], "a": en})
    its = [it for it in unit.get("items") or [] if it.get("o") and it.get("a") in it.get("o")]
    its.sort(key=lambda it: 0 if it.get("src") == "ai_unit" else 1)
    top = its[:max(n_items * 3, n_items)]
    for it in rnd.sample(top, min(n_items, len(top))):
        o = list(it["o"])
        if o != ["对", "错"]:
            rnd.shuffle(o)
        qs.append({"kind": "item", "t": it["t"], "say": "", "lang": lang, "o": o, "a": it["a"], "e": it.get("e", "")})
    return qs


def lesson_check(q, ans):
    """判一题：听写不分大小写、去掉首尾空格和句末标点；其它原样比对。"""
    a, b = str(q.get("a") or "").strip(), str(ans or "").strip()
    if q.get("kind") == "dict":
        norm = lambda s: _re.sub(r"[\s.!?,]+$", "", s).strip().lower().replace("’", "'")   # noqa: E731
        return norm(a) == norm(b)
    return a == b


def lesson_min_seconds(n_sent, minutes):
    """读完才能做小测：至少读满设定分钟数，或全部句子读两遍所需时间（每句约 7 秒），取小的；最少 30 秒。"""
    return max(30, min(int(minutes or 10) * 60, int(n_sent) * 2 * 7))



def _nums_in(text):
    from fractions import Fraction
    return {Fraction(x) for x in _re.findall(r"\d+(?:\.\d+)?", str(text or "").replace(",", ""))}


def verify_math_item(it):
    """AI 出的数学应用题 → 程序验算后的题目；不过关返回 None。过关条件（缺一不可）：
    ① 有列式，程序（calc_value，不用 eval）能算；② 算出的数和 AI 给的答案相等；③ 结果是非负的有限小数（最多两位）；
    ④ 列式里的每个数都在题干里出现过（防止列式和题目对不上）；⑤ 全是整数的列式必须除得尽（有余数的题不收）；⑥ 带原文依据。"""
    from fractions import Fraction
    t = str(it.get("t") or "").strip()[:200]
    expr = str(it.get("expr") or "").strip()[:80]
    q = str(it.get("q") or "").strip()[:80]
    if not t or not expr or not q:
        return None
    v = calc_value(expr)
    try:
        a = Fraction(str(it.get("a") or "").strip())
    except (ValueError, ZeroDivisionError):
        return None
    if v is None or v != a or v < 0 or (v * 100).denominator != 1:
        return None
    nums = _nums_in(expr.replace("×", " ").replace("÷", " "))
    if not nums <= _nums_in(t):
        return None
    if v.denominator != 1 and all(n.denominator == 1 for n in nums):   # 全是整数却除不尽 = 有余数（「25 人每组 4 人」算出 6.25 组不对）
        return None
    ans = str(v.numerator) if v.denominator == 1 else ("%.2f" % float(v)).rstrip("0").rstrip(".")
    unit = str(it.get("unit") or "").strip()[:6]
    shown = expr.replace("*", "×").replace("/", "÷")
    return {"t": t + ("（单位：%s，只填数字）" % unit if unit else "（只填数字）"), "o": [], "a": ans,
            "e": "列式：%s = %s%s" % (shown, ans, unit), "q": q, "expr": shown, "src": "ai_unit", "verified": True}


# ═══════ 英语视频课「跟读检测」（2026-09-29 现场：「轮到你大声跟我说的时候，需要听小孩读检测是否准确，不准确需要纠正」）═══════
# 电脑端录孩子读的 3～7 秒 → CRM 用阿里百炼语音识别（qwen3-asr-flash）转文字 → 这里和该读的内容比：
#   单词：听到的词里有和目标词足够像的（容忍识别把 father 写成 Father / fathers）就算对；
#   句子：按词对齐，读对 7 成以上算过，漏读 / 读错的词列出来给孩子看、再示范一遍。
# 说明：这是「读得让机器听得懂」的检测，不是专业的发音打分（听不出重音、元音长短这类细节）。
def _en_words(t):
    return _re.findall(r"[a-z]+(?:'[a-z]+)?", str(t or "").lower())


def read_check(expect, heard, pass_rate=0.7):
    """→ {'pass', 'score'(0~100), 'wrong': [没读对的词], 'heard'}。heard 为空 = 没听到声音。"""
    import difflib
    exp, got = _en_words(expect), _en_words(heard)
    if not exp:
        return {"pass": True, "score": 100, "wrong": [], "heard": heard or ""}
    if not got:
        return {"pass": False, "score": 0, "wrong": exp, "heard": ""}
    if len(exp) == 1:
        best = max(difflib.SequenceMatcher(None, exp[0], g).ratio() for g in got)
        ok = best >= 0.8
        return {"pass": ok, "score": int(round(best * 100)), "wrong": [] if ok else exp, "heard": heard}
    sm = difflib.SequenceMatcher(None, exp, got, autojunk=False)
    hit = set()
    for a, _b, n in sm.get_matching_blocks():
        hit.update(range(a, a + n))
    for i, w in enumerate(exp):                          # 识别错一两个字母的词（cousin / cousins）也算读对
        if i not in hit and any(difflib.SequenceMatcher(None, w, g).ratio() >= 0.8 for g in got):
            hit.add(i)
    score = int(round(100.0 * len(hit) / len(exp)))
    return {"pass": score >= pass_rate * 100, "score": score, "wrong": [w for i, w in enumerate(exp) if i not in hit], "heard": heard}


# ═══════ 单元测（PRD「K-9 单元阶段性测试系统」第一期，2026-09-29；盘问全部按推荐）═══════
# 卷子 = 这个孩子这单元「做过的题」（错过的优先）约 4 成 + 没做过的新题（每个知识点至少一道）；题干和已选的相似度 ≥ 60% 不要。
# 知识点 = 单元里的题型键（程序出题）+ 课文题（custom）；家长 / 教研不用人工标。
def exam_plan(grade):
    """(题数, 分钟, 总分)。三年级及以下按盘问定的 20 题 / 25 分钟（PRD 的 45 分钟对三年级太长）；4～6 年级 25 题 / 60 分钟；7～9 年级 30 题 / 90 分钟 / 120 分。"""
    gi = GRADES.index(grade) if grade in GRADES else 5
    if gi <= 5:                      # 幼儿园 ~ 三年级
        return 20, 25, 100
    if gi <= 8:
        return 25, 60, 100
    return 30, 90, 120


def exam_level(pct):
    return "A" if pct >= 90 else ("B" if pct >= 75 else ("C" if pct >= 60 else "D"))


LEVEL_NAMES = {"A": "优秀", "B": "良好", "C": "合格", "D": "须努力"}


def similar(a, b):
    import difflib
    x, y = _re.sub(r"\s+", "", str(a or "")), _re.sub(r"\s+", "", str(b or ""))
    if not x or not y:
        return 0.0
    return difflib.SequenceMatcher(None, x, y).ratio()


def exam_report(results, topic_names, unit_title, unit_page=None, total=100):
    """results: [{topic, ok}] → 报告：得分、评级、每个知识点掌握率（< 60% 标红）、诊断语（程序按知识点和页码写，不用 AI）。"""
    n = len(results) or 1
    right = sum(1 for r in results if r.get("ok"))
    score = round(total * right / n, 1)
    pct = 100.0 * right / n
    kps = {}
    for r in results:
        k = r.get("topic") or "custom"
        a = kps.setdefault(k, [0, 0])
        a[0 if r.get("ok") else 1] += 1
    rows = []
    for k, (ok, bad) in kps.items():
        rate = int(round(100.0 * ok / (ok + bad)))
        rows.append({"topic": k, "name": topic_names.get(k, "课文内容" if k == "custom" else k), "right": ok, "wrong": bad,
                     "rate": rate, "weak": rate < 60})
    rows.sort(key=lambda x: x["rate"])
    weak = [r for r in rows if r["weak"]]
    lv = exam_level(pct)
    if weak:
        where = "，建议重新看课本第 %s 页开始的这个单元" % unit_page if unit_page else "，建议回到课本这个单元再复习一遍"
        diag = "「%s」里%s丢分较多%s，把错题再练一遍。" % (unit_title, "、".join("「%s」" % r["name"] for r in weak[:3]), where)
    elif lv == "A":
        diag = "「%s」掌握得很好，每个知识点都过关了，继续保持！" % unit_title
    else:
        diag = "「%s」整体过关，个别题目粗心丢分，把错题再看一遍。" % unit_title
    return {"score": score, "total": total, "pct": round(pct, 1), "level": lv, "level_name": LEVEL_NAMES[lv], "right": right,
            "count": len(results), "kps": rows, "diag": diag}


# ═══════ 打卡任务「一句话布置」（2026-09-29 现场：「家长输入内容，系统自动根据输入发布打卡」—— 按推荐）═══════
# 「每天跳绳 200 下，2 分钟内」→ 运动 / 跳绳 / 200 / 限时 120 秒；「背《山行》」→ 朗读背诵 / 背《山行》；「练琴 20 分钟」→ 其他 / 练琴 / 20。
SPORT_WORDS = (('跳绳', 'rope'), ('拍篮球', 'ball'), ('拍球', 'ball'), ('运球', 'ball'), ('开合跳', 'rope'), ('跳跳', 'rope'),
               ('仰卧起坐', 'situp'), ('俯卧撑', 'pushup'), ('深蹲', 'squat'), ('跑步', 'run'))
_CN_NUM = {'一': 1, '二': 2, '两': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9, '十': 10, '百': 100}


def _cn2int(t):
    t = str(t or '')
    if t.isdigit():
        return int(t)
    if t in ('十',):
        return 10
    n, cur = 0, 0
    for ch in t:
        v = _CN_NUM.get(ch)
        if v is None:
            return None
        if v >= 10:
            n += (cur or 1) * v
            cur = 0
        else:
            cur = v
    return n + cur


def sport_kind(title):
    """任务名 → 计数方式：rope（跳绳类，看身体上下起伏）/ ball（拍球，看手和球 + 落地声）/ ''（不自动计数）。"""
    return next((k for w, k in SPORT_WORDS if w in str(title or '')), '')


def parse_task_sentence(s):
    """一句话 → {kind, title, target_num, seconds, target_text, why}。认不出的字段留空，由家长补。"""
    s = str(s or '').strip()
    out = {'kind': '', 'title': '', 'target_num': 0, 'seconds': 0, 'target_text': '', 'why': ''}
    if not s:
        return out
    m = _re.search(r'([0-9一二两三四五六七八九十百]+)\s*(分钟|分|秒)(?:钟)?(?:内|之内|以内)?', s)
    if m and ('内' in s[m.end() - 2:m.end() + 2] or m.group(2) == '秒'):
        v = _cn2int(m.group(1)) or 0
        out['seconds'] = v * 60 if m.group(2).startswith('分') else v
    sp = next((w for w, _k in SPORT_WORDS if w in s), '')
    if sp:
        out['kind'], out['title'] = 'sport', sp
        n = _re.search(r'([0-9一二两三四五六七八九十百]+)\s*(下|个|次)', s)
        out['target_num'] = (_cn2int(n.group(1)) or 0) if n else 0
        if out['seconds']:
            out['target_text'] = '限时 %d 秒' % out['seconds']
        return out
    poem = _re.search(r'《([^》]{1,20})》', s)
    if poem or any(w in s for w in ('背诵', '朗读', '背', '读课文')):
        out['kind'] = 'read_cn'
        out['title'] = ('背《%s》' % poem.group(1)) if poem and '背' in s else (('读《%s》' % poem.group(1)) if poem else s[:30])
        return out
    if any(w in s for w in ('单词', '英语', '跟读')):
        out['kind'], out['title'] = 'read_en', s[:30]
        return out
    mm = _re.search(r'([0-9一二两三四五六七八九十百]+)\s*分钟', s)
    out['kind'] = 'other'
    out['title'] = _re.sub(r'(每天|每日|[0-9一二两三四五六七八九十百]+\s*分钟|[，,。].*$)', '', s).strip()[:30] or s[:30]
    out['target_num'] = (_cn2int(mm.group(1)) or 0) if mm else 0
    return out


# ═══════════════ 本地批改作业（2026-10-22 现场：「批改作业不用 AI 最好了，现在很多都用 AI 费用会很高」
#   「错了马上反馈给孩子哪里错了，给孩子讲解应该怎么做，但是不能告知孩子答案」）═══════════════
# 照片 → 本机 OCR（RapidOCR / Tesseract，免费、不联网）认出每一行 → 认出「算式 = 孩子写的数」→ 程序精确重算判对错；
# 讲解由程序按算式生成（进位 / 退位 / 口诀 / 试商…），保证不出现答案。认不出的题：按家长设置交给 AI 或留给家长看。
_OCR_FIX = str.maketrans({"x": "×", "X": "×", "*": "×", "✕": "×", "╳": "×", "÷": "÷", ":": "÷", "：": "÷", "/": "÷",
                          "＋": "+", "－": "-", "—": "-", "一": "-", "＝": "=", "（": "(", "）": ")", "o": "0", "O": "0",
                          "l": "1", "I": "1", "|": "1", "S": "5", "s": "5", "B": "8", "Z": "2", "z": "2", "g": "9", "q": "9"})
_CALC_LINE = _re.compile(r"^(?:\(?(\d{1,2})[.、)）]\s*)?([\d.\s+\-×÷()]+?)\s*=\s*([\d.\s/]*)$")


def ocr_line_items(lines, page=0):
    """OCR 出来的行 [(文字, 框[[x,y]…], 置信度)] → 计算题 [{'no','question','expression','student_answer','box','page','conf'}]。
    一行里写了好几道（「12+35=47  8×7=56」）也拆开。"""
    out = []
    for txt, box, conf in lines:
        raw = str(txt or "").strip()
        if not raw or "=" not in raw.replace("＝", "="):
            continue
        parts = _re.split(r"(?<=\d)\s{2,}(?=\(?\d)|[;；]", raw)
        for seg in parts:
            s = seg.translate(_OCR_FIX).strip()
            s = _re.sub(r"\s+", " ", s)
            # 题号：「1.」「1、」「(1)」；「5.3.5+1.25=4.75」这种题号粘在小数前的拆开
            no = ""
            m0 = _re.match(r"^\(?(\d{1,2})[、)）]\s*", s) or _re.match(r"^(\d{1,2})\.\s+", s) or _re.match(r"^(\d{1,2})\.(?=\d+\.\d)", s)
            if m0:
                no, s = m0.group(1), s[m0.end():]
            if "=" not in s:
                continue
            left, _eq, right = s.partition("=")
            expr = left.replace(" ", "")
            ans = right.replace(" ", "")
            if not _re.search(r"[+\-×÷]", expr) or not _re.match(r"^\d", expr):
                continue
            v = calc_value(expr)
            if v is None:
                continue
            out.append({"no": no, "question": "%s =" % expr, "expression": expr, "student_answer": ans, "box": box, "page": page,
                        "conf": float(conf or 0), "kind": "calc"})
    for i, it in enumerate(out):
        if not it["no"]:
            it["no"] = str(i + 1)
    return out


def grade_local(items):
    """本地批改：程序重算，给出对错 + 不含答案的讲解。返回 (items, 对的题数, 总题数)。"""
    res, right = [], 0
    for it in items[:80]:
        v = calc_value(it["expression"])
        if v is None:
            continue
        ok = bool(it["student_answer"]) and num_equal(it["student_answer"], v)
        q = dict(it)
        q.update({"correct_answer": fmt_value(v), "is_correct": ok, "verified": True, "by": "local",
                  "explain": "" if ok else hint_calc(it["expression"], it["student_answer"], v)})
        right += ok
        res.append(q)
    return res, right, len(res)


def _digits(n):
    return [int(c) for c in str(abs(int(n)))][::-1]


def hint_calc(expr, student="", v=None):
    """给孩子的讲解：告诉他错在哪一步、该怎么想，**不出现答案**（回归逐条核对）。"""
    from fractions import Fraction
    e = str(expr or "").replace(" ", "")
    v = v if v is not None else calc_value(e)
    m = _re.fullmatch(r"(\d+(?:\.\d+)?)([+\-×÷])(\d+(?:\.\d+)?)", e)
    tips = []
    if not student:
        tips.append("这题还没写答案，算好写上再交。")
    if m:
        a, op, b = m.group(1), m.group(2), m.group(3)
        dec = "." in a or "." in b
        if dec and op in "+-":
            tips.append("小数加减：先把小数点对齐（位数不够的末尾补 0），再从最右边一位算起，得数的小数点和上面对齐。")
        elif dec and op == "×":
            tips.append("小数乘法：先当整数乘，再数一数两个因数一共有几位小数，就从得数右边数出几位点上小数点。")
        elif dec and op == "÷":
            tips.append("小数除法：除数是小数时，先把除数和被除数的小数点同时向右移，让除数变成整数再除。")
        elif op == "+":
            ia, ib = int(a), int(b)
            da, db = _digits(ia), _digits(ib)
            carry = [i for i in range(max(len(da), len(db))) if (da[i] if i < len(da) else 0) + (db[i] if i < len(db) else 0) >= 10]
            names = ["个位", "十位", "百位", "千位", "万位"]
            if carry:
                tips.append("相同数位对齐，从个位加起；%s相加满十，要向前一位进 1，别忘了把进的 1 加上。" % "、".join(names[i] for i in carry[:3] if i < len(names)))
            else:
                tips.append("相同数位对齐，从个位加起，一位一位地加，再检查一遍有没有抄错数。")
        elif op == "-":
            ia, ib = int(a), int(b)
            da, db = _digits(ia), _digits(ib)
            names = ["个位", "十位", "百位", "千位", "万位"]
            borrow = [i for i in range(len(db)) if i < len(da) and da[i] < db[i]]
            if borrow:
                tips.append("相同数位对齐，从个位减起；%s不够减，要向前一位借 1 当 10，前一位借走后要记得少 1。" % "、".join(names[i] for i in borrow[:3] if i < len(names)))
            else:
                tips.append("相同数位对齐，从个位减起，一位一位地减；做完可以用「差 + 减数 = 被减数」验算。")
        elif op == "×":
            ia, ib = int(a), int(b)
            if ia <= 9 and ib <= 9:
                tips.append("背一背 %s 的乘法口诀，想想「%s %s 得几」；也可以把 %d 个 %d 连加起来验算。" % (_cn_num(max(ia, ib)), _cn_num(min(ia, ib)), _cn_num(max(ia, ib)), min(ia, ib), max(ia, ib)))
            else:
                tips.append("用竖式：先用第二个数的个位去乘第一个数，再用十位去乘（积的末位和十位对齐），最后把两次的积加起来；每一步的进位都要加上。")
        elif op == "÷":
            ia, ib = int(a), int(b)
            if ib <= 9 and ia <= 81:
                tips.append("想乘法口诀：几乘 %d 等于 %d？用口诀求商；做完用「商 × 除数 = 被除数」验算。" % (ib, ia))
            else:
                tips.append("用竖式：从被除数的高位除起，先看前一位够不够除，不够就看前两位；每次商写在对应位置上，余数要比除数小；最后用「商 × 除数 + 余数 = 被除数」验算。")
    else:
        if "(" in e:
            tips.append("有括号的先算括号里面的。")
        if _re.search(r"[×÷]", e) and _re.search(r"[+\-]", e):
            tips.append("运算顺序：先算乘除，后算加减；同级运算从左往右依次算。")
        if not tips:
            tips.append("按从左往右的顺序一步一步算，每一步写在草稿纸上再检查。")
    if student and v is not None:
        try:
            sv = Fraction(str(student).replace(",", ""))
            diff = sv - v
            if abs(diff) in (1, 10, 100, 1000) and v.denominator == 1:
                tips.append("你的得数只差一点点，可能是进位 / 退位那一步漏了，检查一下。")
            elif v != 0 and sv != 0 and (sv / v) in (Fraction(10), Fraction(1, 10), Fraction(100), Fraction(1, 100)):
                tips.append("数字都对，小数点（或末尾的 0）位置不对，再数一数位数。")
        except (ValueError, ZeroDivisionError):
            pass
    out = "".join(tips)
    return strip_answer(out, fmt_value(v) if v is not None else "")


_CN = "零一二三四五六七八九"


def _cn_num(n):
    return _CN[n] if 0 <= n <= 9 else str(n)


def strip_answer(text, answer):
    """讲解里绝不出现答案：AI 写的讲解也过一遍，把正确答案那个数换成「□」。"""
    t = str(text or "")
    a = str(answer or "").strip()
    t = _re.sub(r"(正确答案|答案|得数|结果)(是|为|应该是|应为|=|：|:)\s*[\d./]+", r"\1要你自己算出来", t)
    if a and _re.search(r"\d", a):
        t = _re.sub(r"(?<![\d.])" + _re.escape(a) + r"(?![\d.])", "□", t)
    return t


def child_view(items):
    """给孩子看的结果：去掉正确答案；错题带讲解（不含答案）和在照片上的位置。"""
    out = []
    for it in items or []:
        d = {k: it.get(k) for k in ("no", "question", "student_answer", "is_correct", "verified", "page", "box")}
        if not it.get("is_correct"):
            d["hint"] = strip_answer(it.get("explain") or "", it.get("correct_answer") or "")
        out.append(d)
    return out
