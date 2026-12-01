# -*- coding: utf-8 -*-
# ★ 本文件由 LockQuiz 电脑端 questions.py 原样同步（只改了 import 名）—— 网页版答题（iPad/手机）服务端出题用。
#   题库/出题/判题/解题过程的口径以电脑端为准：改动请在电脑端改，再用 tools/lq_sync_engine.py 同步过来，不要只改这一份。
"""出题引擎 + 判题引擎：选年级 → 自动生成对应难度题目；后台比对答案"""
import math
import random
import re
from dataclasses import dataclass, field
from fractions import Fraction

import lq_bank as bank
import lq_phonics as phonics
import lq_textbooks as textbooks

PHONICS_ON = True      # 锁屏按电脑设置 phonics_on 改它（三、四年级英语题里夹拼读练习）
PROGRESS = 1.0         # 本学年学到哪儿（0~1）：锁屏开始答题时按成员的「学习进度」设置
BOOK_CFG = {}          # 按课本页码出题：{科目: {"book": 书键, "page": 学到第几页, "preview": 预习几页}}，开始答题时按成员设置


# ═══════════════ 学习进度（2026-09-25 现场：「根据目前学习情况出题，不出后续没有学的题目」） ═══════════════
# ★ 与网页后台 lockquiz_rules.PROGRESS_CHOICES / progress_value 同一口径（两边各带一份，改一处要同步改另一处）。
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


def _upto(seq, minimum):
    """按进度取前面学过的那一段（至少 minimum 个，免得开学头几天翻来覆去就那两道）。"""
    return seq[:max(minimum, math.ceil(len(seq) * PROGRESS))]


def _pick(kinds):
    """[(题型, 在本学年第几成出现)] → 只在已经学到的题型里挑；一个都没学到返回 None（由调用方出上一年级的复习题）。"""
    ok = [k for k, pos in kinds if pos <= PROGRESS + 1e-9]
    return random.choice(ok) if ok else None


def _with_progress(p, fn):
    global PROGRESS
    old = PROGRESS
    PROGRESS = p
    try:
        return fn()
    finally:
        PROGRESS = old


def _review(gi):
    """上一年级的复习题（上一年级按学完算）。"""
    return _with_progress(1.0, lambda: _MATH[gi - 1]())

GRADES = ["幼儿园小班", "幼儿园中班", "幼儿园大班",
          "一年级", "二年级", "三年级", "四年级", "五年级", "六年级",
          "七年级", "八年级", "九年级"]


def subjects_for(grade):
    """该年级开设、并且题库里有题的科目（按 2022 义务教育课程方案 + 江西实际）。
    ★ 2026-09-25 现场：「选择不同年级科目应该不一样才对」——
      · 幼儿园：数学、语言、常识；一二年级：语文、数学、道德与法治、科学（英语三年级起）；
      · 三到六年级：语文、数学、英语、科学、道德与法治；
      · 七年级：语文、数学、英语、道德与法治、历史、地理、生物；八年级再加物理；
      · 九年级：语文、数学、英语、道德与法治、历史、物理、化学（生物、地理八年级结业，九年级不再开）。
    ★ 与网页后台 lockquiz_rules.subjects_for 同一口径（回归比对）。"""
    gi = GRADES.index(grade)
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


def default_subjects(grade):
    gi = GRADES.index(grade)
    if gi <= 2:
        return ["数学", "常识"]
    if gi <= 4:
        return ["语文", "数学"]
    return ["语文", "数学", "英语"]


@dataclass
class Q:
    subject: str
    text: str
    answer: str
    options: list = field(default_factory=list)  # 为空 = 填空题
    explain: str = ""
    hint: str = ""
    ordered: bool = True  # 多个答案时是否要求顺序一致
    speak: str = ""       # 出题时自动用英语语音读出来的内容（听音选词）
    lesson: str = ""      # 答错时「看讲解」跳到哪一节拼读课（phonics.LESSONS 的键）
    preview: bool = False  # 预习题（课本还没学到的下一页）：标「预习」，答错不扣分
    unit: str = ""        # 出自课本哪个单元（按页码出题时）
    unit_key: str = ""    # 「书键:单元键」：答错时找这个单元挂的讲解视频
    retry: bool = False   # 错题重练（从错题本来的）
    wrong_times: int = 0  # 这道题以前错过几次
    hard: bool = False    # 错得多（服务端按规则判）：出题就亮提示
    key: str = ""         # 错题本里的键

    @property
    def is_choice(self):
        return bool(self.options)


# ======================= 判题 =======================
_FW = {i: i - 0xFEE0 for i in range(0xFF01, 0xFF5F)}  # 全角转半角
_FW.update({0x3000: 0x20, ord("、"): ord(","), ord("；"): ord(","), ord("−"): ord("-"), ord("—"): ord("-")})


def _norm(s):
    s = str(s).translate(_FW).strip().lower()
    return re.sub(r"\s+", "", s)


def _num(s):
    try:
        return Fraction(s)
    except (ValueError, ZeroDivisionError):
        return None


_CN_D = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
_CN_U = {"十": 10, "百": 100, "千": 1000, "万": 10000}
_UNIT_RE = re.compile(r"(?:平方|立方)?(?:千米|公里|分米|厘米|毫米|米|千克|公斤|克|吨|毫升|升|元|角|分钟|分|秒|小时|时|天|日|周|"
                      r"个月|月|年|岁|度|°|个|只|条|本|张|支|朵|棵|块|辆|人|名|位|次|页|件|头|匹|颗|根|台|把|瓶|盒|箱|包|袋|杯|双|对|"
                      r"cm²|cm³|dm²|m²|km²|cm|dm|mm|km|kg|ml|m|g|l|h|min|s)$")


def _cn_int(s):
    """中文数字 → 整数：二十四、一百零五、两千、十三；认不出 → None。"""
    if not s or any(c not in _CN_D and c not in _CN_U for c in s):
        return None
    total, sec, num = 0, 0, None
    for c in s:
        if c in _CN_D:
            num = _CN_D[c]
        else:
            u = _CN_U[c]
            if u == 10000:
                total += (sec + (num or 0)) * u
                sec, num = 0, None
            else:
                sec += (1 if num is None else num) * u
                num = None
    return total + sec + (num or 0)


def _cn_num(s):
    """中文写法 → 数字串：负三、零点五、三分之二、百分之五十、二十四（认不出原样返回）。"""
    t = s
    neg = t.startswith("负")
    if neg:
        t = t[1:]
    m = re.fullmatch(r"(.+?)分之(.+)", t)
    if m:
        a, b = _cn_int(m.group(2)), _cn_int(m.group(1))
        if t.startswith("百分之") and _cn_int(t[3:]) is not None:
            v = "%d%%" % _cn_int(t[3:])
        elif a is not None and b:
            v = "%d/%d" % (a, b)
        else:
            return s
    elif "点" in t:
        i, _, f = t.partition("点")
        iv = _cn_int(i) if i else 0
        if iv is None or not f or any(c not in _CN_D for c in f):
            return s
        v = "%d.%s" % (iv, "".join(str(_CN_D[c]) for c in f))
    else:
        iv = _cn_int(t)
        if iv is None:
            return s
        v = str(iv)
    return ("-" + v) if neg else v


def _smart_num(p):
    """一个答案片段 → Fraction（认得出的写法都换算：1又1/2、1 1/2、50%、√ 不算），认不出 → None。"""
    p = p.replace("根号", "√")
    p = _cn_num(p)
    m = re.fullmatch(r"(-?)(\d+)(?:又|\+| )(\d+)/(\d+)", p)                  # 带分数
    if m:
        v = int(m.group(2)) + Fraction(int(m.group(3)), int(m.group(4)))
        return -v if m.group(1) else v
    if p.endswith("%"):
        v = _num(p[:-1])
        return None if v is None else v / 100
    return _num(p)


def _strip_unit(p):
    """24厘米 / 24 个 / 5元 → 24 / 5（只去掉数字后面的单位）。"""
    for _ in range(2):
        m = re.fullmatch(r"(.*?[\d零〇一二两三四五六七八九十百千万])\s*" + _UNIT_RE.pattern, p)
        if not m:
            break
        p = m.group(1)
    return p


def _parts(s):
    s = str(s).translate(_FW).strip().lower().replace("根号", "√")
    s = re.sub(r"[。．.!！?？\"'“”‘’]+$", "", s) if not re.search(r"\d\.$", s) else s
    s = re.sub(r"(\d)\s+(\d+/\d+)", r"\1又\2", s)                          # 1 1/2 是带分数，不是两个答案
    return [p for p in re.split(r"\s*[,;]\s*|\s+(?=-?\d)", s) if p]


def check_answer(q, user):
    """判断对错（会算）：数值相等就算对 —— 0.5 = 1/2 = 50% = 零点五；二十四 = 24；24厘米 = 24；1又1/2 = 3/2；
    多个答案可用逗号 / 顿号 / 空格隔开（x=3 也认）；方程两个相等的根只填一个也算对。"""
    if q.is_choice:
        return str(user) == q.answer
    a, u = _norm(q.answer), _norm(user)
    if not u:
        return False
    if a == u:
        return True
    ap = [p for p in a.split(",") if p]
    up = [re.sub(r"^[a-z]\d*=", "", p) for p in _parts(user)]               # 允许写 x=3、x1=2
    if not up:
        return False
    if len(ap) > 1 and len(set(ap)) == 1 and len(up) == 1:                    # 重根：x² - 4x + 4 = 0 只填 2
        up = up * len(ap)
    if len(ap) != len(up):
        return False
    an = [_smart_num(p) for p in ap]
    if None in an:                                                         # 文字答案：去掉句末标点、大小写、空格再比
        return [re.sub(r"\s+", "", p) for p in ap] == [re.sub(r"\s+", "", p) for p in up]
    un = [_smart_num(_strip_unit(p)) for p in up]
    if None in un:
        return False
    a_pct = [p.endswith("%") for p in ap]
    if any(a_pct):                                                         # 答案是百分数：写 50 也算（题目问「百分之几」）
        un = [v if not ap_ or "%" in up_ else (v / 100 if v == an_ * 100 else v) for v, ap_, up_, an_ in zip(un, a_pct, up, an)]
    else:                                                                  # 答案不是百分数：写 50% 当 50（「50%」= 题目问的那个数）
        un = [_smart_num(_strip_unit(p)[:-1]) if p.endswith("%") and v is not None and v not in an else v for v, p in zip(un, up)]
    if None in un:
        return False
    return an == un if q.ordered else sorted(an) == sorted(un)


_VOICE_FILL = re.compile(r"^(?:嗯+|呃+|那个|我觉得|我认为|我选|选|答案是|答案|应该是|是|等于|结果是|得)+|(?:吧|啊|呀|吗|嘛|呢|了)+$")
_ORD = {"一": 0, "1": 0, "a": 0, "①": 0, "二": 1, "两": 1, "2": 1, "b": 1, "②": 1, "三": 2, "3": 2, "c": 2, "③": 2,
        "四": 3, "4": 3, "d": 3, "④": 3, "五": 4, "5": 4, "e": 4, "⑤": 4, "六": 5, "6": 5, "f": 5, "⑥": 5}
_CMP = {"大于": ">", "小于": "<", "等于": "=", "大": ">", "小": "<", "相等": "=", "一样": "="}


def _vclean(s):
    s = str(s or "").translate(_FW).strip().lower()
    s = re.sub(r"[\s。，,.!！?？、；;：:\"'“”‘’]+$", "", s)
    s = re.sub(r"^[\s，,。]+", "", s)
    return s


def voice_answer(q, heard):
    """孩子说出来的答案（语音识别的文字）→ 能交的答案；拿不准 → (None, 说明)。返回 (答案, 说明)。
    选择题：说选项内容 / 「第二个」「选 B」「2」/ 比大小说「大于」都认；填空：「答案是二十四」→ 24、「三分之二」→ 2/3、多个数用逗号；
    拼写题：要一个字母一个字母说（O-R-A-N-G-E）—— 只说单词不算（那是在考拼写）。"""
    raw = _vclean(heard)
    if not raw:
        return None, "没听清，再说一次"
    s = _VOICE_FILL.sub("", raw).strip() or raw
    if q.is_choice:
        opts = [str(o) for o in q.options]
        low = [_vclean(o) for o in opts]
        for cand in (raw, s):                                          # 说的就是某个选项
            if cand in low:
                return opts[low.index(cand)], ""
        if all(o in "<>=" for o in opts):                                # 比大小：大于 / 小于 / 等于
            for k, v in sorted(_CMP.items(), key=lambda x: -len(x[0])):
                if k in s and v in opts:
                    return v, ""
        m = re.fullmatch(r"(?:第)?([一二两三四五六1-6a-f①-⑥])(?:个|项|号|个选项)?", s)
        if m and _ORD.get(m.group(1), 99) < len(opts):
            return opts[_ORD[m.group(1)]], ""
        hits = [o for o, lo in zip(opts, low) if lo and (lo in raw)]       # 句子里只出现了一个选项
        if len(hits) == 1:
            return hits[0], ""
        nums = [o for o in opts if _smart_num(o) is not None and _smart_num(o) == _smart_num(_cn_num(s))]
        if len(nums) == 1:
            return nums[0], ""
        return None, "听到「%s」，没对上选项：说选项内容，或者说「第几个」" % raw[:20]
    ans = str(q.answer)
    if re.fullmatch(r"[A-Za-z]+", ans) and is_spelling(q):
        letters = re.findall(r"[a-z]+", raw)
        if letters and all(len(x) == 1 for x in letters):
            return "".join(letters), ""
        return None, "拼写题要一个字母一个字母说，比如 O-R-A-N-G-E"
    if _smart_num(ans.split(",")[0]) is not None:                       # 数字题：把说的数一个个拿出来
        s2 = re.sub(r"(负)?([零〇一二两三四五六七八九十百千万点]+分之[零〇一二两三四五六七八九十百千万]+|百分之[零〇一二两三四五六七八九十百]+|"
                    r"[零〇一二两三四五六七八九十百千万]+(?:点[零〇一二三四五六七八九]+)?)",
                    lambda m: (("-" if m.group(1) else "") + _cn_num(m.group(2))), s)
        s2 = s2.replace("负", "-").replace("减", "-").replace("分之", "/")
        nums = re.findall(r"-?\d+(?:又\d+/\d+|/\d+|\.\d+)?%?", s2)
        need = len([p for p in ans.split(",") if p])
        if not nums:
            return None, "听到「%s」，没听出数字，再说一次" % raw[:20]
        if need == 1:
            return nums[-1], ""                                          # 「七乘八等于五十六」取最后一个数
        if len(nums) >= need:
            return ",".join(nums[-need:]), ""
        if len(set(ans.split(","))) == 1 and len(nums) == 1:
            return nums[0], ""
        return None, "这题要说 %d 个数，听到「%s」" % (need, raw[:20])
    return s, ""


# ======================= 工具函数 =======================
R = random.randint
SYMS = {"●": "圆点", "★": "星星", "▲": "三角形", "♥": "爱心", "■": "方块", "◆": "菱形"}


def choice_q(subject, text, correct, wrongs, explain=""):
    correct = str(correct)
    ws = []
    for w in wrongs:
        w = str(w)
        if w != correct and w not in ws:
            ws.append(w)
    random.shuffle(ws)
    opts = ws[:3] + [correct]
    random.shuffle(opts)
    return Q(subject, text, correct, opts, explain)


def _near(n, lo=None, hi=None, k=3, spread=3):
    c, tries = set(), 0
    while len(c) < k and tries < 200:
        tries += 1
        v = n + (R(-spread, spread) or 1)
        if v != n and (lo is None or v >= lo) and (hi is None or v <= hi):
            c.add(v)
    v = n + 1
    while len(c) < k:
        if v != n:
            c.add(v)
        v += 1
    return list(c)


def _row(s, n):
    return "  ".join(s * n)


def _p(n):  # 负数加括号
    return f"({n})" if n < 0 else str(n)


def _dec(x):
    x = Fraction(x)
    if x.denominator == 1:
        return str(x.numerator)
    return f"{float(x):.6f}".rstrip("0").rstrip(".")


def _fs(x):
    x = Fraction(x)
    return str(x.numerator) if x.denominator == 1 else f"{x.numerator}/{x.denominator}"


def _poly(coefs, var="x"):
    deg = len(coefs) - 1
    parts = []
    for i, c in enumerate(coefs):
        p = deg - i
        if c == 0:
            continue
        v = "" if p == 0 else (var if p == 1 else var + "²")
        mag = abs(c)
        cs = "" if (mag == 1 and p > 0) else str(mag)
        parts.append(("-" if c < 0 else "+", cs + v))
    if not parts:
        return "0"
    s = ("-" if parts[0][0] == "-" else "") + parts[0][1]
    for sg, t in parts[1:]:
        s += f" {sg} {t}"
    return s


def _mq(text, ans, explain="", hint="只填数字", ordered=True):
    return Q("数学", text, str(ans), [], explain or explain_calc(text) or f"正确答案是 {ans}", hint, ordered)


def _mc(text, correct, wrongs, explain=""):
    return choice_q("数学", text, correct, wrongs, explain or explain_calc(text))


# ═══════════════ 解题过程（2026-09-25 现场：「答错的题目需要给出解释，如何计算的」） ═══════════════
# 所有「a 运算 b = ?」的计算题都从这里出步骤 —— 只此一份，别在各年级出题函数里各写各的。
_CN = "零一二三四五六七八九"


def _cn(n):
    """100 以内的数写成中文（口诀用）。"""
    if n < 10:
        return _CN[n]
    t, o = divmod(n, 10)
    return ("" if t == 1 else _CN[t]) + "十" + ("" if o == 0 else _CN[o])


def _koujue(a, b):
    """乘法口诀：小数在前；积小于 10 加「得」。六八四十八、二三得六。"""
    x, y = min(a, b), max(a, b)
    return "%s%s%s%s" % (_CN[x], _CN[y], "得" if x * y < 10 else "", _cn(x * y))


def _digits(n):
    return [int(c) for c in str(n)][::-1]          # 个位在前


_PLACE = ["个位", "十位", "百位", "千位", "万位", "十万位"]


def _explain_add(a, b):
    if a < 10 and b < 10:
        if a + b < 10:
            return "%d + %d = %d" % (a, b, a + b)
        big, small = max(a, b), min(a, b)
        need = 10 - big
        return "凑十法：把 %d 分成 %d 和 %d，先算 %d + %d = 10，再算 10 + %d = %d" % (
            small, need, small - need, big, need, small - need, a + b)
    da, db = _digits(a), _digits(b)
    steps, carry = [], 0
    for i in range(max(len(da), len(db))):
        x, y = (da[i] if i < len(da) else 0), (db[i] if i < len(db) else 0)
        t = x + y + carry
        s = "%s %d + %d%s = %d" % (_PLACE[i] if i < len(_PLACE) else "", x, y, " + 1（进位）" if carry else "", t)
        s += "，写 %d 进 1" % (t - 10) if t >= 10 else ""
        steps.append(s)
        carry = 1 if t >= 10 else 0
    return "列竖式，从个位加起：" + "；".join(steps) + "。所以 %d + %d = %d" % (a, b, a + b)


def _explain_sub(a, b):
    if a < 20 and b < 10 and a >= 10 and a - b < 10:
        return "破十法：%d 分成 10 和 %d，先算 10 - %d = %d，再算 %d + %d = %d" % (
            a, a - 10, b, 10 - b, 10 - b, a - 10, a - b)
    if a < 10:
        return "%d - %d = %d" % (a, b, a - b)
    da, db = _digits(a), _digits(b)
    steps, borrow = [], 0
    for i in range(len(da)):
        y = db[i] if i < len(db) else 0
        name = _PLACE[i] if i < len(_PLACE) else ""
        if borrow and da[i] == 0:
            # 这一位是 0 却被后一位借了：先向前一位借 1 当 10，借出去 1 后剩 9（不能写成「-1」，孩子看不懂）
            steps.append("%s是 0，先向前一位借 1 当 10，借给后一位后剩 9：9 - %d = %d" % (name, y, 9 - y))
            borrow = 1
            continue
        x = da[i] - borrow
        pre = "（被借走 1 后是 %d）" % x if borrow else ""
        if x < y:
            steps.append("%s%s %d - %d 不够减，向前一位借 1 当 10：%d - %d = %d" % (name, pre, x, y, x + 10, y, x + 10 - y))
            borrow = 1
        else:
            if i >= len(db) and not borrow:
                steps.append("%s 直接落下 %d" % (name, x))
            else:
                steps.append("%s%s %d - %d = %d" % (name, pre, x, y, x - y))
            borrow = 0
    return "列竖式，从个位减起：" + "；".join(steps) + "。所以 %d - %d = %d" % (a, b, a - b)


def _explain_mul(a, b):
    if a < 10 and b < 10:
        return "乘法口诀：%s，所以 %d × %d = %d" % (_koujue(a, b), a, b, a * b)
    if b < 10 or a < 10:
        big, small = (a, b) if b < 10 else (b, a)
        parts = [int(d) * 10 ** i for i, d in enumerate(_digits(big)) if d][::-1]
        return "把 %d 拆成 %s，分别乘 %d：%s = %s = %d" % (
            big, " + ".join(map(str, parts)), small, " + ".join("%d × %d" % (p, small) for p in parts),
            " + ".join(str(p * small) for p in parts), a * b)
    tens, ones = (b // 10) * 10, b % 10
    return "把 %d 拆成 %d + %d：%d × %d + %d × %d = %d + %d = %d" % (
        b, tens, ones, a, tens, a, ones, a * tens, a * ones, a * b) if ones else \
        "先算 %d × %d = %d，再在末尾添 %d 个 0：%d" % (a, b // 10 ** (len(str(b)) - len(str(b).rstrip("0"))),
                                                   a * int(str(b).rstrip("0")), len(str(b)) - len(str(b).rstrip("0")), a * b)


def _signed(n):
    return "(%s)" % n if n < 0 else str(n)


def _explain_signed(a, op, b):
    r = {"+": a + b, "-": a - b, "×": a * b}[op]
    if op == "+":
        if (a >= 0) == (b >= 0):
            why = "同号相加：取相同的符号，绝对值相加 %d + %d = %d" % (abs(a), abs(b), abs(r))
        else:
            why = "异号相加：取绝对值大的那个数的符号，用大绝对值减小绝对值 %d - %d = %d" % (
                max(abs(a), abs(b)), min(abs(a), abs(b)), abs(r))
        return "%s，所以结果是 %d" % (why, r)
    if op == "-":
        return "减去一个数等于加上它的相反数：%s - %s = %s + %s = %d" % (_signed(a), _signed(b), _signed(a), _signed(-b), r)
    return "%s：%d × %d = %d，所以结果是 %d" % ("同号得正" if (a >= 0) == (b >= 0) else "异号得负", abs(a), abs(b), abs(r), r)


def _explain_dec(a, op, b):
    fa, fb = Fraction(a), Fraction(b)
    if op in "+-":
        n = max(len(a.split(".")[1]) if "." in a else 0, len(b.split(".")[1]) if "." in b else 0)
        r = fa + fb if op == "+" else fa - fb
        return "小数点对齐（位数不够补 0）：%s %s %s，按整数那样%s，结果 %s" % (
            ("%." + str(n) + "f") % float(fa), op, ("%." + str(n) + "f") % float(fb), "加" if op == "+" else "减", _dec(r))
    if op == "×":
        na = len(a.split(".")[1]) if "." in a else 0
        nb = len(b.split(".")[1]) if "." in b else 0
        ia, ib = int(a.replace(".", "")), int(b.replace(".", ""))
        _pt = ("%." + str(na + nb) + "f") % float(fa * fb)
        return "先按整数算：%d × %d = %d；两个因数一共有 %d 位小数，就从积的右边数出 %d 位点上小数点：%s%s" % (
            ia, ib, ia * ib, na + nb, na + nb, _pt, "，末尾的 0 可以去掉，即 %s" % _dec(fa * fb) if _pt != _dec(fa * fb) else "")
    q = fa / fb
    return "想乘法：%s × %s = %s，所以 %s ÷ %s = %s" % (b, _dec(q), a, a, b, _dec(q))


def _explain_frac(a, op, b):
    fa, fb = Fraction(a), Fraction(b)
    if op == "×":
        r = fa * fb
        return "分子乘分子、分母乘分母：%s × %s = (%d×%d)/(%d×%d) = %d/%d%s" % (
            a, b, fa.numerator, fb.numerator, fa.denominator, fb.denominator, fa.numerator * fb.numerator,
            fa.denominator * fb.denominator, "，约分得 %s" % _fs(r) if _fs(r) != "%d/%d" % (
                fa.numerator * fb.numerator, fa.denominator * fb.denominator) else "")
    r = fa / fb
    return "除以一个数等于乘它的倒数：%s ÷ %s = %s × %s = %s" % (a, b, a, _fs(1 / fb), _fs(r))


_CALC_RE = re.compile(r"^\(?(-?[\d./]+)\)?\s*([+\-×÷])\s*\(?(-?[\d./]+)\)?\s*=\s*\?$")


def explain_calc(text):
    """「a 运算 b = ?」→ 解题过程；认不出的题型返回空串（用题目自带的解析）。"""
    m = _CALC_RE.match((text or "").strip())
    if not m:
        return ""
    a, op, b = m.groups()
    try:
        if "/" in a or "/" in b:
            return _explain_frac(a, op, b) if op in "×÷" else ""
        if "." in a or "." in b:
            return _explain_dec(a, op, b)
        x, y = int(a), int(b)
        if x < 0 or y < 0:
            return _explain_signed(x, op, y) if op in "+-×" else ""
        if op == "+":
            return _explain_add(x, y)
        if op == "-":
            return _explain_sub(x, y)
        if op == "×":
            return _explain_mul(x, y)
        if op == "÷" and y and x % y == 0:
            return "想乘法：%d × %d = %d，所以 %d ÷ %d = %d" % (y, x // y, x, x, y, x // y)
    except (ValueError, ZeroDivisionError, IndexError):
        return ""
    return ""


# ======================= 数学（按年级生成） =======================
def _m_k0():
    s = random.choice(list(SYMS))
    if random.random() < 0.7:
        n = R(1, 5)
        return _mc(f"数一数，一共有几个{SYMS[s]}？\n\n{_row(s, n)}", n, _near(n, 1, 6), f"一个一个数，一共 {n} 个")
    a, b = R(1, 5), R(1, 5)
    while a == b:
        b = R(1, 5)
    return _mc(f"哪边的{SYMS[s]}多？\n\n左边：{_row(s, a)}\n右边：{_row(s, b)}",
               "左边" if a > b else "右边", ["左边", "右边", "一样多"])


def _m_k1():
    s = random.choice(list(SYMS))
    if random.random() < 0.5:
        n = R(3, 10)
        return _mc(f"数一数，一共有几个{SYMS[s]}？\n\n{_row(s, n)}", n, _near(n, 1, 10), f"一共 {n} 个")
    a = R(1, 4)
    b = R(1, 5 - a)
    return _mc(f"先有 {a} 个{SYMS[s]}，又来了 {b} 个，一共有几个？\n\n{_row(s, a)}   +   {_row(s, b)}",
               a + b, _near(a + b, 1, 7), f"{a} + {b} = {a + b}")


def _m_k2():
    k = random.choice(["add", "sub", "split"])
    if k == "add":
        a = R(1, 9)
        b = R(1, 10 - a)
        return _mc(f"{a} + {b} = ?", a + b, _near(a + b, 0, 12))
    if k == "sub":
        a = R(2, 10)
        b = R(1, a)
        return _mc(f"{a} - {b} = ?", a - b, _near(a - b, 0, 10))
    n = R(3, 10)
    a = R(1, n - 1)
    return _mc(f"{n} 可以分成 {a} 和几？", n - a, _near(n - a, 0, 10), f"{a} + {n - a} = {n}")


def _m_g1():
    k = _pick([("k10", 0), ("cmp10", 0), ("jin", 0.4), ("tui", 0.5), ("cmp", 0.65), ("add2", 0.7), ("zs", 0.8)])
    if k == "k10":
        a = R(0, 9)
        b = R(0, 10 - a)
        return _mq(f"{a} + {b} = ?", a + b) if random.random() < 0.5 else _mq(f"{a + b} - {b} = ?", a)
    if k == "cmp10":
        a, b = R(0, 20), R(0, 20)
        return _mc(f"在○里填上 >、< 或 =\n\n{a}  ○  {b}", ">" if a > b else ("<" if a < b else "="), [">", "<", "="])
    if k in ("jin", "tui"):
        a = R(2, 9)
        b = R(max(2, 11 - a), 9)
        if k == "jin":
            return _mq(f"{a} + {b} = ?", a + b, "凑十法：先凑成10再加剩下的")
        return _mq(f"{a + b} - {b} = ?", a, "想加算减")
    if k == "zs":
        a, b = R(1, 8) * 10, 0
        b = R(1, (100 - a) // 10) * 10
        if random.random() < 0.5:
            return _mq(f"{a} + {b} = ?", a + b)
        return _mq(f"{a + b} - {b} = ?", a)
    if k == "add2":
        a = R(2, 9) * 10
        b = R(1, 9)
        return _mq(f"{a} + {b} = ?", a + b)
    a, b = R(10, 99), R(10, 99)
    ans = ">" if a > b else ("<" if a < b else "=")
    return _mc(f"在○里填上 >、< 或 =\n\n{a}  ○  {b}", ans, [">", "<", "="])


def _m_g2():
    k = _pick([("add", 0), ("sub", 0), ("mul", 0.25), ("div", 0.5), ("rem", 0.75)])
    if k == "add":
        a = R(10, 89)
        b = R(10, 99 - a) if a < 89 else 10
        return _mq(f"{a} + {b} = ?", a + b)
    if k == "sub":
        a = R(30, 99)
        b = R(10, a - 1)
        return _mq(f"{a} - {b} = ?", a - b)
    if k == "mul":
        a, b = R(2, 9), R(2, 9)
        return _mq(f"{a} × {b} = ?", a * b, f"乘法口诀：{min(a, b)}{max(a, b)}{a * b}")
    if k == "div":
        b, q = R(2, 9), R(2, 9)
        return _mq(f"{b * q} ÷ {b} = ?", q, f"想：{b} × {q} = {b * q}")
    d, q = R(3, 9), R(1, 9)
    r = R(1, d - 1)
    return _mq(f"{d * q + r} ÷ {d} = ( ) …… ( )", f"{q},{r}",
               f"{d} × {q} = {d * q}，{d * q + r} - {d * q} = {r}，所以商 {q} 余 {r}",
               hint="先填商，再填余数，中间用逗号隔开，例如：3,2")


_UNITS = [("千克", "克", 1000), ("米", "厘米", 100), ("分米", "厘米", 10), ("时", "分", 60),
          ("分", "秒", 60), ("吨", "千克", 1000), ("千米", "米", 1000)]


def _m_g3():
    k = _pick([("add", 0), ("sub", 0), ("unit", 0.1), ("mul1", 0.3), ("div1", 0.5), ("mul22", 0.7)])
    if k == "add":
        a = R(100, 800)
        b = R(100, 999 - a)
        return _mq(f"{a} + {b} = ?", a + b)
    if k == "sub":
        a = R(300, 999)
        b = R(100, a - 1)
        return _mq(f"{a} - {b} = ?", a - b)
    if k == "mul1":
        a, b = R(12, 400), R(2, 9)
        return _mq(f"{a} × {b} = ?", a * b)
    if k == "div1":
        d, q = R(2, 9), R(12, 150)
        return _mq(f"{d * q} ÷ {d} = ?", q)
    if k == "mul22":
        a, b = R(11, 99), R(11, 99)
        return _mq(f"{a} × {b} = ?", a * b)
    big, small, rate = random.choice(_UNITS)
    n = R(2, 9)
    return _mq(f"{n} {big} = (   ) {small}", n * rate, f"1 {big} = {rate} {small}，所以 {n} {big} = {n * rate} {small}")


def _m_g4():
    k = _pick([("mul32", 0.3), ("div2", 0.4), ("easy", 0.55), ("dec", 0.75)])
    if k is None:
        return _review(6)
    if k == "mul32":
        a, b = R(100, 999), R(11, 99)
        return _mq(f"{a} × {b} = ?", a * b)
    if k == "div2":
        d, q = R(11, 99), R(2, 40)
        return _mq(f"{d * q} ÷ {d} = ?", q, f"想：{d} × {q} = {d * q}")
    if k == "dec":
        a, b = Fraction(R(11, 999), 100), Fraction(R(11, 999), 100)
        if random.random() < 0.5:
            return _mq(f"{_dec(a)} + {_dec(b)} = ?", _dec(a + b), hint="填小数，例如 3.25")
        a, b = max(a, b), min(a, b)
        return _mq(f"{_dec(a)} - {_dec(b)} = ?", _dec(a - b), hint="填小数，例如 3.25")
    t = random.choice(["25x4", "125x8", "dist"])
    if t == "25x4":
        n = R(3, 49)
        return _mq(f"用简便方法计算：25 × {n} × 4 = ?", 100 * n, f"先算 25 × 4 = 100，再乘 {n}")
    if t == "125x8":
        n = R(3, 29)
        return _mq(f"用简便方法计算：125 × {n} × 8 = ?", 1000 * n, f"先算 125 × 8 = 1000")
    a = R(12, 99)
    b = R(11, 89)
    return _mq(f"用简便方法计算：{a} × {b} + {a} × {100 - b} = ?", a * 100,
               f"乘法分配律：{a} × ({b} + {100 - b}) = {a} × 100")


def _m_g5():
    k = _pick([("dmul", 0), ("ddiv", 0.15), ("eq", 0.35), ("gcd", 0.6), ("lcm", 0.65)])
    if k == "dmul":
        a, b = Fraction(R(11, 99), 10), random.choice([Fraction(R(2, 9)), Fraction(R(11, 49), 10)])
        return _mq(f"{_dec(a)} × {_dec(b)} = ?", _dec(a * b), hint="填小数，例如 3.25")
    if k == "ddiv":
        b, q = R(2, 9), Fraction(R(11, 99), 10)
        return _mq(f"{_dec(q * b)} ÷ {b} = ?", _dec(q), hint="填小数，例如 3.25")
    if k == "eq":
        x = R(2, 30)
        t = random.choice([1, 2, 3])
        if t == 1:
            a = R(2, 50)
            return _mq(f"解方程：x + {a} = {x + a}\n\nx = ?", x, f"x = {x + a} - {a} = {x}")
        if t == 2:
            a = R(2, 12)
            return _mq(f"解方程：{a}x = {a * x}\n\nx = ?", x, f"x = {a * x} ÷ {a} = {x}")
        a, b = R(2, 9), R(1, 30)
        return _mq(f"解方程：{a}x + {b} = {a * x + b}\n\nx = ?", x,
                   f"{a}x = {a * x + b} - {b} = {a * x}，x = {x}")
    a, b = R(4, 36), R(4, 36)
    while a == b:
        b = R(4, 36)
    if k == "gcd":
        return _mq(f"{a} 和 {b} 的最大公因数是多少？", math.gcd(a, b))
    return _mq(f"{a} 和 {b} 的最小公倍数是多少？", a * b // math.gcd(a, b))


def _rand_frac():
    d = R(2, 9)
    return Fraction(R(1, d * 2), d)


def _m_g6():
    k = _pick([("fmul", 0), ("fdiv", 0.2), ("ratio", 0.3), ("circle", 0.35), ("pct", 0.45)])
    fh = "分数写成 a/b 的形式，例如 3/4"
    if k == "fmul":
        a, b = _rand_frac(), _rand_frac()
        return _mq(f"{_fs(a)} × {_fs(b)} = ?", _fs(a * b), hint=fh)
    if k == "fdiv":
        a, b = _rand_frac(), _rand_frac()
        return _mq(f"{_fs(a)} ÷ {_fs(b)} = ?", _fs(a / b), f"除以一个数等于乘它的倒数，答案 {_fs(a / b)}", hint=fh)
    if k == "pct":
        n = R(2, 30) * 10
        p = random.choice([10, 20, 25, 30, 40, 50, 60, 75, 80])
        return _mq(f"{n} 的 {p}% 是多少？", _dec(Fraction(n * p, 100)), f"{n} × {p}% = {_dec(Fraction(n * p, 100))}")
    if k == "ratio":
        x, y = R(1, 9), R(1, 9)
        while math.gcd(x, y) != 1 or x == y:
            x, y = R(1, 9), R(1, 9)
        m = R(2, 12)
        return _mq(f"把 {x * m} : {y * m} 化成最简整数比", f"{x}:{y}", f"前项和后项同时除以 {m}",
                   hint="用冒号，例如 3:2")
    r = R(1, 10)
    return _mq(f"一个圆的半径是 {r} 厘米，它的面积是多少平方厘米？（π 取 3.14）", _dec(Fraction(314 * r * r, 100)),
               f"S = πr² = 3.14 × {r} × {r}", hint="只填数字，可以是小数")


def _m_g7():
    k = _pick([("rat", 0.05), ("pow", 0.2), ("val", 0.3), ("eq", 0.4)])
    if k is None:
        return _review(9)
    if k == "rat":
        a, b = R(-20, 20) or 3, R(-20, 20) or -4
        op = random.choice(["+", "-", "×"])
        ans = a + b if op == "+" else (a - b if op == "-" else a * b)
        return _mq(f"{_p(a)} {op} {_p(b)} = ?", ans, hint="负数请写负号，例如 -5")
    if k == "pow":
        a, n = R(1, 5), random.choice([2, 3, 4])
        sup = {2: "²", 3: "³", 4: "⁴"}[n]
        return _mq(f"(-{a}){sup} = ?", (-a) ** n, "负数的偶次方是正数，奇次方是负数", hint="负数请写负号")
    if k == "eq":
        x = R(-9, 9)
        a, c = R(2, 9), R(1, 9)
        while c == a:
            c = R(1, 9)
        b = R(-15, 15)
        d = a * x + b - c * x
        return _mq(f"解方程：{_poly([a, b])} = {_poly([c, d])}\n\nx = ?", x,
                   f"移项：({a} - {c})x = {d} - ({b})，x = {x}", hint="只填 x 的值")
    x = R(-5, 5)
    a, b = random.choice([-3, -2, 2, 3]), R(-9, 9)
    return _mq(f"当 x = {x} 时，代数式 {_poly([a, 0, b])} 的值是多少？", a * x * x + b, hint="负数请写负号")


_TRIPLES = [(3, 4, 5), (5, 12, 13), (6, 8, 10), (8, 15, 17), (9, 12, 15), (7, 24, 25), (12, 16, 20)]


def _m_g8():
    k = _pick([("pyth", 0), ("sqrt", 0.1), ("cbrt", 0.12), ("lin", 0.25), ("sys", 0.35)])
    if k == "sqrt":
        n = R(2, 25)
        return _mq(f"{n * n} 的算术平方根是多少？", n)
    if k == "cbrt":
        n = R(-5, 5) or 2
        return _mq(f"{n ** 3} 的立方根是多少？", n, hint="负数请写负号")
    if k == "pyth":
        a, b, c = random.choice(_TRIPLES)
        if random.random() < 0.5:
            return _mq(f"直角三角形两条直角边分别是 {a} 和 {b}，斜边长是多少？", c, f"勾股定理：√({a}² + {b}²) = {c}")
        return _mq(f"直角三角形的斜边是 {c}，一条直角边是 {a}，另一条直角边是多少？", b, f"√({c}² - {a}²) = {b}")
    if k == "sys":
        x, y = R(-6, 6), R(-6, 6)
        while True:
            a1, b1, a2, b2 = R(1, 5), R(-5, 5) or 1, R(1, 5), R(-5, 5) or -1
            if a1 * b2 - a2 * b1 != 0:
                break
        def line(a, b, c):
            by = f"+ {b}y" if b > 0 else f"- {-b}y"
            by = by.replace(" 1y", " y")
            ax = "x" if a == 1 else f"{a}x"
            return f"{ax} {by} = {c}"
        return _mq(f"解方程组：\n{line(a1, b1, a1 * x + b1 * y)}\n{line(a2, b2, a2 * x + b2 * y)}",
                   f"{x},{y}", f"x = {x}，y = {y}", hint="按 x,y 顺序填，用逗号隔开，例如 2,-1")
    kk, b, x = R(-5, 5) or 2, R(-9, 9), R(-5, 5)
    return _mq(f"一次函数 y = {_poly([kk, b])}，当 x = {x} 时，y = ?", kk * x + b, hint="负数请写负号")


_TRIG = [("sin30°", "1/2"), ("cos60°", "1/2"), ("tan45°", "1"), ("sin60°", "√3/2"), ("cos30°", "√3/2"),
         ("sin45°", "√2/2"), ("cos45°", "√2/2"), ("tan60°", "√3"), ("tan30°", "√3/3")]


def _m_g9():
    k = _pick([("quad", 0.1), ("disc", 0.15), ("inv", 0.4), ("trig", 0.5)])
    if k is None:
        return _review(11)
    if k == "quad":
        p, q = R(-9, 9), R(-9, 9)
        return _mq(f"解方程：{_poly([1, -(p + q), p * q])} = 0", f"{p},{q}",
                   f"因式分解：(x - {_p(p)})(x - {_p(q)}) = 0", hint="两个根用逗号隔开，例如 2,-3（两根相等也写两次）",
                   ordered=False)
    if k == "trig":
        name, val = random.choice(_TRIG)
        vals = list({v for _, v in _TRIG} | {"0", "2"})
        return _mc(f"{name} = ?", val, [v for v in vals if v != val])
    if k == "inv":
        x0 = random.choice([-4, -3, -2, -1, 1, 2, 3, 4])
        y0 = R(-6, 6) or 3
        return _mq(f"反比例函数 y = k/x 的图象经过点 ({x0}, {y0})，则 k = ?", x0 * y0, f"k = x·y = {x0 * y0}",
                   hint="负数请写负号")
    t = random.choice(["two", "one", "none"])
    if t == "one":
        p = R(-6, 6)
        a, b, c = 1, -2 * p, p * p
    elif t == "two":
        p, q = R(-6, 6), R(-6, 6)
        while p == q:
            q = R(-6, 6)
        a, b, c = 1, -(p + q), p * q
    else:
        a, b = 1, R(-4, 4)
        c = b * b // 4 + R(1, 6)
    D = b * b - 4 * a * c
    ans = "有两个不相等的实数根" if D > 0 else ("有两个相等的实数根" if D == 0 else "没有实数根")
    return _mc(f"方程 {_poly([a, b, c])} = 0 的根的情况是？", ans,
               ["有两个不相等的实数根", "有两个相等的实数根", "没有实数根"], f"Δ = b² - 4ac = {D}")


_MATH = [_m_k0, _m_k1, _m_k2, _m_g1, _m_g2, _m_g3, _m_g4, _m_g5, _m_g6, _m_g7, _m_g8, _m_g9]


def math_q(gi):
    # 开学头几周（进度不到三成）：四成机会出上一年级的复习题，免得新学的题型太少、翻来覆去就那几道
    if gi >= 4 and PROGRESS < 0.3 and random.random() < 0.4:
        return _review(gi)
    return _MATH[gi]()


# ======================= 语文 =======================
_TONES = ["āáǎà", "ōóǒò", "ēéěè", "īíǐì", "ūúǔù", "ǖǘǚǜ"]


def _tone_variants(py):
    for group in _TONES:
        for ch in group:
            if ch in py:
                return [py.replace(ch, o) for o in group if o != ch]
    return []


def _nearest(d, g):
    keys = sorted(d)
    return max([k for k in keys if k <= g] or [keys[0]])


def chinese_q(gi):
    g = gi - 2  # 1~9
    if g > 1 and PROGRESS < 0.3 and random.random() < 0.4:
        return _with_progress(1.0, lambda: chinese_q(gi - 1))      # 开学初穿插上一年级复习
    kinds = ["py", "py", "poem", "poem", "author"] + (["anto"] if g <= 3 else [])
    k = random.choice(kinds)
    if k == "py":
        pool = bank.SHENGZI[_nearest(bank.SHENGZI, g)]
        ch, py = random.choice(_upto(pool, 6))              # 只考学到的生字（干扰项可以用整册的）
        others = [p for c, p in pool if p != py]
        wr = _tone_variants(py)[:2] + random.sample(others, min(2, len(others)))
        return choice_q("语文", f"“{ch}”字的正确读音是？", py, wr, f"“{ch}”读 {py}")
    if k == "anto":
        a, b = random.choice(bank.ANTONYMS)
        if random.random() < 0.5:
            a, b = b, a
        others = [x for p in bank.ANTONYMS for x in p if x not in (a, b)]
        return choice_q("语文", f"“{a}”的反义词是？", b, random.sample(others, 3))
    pk = _nearest(bank.POEMS, g)
    pool = bank.POEMS[pk]
    title, author, text = random.choice(_upto(pool, 1))   # 只考学到的古诗
    if k == "author":
        authors = list({p[1] for ps in bank.POEMS.values() for p in ps if p[1] != author})
        return choice_q("语文", f"古诗《{title}》的作者是？", author, random.sample(authors, 3), f"《{title}》的作者是{author}")
    lines = text.split("|")
    i = R(0, len(lines) - 2)
    cur, nxt = lines[i], lines[i + 1]
    near = [ln for kk in bank.POEMS if abs(kk - pk) <= 2 for p in bank.POEMS[kk] for ln in p[2].split("|")]
    cand = [ln for ln in near if ln not in (cur, nxt) and len(ln) == len(nxt)]
    if len(cand) < 3:
        cand = [ln for ln in near if ln not in (cur, nxt)]
    return choice_q("语文", f"《{title}》（{author}）\n\n“{cur}”的下一句是？", nxt, random.sample(cand, 3),
                    f"{cur}，{nxt}")


# ======================= 英语 =======================
def english_q(gi):
    if PHONICS_ON and gi in (5, 6) and random.random() < 0.4:
        p = phonics.practice(gi, PROGRESS)
        if p["kind"] == "choice":
            q = choice_q("英语", p["text"], p["answer"], p["wrongs"], p["explain"])
        else:
            q = Q("英语", p["text"], p["answer"], [], p["explain"], p.get("hint", ""))
        q.speak, q.lesson = p.get("speak", ""), p["lesson"]
        return q
    q = _english_vocab_q(gi)
    if gi <= 6 and not q.lesson:
        _w = q.answer if q.answer.isascii() and len(q.answer) > 1 else ""
        _w = _w or (q.explain.replace("完整单词是 ", "") if q.explain.startswith("完整单词是") else "")
        if not _w:
            m = re.search(r"“([A-Za-z]+)”", q.text)
            _w = m.group(1) if m else ""
        if _w and " " not in _w:
            q.lesson = phonics.lesson_for_word(_w)
    return q


def _english_vocab_q(gi):
    g = max(3, gi - 2)
    if g > 3 and PROGRESS < 0.3 and random.random() < 0.4:
        return _with_progress(1.0, lambda: _english_vocab_q(gi - 1))   # 开学初穿插上一年级单词
    pool = bank.VOCAB[_nearest(bank.VOCAB, g)]
    en, cn = random.choice(_upto(pool, 8))                 # 只考学到的单词（干扰项可以用整册的）
    kinds = ["e2c", "c2e"] + (["spell"] if g >= 5 and " " not in en and len(en) >= 4 else [])
    k = random.choice(kinds)
    if k == "e2c":
        return choice_q("英语", f"“{en}” 的中文意思是？", cn, random.sample([c for e, c in pool if c != cn], 3))
    if k == "c2e":
        return choice_q("英语", f"“{cn}” 用英语怎么说？", en, random.sample([e for e, c in pool if e != en], 3))
    idx = R(0, len(en) - 1)
    masked = " ".join("_" if j == idx else ch for j, ch in enumerate(en))
    return Q("英语", f"补全单词（{cn}）：\n\n{masked}", en[idx].lower(), [], f"完整单词是 {en}",
             "只填缺少的那一个字母")


# ======================= 出题入口 =======================
_GEN = {"数学": math_q, "语文": chinese_q, "英语": english_q}


def _from_static(subject, gi):
    items = [s for s in bank.STATIC.get(subject, []) if s[0] <= gi <= s[1]]
    if not items:
        return None
    lo, hi, text, ans, wrongs, exp = random.choice(items)
    return choice_q(subject, text, ans, wrongs, exp)


def _from_custom(c):
    opts = [o.strip() for o in c.get("options", []) if o.strip()]
    if opts:
        o = opts[:]
        random.shuffle(o)
        return Q(c["subject"], c["text"], c["answer"], o, c.get("explain", ""))
    return Q(c["subject"], c["text"], c["answer"], [], c.get("explain", ""), "")


def _gen_once(gi, subject, cpool):
    bc = BOOK_CFG.get(subject)
    _books = textbooks.all_books()
    if bc and bc.get("book") in _books and _books[bc["book"]]["grade"] == GRADES[gi]:
        q = make_book_q(bc)
        if q is not None:
            return q
    has_builtin = subject in _GEN or any(s[0] <= gi <= s[1] for s in bank.STATIC.get(subject, []))
    if cpool and (not has_builtin or random.random() < 0.5):
        return _from_custom(random.choice(cpool))
    if subject in _GEN and not (subject == "英语" and gi < 5) and not (subject == "语文" and gi < 3):
        return _GEN[subject](gi)
    return _from_static(subject, gi) or math_q(gi)


# ═══════════════ 按课本页码出题（2026-09-25） ═══════════════
# 现场：「老师说今天学到 P6，题目就从 P6 之前的出，再加 P7 预习；家长可以设置」。目录与页码在 textbooks.py。
def _bq(subject, text, ans, wrongs=None, explain="", hint="只填数字"):
    if wrongs:
        return choice_q(subject, text, ans, wrongs, explain)
    return Q(subject, text, str(ans), [], explain or explain_calc(text) or "正确答案是 %s" % ans, hint)


def _t_observe(u, ctx):
    items = [("从不同方向观察同一个物体，看到的形状可能怎样？", "可能不同", ["一定相同", "一定都是正方形", "什么也看不到"]),
             ("一个正方体（每个面都是正方形），从正面、上面、侧面看，看到的都是？", "正方形", ["长方形", "三角形", "圆形"]),
             ("一个圆柱（像立着的易拉罐），从上面看到的形状是？", "圆形", ["长方形", "正方形", "三角形"]),
             ("一个圆柱（像立着的易拉罐），从正面看到的形状是？", "长方形", ["圆形", "三角形", "梯形"]),
             ("一个球，从任何方向看到的形状都是？", "圆形", ["正方形", "长方形", "三角形"]),
             ("一个长方体盒子，从上面最多能同时看到它的几个面？", "1个", ["2个", "3个", "6个"])]
    t, a, w = random.choice(items)
    return _bq("数学", t, a, w)


def _t_mixed_ops(u, ctx):
    k = random.choice(["same", "muladd", "mulsub", "divadd", "br_mul", "br_div", "mul_br"])
    if k == "same":
        a, b = R(20, 90), R(10, 60)
        c = R(1, a + b - 1)
        return _bq("数学", "%d + %d - %d = ?" % (a, b, c), a + b - c,
                   explain="只有加减法，从左往右算：先算 %d + %d = %d，再算 %d - %d = %d" % (a, b, a + b, a + b, c, a + b - c))
    if k in ("muladd", "mulsub"):
        b, c = R(2, 9), R(2, 9)
        a = R(b * c + 1, 90) if k == "mulsub" else R(5, 90)
        r = a + b * c if k == "muladd" else a - b * c
        op = "+" if k == "muladd" else "-"
        return _bq("数学", "%d %s %d × %d = ?" % (a, op, b, c), r,
                   explain="先乘除后加减：先算 %d × %d = %d，再算 %d %s %d = %d" % (b, c, b * c, a, op, b * c, r))
    if k == "divadd":
        c, qv = R(2, 9), R(2, 9)
        a = R(5, 80)
        return _bq("数学", "%d + %d ÷ %d = ?" % (a, c * qv, c), a + qv,
                   explain="先乘除后加减：先算 %d ÷ %d = %d，再算 %d + %d = %d" % (c * qv, c, qv, a, qv, a + qv))
    if k == "br_mul":
        a, b, c = R(2, 30), R(2, 30), R(2, 9)
        return _bq("数学", "(%d + %d) × %d = ?" % (a, b, c), (a + b) * c,
                   explain="有括号先算括号里：%d + %d = %d，再算 %d × %d = %d" % (a, b, a + b, a + b, c, (a + b) * c))
    if k == "br_div":
        c, qv = R(2, 9), R(2, 12)
        a = R(1, c * qv - 1)
        b = c * qv - a
        return _bq("数学", "(%d + %d) ÷ %d = ?" % (a, b, c), qv,
                   explain="先算括号里：%d + %d = %d，再算 %d ÷ %d = %d" % (a, b, c * qv, c * qv, c, qv))
    b, c = R(2, 9), R(2, 9)
    a = R(2, 9)
    return _bq("数学", "%d × (%d + %d) = ?" % (a, b, c), a * (b + c),
               explain="先算括号里：%d + %d = %d，再算 %d × %d = %d" % (b, c, b + c, a, b + c, a * (b + c)))


_LEN = [("厘米", "毫米", 10), ("分米", "厘米", 10), ("米", "分米", 10), ("米", "厘米", 100), ("千米", "米", 1000)]
_MASS = [("千克", "克", 1000), ("吨", "千克", 1000)]


def _conv(subject, table, choose):
    big, small, rate = random.choice(table)
    n = R(2, 9)
    if random.random() < 0.5:
        return _bq(subject, "%d %s = (   ) %s" % (n, big, small), n * rate,
                   explain="1 %s = %d %s，所以 %d %s = %d %s" % (big, rate, small, n, big, n * rate, small))
    return _bq(subject, "%d %s = (   ) %s" % (n * rate, small, big), n,
               explain="%d %s = 1 %s，%d 里有 %d 个 %d，所以是 %d %s" % (rate, small, big, n * rate, n, rate, n, big))


def _t_len_units(u, ctx):
    if random.random() < 0.55:
        return _conv("数学", _LEN, None)
    t, a, w = random.choice([("一支铅笔长约 18（  ）", "厘米", ["毫米", "分米", "米"]),
                             ("一枚 1 元硬币厚约 2（  ）", "毫米", ["厘米", "分米", "米"]),
                             ("教室的门高约 2（  ）", "米", ["厘米", "分米", "千米"]),
                             ("从家走到学校大约 2（  ）", "千米", ["米", "分米", "厘米"]),
                             ("一拃（张开手掌）长约 1（  ）", "分米", ["毫米", "米", "千米"])])
    return _bq("数学", "填上合适的单位：" + t, a, w, "按生活中的实际大小判断")


def _t_mass_units(u, ctx):
    if random.random() < 0.55:
        return _conv("数学", _MASS, None)
    t, a, w = random.choice([("一个鸡蛋约重 50（  ）", "克", ["千克", "吨", "米"]),
                             ("一袋大米约重 10（  ）", "千克", ["克", "吨", "厘米"]),
                             ("一头大象约重 5（  ）", "吨", ["千克", "克", "米"]),
                             ("一个苹果约重 200（  ）", "克", ["千克", "吨", "分米"])])
    return _bq("数学", "填上合适的单位：" + t, a, w, "1 千克 = 1000 克，1 吨 = 1000 千克；按实际轻重判断")


def _t_mul_oral(u, ctx):
    k = random.choice([10, 100, 1000])
    a, b = R(1, 9), R(2, 9)
    names = {10: "十", 100: "百", 1000: "千"}
    return _bq("数学", "%d × %d = ?" % (a * k, b), a * k * b,
               explain="%d 个%s乘 %d 是 %d 个%s，就是 %d" % (a, names[k], b, a * b, names[k], a * k * b))


def _t_mul1(u, ctx):
    a, b = R(12, 999), R(2, 9)
    return _bq("数学", "%d × %d = ?" % (a, b), a * b)


def _t_estimate(u, ctx):
    base = R(2, 9) * 100
    a = base + random.choice([-3, -2, -1, 1, 2, 3, 4])
    b = R(2, 9)
    ans = base * b
    return _bq("数学", "估一估：%d × %d 大约是多少？" % (a, b), ans, [ans - 100 * b if ans > 100 * b else ans + 200, ans + 100 * b, ans // 2],
               "把 %d 看成接近的整百数 %d，%d × %d = %d" % (a, base, base, b, ans))


def _t_code(u, ctx):
    t, a, w = random.choice([("我国的邮政编码一共有几位数字？", "6位", ["4位", "8位", "11位"]),
                             ("我国的居民身份证号码一共有几位？", "18位", ["15位", "11位", "6位"]),
                             ("身份证号码的第 7～14 位表示的是？", "出生日期", ["住址", "电话号码", "身高"]),
                             ("身份证号码倒数第二位是单数（奇数），表示这个人是？", "男性", ["女性", "小孩", "老人"]),
                             ("手机号码一般有几位？", "11位", ["6位", "8位", "18位"])])
    return _bq("数学", t, a, w)


def _t_lines(u, ctx):
    t, a, w = random.choice([("线段有几个端点？", "2个", ["1个", "0个", "无数个"]),
                             ("射线有几个端点？", "1个", ["2个", "0个", "3个"]),
                             ("直线有几个端点？", "0个", ["1个", "2个", "3个"]),
                             ("可以向一端无限延长的是？", "射线", ["线段", "直线", "都不能"]),
                             ("可以量出长度的是？", "线段", ["射线", "直线", "都可以"]),
                             ("从一个点出发可以画出几条直线？", "无数条", ["1条", "2条", "3条"]),
                             ("经过两个点可以画出几条直线？", "1条", ["2条", "无数条", "0条"]),
                             ("两点之间，哪种线最短？", "线段", ["曲线", "折线", "一样长"])])
    return _bq("数学", t, a, w)


def _t_angles(u, ctx):
    t, a, w = random.choice([("一个角由一个顶点和几条边组成？", "2条", ["1条", "3条", "4条"]),
                             ("比直角小的角叫？", "锐角", ["钝角", "平角", "直角"]),
                             ("比直角大、又比平角小的角叫？", "钝角", ["锐角", "直角", "平角"]),
                             ("一副三角尺中，每把三角尺上有几个直角？", "1个", ["2个", "3个", "0个"]),
                             ("角的两条边画得长一些，这个角会？", "大小不变", ["变大", "变小", "不一定"]),
                             ("钟面上 3 时整，时针和分针组成的角是？", "直角", ["锐角", "钝角", "平角"]),
                             ("钟面上 1 时整，时针和分针组成的角是？", "锐角", ["直角", "钝角", "平角"]),
                             ("钟面上 5 时整，时针和分针组成的角是？", "钝角", ["锐角", "直角", "平角"])])
    return _bq("数学", t, a, w)


_CN_NUM = "零一二三四五六七八九十"


def _t_frac_meaning(u, ctx):
    n = R(2, 10)
    m = R(1, n - 1)
    k = random.choice(["one", "some", "read"])
    if k == "one":
        return _bq("数学", "把一个蛋糕平均分成 %d 份，每份是这个蛋糕的几分之几？" % n, "1/%d" % n,
                   explain="平均分成 %d 份，每份就是它的 %d 分之一，写作 1/%d" % (n, n, n), hint="写成 1/4 这样")
    if k == "some":
        return _bq("数学", "把一张纸平均分成 %d 份，涂色了 %d 份，涂色部分是这张纸的几分之几？" % (n, m), "%d/%d" % (m, n),
                   explain="平均分成 %d 份（分母是 %d），涂了 %d 份（分子是 %d），就是 %d/%d" % (n, n, m, m, m, n), hint="写成 3/4 这样")
    return _bq("数学", "%d/%d 读作？" % (m, n), "%s分之%s" % (_CN_NUM[n], _CN_NUM[m]),
               ["%s分之%s" % (_CN_NUM[m], _CN_NUM[n]), "%s分%s" % (_CN_NUM[n], _CN_NUM[m]), "%s除%s" % (_CN_NUM[m], _CN_NUM[n])],
               "读分数先读分母，再读「分之」，最后读分子")


def _t_frac_compare(u, ctx):
    if random.random() < 0.5:
        n = R(3, 10)
        a, b = R(1, n - 1), R(1, n - 1)
        ans = ">" if a > b else ("<" if a < b else "=")
        why = "分母相同，分子大的分数大" if a != b else "两个分数一样"
    else:
        x, y = R(2, 9), R(2, 9)
        a = b = 1
        ans = ">" if x < y else ("<" if x > y else "=")
        why = "分子都是 1，分母越大（分的份数越多），每份越小"
        return _bq("数学", "在○里填上 >、< 或 =\n\n1/%d  ○  1/%d" % (x, y), ans, [">", "<", "="], why)
    return _bq("数学", "在○里填上 >、< 或 =\n\n%d/%d  ○  %d/%d" % (a, n, b, n), ans, [">", "<", "="], why)


def _t_frac_addsub(u, ctx):
    n = R(3, 10)
    if random.random() < 0.5:
        a = R(1, n - 2)
        b = R(1, n - 1 - a)
        return _bq("数学", "%d/%d + %d/%d = ?" % (a, n, b, n), "%d/%d" % (a + b, n),
                   explain="分母相同，分母不变、分子相加：%d + %d = %d，所以是 %d/%d" % (a, b, a + b, a + b, n), hint="写成 3/4 这样")
    a = R(1, n - 1)
    if random.random() < 0.5:
        return _bq("数学", "1 - %d/%d = ?" % (a, n), "%d/%d" % (n - a, n),
                   explain="把 1 看成 %d/%d，%d/%d - %d/%d = %d/%d" % (n, n, n, n, a, n, n - a, n), hint="写成 3/4 这样")
    b = R(1, a)
    return _bq("数学", "%d/%d - %d/%d = ?" % (a, n, b, n), "%d/%d" % (a - b, n) if a != b else "0",
               explain="分母不变、分子相减：%d - %d = %d" % (a, b, a - b), hint="写成 3/4 这样，得 0 就填 0")


# ═══════════════ 三年级下册题型（2026-09-28 现场：「数学不让 AI 出题，那怎么出题？」→「补三下的题型 + AI 应用题程序验算，一起做」）═══════════════
# 覆盖人教版三下（新旧版单元内容相同，只是顺序 / 页码不同 —— 页码由「AI 生成教材目录」按实际课本定，题型从这里的键里选）：
# 位置与方向、除数是一位数的除法、复式统计、两位数乘两位数、面积、年月日、小数的初步认识、搭配。答案全部由程序算。
_DIRS = [("东", "西"), ("南", "北"), ("东北", "西南"), ("西北", "东南")]


def _t_position(u, ctx):
    a, b = random.choice(_DIRS)
    if random.random() < 0.5:
        a, b = b, a
    k = random.choice(["opp", "map", "turn"])
    others = ["东", "南", "西", "北", "东北", "东南", "西北", "西南"]
    if k == "opp":
        return _bq("数学", "和「%s」相对的方向是？" % a, b, [x for x in others if x not in (a, b)][:6],
                   "东和西相对、南和北相对；东北和西南相对、西北和东南相对")
    if k == "map":
        return _bq("数学", "地图通常是按「上____下____左____右____」绘制的，第一个空填？", "北", ["南", "东", "西"],
                   "地图的方向：上北、下南、左西、右东")
    turns = [("面向北，向右转，面向", "东"), ("面向东，向右转，面向", "南"), ("面向南，向右转，面向", "西"),
             ("面向西，向右转，面向", "北"), ("面向北，向后转，面向", "南"), ("面向东，向左转，面向", "北")]
    t, ans = random.choice(turns)
    return _bq("数学", t + "？", ans, [x for x in ["东", "南", "西", "北"] if x != ans], "按顺时针：北 → 东 → 南 → 西；向右转顺时针转一格，向后转转两格")


def _t_div_oral(u, ctx):
    b = R(2, 9)
    k = random.choice([10, 100])
    q = R(1, 9) * k if random.random() < 0.6 else R(11, 30) * (k // 10 if k == 100 else 1)
    a = q * b
    return _bq("数学", "%d ÷ %d = ?" % (a, b), q,
               explain="想乘法：%d × %d = %d，所以 %d ÷ %d = %d" % (b, q, a, a, b, q))


def _t_div1(u, ctx):
    """除数是一位数的笔算除法：三成带余数（答「商,余数」）。"""
    b = R(2, 9)
    if random.random() < 0.3:
        r = R(1, b - 1)
        q = R(12, (999 - r) // b)
        a = q * b + r
        return Q("数学", "%d ÷ %d = (   ) …… (   )" % (a, b), "%d,%d" % (q, r), [],
                 "%d ÷ %d 商 %d 余 %d。验算：%d × %d + %d = %d。余数 %d 要比除数 %d 小" % (a, b, q, r, q, b, r, a, r, b),
                 "商和余数用逗号隔开，如 39,1")
    q = R(12, 999 // b)                            # 三下以「三位数除以一位数」为主，被除数不超过 999
    if random.random() < 0.25:                     # 商中间有 0（如 624 ÷ 3 = 208）
        b = R(2, 4)
        q = R(1, 999 // b // 100) * 100 + R(1, 9)
    a = q * b
    return _bq("数学", "%d ÷ %d = ?" % (a, b), q,
               explain="从最高位除起，哪一位不够商 1 就看下一位，哪一位上不够商 1 就在那一位上写 0。验算：%d × %d = %d" % (q, b, a))


def _t_div_estimate(u, ctx):
    b = R(2, 9)
    q = R(2, 9) * (10 if random.random() < 0.6 else 100)
    base = q * b
    a = base + random.choice([-4, -3, -2, -1, 1, 2, 3, 4]) * (1 if q < 100 else 5)
    return _bq("数学", "估一估：%d ÷ %d 大约是多少？" % (a, b), q, [q + (10 if q < 100 else 100), max(1, q - (10 if q < 100 else 100)), q * 2],
               "把 %d 看成接近的 %d，%d ÷ %d = %d" % (a, base, base, b, q))


def _t_mul2_oral(u, ctx):
    a, b = R(1, 9) * 10, R(11, 40)
    if random.random() < 0.5:
        a, b = R(2, 9) * 10, R(1, 9) * 10
    return _bq("数学", "%d × %d = ?" % (a, b), a * b,
               explain="先不看末尾的 0 算，再在积的末尾添上 0：%d × %d = %d" % (a, b, a * b))


def _t_mul2(u, ctx):
    a, b = R(11, 99), R(11, 99)
    return _bq("数学", "%d × %d = ?" % (a, b), a * b,
               explain="用第二个因数个位上的 %d 去乘，得 %d；再用十位上的 %d 去乘，得 %d 个十（%d）；两次的积相加：%d + %d = %d"
               % (b % 10, a * (b % 10), b // 10, a * (b // 10), a * (b // 10) * 10, a * (b % 10), a * (b // 10) * 10, a * b))


_AREA_UNITS = [("平方米", "平方分米", 100), ("平方分米", "平方厘米", 100)]


def _t_area(u, ctx):
    k = random.choice(["rect", "square", "back", "conv", "conv", "vs", "unit"])
    if k == "rect":
        a, b = R(3, 20), R(2, 12)
        return _bq("数学", "一个长方形长 %d 厘米、宽 %d 厘米，面积是多少平方厘米？" % (a, b), a * b,
                   explain="长方形的面积 = 长 × 宽 = %d × %d = %d（平方厘米）" % (a, b, a * b))
    if k == "square":
        a = R(2, 15)
        return _bq("数学", "一个正方形边长 %d 米，面积是多少平方米？" % a, a * a,
                   explain="正方形的面积 = 边长 × 边长 = %d × %d = %d（平方米）" % (a, a, a * a))
    if k == "back":
        a, b = R(3, 15), R(2, 9)
        return _bq("数学", "一个长方形面积是 %d 平方分米，宽 %d 分米，长是多少分米？" % (a * b, b), a,
                   explain="长 = 面积 ÷ 宽 = %d ÷ %d = %d（分米）" % (a * b, b, a))
    if k == "vs":
        a, b = R(3, 12), R(2, 9)
        return _bq("数学", "一个长方形长 %d 米、宽 %d 米。它的周长是多少米？" % (a, b), 2 * (a + b),
                   explain="周长是一圈的长度：(长 + 宽) × 2 = (%d + %d) × 2 = %d（米）；面积才是 长 × 宽 = %d 平方米" % (a, b, 2 * (a + b), a * b))
    if k == "unit":
        t, ans, w = random.choice([("一张课桌桌面的面积约 24（    ）", "平方分米", ["平方厘米", "平方米", "分米"]),
                                   ("一枚邮票的面积约 6（    ）", "平方厘米", ["平方分米", "平方米", "厘米"]),
                                   ("教室地面的面积约 60（    ）", "平方米", ["平方分米", "平方厘米", "米"]),
                                   ("数学课本封面的面积约 4（    ）", "平方分米", ["平方厘米", "平方米", "分米"])])
        return _bq("数学", "填上合适的单位：" + t, ans, w, "边长 1 厘米的正方形面积是 1 平方厘米；1 分米的是 1 平方分米；1 米的是 1 平方米")
    big, small, rate = random.choice(_AREA_UNITS)
    n = R(2, 9)
    if random.random() < 0.5:
        return _bq("数学", "%d %s = (   ) %s" % (n, big, small), n * rate,
                   explain="1 %s = %d %s（面积单位进率是 100），所以 %d %s = %d %s" % (big, rate, small, n, big, n * rate, small))
    return _bq("数学", "%d %s = (   ) %s" % (n * rate, small, big), n,
               explain="%d %s = 1 %s，所以 %d %s = %d %s" % (rate, small, big, n * rate, small, n, big))


_BIG_M, _SMALL_M = [1, 3, 5, 7, 8, 10, 12], [4, 6, 9, 11]


def _t_ymd(u, ctx):
    k = random.choice(["days", "leap", "clock24", "passed", "passed", "year"])
    if k == "days":
        m = R(1, 12)
        d = 31 if m in _BIG_M else (30 if m in _SMALL_M else None)
        if d is None:
            return _bq("数学", "平年的 2 月有多少天？", 28, [29, 30, 31], "平年 2 月 28 天，闰年 2 月 29 天")
        return _bq("数学", "%d 月有多少天？" % m, d, [x for x in (28, 29, 30, 31) if x != d],
                   "大月（1、3、5、7、8、10、12 月）31 天，小月（4、6、9、11 月）30 天")
    if k == "leap":
        y = random.choice([2020, 2024, 2028, 2032, 2021, 2022, 2023, 2025, 2026, 2027, 1900, 2000, 2100])
        leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
        why = ("%d 是整百年，要能被 400 整除才是闰年" % y) if y % 100 == 0 else ("%d 能被 4 整除" % y if leap else "%d 不能被 4 整除" % y)
        return _bq("数学", "%d 年是平年还是闰年？" % y, "闰年" if leap else "平年", ["平年" if leap else "闰年"], why)
    if k == "year":
        leap = random.random() < 0.5
        return _bq("数学", "%s一共有多少天？" % ("闰年" if leap else "平年"), 366 if leap else 365, [365 if leap else 366, 360, 364],
                   "平年 365 天，闰年 366 天（闰年的 2 月多一天）")
    if k == "clock24":
        h = R(1, 11)
        mi = random.choice([0, 15, 30, 45])
        return _bq("数学", "下午 %d:%02d 用 24 时计时法表示是？" % (h, mi), "%d:%02d" % (h + 12, mi),
                   ["%d:%02d" % (h, mi), "%d:%02d" % (h + 10, mi), "%d:%02d" % (h + 2, mi)], "下午的时刻用 24 时计时法：加上 12 时，%d + 12 = %d" % (h, h + 12))
    s = R(7, 15)
    dur = R(1, 6)
    return _bq("数学", "一家商店 %d:00 开门，%d:00 关门，一天营业多少小时？" % (s, s + dur), dur,
               explain="经过的时间 = 结束时刻 - 开始时刻 = %d - %d = %d（小时）" % (s + dur, s, dur))


def _t_decimal(u, ctx):
    k = random.choice(["read", "yuan", "cmp", "add", "sub", "frac"])
    if k == "read":
        a, b = R(0, 20), R(1, 9)
        cn, ipart = _CN_NUM, _cn(a)
        return _bq("数学", "%d.%d 读作？" % (a, b), "%s点%s" % (ipart, cn[b]),
                   ["%s点%s" % (ipart, cn[b % 9 + 1]), "%s又%s" % (ipart, cn[b]), "%s分之%s" % (cn[b], ipart)],
                   "小数点左边按整数读，小数点读作「点」，右边的数字一个一个地读")
    if k == "yuan":
        y, j = R(1, 20), R(1, 9)
        return _bq("数学", "%d 元 %d 角 = (   ) 元（写成小数）" % (y, j), "%d.%d" % (y, j),
                   explain="1 角 = 0.1 元，%d 角 = 0.%d 元，所以是 %d.%d 元" % (j, j, y, j), hint="写成 3.5 这样")
    if k == "frac":
        n = R(1, 9)
        return _bq("数学", "%d/10 写成小数是？" % n, "0.%d" % n, explain="十分之几就是零点几：%d/10 = 0.%d" % (n, n), hint="写成 0.3 这样")
    if k == "cmp":
        a, b = R(1, 99), R(1, 99)
        x, y = Fraction(a, 10), Fraction(b, 10)
        ans = ">" if x > y else ("<" if x < y else "=")
        return _bq("数学", "在○里填上 >、< 或 =\n\n%s  ○  %s" % (_dec(x), _dec(y)), ans, [">", "<", "="],
                   "先比整数部分，整数部分相同再比十分位")
    a, b = R(11, 99), R(11, 99)
    if k == "sub" and a < b:
        a, b = b, a
    x, y = Fraction(a, 10), Fraction(b, 10)
    r = x + y if k == "add" else x - y
    return _bq("数学", "%s %s %s = ?" % (_dec(x), "+" if k == "add" else "-", _dec(y)), _dec(r),
               explain="小数点对齐（相同数位对齐），从低位算起：%s %s %s = %s" % (_dec(x), "+" if k == "add" else "-", _dec(y), _dec(r)))


def _t_stats(u, ctx):
    """复式统计：程序随机出一张小表，问合计 / 相差 / 最多（答案按表计算）。"""
    cls = random.sample(["一班", "二班", "三班", "四班"], 3)
    boys = [R(12, 30) for _ in cls]
    girls = [R(12, 30) for _ in cls]
    table = "\n".join("%s：男生 %d 人，女生 %d 人" % (c, b, g) for c, b, g in zip(cls, boys, girls))
    k = random.choice(["sum", "diff", "most"])
    if k == "sum":
        i = R(0, 2)
        return _bq("数学", "三年级各班人数统计：\n%s\n\n%s一共有多少人？" % (table, cls[i]), boys[i] + girls[i],
                   explain="%s男生 %d 人 + 女生 %d 人 = %d 人" % (cls[i], boys[i], girls[i], boys[i] + girls[i]))
    if k == "diff":
        i = R(0, 2)
        d = abs(boys[i] - girls[i])
        return _bq("数学", "三年级各班人数统计：\n%s\n\n%s男生和女生相差多少人？" % (table, cls[i]), d,
                   explain="用多的减少的：%d - %d = %d" % (max(boys[i], girls[i]), min(boys[i], girls[i]), d))
    tot = [b + g for b, g in zip(boys, girls)]
    if len(set(tot)) < 3:
        return _t_stats(u, ctx)
    return _bq("数学", "三年级各班人数统计：\n%s\n\n哪个班人数最多？" % table, cls[tot.index(max(tot))], [c for c in cls],
               "每班男女生相加：" + "，".join("%s %d 人" % (c, t) for c, t in zip(cls, tot)))


def _t_combine(u, ctx):
    k = random.choice(["wear", "hand", "num", "route"])
    if k == "wear":
        a, b = R(2, 5), R(2, 4)
        return _bq("数学", "有 %d 件上衣、%d 条裤子，一件上衣配一条裤子，一共有多少种穿法？" % (a, b), a * b,
                   explain="每件上衣都能配 %d 条裤子：%d × %d = %d（种）" % (b, a, b, a * b))
    if k == "hand":
        n = R(3, 6)
        return _bq("数学", "%d 个小朋友每两人握一次手，一共要握多少次？" % n, n * (n - 1) // 2,
                   explain="第 1 人和其余 %d 人各握一次，第 2 人再和剩下的 %d 人握……：%s = %d（次）"
                   % (n - 1, n - 2, " + ".join(str(x) for x in range(n - 1, 0, -1)), n * (n - 1) // 2))
    if k == "route":
        a, b = R(2, 4), R(2, 4)
        return _bq("数学", "从甲地到乙地有 %d 条路，从乙地到丙地有 %d 条路。从甲地经过乙地到丙地，一共有多少种走法？" % (a, b), a * b,
                   explain="甲到乙每一条路，都能接乙到丙的 %d 条路：%d × %d = %d（种）" % (b, a, b, a * b))
    ds = random.sample(range(1, 10), 3)
    return _bq("数学", "用 %d、%d、%d 三张数字卡片，能组成多少个不同的两位数（数字不重复）？" % tuple(ds), 6,
               explain="十位有 3 种选法，个位只剩 2 种：3 × 2 = 6（个）")


def _en_pairs(u, max_page=None, min_page=None):
    """单元词汇："word=中文@页码;…"（页码来自书后单元词汇表）。按页码筛：只要 min_page < 页 ≤ max_page 的词。"""
    out = []
    for p in (u.get("words") or "").split(";"):
        if "=" not in p:
            continue
        en, rest = p.split("=", 1)
        cn, _, pg = rest.partition("@")
        pg = int(pg) if pg.isdigit() else None
        if pg is not None and ((max_page is not None and pg > max_page) or (min_page is not None and pg <= min_page)):
            continue
        out.append((en.strip(), cn.strip()))
    return out


def _cn_parts(cn):
    return {re.sub(r"（[^）]*）", "", x).strip() for x in cn.split("；") if x.strip()}


def _t_en_words(u, ctx):
    page, ahead = ctx.get("page"), ctx.get("ahead")
    # 学过的：这一页及以前出现过的词；预习：后面几页的词（书后词汇表每个词都有页码）
    pairs = (_en_pairs(u, page + ctx.get("preview", 0), page) if ahead else _en_pairs(u, page)) if page else _en_pairs(u)
    pairs = pairs or _en_pairs(u)
    en, cn = random.choice(pairs)
    mine = _cn_parts(cn)
    # 干扰项不能和正确答案意思重叠（mum / mother 都是「妈妈」，grandpa / grandfather 都有「爷爷」）
    others = [(e, c) for x in ctx["units"] for (e, c) in _en_pairs(x) if e != en and not (_cn_parts(c) & mine)]
    others = list(dict(others).items())
    k = random.choice(["e2c", "c2e", "spell"]) if len(en) >= 3 and en.isalpha() else random.choice(["e2c", "c2e"])
    if len(others) < 3:
        k = "spell" if len(en) >= 3 and en.isalpha() else "e2c"
    if k == "e2c" and len(others) >= 3:
        cs = list(dict.fromkeys(c for e, c in others))
        return choice_q("英语", "“%s” 的中文意思是？" % en, cn, random.sample(cs, min(3, len(cs))))
    if k == "c2e" and len(others) >= 3:
        q = choice_q("英语", "“%s” 用英语怎么说？" % cn, en, random.sample([e for e, c in others], 3))
        q.speak = ""
        return q
    i = R(0, len(en) - 1)
    return Q("英语", "补全单词（%s）：\n\n%s" % (cn, " ".join("_" if j == i else ch for j, ch in enumerate(en))),
             en[i].lower(), [], "完整单词是 %s" % en, "只填缺少的那一个字母", speak=en)


def _t_cn_poems(u, ctx):
    title, author, text = random.choice(u["poems"])
    lines = text.split("|")
    all_lines = [ln for x in ctx["units"] for p in x.get("poems", []) for ln in p[2].split("|")]
    if author != "文言文" and random.random() < 0.3:
        authors = list({p[1] for x in textbooks.all_books()[ctx["book"]]["units"] for p in x.get("poems", []) if p[1] not in (author, "文言文")}
                       | {"李白", "杜甫", "白居易", "王维", "苏轼"} - {author})
        return choice_q("语文", "《%s》的作者是？" % title, author, random.sample(authors, 3), "《%s》是%s写的" % (title, author))
    i = R(0, len(lines) - 2)
    cand = [ln for ln in all_lines if ln not in (lines[i], lines[i + 1])]
    same = [ln for ln in cand if len(ln) == len(lines[i + 1])]
    pool = same if len(same) >= 3 else cand
    return choice_q("语文", "《%s》%s\n\n“%s”的下一句是？" % (title, "" if author == "文言文" else "（%s）" % author, lines[i]),
                    lines[i + 1], random.sample(pool, min(3, len(pool))), "%s，%s" % (lines[i], lines[i + 1]))


_TONE_MARKS = {"a": "āáǎà", "o": "ōóǒò", "e": "ēéěè", "i": "īíǐì", "u": "ūúǔù", "ü": "ǖǘǚǜ"}   # 别叫 _TONES：上面语文区已有同名列表


def _plain(py):
    """去掉声调：piāo → piao（看拼音选字时，同音字不能当干扰项：睬/踩 都读 cǎi）。"""
    for base, marks in _TONE_MARKS.items():
        for m in marks:
            py = py.replace(m, base)
    return py


def _tone_alts(py):
    """同一个音节的其他声调：piāo → piáo / piǎo / piào（读音题最好的干扰项）。"""
    for base, marks in _TONE_MARKS.items():
        for m in marks:
            if m in py:
                return [py.replace(m, x) for x in marks if x != m]
    return []


def _chars(u):
    """写字表："坡pō 球qiú 相*xiāng …" → [(字, 拼音, 是否多音字)]。"""
    out = []
    for tok in (u.get("chars") or "").split():
        ch, rest = tok[0], tok[1:]
        out.append((ch, rest.lstrip("*"), rest.startswith("*")))
    return out


def _t_cn_chars(u, ctx):
    """生字：看拼音选字 / 选读音。多音字不出读音题（课文里读哪个音要看语境，出了容易出错题）。"""
    mine = [c for c in _chars(u) if not c[2]]
    pool = [c for x in ctx["units"] for c in _chars(x)]
    ch, py, _ = random.choice(mine)
    if random.random() < 0.5:
        wrong = [c for c, p, _m in pool if c != ch and _plain(p) != _plain(py)]
        wrong = list(dict.fromkeys(wrong))
        return choice_q("语文", "看拼音选字：「%s」是哪个字？" % py, ch, random.sample(wrong, min(3, len(wrong))),
                        "「%s」读 %s（%s 的生字）" % (ch, py, u["title"]))
    tv = _tone_alts(py)
    others = [p for c, p, _m in pool if _plain(p) != _plain(py)]
    wrong = random.sample(tv, min(2, len(tv))) + random.sample(others, min(3, len(others)))
    wrong = list(dict.fromkeys(w for w in wrong if w != py))[:3]
    return choice_q("语文", "「%s」的读音是？" % ch, py, wrong, "「%s」读 %s" % (ch, py))


def _t_cn_reads(u, ctx):
    """多音字在词语里的读音（词语表）：「朝阳」的「朝」读 zhāo —— 词语里读音是确定的，不会出错题。"""
    word, ch, py, alts = random.choice(u["reads"])
    wrong = list(dict.fromkeys(alts + [x for x in _tone_alts(py) if x not in alts]))[:3]
    return choice_q("语文", "「%s」里的「%s」读什么？" % (word, ch), py, wrong,
                    "「%s」在「%s」里读 %s；「%s」是多音字，要看它在哪个词里" % (ch, word, py, ch))


def _t_en_sents(u, ctx):
    """常用表达法（书后第 89～90 页）：句子的意思 / 中文怎么说。这一单元还没学完（页码没到单元最后一个词）就改出单词题。"""
    pages = [int(p.rsplit("@", 1)[1]) for p in (u.get("words") or "").split(";") if "@" in p and p.rsplit("@", 1)[1].isdigit()]
    if ctx.get("page") and pages and ctx["page"] < max(pages) and not ctx.get("ahead"):
        return _t_en_words(u, ctx)
    en, cn = random.choice(u["sents"])
    pool = [(e, c) for x in ctx["units"] for (e, c) in x.get("sents", []) if e != en and c != cn]
    if len(pool) < 3:
        return _t_en_words(u, ctx)
    if random.random() < 0.5:
        return choice_q("英语", "“%s” 是什么意思？" % en, cn, random.sample(list(dict.fromkeys(c for e, c in pool)), 3), "%s = %s" % (en, cn))
    q = choice_q("英语", "“%s” 用英语怎么说？" % cn, en, random.sample(list(dict.fromkeys(e for e, c in pool)), 3), "%s = %s" % (cn, en))
    return q


def _t_cn_facts(u, ctx):
    t, a, w = random.choice(u["facts"])
    return choice_q("语文", t, a, w, "见课文《%s》" % u["title"].split(" ", 1)[-1])


def _t_custom(u, ctx):
    """导入的单元题目（后台「教材目录」CSV 导入）：有选项的出选择题，没有的出填空题。"""
    it = random.choice(u.get("items") or [])
    subj = textbooks.all_books()[ctx["book"]]["subject"]
    if it.get("o"):
        return choice_q(subj, it["t"], it["a"], [o for o in it["o"] if o != it["a"]], it.get("e", ""))
    return Q(subj, it["t"], it["a"], [], it.get("e") or "正确答案是 %s" % it["a"], "")


_TOPICS = {"cn_reads": _t_cn_reads, "en_sents": _t_en_sents, "cn_chars": _t_cn_chars, "custom": _t_custom, "observe": _t_observe, "mixed_ops": _t_mixed_ops, "len_units": _t_len_units, "mass_units": _t_mass_units,
           "mul_oral": _t_mul_oral, "mul1": _t_mul1, "estimate": _t_estimate, "code": _t_code, "lines": _t_lines,
           "angles": _t_angles, "frac_meaning": _t_frac_meaning, "frac_compare": _t_frac_compare,
           "frac_addsub": _t_frac_addsub,
           # ★ 2026-09-28 三年级下册
           "position": _t_position, "div_oral": _t_div_oral, "div1": _t_div1, "div_estimate": _t_div_estimate, "mul2_oral": _t_mul2_oral,
           "mul2": _t_mul2, "area": _t_area, "ymd": _t_ymd, "decimal": _t_decimal, "stats": _t_stats, "combine": _t_combine,
           "en_words": _t_en_words, "cn_poems": _t_cn_poems, "cn_facts": _t_cn_facts}


def book_page(cfg, book_key):
    """家长填了页码就用；没填（0）就按日期估：学年进度 × 全书页数。"""
    p = int((cfg or {}).get("page") or 0)
    if p > 0:
        return p
    units = textbooks.all_books()[book_key]["units"]
    return int(PROGRESS * 2 * (units[-1]["page"] + 10)) if PROGRESS <= 0.5 else units[-1]["page"] + 10


def make_book_q(cfg):
    """按课本页码出一题：约 8 成出学过的（正在学的单元权重高），2 成出预习页所在单元（标「预习」）。"""
    key = cfg.get("book")
    learned, ahead = textbooks.unit_sets(key, book_page(cfg, key), cfg.get("preview", 1))
    real = [u for u in learned if u["topics"] != ["review"]] or learned
    use_ahead = bool(ahead) and (not learned or random.random() < 0.2)
    if use_ahead:
        unit = random.choice(ahead)
    else:
        weights = [3 if u is learned[-1] else 1 for u in learned]
        unit = random.choices(learned, weights=weights)[0]
    topics = list(unit.get("topics") or []) + (["custom"] if unit.get("items") else [])
    if not topics:
        return None
    topic = random.choice(topics)
    if topic == "review":                                # 复习单元：从学过的所有单元里挑
        unit = random.choice([u for u in real if u["topics"] != ["review"]] or real)
        topic = random.choice(list(unit.get("topics") or []) + (["custom"] if unit.get("items") else []) or ["custom"])
    if topic not in _TOPICS:
        return None
    q = _TOPICS[topic](unit, {"book": key, "units": learned + ahead, "page": book_page(cfg, key),
                              "preview": int(cfg.get("preview", 1) or 0), "ahead": use_ahead})
    q.preview, q.unit, q.unit_key = use_ahead, unit["title"], "%s:%s" % (key, unit["key"])
    q.topic = topic                                     # 知识点（题型键）：单元测按它统计掌握率（2026-09-29）
    return q


def make_one(grade, subject, custom=None, seen=None, history=None):
    """按年级+科目生成一道题。
    custom：家长导入的题库；seen：本次已出过的题；history：以前做过的题（尽量不重复）"""
    gi = GRADES.index(grade)
    seen = seen or set()
    history = history or set()
    cpool = [c for c in (custom or []) if c.get("grade") == grade and c.get("subject") == subject]
    q = None
    # 1) 以前没做过、这次也没出过的新题
    for _ in range(30):
        q = _gen_once(gi, subject, cpool)
        if q.text not in seen and q.text not in history:
            return q
    # 2) 这个科目的题都做过了：允许出以前做过的，但本次不重复
    for _ in range(30):
        q = _gen_once(gi, subject, cpool)
        if q.text not in seen:
            return q
    # 3) 实在不够：换成数学题（数学题是无限生成的）
    for _ in range(30):
        q = math_q(gi)
        if q.text not in seen:
            return q
    return q


def make_set(grade, subjects, count, custom=None):
    seen, out = set(), []
    for i in range(count):
        q = make_one(grade, subjects[i % len(subjects)], custom, seen)
        seen.add(q.text)
        out.append(q)
    return out


def speech_text(q, no=None):
    """朗读稿（2026-09-25 现场：「从左往右读题，要读第 1 题、第 2 题，选项上加数字」）。
    先报题号，再按屏幕上从左往右的顺序读题目；选项按编号读「1，……；2，……」，和按钮上的数字对得上。"""
    t = q.text
    for sym in SYMS:
        t = t.replace(sym, "")
    t = re.sub(r"=\s*[?？]", "等于多少", t)
    t = re.sub(r"(?<![\d)])-(\d)", r"负\1", t)            # 负数读「负」，减号读「减」
    rep = {"×": "乘", "÷": "除以", "=": "等于", "+": "加", "-": "减", "○": "圆圈", "?": "", "？": "",
           "\n": "。", "_": "空格", "²": "的平方", "³": "的立方"}
    for x, y in rep.items():
        t = t.replace(x, y)
    head = "第%d题。" % no if no else ""
    if q.options:
        t += "。选项：" + "；".join("%d，%s" % (i + 1, o) for i, o in enumerate(q.options))
    return head + t


_NO_EMOJI_SP = re.compile("[\U0001F000-\U0001FAFF\U0001F1E6-\U0001F1FF\u2600-\u27BF\u2B00-\u2BFF\u2190-\u21FF\u25A0-\u25FF"
                          "\u2300-\u23FF\u3030\u303D\u3297\u3299\uFE0F\u200D\u20E3\U000E0020-\U000E007F]")


def speech_plain(text):
    """解析这类纯文字的朗读稿：符号换成读法。"""
    text = _NO_EMOJI_SP.sub(" ", str(text or ""))           # ★ 2026-11-08 表情不读出来
    return speech_text(Q("", text, ""))


def mask_answer(explain, answer):
    """💡提示 = 解题方法，但把答案遮住（「……= 1536」→「……= ？」）。遮完没剩什么就不给提示。
    ★ 电脑端和网页端（lq_questions）共用这一份。"""
    e, a = str(explain or ""), str(answer or "")
    if not e or e == "正确答案是 %s" % a:
        return ""
    if a:
        e = e.replace(a, "？")
        parts = [p for p in a.split(",") if p]
        if len(parts) > 1:
            # ★ 2.79 多个答案（商和余数、方程两个根）：「所以商 3 余 2」「x1 = -3，x2 = 4」也要遮（原来只遮整串「3,2」，提示里照样看得到答案）
            e = re.sub(r"(?<![\w.)])([a-zA-Z]\d?\s*[=＝]\s*)-?[\d./√]+(?![\w(])", r"\1？", e)
            i = max(e.rfind("所以"), e.rfind("答："), e.rfind("得 "), e.rfind("得："))
            if i >= 0:
                tail = e[i:]
                for p in sorted(set(parts), key=len, reverse=True):
                    tail = re.sub(r"(?<![\d./])%s(?![\d./])" % re.escape(p), "？", tail)
                e = e[:i] + tail
        if re.fullmatch(r"[A-Za-z]{2,}", a):                  # 2.59 拼写题：解析里一个字母一个字母摆出来的拼写也要遮
            e = re.sub(re.escape(a), "？", e, flags=re.I)
            e = mask_spelling(e)
    # 遮完只剩数字和运算符（「1 + 7 = ？」）就是把题目又念一遍，没用 —— 不给提示（2026-09-26 现场截图）
    if re.fullmatch(r"[\d\s+\-×÷=？?().,/（）…:：]+", e):
        return ""
    return e if len(e.replace("？", "").strip()) >= 4 else ""


def from_wrongbook(d):
    """错题本里的一道题（服务端下发的 dict）→ Q，标上错题重练。"""
    q = Q(d.get("subject") or "", d.get("text") or "", str(d.get("answer")), list(d.get("options") or []),
          d.get("explain") or "", d.get("hint") or "", bool(d.get("ordered", True)))
    q.retry, q.wrong_times, q.hard, q.key = True, int(d.get("wrong_times") or 0), bool(d.get("hard")), d.get("key") or ""
    q.lesson, q.unit_key, q.unit = d.get("lesson") or "", d.get("unit_key") or "", d.get("unit") or ""
    return q



# ═══════════════ 拼写题：提示不给答案、错了拆分练（2.59，2026-10-22 现场） ═══════════════
# 「提示不能告知答案，只是举例或者找个类似的图案说明，直接告诉答案那孩子就不会去记住；多次没有搞定，需要拆分让孩子理解」
_VOW = "aeiou"


def is_spelling(q):
    """英文拼写题：填空、答案全是字母（听写 / 「用英语怎么说」填空）。"""
    return (not getattr(q, "is_choice", False)) and bool(re.fullmatch(r"[A-Za-z]{2,}", str(getattr(q, "answer", "") or "")))


def spell_chunks(word):
    """按读音大致拆段（辅音 + 元音一段，词尾单个辅音并进上一段）：aunt → au·nt，mother → mo·ther，banana → ba·na·na。"""
    w = (word or "").lower()
    parts = re.findall(r"[^%s]*[%s]+|[^%s]+$" % (_VOW, _VOW, _VOW), w)
    out = []
    for p in parts:
        if out and len(p) == 1 and p not in _VOW:
            out[-1] += p
        else:
            out.append(p)
    if len(out) >= 2 and len(out[-1]) == 1:
        out[-2] += out.pop()
    return out or [w]


def spell_hint(word, level):
    """分级提示，哪一级都不出现完整拼写：
    1 = 几个字母、什么开头、再听读音；2 = 拆成几段、每段几个字母（只亮第一个字母，其余用 _）；3 = 由界面做「拆分练」（一个字母一个字母来）。"""
    w = (word or "").lower()
    if not w:
        return ""
    if level <= 1:
        return "这个单词有 %d 个字母，%s 开头。点「朗读题目」再听一遍，按读音一段一段拼，不要猜" % (len(w), w[0])
    ch = spell_chunks(w)
    blanks = " · ".join((c[0] if i == 0 else "_") + " ".join("_" for _ in c[1:]) if True else c for i, c in enumerate(ch))
    blanks = " · ".join(("%s %s" % (c[0], " ".join("_" for _ in c[1:]))).strip() if i == 0 else " ".join("_" for _ in c) for i, c in enumerate(ch))
    return "拆成 %d 段读：%s（%s）。先拼第 1 段，再拼下一段" % (len(ch), blanks, "、".join("%d 个字母" % len(c) for c in ch))


def spell_feedback(word, typed):
    """答错时的反馈：只说对了几个、差几个，不说是哪个字母。"""
    w, t = (word or "").lower(), re.sub(r"[^a-z]", "", (typed or "").lower())
    if not t:
        return "没写呢，再听一遍再拼"
    pre = 0
    for a, b in zip(w, t):
        if a != b:
            break
        pre += 1
    if len(t) < len(w) and pre == len(t):
        return "你写的 %s 前面都对，还差 %d 个字母，接着往下拼" % (t, len(w) - len(t))
    if len(t) > len(w):
        return "多了 %d 个字母（这个词一共 %d 个）；前 %d 个对了" % (len(t) - len(w), len(w), pre)
    right = sum(1 for a, b in zip(w, t) if a == b)
    return "一共 %d 个字母，你写对了 %d 个（前 %d 个是对的）；再听一遍，想想中间的读音" % (len(w), right, pre)


def mask_spelling(text):
    """把解析里「拼写 A, U, N, T」「a-u-n-t」「A U N T」这种把答案一个字母一个字母摆出来的，遮成「？」（提示永远不给答案）。"""
    s = str(text or "")
    s = re.sub(r"(拼写|spell(?:ing)?)\s*[:：]?\s*[A-Za-z](?:\s*[,，、\-·\s]\s*[A-Za-z]){1,}", r"\1 ？", s, flags=re.I)
    s = re.sub(r"\b[A-Za-z](?:\s*[,，、\-·]\s*[A-Za-z]){2,}\b", "？", s)
    return s


# ═══════════════ 讲解方案（2026-09-25 现场） ═══════════════
# 「孩子不懂可以点问号弹窗讲解，错题也是；可以反复看；看完问是否明白，不明白换个讲解方案；上传了视频就优先用视频」。
# 这里只出**数据**（每种讲法 = 一串步骤，每步 = 黑板上的几行字 + 高亮的格子 + 要朗读的话），
# 电脑（Tk 画布）和 iPad（网页）各自照着画 —— 两边讲的一模一样。视频方案由调用方按单元加在最前面。
#   答题前点「？」：讲一道**同类型的例题**（换一组数），不直接讲原题 —— 否则等于把答案告诉他；
#   答错以后：讲这道题本身。
def _step(rows, say, hl=None, small=None, text=None):
    return {"rows": list(rows), "hl": [list(x) for x in (hl or [])], "small": list(small or []), "say": say, "text": text or say}


def _col_add(a, b):
    """加法列竖式：从个位加起，逐位高亮，进位写在上面一行（小字）。"""
    s = a + b
    w = max(len(str(a)), len(str(b)), len(str(s))) + 2
    A, B = str(a).rjust(w), ("+" + str(b).rjust(w - 1))
    carry, res = [" "] * w, [" "] * w
    line = "-" * w
    steps = [_step(["".join(carry), A, B, line, "".join(res)], "列竖式：把两个数的个位对齐，从个位加起", small=[0])]
    da, db, c = str(a)[::-1], str(b)[::-1], 0
    names = ["个位", "十位", "百位", "千位", "万位", "十万位"]
    for i in range(len(str(s))):
        col = w - 1 - i
        x = int(da[i]) if i < len(da) else 0
        y = int(db[i]) if i < len(db) else 0
        t = x + y + c
        res[col] = str(t % 10)
        say = "%s：%d 加 %d%s，等于 %d" % (names[i] if i < len(names) else "", x, y, " 再加进位 1" if c else "", t)
        if t >= 10 and i + 1 < len(str(s)) and (i + 1 < max(len(da), len(db))):
            say += "，写 %d，向前一位进 1" % (t % 10)
            carry[col - 1] = "1"
        elif t >= 10:
            say += "，写 %d，进 1" % (t % 10)
            carry[col - 1] = "1"
            res[col - 1] = "1"
        else:
            say += "，写 %d" % t
        c = 1 if t >= 10 else 0
        steps.append(_step(["".join(carry), A, B, line, "".join(res)], say, hl=[[1, col], [2, col], [4, col]], small=[0]))
        if t >= 10 and res[col - 1] == "1" and i + 1 >= max(len(da), len(db)):
            break
    steps.append(_step(["".join(carry), A, B, line, "".join(res)], "所以 %d 加 %d 等于 %d" % (a, b, s), small=[0]))
    return {"title": "列竖式", "steps": steps}


def _col_sub(a, b):
    """减法列竖式：不够减就向前一位借 1 当 10，借走的那一位上面标「·」。"""
    d = a - b
    w = max(len(str(a)), len(str(b))) + 2
    A, B = str(a).rjust(w), ("-" + str(b).rjust(w - 1))
    mark, res, line = [" "] * w, [" "] * w, "-" * w
    steps = [_step(["".join(mark), A, B, line, "".join(res)], "列竖式：个位对齐，从个位减起", small=[0])]
    da, db, borrow = [int(x) for x in str(a)[::-1]], [int(x) for x in str(b)[::-1]], 0
    names = ["个位", "十位", "百位", "千位", "万位"]
    for i in range(len(da)):
        col = w - 1 - i
        x, y = da[i] - borrow, (db[i] if i < len(db) else 0)
        if x < y:
            say = "%s：%d 减 %d 不够减，向前一位借 1 当 10，%d 减 %d 等于 %d" % (names[i], max(x, 0), y, x + 10, y, x + 10 - y)
            res[col], borrow = str(x + 10 - y), 1
            mark[col - 1] = "·"
        else:
            say = "%s：%s%d 减 %d 等于 %d" % (names[i], "被借走 1 以后是 %d，" % x if borrow else "", x, y, x - y)
            res[col], borrow = str(x - y), 0
        steps.append(_step(["".join(mark), A, B, line, "".join(res)], say, hl=[[1, col], [2, col], [4, col]], small=[0]))
    shown = "".join(res).strip().lstrip("0") or "0"
    steps.append(_step(["".join(mark), A, B, line, str(d).rjust(w)], "前面的 0 不用写，所以 %d 减 %d 等于 %d" % (a, b, d)
                       if shown != str(d) else "所以 %d 减 %d 等于 %d" % (a, b, d), small=[0]))
    return {"title": "列竖式", "steps": steps}


def _lines(title, rows_says):
    """一行一行写出来的讲法（拆数、想乘法、运算顺序……）：每一步多写一行。"""
    steps, rows = [], []
    for row, say in rows_says:
        rows.append(row)
        steps.append(_step(rows, say, hl=[[len(rows) - 1, c] for c in range(len(row))]))
    return {"title": title, "steps": steps}


def _plans_calc(a, op, b):
    """一道「a 运算 b」的几种讲法（按孩子常用的顺序排）。"""
    plans = []
    if op == "+":
        if a >= 10 or b >= 10:
            plans.append(_col_add(a, b))
        parts = [int(d) * 10 ** i for i, d in enumerate(str(b)[::-1]) if d != "0"][::-1]
        if len(parts) > 1:
            cur, rs = a, [("%d + %d" % (a, b), "先把 %d 拆开：%s" % (b, " 加 ".join(map(str, parts))))]
            rs.append(("= %d + %s" % (a, " + ".join(map(str, parts))), "变成 %d 加 %s" % (a, "，再加 ".join(map(str, parts)))))
            for p in parts:
                rs.append(("= %d%s" % (cur + p, "".join(" + %d" % x for x in parts[parts.index(p) + 1:])), "%d 加 %d 等于 %d" % (cur, p, cur + p)))
                cur += p
            plans.append(_lines("拆数，一部分一部分地加", rs))
        if a < 10 and b < 10 and a + b > 10:
            big, small = max(a, b), min(a, b)
            need = 10 - big
            plans.append(_lines("凑十法", [("%d + %d" % (big, small), "看大数 %d，还差 %d 就是 10" % (big, need)),
                                            ("%d = %d + %d" % (small, need, small - need), "把 %d 分成 %d 和 %d" % (small, need, small - need)),
                                            ("%d + %d = 10" % (big, need), "%d 加 %d 凑成 10" % (big, need)),
                                            ("10 + %d = %d" % (small - need, a + b), "10 再加 %d 等于 %d" % (small - need, a + b))]))
        pa = [int(d) * 10 ** i for i, d in enumerate(str(a)[::-1])][::-1]
        pb = [int(d) * 10 ** i for i, d in enumerate(str(b).rjust(len(str(a)), "0")[::-1])][::-1] if len(str(b)) <= len(str(a)) else None
        if pb and len(pa) > 1:
            rs = [("%d + %d" % (a, b), "按数位分开加：百位和百位加，十位和十位加，个位和个位加")]
            for x, y in zip(pa, pb):
                rs.append(("%d + %d = %d" % (x, y, x + y), "%d 加 %d 等于 %d" % (x, y, x + y)))
            rs.append((" + ".join(str(x + y) for x, y in zip(pa, pb)) + " = %d" % (a + b), "合起来等于 %d" % (a + b)))
            plans.append(_lines("按数位分开加", rs))
    elif op == "-":
        if a >= 10:
            plans.append(_col_sub(a, b))
        parts = [int(d) * 10 ** i for i, d in enumerate(str(b)[::-1]) if d != "0"][::-1]
        if len(parts) > 1:
            cur, rs = a, [("%d - %d" % (a, b), "把 %d 拆开，一部分一部分地减" % b)]
            for p in parts:
                rs.append(("%d - %d = %d" % (cur, p, cur - p), "%d 减 %d 等于 %d" % (cur, p, cur - p)))
                cur -= p
            plans.append(_lines("拆数，一部分一部分地减", rs))
        plans.append(_lines("想加法", [("%d - %d = ?" % (a, b), "减法可以想成加法：%d 加几等于 %d？" % (b, a)),
                                     ("%d + ? = %d" % (b, a), "从 %d 往上数到 %d" % (b, a)),
                                     ("%d + %d = %d" % (b, a - b, a), "%d 加 %d 正好等于 %d" % (b, a - b, a)),
                                     ("所以 %d - %d = %d" % (a, b, a - b), "所以 %d 减 %d 等于 %d" % (a, b, a - b))]))
    elif op == "×":
        if a < 10 and b < 10:
            plans.append(_lines("乘法口诀", [("%d × %d" % (a, b), "想乘法口诀"), (_koujue(a, b), _koujue(a, b)),
                                           ("%d × %d = %d" % (a, b, a * b), "所以等于 %d" % (a * b))]))
            if min(a, b) <= 5:
                n, m = max(a, b), min(a, b)
                plans.append(_lines("连加", [("%d × %d" % (a, b), "%d 个 %d 相加" % (m, n)),
                                           (" + ".join([str(n)] * m), "%d 个 %d 加起来" % (m, n)),
                                           ("= %d" % (a * b), "等于 %d" % (a * b))]))
        else:
            big, small = (a, b) if b < 10 else ((b, a) if a < 10 else (a, b))
            if small < 10:
                parts = [int(d) * 10 ** i for i, d in enumerate(str(big)[::-1]) if d != "0"][::-1]
                rs = [("%d × %d" % (a, b), "把 %d 拆成 %s" % (big, " 加 ".join(map(str, parts))))]
                rs += [("%d × %d = %d" % (p, small, p * small), "%d 乘 %d 等于 %d" % (p, small, p * small)) for p in parts]
                rs.append((" + ".join(str(p * small) for p in parts) + " = %d" % (a * b), "加起来等于 %d" % (a * b)))
                plans.append(_lines("拆数再乘", rs))
            else:
                t, o = (b // 10) * 10, b % 10
                rs = [("%d × %d" % (a, b), "把 %d 拆成 %d 和 %d" % (b, t, o)),
                      ("%d × %d = %d" % (a, t, a * t), "先算 %d 乘 %d 等于 %d" % (a, t, a * t))]
                if o:
                    rs.append(("%d × %d = %d" % (a, o, a * o), "再算 %d 乘 %d 等于 %d" % (a, o, a * o)))
                    rs.append(("%d + %d = %d" % (a * t, a * o, a * b), "合起来 %d 加 %d 等于 %d" % (a * t, a * o, a * b)))
                plans.append(_lines("拆数再乘", rs))
    elif op == "÷" and b and a % b == 0:
        q_ = a // b
        plans.append(_lines("想乘法", [("%d ÷ %d = ?" % (a, b), "除法想乘法：%d 乘几等于 %d？" % (b, a)),
                                     ("%d × %d = %d" % (b, q_, a), "%d 乘 %d 等于 %d" % (b, q_, a)),
                                     ("所以 %d ÷ %d = %d" % (a, b, q_), "所以 %d 除以 %d 等于 %d" % (a, b, q_))]))
        if a <= 60:
            plans.append(_lines("分一分", [("%d ÷ %d" % (a, b), "把 %d 个东西，每 %d 个分成一份" % (a, b)),
                                         (" | ".join(["●" * b] * q_) if b <= 6 else "每 %d 个一份" % b, "一份一份地分"),
                                         ("一共分成 %d 份" % q_, "数一数，一共分成了 %d 份" % q_)]))
    return plans


def _mix_plan(text):
    """混合运算（运算顺序）：括号里的先算 → 再乘除 → 最后加减，每算一步写一行（结果替换进算式）。
    只处理整数、最多一层括号、2～3 个运算符的题；认不出返回 None。"""
    if "(-" in text or text.strip().startswith("-"):
        return None                                      # 负数（初中有理数）走原来的符号法则讲解
    toks = re.findall(r"\d+|[+\-×÷()]", text.replace(" = ?", ""))
    nops = sum(t in "+-×÷" for t in toks)
    if nops < 2 or nops > 3 or "".join(toks) != re.sub(r"\s", "", text.replace(" = ?", "")):
        return None
    ops = {"+": lambda x, y: x + y, "-": lambda x, y: x - y, "×": lambda x, y: x * y, "÷": lambda x, y: x // y}

    def show(ts):
        out = ""
        for t in ts:
            out += (t if t in "()" else (" %s " % t if t in "+-×÷" else t))
        return out.replace("( ", "(").replace(" )", ")")

    rs = [(show(toks), "先看运算顺序：有括号先算括号里的，再算乘除，最后算加减")]
    for _ in range(4):
        if len(toks) == 1:
            break
        if "(" in toks:
            lo = toks.index("(")
            hi = toks.index(")", lo)
            seg = toks[lo + 1:hi]
            if len(seg) == 1:
                toks = toks[:lo] + seg + toks[hi + 1:]
                continue
            k = next((n for n in range(1, len(seg), 2) if seg[n] in "×÷"), 1)
            base, why = lo + 1, "括号里的先算"
        else:
            k0 = next((n for n in range(1, len(toks), 2) if toks[n] in "×÷"), None)
            base, k, why = 0, (k0 if k0 is not None else 1), ("先算乘除" if k0 is not None else "从左往右算")
        try:
            a, op, b = int(toks[base + k - 1]), toks[base + k], int(toks[base + k + 1])
        except (ValueError, IndexError):
            return None
        if op == "÷" and (b == 0 or a % b):
            return None
        r = ops[op](a, b)
        toks = toks[:base + k - 1] + [str(r)] + toks[base + k + 2:]
        for n in range(len(toks) - 2):                   # 括号里只剩一个数：括号去掉再写（写成 30 × 4，不写 (30) × 4）
            if toks[n] == "(" and toks[n + 2] == ")":
                toks = toks[:n] + [toks[n + 1]] + toks[n + 3:]
                break
        rs.append(("= " + show(toks), "%s：%d %s %d 等于 %d" % (why, a, {"+": "加", "-": "减", "×": "乘", "÷": "除以"}[op], b, r)))
    return _lines("看运算顺序", rs) if len(toks) == 1 else None


def _example_of(text):
    """答题前的「？」：同类型、同位数的例题（换一组数）。认不出的题型返回 None。"""
    m = _CALC_RE.match((text or "").strip())
    if not m or "/" in text or "." in text or "-" in (m.group(1) + m.group(3)):
        return None
    a, op, b = m.groups()
    for _ in range(30):
        x = random.randint(10 ** (len(a) - 1) if len(a) > 1 else 1, 10 ** len(a) - 1)
        y = random.randint(10 ** (len(b) - 1) if len(b) > 1 else 1, 10 ** len(b) - 1)
        if (x, y) == (int(a), int(b)) or (op == "-" and x <= y):
            continue
        if op == "÷":
            y = max(2, y if len(b) > 1 else random.randint(2, 9))
            x = y * random.randint(2, max(2, int(a) // max(1, int(b))))
        return "%d %s %d = ?" % (x, op, y)
    return None


def explain_plans(q, before=False):
    """这道题的讲解方案列表（按顺序：没听懂就换下一个）。before=True：答题前点「？」，讲同类例题。"""
    text = q.text
    if before:
        sp = smart_hint_plans(q)            # ★ 2026-10-07 单词题：打比方 / 相反同类 / 线索 / 排除法，不再是「small：?」
        if sp:
            return sp
        ex = _example_of(text)
        if ex is None:
            tip = mask_answer(q.explain, q.answer)
            return [{"title": "提示", "steps": [_step([tip], "提示：" + tip)]}] if tip else []
        text = ex
    plans = []
    mp = _mix_plan(text)
    if mp:
        plans.append(mp)
    m = _CALC_RE.match(text.strip())
    if m and "/" not in text and "." not in text:
        try:
            a, op, b = int(m.group(1)), m.group(2), int(m.group(3))
            if a >= 0 and b >= 0:
                plans += _plans_calc(a, op, b)
        except ValueError:
            pass
    if not before and not plans:
        # ★ 2026-09-26 现场截图：英语补字母题答错后点「讲解」提示「这道题没有讲解」—— 答完的题至少要有讲法
        m2 = re.search(r"（([^）]*)）[：:]\s*\n+\s*([A-Za-z](?: [A-Za-z_])+|[A-Za-z_]*_[A-Za-z_]*)\s*$", text)
        if m2 and len(str(q.answer)) == 1:
            pat = m2.group(2)
            word = pat.replace(" ", "").replace("_", str(q.answer))
            letters = " ".join(word)
            hl = [[1, i] for i, ch in enumerate(pat) if ch == "_"]
            plans.append({"title": "拼一拼", "steps": [
                _step([pat], "这个单词少了一个字母"),
                _step([pat, pat.replace("_", str(q.answer))], "把 %s 填进空里" % q.answer, hl=hl),
                _step([pat, pat.replace("_", str(q.answer)), word], "%s，%s，意思是%s" % (letters, word, m2.group(1)))]})
        if q.explain and q.explain != "正确答案是 %s" % q.answer:
            parts = [p for p in re.split(r"[；。]", q.explain) if p.strip()]
            plans.append(_lines("看解析", [(p.strip(), p.strip()) for p in parts[:8]]))
        first = [ln for ln in text.splitlines() if ln.strip()][:3]
        plans.append(_lines("看正确答案", [(ln.strip(), ln.strip()) for ln in first] +
                            [("正确答案：%s" % q.answer, "正确答案是 %s" % q.answer)]))
    if not before:
        wp = word_pic_plan(q)                  # ★ 2026-10-20 单词题先「看图记单词」（彩色图 + 单词 + 中文）
        if wp:
            plans.insert(0, wp)
    if before and plans:
        for p in plans:
            p["title"] = "例题 %s · %s" % (text.replace(" = ?", ""), p["title"])
    return plans


# ======================= 看图记单词（2026-10-20 现场：「看图解析，实际没有任何图片」）=======================
# 截图：英语单词题答完点「讲解」，弹窗里是一大块空白黑板 + 一行「读的是 zoo（动物园）」，孩子以为是「看图」却没有图。
# 单词（或两个词的词组，如 red panda / ice cream）有配图的：讲解第一种讲法改成「看图记单词」—— 彩色图 + 单词 + 中文，读两遍。
# 电脑端用 wordpics.py 里的 Twemoji 彩色图（Tk 画 emoji 是黑白的），网页端浏览器直接显示彩色 emoji。两边共用这一段。
EN_PIC = {
    'air': '🌬', 'angry': '😠', 'animal': '🐾', 'ant': '🐜', 'apple': '🍎', 'arm': '💪',
    'aunt': '👩', 'baby': '👶', 'bag': '🎒', 'ball': '⚽', 'banana': '🍌', 'basketball': '🏀',
    'bath': '🛁', 'bear': '🐻', 'bed': '🛏', 'bee': '🐝', 'big': '🐘', 'bike': '🚲',
    'bird': '🐦', 'birthday': '🎂', 'black': '⚫', 'blue': '🔵', 'boat': '⛵', 'body': '🧍',
    'book': '📖', 'box': '📦', 'boy': '👦', 'bread': '🍞', 'brother': '👦', 'brown': '🟤',
    'bus': '🚌', 'butterfly': '🦋', 'bye': '👋', 'cake': '🎂', 'candy': '🍬', 'cap': '🧢',
    'car': '🚗', 'carrot': '🥕', 'cat': '🐱', 'chair': '🪑', 'chick': '🐤', 'chicken': '🍗',
    'cinema': '🎬', 'classroom': '🏫', 'clock': '🕰', 'cloud': '☁', 'cloudy': '☁', 'coat': '🧥',
    'cold': '🥶', 'colour': '🎨', 'computer': '💻', 'cookie': '🍪', 'cousin': '🧒', 'cow': '🐮',
    'crayon': '🖍', 'cut': '🔪', 'cute': '🥰', 'dad': '👨', 'dance': '💃', 'desk': '🪑',
    'doctor': '🧑\u200d⚕', 'dog': '🐶', 'doll': '🪆', 'dolphin': '🐬', 'door': '🚪', 'draw': '✏',
    'dress': '👗', 'duck': '🦆', 'ear': '👂', 'eat': '🍽', 'egg': '🥚', 'eight': '8',
    'elephant': '🐘', 'eraser': '🧽', 'eye': '👁', 'face': '🙂', 'family': '👪', 'farm': '🚜',
    'fast': '💨', 'father': '👨', 'fish': '🐟', 'five': '5', 'flower': '🌸', 'foot': '🦶',
    'football': '⚽', 'four': '4', 'fox': '🦊', 'friend': '🧑\u200d🤝\u200d🧑', 'frog': '🐸', 'garden': '🏡',
    'gift': '🎁', 'giraffe': '🦒', 'girl': '👧', 'go': '🚶', 'good': '👍', 'goodbye': '👋',
    'grandfather': '👴', 'grandma': '👵', 'grandmother': '👵', 'grandpa': '👴', 'grape': '🍇', 'grass': '🌱',
    'green': '🟢', 'hair': '💇', 'hamburger': '🍔', 'hand': '✋', 'happy': '😄', 'hat': '👒',
    'head': '🗣', 'hello': '👋', 'help': '🤝', 'hen': '🐔', 'hi': '👋', 'home': '🏡',
    'horse': '🐴', 'hospital': '🏥', 'hot': '🥵', 'hot dog': '🌭', 'house': '🏠', 'hungry': '😋',
    'ice cream': '🍦', 'juice': '🧃', 'jump': '🤸', 'kangaroo': '🦘', 'key': '🔑', 'kite': '🪁',
    'koala': '🐨', 'leg': '🦵', 'lemon': '🍋', 'library': '📚', 'light': '💡', 'lion': '🦁',
    'listen': '👂', 'man': '👨', 'map': '🗺', 'meat': '🥩', 'milk': '🥛', 'monkey': '🐵',
    'moon': '🌙', 'morning': '🌅', 'mother': '👩', 'mouse': '🐭', 'mouth': '👄', 'mum': '👩',
    'music': '🎵', 'name': '📛', 'new': '🆕', 'night': '🌃', 'nine': '9', 'no': '❌',
    'noodles': '🍜', 'nose': '👃', 'nurse': '🧑\u200d⚕', "o'clock": '🕐', 'old': '🎂', 'one': '1',
    'orange': '🍊', 'panda': '🐼', 'park': '🏞', 'peach': '🍑', 'pear': '🍐', 'pear tree': '🍐',
    'pen': '🖊', 'pencil': '✏', 'pet': '🐾', 'phone': '📱', 'pig': '🐷', 'pink': '🩷',
    'pizza': '🍕', 'plane': '✈', 'plant': '🪴', 'potato': '🥔', 'present': '🎁', 'purple': '🟣',
    'rabbit': '🐰', 'rain': '🌧', 'rainy': '🌧', 'read': '📖', 'red': '🔴', 'red panda': '🦝',
    'rice': '🍚', 'room': '🛏', 'ruler': '📏', 'run': '🏃', 'sad': '😢', 'say': '💬',
    'school': '🏫', 'schoolbag': '🎒', 'sea': '🌊', 'seven': '7', 'share': '🤲', 'sheep': '🐑',
    'ship': '🚢', 'shirt': '👕', 'shoe': '👟', 'shoes': '👟', 'shop': '🏪', 'sing': '🎤',
    'sister': '👧', 'six': '6', 'sleep': '😴', 'small': '🐭', 'smile': '😊', 'snail': '🐌',
    'snake': '🐍', 'snow': '❄', 'snowy': '❄', 'sorry': '🙇', 'spider': '🕷', 'star': '⭐',
    'strawberry': '🍓', 'student': '🧑\u200d🎓', 'sun': '☀', 'sunny': '☀', 'swim': '🏊', 'T-shirt': '👕',
    'tall': '📏', 'tea': '🍵', 'teacher': '🧑\u200d🏫', 'teeth': '🦷', 'ten': '10', 'thank you': '🙏',
    'thanks': '🙏', 'three': '3', 'tiger': '🐯', 'tired': '😪', 'tomato': '🍅', 'tooth': '🦷',
    'toy': '🧸', 'train': '🚆', 'tree': '🌳', 'turtle': '🐢', 'TV': '📺', 'two': '2',
    'umbrella': '☂', 'uncle': '👨', 'warm': '🌤', 'water': '💧', 'watermelon': '🍉', 'whale': '🐋',
    'white': '⚪', 'wind': '🌬', 'window': '🪟', 'windy': '🌬', 'woman': '👩', 'write': '✍',
    'year': '📅', 'yellow': '🟡', 'yes': '✅', 'zero': '0️⃣', 'zoo': '🦁',
}

_EN_TOK = re.compile(r"[A-Za-z][A-Za-z'\-]*")


def _zh_of(q, en):
    """这个单词的中文意思：从解析（en（中文） / en：中文 / 中文：en）、题干（意思：中文）、答案里找。"""
    ex = q.explain or ""
    for pat in (r"%s\s*[（(]\s*([^）)；;。]+)" % re.escape(en), r"%s\s*[：:]\s*([^；;。\s]+)" % re.escape(en),
                r"([一-鿿][^：:；;。]*)\s*[：:]\s*%s\b" % re.escape(en)):
        m = re.search(pat, ex, re.I)
        if m and re.search(r"[一-鿿]", m.group(1)):
            return m.group(1).strip()
    m = re.search(r"意思[：:]\s*([^）)，,。]+)", q.text or "")
    if m:
        return m.group(1).strip()
    a = str(q.answer or "")
    return a if re.search(r"[一-鿿]", a) and len(a) <= 12 else ""


def _pic_word(q):
    """这道题考的是哪个有配图的英语单词：返回 (单词, 中文, emoji) 或 None。
    依次看朗读词 → 答案 → 题干 → 解析；只认「这一处英文就一两个词」的（句子题不配图，免得拿句子里的 go 配个走路的图）。"""
    if (getattr(q, "subject", "") or "") not in ("英语", "") and not getattr(q, "speak", ""):
        return None
    low = {k.lower(): k for k in EN_PIC}
    for s in (getattr(q, "speak", "") or "", str(q.answer or ""), q.text or "", q.explain or ""):
        toks = _EN_TOK.findall(s)
        if not 1 <= len(toks) <= 2:
            continue
        for w in ([" ".join(toks)] if len(toks) == 2 else []) + toks:
            en = low.get(w.lower())
            if en:
                return en, _zh_of(q, en), EN_PIC[en]
    return None


def word_pic_plan(q):
    """「看图记单词」讲法：① 看图 + 单词（读英文）② 图 + 单词 + 中文意思。没配图的单词返回 None。"""
    hit = _pic_word(q)
    if not hit:
        return None
    en, zh, e = hit
    s1 = _step([en], "看图，这是 %s" % en, text="看图：%s" % en)
    s2 = _step([en, zh] if zh else [en], ("%s，意思是%s" % (en, zh)) if zh else en, hl=[[1, 0]] if zh else None,
               text=("%s：%s" % (en, zh)) if zh else en)
    for s in (s1, s2):
        s["pic"], s["en"] = e, en
    return {"title": "看图记单词", "steps": [s1, s2]}


# ======================= 智能提示（2026-10-07 现场：「提示跟题目一样那不是提示，比如这个可以说个相近，或者打比方」）=======================
# 截图：英语题「small 的中文意思是？」点 💡提示 出来「small：?」—— 原来提示 = 把解析里的答案遮掉，单词题遮完就只剩题目本身。
# 现在单词题按「由浅到深」给几种提示，每种都不含答案：① 打比方（生活场景）② 相反 / 同一类的词 ③ 线索（几个字 / 首字母和字母数）
# ④ 排除法（选择题先去掉两个肯定不对的）。电脑端（questions.py）和网页端（lq_questions.py）共用这一段。
EN_SCENE = {
    "small": "蚂蚁和大象比，蚂蚁就很 small", "big": "大象和蚂蚁比，大象就很 big", "long": "长颈鹿的脖子很 long",
    "short": "小兔子的尾巴很 short", "tall": "篮球运动员个子很 tall", "fat": "小猪吃得圆滚滚的，很 fat",
    "thin": "竹竿细细的，很 thin", "hot": "夏天中午的太阳晒得人很 hot", "cold": "冬天下雪、冰淇淋摸起来很 cold",
    "warm": "春天晒着太阳、盖着被子很 warm", "cool": "秋天的风吹在脸上很 cool", "fast": "猎豹跑得很 fast",
    "slow": "蜗牛爬得很 slow", "happy": "过生日收到礼物，你会很 happy", "sad": "心爱的玩具弄丢了，你会很 sad",
    "angry": "弟弟把你的画撕了，你会很 angry", "tired": "跑完 800 米，你会觉得很 tired", "hungry": "放学回家肚子咕咕叫，你很 hungry",
    "new": "刚买回来、还没用过的书包是 new 的", "old": "爷爷奶奶年纪大了，是 old", "young": "刚出生的小宝宝很 young",
    "good": "考了一百分，老师说你真 good", "bad": "乱扔垃圾是 bad 的习惯", "beautiful": "春天开满鲜花的公园很 beautiful",
    "clean": "刚洗过、亮晶晶的碗很 clean", "dirty": "在泥巴里玩完的手很 dirty", "full": "吃饱了饭，肚子很 full",
    "open": "早上要把窗户 open，让新鲜空气进来", "close": "睡觉前要把门 close", "up": "电梯往楼顶走是 up",
    "down": "坐滑梯是往 down 滑", "day": "太阳出来的时候是 day", "night": "月亮和星星出来的时候是 night",
    "morning": "起床、吃早饭的时候是 morning", "apple": "红红圆圆、咬一口脆脆甜甜的水果", "banana": "弯弯的、黄色、猴子最爱吃的水果",
    "orange": "圆圆的、剥开皮一瓣一瓣的水果，颜色也叫这个名字", "pear": "上小下大、像个小葫芦的水果", "grape": "一串一串、紫色小圆球的水果",
    "watermelon": "夏天吃的大水果，外面绿、里面红、有黑籽", "milk": "奶牛产的白色饮料", "water": "口渴时喝的、没有颜色的东西",
    "rice": "中国人每天吃的白白的一粒一粒的主食", "bread": "早餐常吃、软软的、用面粉烤出来的", "egg": "母鸡下的，可以煮、可以炒",
    "cat": "会「喵喵」叫、爱抓老鼠的动物", "dog": "会「汪汪」叫、看家的好朋友", "bird": "有翅膀、会在天上飞、会唱歌的动物",
    "fish": "住在水里、用鳃呼吸、会游泳的动物", "duck": "会「嘎嘎」叫、脚掌扁扁会游泳的动物", "pig": "会「哼哼」叫、鼻子大大、爱睡觉的动物",
    "cow": "会「哞哞」叫、能产牛奶的动物", "horse": "跑得很快、可以骑的动物", "rabbit": "耳朵长长、尾巴短短、爱吃胡萝卜的动物",
    "monkey": "爱爬树、爱吃香蕉的动物", "panda": "黑白相间、爱吃竹子的中国国宝", "tiger": "身上有黑色条纹的「森林之王」",
    "elephant": "鼻子长长、耳朵像扇子的大动物", "bear": "冬天要冬眠、爱吃蜂蜜的动物", "mother": "生你养你、每天照顾你的女家长",
    "father": "家里的男家长，你叫他爸爸", "brother": "和你同一个爸爸妈妈的男孩", "sister": "和你同一个爸爸妈妈的女孩",
    "grandmother": "爸爸或妈妈的妈妈", "grandfather": "爸爸或妈妈的爸爸", "teacher": "在学校给你们上课的人",
    "student": "每天背书包去学校上课的人，比如你", "doctor": "生病了去医院，给你看病的人", "eye": "脸上用来看东西的部位",
    "ear": "头两边用来听声音的部位", "nose": "脸中间用来闻味道的部位", "mouth": "用来吃饭、说话的部位",
    "hand": "手腕下面、有五根手指的部位", "foot": "走路时踩在地上的部位", "head": "身体最上面、长头发的部位",
    "book": "上课要翻开读的、一页一页的东西", "pen": "写字用的、里面有墨水的文具", "pencil": "写字用的、可以用橡皮擦掉的文具",
    "ruler": "量长度、画直线用的文具", "eraser": "写错了用来擦掉铅笔字的文具", "bag": "装书和文具、背去上学的东西",
    "desk": "上课时放书、写作业的桌子", "chair": "用来坐的、有靠背的家具", "sun": "白天挂在天上、又亮又热的大火球",
    "moon": "晚上挂在天上、会变圆变弯的", "star": "晚上天上一闪一闪的小亮点", "rain": "天上掉下来的水滴，要打伞",
    "snow": "冬天天上飘下来的白色东西，可以堆雪人", "wind": "看不见、但能把风筝吹起来的", "red": "苹果、国旗、消防车的颜色",
    "yellow": "香蕉、柠檬、小鸡绒毛的颜色", "blue": "晴天的天空、大海的颜色", "green": "小草、树叶的颜色",
    "white": "雪花、牛奶的颜色", "black": "夜晚、乌鸦的颜色", "pink": "小猪、桃花的颜色", "purple": "葡萄、茄子的颜色",
    "brown": "巧克力、泥土的颜色", "one": "你有几个鼻子？", "two": "你有几只眼睛？", "five": "一只手有几根手指？",
    "ten": "两只手一共有几根手指？", "run": "体育课上用最快速度往前冲", "jump": "跳绳时双脚离开地面", "swim": "在水里划着手脚前进",
    "sing": "用嗓子唱出好听的歌", "dance": "跟着音乐扭动身体", "read": "拿起书一个字一个字地看", "write": "拿着笔在本子上写字",
    "sleep": "晚上闭上眼睛躺在床上", "eat": "把饭菜放进嘴里吃下去", "drink": "把水、牛奶喝下去", "fly": "小鸟在天上扇动翅膀",
}
EN_OPP = [("big", "small"), ("long", "short"), ("tall", "short"), ("fat", "thin"), ("hot", "cold"), ("warm", "cool"),
          ("fast", "slow"), ("happy", "sad"), ("new", "old"), ("old", "young"), ("good", "bad"), ("clean", "dirty"),
          ("open", "close"), ("up", "down"), ("day", "night"), ("black", "white"), ("in", "out"), ("left", "right"),
          ("come", "go"), ("yes", "no"), ("full", "hungry"), ("light", "dark"), ("high", "low"), ("early", "late")]
EN_GROUPS = {
    "颜色": "red yellow blue green white black pink purple brown orange grey gray",
    "动物": "cat dog bird fish duck pig cow horse rabbit monkey panda tiger elephant bear lion sheep chicken mouse zoo",
    "水果": "apple banana orange pear grape watermelon peach strawberry",
    "数字": "one two three four five six seven eight nine ten eleven twelve",
    "家人": "mother father brother sister grandmother grandfather mum dad baby family",
    "身体部位": "eye ear nose mouth hand foot head face arm leg",
    "学习用品": "book pen pencil ruler eraser bag desk chair crayon",
    "天气 / 天空": "sun moon star rain snow wind cloud sunny rainy windy cloudy",
    "动作": "run jump swim sing dance read write sleep eat drink fly walk play",
    "描述样子 / 感觉的词": "small big long short tall fat thin hot cold warm cool fast slow happy sad angry tired hungry new old young good bad beautiful clean dirty",
}


def _en_group(word):
    w = (word or "").lower().strip()
    for g, ws in EN_GROUPS.items():
        if w in ws.split():
            return g, [x for x in ws.split() if x != w]
    return None, []


def smart_hint_plans(q):
    """单词题的分层提示（打比方 → 相反 / 同类 → 线索 → 排除法），每一种都不含答案。不是单词题返回 []。"""
    text, ans = str(getattr(q, "text", "") or ""), str(getattr(q, "answer", "") or "")
    m1 = re.search(r"[“\"](.+?)[”\"]\s*的中文意思是", text)          # 英译中：答案是中文
    m2 = re.search(r"[“\"](.+?)[”\"]\s*用英语怎么说", text)           # 中译英：答案是英文
    m3 = re.search(r"补全单词（([^）]*)）[：:]\s*\n+\s*(\S.*)$", text)  # 补字母
    if not (m1 or m2 or m3):
        return []
    en = (m1.group(1) if m1 else (ans if m2 else (m3.group(2).replace(" ", "").replace("_", ans) if m3 else ""))).strip()
    w = en.lower()
    plans = []

    def ok(s):
        """提示里不能出现答案（补字母题的答案只是一个字母，改成把整个单词遮掉）。"""
        if not s:
            return False
        return True if m3 else ans.lower() not in s.lower()

    def mask(s):
        """中译英 / 补字母：答案就是这个英文单词，比方里出现它就换成「它」。"""
        return re.sub(r"\b%s\b" % re.escape(en), "___", s, flags=re.I) if (m2 or m3) and en else s
    sc = EN_SCENE.get(w)
    if sc:
        s = mask(sc)
        if ok(s):
            plans.append({"title": "打个比方", "steps": [_step(["想一想：", s], "想一想：" + s)]})
    opp = next((b if a == w else a for a, b in EN_OPP if w in (a, b)), None)
    g, mates = _en_group(w)
    rel = []
    if opp:
        rel.append("它的反义词是 %s" % opp)
    if g:
        rel.append("它属于「%s」这一类，和 %s 是一家" % (g, "、".join(mates[:3])))
    rel = [mask(r) for r in rel if ok(mask(r))]
    if rel:
        plans.append({"title": "相反 / 同一类", "steps": [_step(rel, "；".join(rel))]})
    if m1:
        clue = "答案是 %d 个字的中文" % len(ans) + ("，说的是%s" % g if g else "")
    elif m2:
        clue = "首字母是 %s，一共 %d 个字母：%s" % (en[0], len(en), " ".join([en[0]] + ["_"] * (len(en) - 1)))
    else:
        clue = "把这个单词大声读一读：%s 的意思是「%s」，听听缺的是哪个音" % (m3.group(2).strip(), m3.group(1))
    if ok(clue):
        plans.append({"title": "给个线索", "steps": [_step([clue], clue)]})
    opts = [o for o in (getattr(q, "options", None) or []) if str(o) != ans]
    if len(opts) >= 2:
        drop = random.sample(opts, 2)
        s = "先排除：「%s」和「%s」肯定不对，在剩下的里面选" % (drop[0], drop[1])
        plans.append({"title": "排除法", "steps": [_step([s], s)]})
    return plans
