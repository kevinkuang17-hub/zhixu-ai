"""国家中小学智慧教育平台 · 课本下载（2026-09-27 现场：「现成的工具很多不能下载，还是需要我们自己的，集成到 CRM 的家庭作业里」）

边界：用家长**自己账号**的登录凭证（access_token + mac_key，在浏览器里登录平台后一条命令复制出来），逐本按需下载，
不做「不登录也能下」的绕过、不做整站批量。下载的课本只放家长私有目录，供自家孩子学习。

平台结构（公开资料核实，2026-09）：
  · 目录：s-file-{1,2,3}.ykt.cbern.com.cn/zxx/ndrs/resources/tch_material/version/data_version.json → 若干 part_*.json（公开静态文件）
  · 课本详情：…/zxx/ndrv2/resources/tch_material/details/{id}.json（旧路径 ndrs），ti_items 里有 PDF 地址；要带 X-Nd-Auth
  · 专题 / 特殊教育教材（thematic_course）没有 details（请求 403），资源在 …/zxx/ndrs/special_edu/thematic_course/{id}/resources/list.json
  · X-Nd-Auth：MAC id="token",nonce="毫秒时间:随机串",mac="base64(HMAC-SHA256(mac_key, nonce\\nGET\\n路径\\n主机\\n))"
    （只有 token 没有 mac_key 时退回 nonce="0",mac="0" 的老写法，平台可能不认）
"""
import base64
import hashlib
import hmac
import json
import os
import random
import re
import string
import time
import urllib.error
import urllib.parse
import urllib.request

HOSTS = ["https://s-file-1.ykt.cbern.com.cn", "https://s-file-2.ykt.cbern.com.cn", "https://s-file-3.ykt.cbern.com.cn"]
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"
TIMEOUT = 30

# 家长在浏览器 F12 → Console 里运行，得到一行 JSON，整段粘贴到 CRM
CONSOLE_SNIPPET = ('(function(){var k=Object.keys(localStorage).find(function(x){return x.indexOf("ND_UC_AUTH")===0});'
                   'if(!k){console.log("没找到登录信息：请先登录 basic.smartedu.cn");return}'
                   'var v=JSON.parse(JSON.parse(localStorage.getItem(k)).value);'
                   'console.log(JSON.stringify({access_token:v.access_token,mac_key:v.mac_key||""}))})()')


class SmartEduError(Exception):
    """带给家长看的原因。"""


def parse_credential(text):
    """粘贴的内容 → {"access_token", "mac_key"}：认控制台输出的 JSON，也认只贴了 token 的一串。"""
    t = (text or "").strip()
    m = re.search(r"\{.*\}", t, re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            tok = str(d.get("access_token") or "").strip()
            if tok:
                return {"access_token": tok, "mac_key": str(d.get("mac_key") or "").strip(),
                        "refresh_token": str(d.get("refresh_token") or "").strip(), "expires_at": str(d.get("expires_at") or "").strip()}
        except ValueError:
            pass
    t = t.strip().strip('"').strip("'")
    if re.fullmatch(r"[A-Za-z0-9._\-+/=]{16,}", t):
        return {"access_token": t, "mac_key": ""}
    raise SmartEduError("没认出登录凭证：请在平台登录后按说明运行那条命令，把输出的一整行粘贴进来")


def auth_header(cred, url, method="GET", now_ms=None, rnd=None):
    """X-Nd-Auth。有 mac_key 就按平台的 MAC 规则签名；没有就用老写法。"""
    tok = (cred or {}).get("access_token") or ""
    key = (cred or {}).get("mac_key") or ""
    if not key:
        return 'MAC id="%s",nonce="0",mac="0"' % tok
    u = urllib.parse.urlsplit(url)
    path = u.path + ("?" + u.query if u.query else "")
    nonce = "%d:%s" % (int(now_ms if now_ms is not None else time.time() * 1000),
                       rnd or "".join(random.choice(string.ascii_letters + string.digits) for _ in range(8)))
    msg = "%s\n%s\n%s\n%s\n" % (nonce, method.upper(), path, u.hostname or "")
    mac = base64.b64encode(hmac.new(key.encode("utf-8"), msg.encode("utf-8"), hashlib.sha256).digest()).decode("ascii")
    return 'MAC id="%s",nonce="%s",mac="%s"' % (tok, nonce, mac)


def norm_url(url):
    """网址里的中文、空格等转成 %XX（已经编码过的不重复编码）。
    ★ 2026-09-28 现场（下载报「'ascii' codec can't encode characters」）：平台给的 PDF 地址文件名常是中文，
      Python 发请求只认 ASCII 网址。签名也要按编码后的路径算（平台收到的就是编码后的）。"""
    u = urllib.parse.urlsplit(url)
    path = urllib.parse.quote(u.path, safe="/%:@!$&'()*+,;=-._~")
    query = urllib.parse.quote(u.query, safe="=&%:@!$'()*+,;/?-._~")
    host = u.netloc.encode("idna").decode("ascii") if any(ord(c) > 127 for c in u.netloc) else u.netloc
    return urllib.parse.urlunsplit((u.scheme, host, path, query, u.fragment))


def _open(url, cred=None, timeout=TIMEOUT):
    url = norm_url(url)
    h = {"User-Agent": UA, "Referer": "https://basic.smartedu.cn/"}
    if cred:
        h["X-Nd-Auth"] = auth_header(cred, url)
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout)


def _json(url, cred=None, timeout=TIMEOUT):
    with _open(url, cred, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _why(e):
    """网络错误 → 给家长看的原因。"""
    if isinstance(e, urllib.error.HTTPError):
        if e.code in (401, 403):
            # ★ 2026-09-28 现场：凭证 13:56 刚存、14:23 探测照样 403 —— 这个平台对「不存在的地址」也回 403，不能一律说凭证过期
            return "平台拒绝（%d）：登录凭证不对 / 过期，或平台上没有这个地址（这个平台对不存在的地址也回 403）" % e.code
        if e.code == 404:
            return "平台上找不到这个资源（404）：可能已下架或换了地址"
        return "平台返回错误 %d" % e.code
    if isinstance(e, (urllib.error.URLError, TimeoutError, OSError)):
        return "连不上平台（%s）：服务器所在网络可能访问不到智慧教育平台" % (getattr(e, "reason", None) or e)
    return str(e)[:120]


def content_id(text):
    """课本网址 / 直接的 ID → contentId。"""
    m = re.search(r"contentId=([0-9a-fA-F-]{20,})", text or "") or re.fullmatch(r"\s*([0-9a-fA-F-]{20,})\s*", text or "")
    return m.group(1).lower() if m else None


# ───────────── 目录 ─────────────
def probe(timeout=8):
    """服务器能不能连上平台（点「拉取目录」时先试一下，连不上马上告诉家长，不用干等）。返回 "" 或原因。"""
    last = None
    for h in HOSTS:
        try:
            with _open(h + "/zxx/ndrs/resources/tch_material/version/data_version.json", timeout=timeout) as r:
                r.read(64)
            return ""
        except Exception as e:                           # noqa: BLE001
            last = e
    return _why(last)


CATALOG_INDEX = "/zxx/ndrs/resources/tch_material/version/data_version.json"
SYNC_CATALOG_INDEX = "/zxx/ndrs/national_lesson/teachingmaterials/version/data_version.json"   # 同步课堂的课程总目录（2026-09-28 探测确认）


def fetch_catalog(progress=None, deadline_s=300, index=CATALOG_INDEX):
    """拉平台全部课本目录（公开静态文件）→ [{id, title, path: [学段, 学科, 版本, 年级…], special}]。
    progress(已拉份数, 总份数)；超过 deadline_s 秒还没拉完就停下报原因（境外服务器连国内 CDN 可能很慢）。
    index=SYNC_CATALOG_INDEX 拉同步课堂的课程目录（格式相同：每条一门课，带学段 / 学科 / 版本 / 年级 / 册标签）。"""
    last, t0 = None, time.time()
    for h in HOSTS:
        try:
            ver = _json(h + index)
            urls = ver.get("urls") or []
            if isinstance(urls, str):
                urls = [u for u in urls.split(",") if u]
            items = []
            for i, u in enumerate(urls):
                if time.time() - t0 > deadline_s:
                    raise SmartEduError("拉目录超过 %d 秒还没拉完（已拉 %d / %d 份）：服务器到平台的网络太慢" % (deadline_s, i, len(urls)))
                if progress:
                    progress(i, len(urls))
                items.extend(_json(u if u.startswith("http") else h + u))
            return [_brief(x) for x in items if isinstance(x, dict) and x.get("id")]
        except SmartEduError:
            raise
        except Exception as e:                           # noqa: BLE001  换个镜像再试
            last = e
    raise SmartEduError("拉不到平台目录：" + _why(last))


def _brief(x):
    names = {t.get("tag_id"): t.get("tag_name") for t in x.get("tag_list") or [] if isinstance(t, dict)}
    path = []
    tp = (x.get("tag_paths") or [""])[0] if x.get("tag_paths") else ""
    for tid in (tp or "").split("/"):
        if names.get(tid):
            path.append(names[tid])
    if not path:
        path = [t.get("tag_name") for t in x.get("tag_list") or [] if isinstance(t, dict) and t.get("tag_name")]
    # ★ 2026-09-28：教材浏览页（像智慧教育平台那样）要封面和出版社 —— 从目录里一并存下（字段各版本不一，挨个试）
    cp = x.get("custom_properties") if isinstance(x.get("custom_properties"), dict) else {}
    thumbs = cp.get("thumbnails") or x.get("thumbnails") or []
    cover = thumbs[0] if isinstance(thumbs, list) and thumbs else (thumbs if isinstance(thumbs, str) else "")
    prov = x.get("provider_list") if isinstance(x.get("provider_list"), list) else []
    pub = (prov[0].get("name") if prov and isinstance(prov[0], dict) else "") or cp.get("publisher") or \
        next((t for t in path if t.endswith("出版社")), "")
    return {"id": x["id"], "title": x.get("title") or "", "path": [p for p in path if p][:6],
            "special": x.get("resource_type_code") == "thematic_course",
            "cover": cover if isinstance(cover, str) and cover.startswith("http") else "", "publisher": pub or ""}


STAGE_ORDER = ["小学", "初中", "小学（五•四学制）", "初中（五•四学制）", "高中", "特殊教育"]
GRADE_ORDER = ["一年级", "二年级", "三年级", "四年级", "五年级", "六年级", "七年级", "八年级", "九年级",
               "高一", "高二", "高三", "必修", "选择性必修"]


def facets(item):
    """一本书的分类（学段 / 学科 / 版本 / 年级 / 册），从标签路径按位置取；开头的「电子教材」去掉。"""
    p = [t for t in (item.get("path") or [])]
    if p and p[0] == "电子教材":
        p = p[1:]
    keys = ("stage", "subject", "edition", "grade", "volume")
    return {k: (p[i] if i < len(p) else "") for i, k in enumerate(keys)}


def browse(items, stage="", subject="", edition="", grade="", q=""):
    """教材浏览：按 学段 → 学科 → 版本 → 年级 一层层筛（和平台页面一样，上一层选了下一层才列对应的选项）。
    返回 (筛选项 dict, 结果列表)。"""
    fs = [(it, facets(it)) for it in items or []]

    def pick(field, pool):
        seen = []
        for _it, f in pool:
            if f[field] and f[field] not in seen:
                seen.append(f[field])
        order = STAGE_ORDER if field == "stage" else (GRADE_ORDER if field == "grade" else [])
        return sorted(seen, key=lambda v: (order.index(v) if v in order else len(order), seen.index(v)))
    stages = pick("stage", fs)
    st = stage if stage in stages else (stages[0] if stages else "")
    p1 = [x for x in fs if x[1]["stage"] == st]
    subjects = pick("subject", p1)
    p2 = [x for x in p1 if not subject or x[1]["subject"] == subject]
    editions = pick("edition", p2)
    p3 = [x for x in p2 if not edition or x[1]["edition"] == edition]
    grades = pick("grade", p3)
    p4 = [x for x in p3 if not grade or x[1]["grade"] == grade]
    ws = [w for w in re.split(r"\s+", q or "") if w]
    res = [it for it, f in p4 if all(w in it.get("title", "") + " " + " ".join(it.get("path") or []) for w in ws)]
    return {"stages": stages, "stage": st, "subjects": subjects, "editions": editions, "grades": grades}, res


def filter_catalog(items, words, limit=60):
    """按关键字过滤（书名或学段 / 学科 / 版本 / 年级任意一项包含，全部关键字都要满足）。"""
    ws = [w for w in re.split(r"\s+", words or "") if w]
    out = []
    for it in items:
        hay = it["title"] + " " + " ".join(it["path"])
        if all(w in hay for w in ws):
            out.append(it)
            if len(out) >= limit:
                break
    return out


# ───────────── 解析 PDF 地址 ─────────────
def _pdf_urls(items):
    urls = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        flag, fmt = str(it.get("ti_file_flag") or ""), str(it.get("ti_format") or "")
        if fmt.lower() != "pdf" and flag not in ("source", "pdf"):
            continue
        for u in it.get("ti_storages") or ([it.get("ti_storage")] if it.get("ti_storage") else []):
            if u and u not in urls:
                urls.append(u)
    return urls


def resolve(cid, cred):
    """contentId → (书名, [PDF 地址…])。普通教材按 ndrv2 → ndrs、三个镜像依次试；专题课程走 thematic_course 列表。"""
    last, denied = None, None
    for ver in ("ndrv2", "ndrs"):
        for h in HOSTS:
            try:
                d = _json("%s/zxx/%s/resources/tch_material/details/%s.json" % (h, ver, cid), cred)
                urls = _pdf_urls(d.get("ti_items"))
                if urls:
                    return d.get("title") or cid, urls
                last = SmartEduError("这本书的资料里没有 PDF 文件")
            except Exception as e:                       # noqa: BLE001
                last = e
                if isinstance(e, urllib.error.HTTPError) and e.code == 401:
                    denied = e                           # 登录被拒：比后面别的路径报的 404 更说明问题
    for h in HOSTS:                                      # 专题 / 特殊教育教材：没有 details，资源在专题列表里
        try:
            lst = _json("%s/zxx/ndrs/special_edu/thematic_course/%s/resources/list.json" % (h, cid), cred)
            title, urls = "", []
            for r in lst if isinstance(lst, list) else (lst.get("items") or []):
                urls += [u for u in _pdf_urls(r.get("ti_items")) if u not in urls]
                title = title or r.get("title") or ""
            if urls:
                return title or cid, urls
        except Exception as e:                           # noqa: BLE001
            last = e
    if denied is not None:
        raise SmartEduError(_why(denied))
    raise SmartEduError(_why(last) if not isinstance(last, SmartEduError) else str(last))


def download(cid, cred, dest, progress=None, max_mb=400):
    """下载一本到 dest（先写 .part，完整了再改名）。返回书名。失败抛 SmartEduError（原因写清楚）。"""
    title, urls = resolve(cid, cred)
    last = None
    for u in urls:
        try:
            with _open(u, cred, timeout=120) as r, open(dest + ".part", "wb") as f:
                total, got = int(r.headers.get("Content-Length") or 0), 0
                head = r.read(5)
                if head != b"%PDF-":
                    raise SmartEduError("平台返回的不是 PDF（可能是登录页或错误页）")
                f.write(head)
                got = len(head)
                for chunk in iter(lambda: r.read(1 << 20), b""):
                    f.write(chunk)
                    got += len(chunk)
                    if got > max_mb << 20:
                        raise SmartEduError("文件太大（超过 %d MB）" % max_mb)
                    if progress:
                        progress(got, total)
            os.replace(dest + ".part", dest)
            return title
        except Exception as e:                           # noqa: BLE001  换下一个地址
            last = e
            try:
                os.remove(dest + ".part")
            except OSError:
                pass
    raise SmartEduError(_why(last) if not isinstance(last, SmartEduError) else str(last))



# 内置课本 → 平台上是哪一本（2026-09-27 现场：「内置课本也要能像智慧教育平台那样看书，要不然哪里知道是什么书」）
EDITION_HINTS = {"pep2025-math-3a": ["人教"], "pep2024-eng-3a": ["人教", "PEP"], "tongbian2025-cn-3a": ["统编", "人教"]}


def match_book(items, subject, grade, term, hints=()):
    """按 科目 + 年级 + 上 / 下册 找平台上的书（三样必须都对）；版本提示（人教 / PEP / 统编）加分，
    「根据 2022 年版课程标准修订」的新版加分。返回按得分排好的候选。"""
    want_term = "上册" if str(term).startswith("上") else "下册"
    out = []
    for it in items or []:
        hay = it.get("title", "") + " " + " ".join(it.get("path") or [])
        if subject not in hay or grade not in hay or want_term not in hay:
            continue
        sc = sum(2 for h in hints if h in hay) + (1 if "2022年版" in it.get("title", "") else 0)
        out.append((sc, it))
    out.sort(key=lambda x: -x[0])
    return [it for _sc, it in out], (out[0][0] if out else 0), (out[1][0] if len(out) > 1 else -1)


# ───────────── 同步课堂（学生自主学习）接口探测（2026-09-28 现场：「把同步课堂的视频对接过来，按年级、版本展示」）─────────────
# 同步课堂的「课程列表」结构公开资料里没有可靠说明，靠猜做出来大概率用不了 —— 让服务器用家长的登录凭证把候选地址挨个试，
# 报告哪些有数据、数据长什么样（字段、条数、样例、视频地址），据此再做正式的浏览 / 播放页。
def lesson_ids(url):
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(url or "").query)
    g = lambda k: (q.get(k) or [""])[0]                                   # noqa: E731
    ok = lambda v: v if re.fullmatch(r"[0-9a-fA-F-]{16,}", v or "") else ""  # noqa: E731
    # 列表页网址 ?defaultTag=学段/学科/版本/年级/册…（2026-09-28 现场给的第二个网址）：分类标签编号
    tags = [t for t in urllib.parse.unquote(g("defaultTag")).split("/") if re.fullmatch(r"[0-9A-Za-z-]{6,}", t)]
    return {"activity": ok(g("activityId")), "material": ok(g("teachingmaterialId")), "chapter": ok(g("chapterId")), "tags": tags}


def probe_candidates(ids):
    a, m = ids.get("activity"), ids.get("material")
    c = []
    if a:
        c += ["/zxx/ndrv2/national_lesson/resources/details/%s.json" % a, "/zxx/ndrs/national_lesson/resources/details/%s.json" % a,
              "/zxx/s_course/v2/activity_sets/%s/fulls.json" % a, "/zxx/s_course/v1/x_class_hour_activity/%s/resources.json" % a]
    if m:
        c += ["/zxx/ndrv2/national_lesson/trees/%s.json" % m, "/zxx/ndrs/national_lesson/trees/%s.json" % m,
              "/zxx/ndrs/national_lesson/teachingmaterials/%s/resources/parts.json" % m,
              "/zxx/ndrv2/national_lesson/teachingmaterials/%s/resources/parts.json" % m,
              "/zxx/ndrs/national_lesson/teachingmaterials/%s.json" % m, "/zxx/ndrv2/national_lesson/teachingmaterials/%s.json" % m,
              "/zxx/ndrs/resources/tch_material/details/%s.json" % m]
    c += ["/zxx/ndrs/national_lesson/teachingmaterials/version/data_version.json",
          "/zxx/ndrs/national_lesson/version/data_version.json", "/zxx/ndrs/tags/national_lesson_tag.json"]
    if ids.get("tags"):                                   # 列表页：分类标签表 + 按标签的目录
        c += ["/zxx/ndrv2/tags/national_lesson_tag.json", "/zxx/ndrs/tags/sync_classroom_tag.json",
              "/zxx/ndrs/national_lesson/tags/%s.json" % ids["tags"][-1],
              "/zxx/ndrv2/national_lesson/teachingmaterials/version/data_version.json",
              "/zxx/ndrs/national_lesson/teachingmaterials/list/%s.json" % ids["tags"][-1]]
    return c


def _shape(d):
    """数据长什么样：顶层字段 / 列表条数 / 第一项的字段。"""
    if isinstance(d, list):
        first = d[0] if d else None
        return "列表 %d 条%s" % (len(d), ("，每条字段：" + "、".join(list(first.keys())[:14])) if isinstance(first, dict) else "")
    if isinstance(d, dict):
        return "字段：" + "、".join(list(d.keys())[:18])
    return type(d).__name__


def _media_urls(d, out=None, depth=0):
    """从任意 JSON 里把视频 / 音频 / PDF 地址都找出来（m3u8、mp4、mp3、pdf）。"""
    out = [] if out is None else out
    if depth > 8 or len(out) >= 12:
        return out
    if isinstance(d, dict):
        for v in d.values():
            _media_urls(v, out, depth + 1)
    elif isinstance(d, list):
        for v in d[:60]:
            _media_urls(v, out, depth + 1)
    elif isinstance(d, str) and d.startswith("http") and re.search(r"\.(m3u8|mp4|mp3|pdf)(\?|$)", d) and d not in out:
        out.append(d)
    return out


def probe_lesson(url, cred, hosts=None):
    """把候选地址在各镜像上试一遍：[{path, host, status, shape, sample, media}]（每个地址只报第一个有结果的镜像）。"""
    ids = lesson_ids(url)
    rows = []
    for path in probe_candidates(ids):
        res = None
        for h in hosts or HOSTS:
            try:
                d = _json(h + path, cred, timeout=10)
                res = {"path": path, "host": h, "status": "有数据", "shape": _shape(d),
                       "sample": json.dumps(d, ensure_ascii=False)[:600], "media": _media_urls(d)}
                urls = d.get("urls") if isinstance(d, dict) else None       # 目录索引：顺着读第一份分片，看每门课带哪些字段
                if isinstance(urls, str):
                    urls = [u for u in urls.split(",") if u]
                if urls:
                    try:
                        part = _json(urls[0] if urls[0].startswith("http") else h + urls[0], cred, timeout=15)
                        res["part"] = {"url": urls[0], "count": len(urls), "shape": _shape(part),
                                       "sample": json.dumps(part[:2] if isinstance(part, list) else part, ensure_ascii=False)[:1500]}
                        tags = set(ids.get("tags") or [])
                        if tags and isinstance(part, list):          # 这一份里有没有带着网址里这些标签的课程
                            hit = [x for x in part if isinstance(x, dict) and tags & set(re.findall(r"[0-9A-Za-z-]{6,}", json.dumps(x.get("tag_paths") or x.get("tag_list") or "")))]
                            res["part"]["tag_hits"] = len(hit)
                    except Exception as e:                   # noqa: BLE001
                        res["part"] = {"url": urls[0], "error": _why(e)[:80]}
                break
            except Exception as e:                       # noqa: BLE001
                res = {"path": path, "host": h, "status": _why(e)[:80], "shape": "", "sample": "", "media": []}
        rows.append(res)
    return ids, rows



def bookmarklet(target):
    """「一键保存凭证」书签（2026-09-28 现场：「这个凭证可以自动获取吗？就是在网站提取」）：
    家长在 basic.smartedu.cn 登录后点一下书签 → 读出登录凭证 → 放在网址 # 后面打开管理系统的接收页（# 后面不会发到服务器、不进日志）
    → 接收页再按正常流程提交保存。书签本身不含任何密码或密钥。"""
    t = json.dumps(target)
    return ("javascript:(function(){var k=Object.keys(localStorage).find(function(x){return x.indexOf('ND_UC_AUTH')===0});"
            "if(!k||location.hostname.indexOf('smartedu.cn')<0){alert('请先打开 basic.smartedu.cn 并登录，再点这个书签');return}"
            "var v=JSON.parse(JSON.parse(localStorage.getItem(k)).value);"
            "window.open(" + t + "+'#'+encodeURIComponent(JSON.stringify({access_token:v.access_token,mac_key:v.mac_key||'',"
            "refresh_token:v.refresh_token||'',expires_at:v.expires_at||''})),'_blank')})()")   # 2026-10-01 多带刷新令牌和到期时间（自动续期用）



# ───────────── 同步课堂视频（2026-09-28 现场探测结果定型）─────────────
# 探测确认的结构（家长贴了一节课的网址 classActivity?activityId=…&chapterId=…&teachingmaterialId=…）：
#   · 课程总目录：SYNC_CATALOG_INDEX → part_*.json，每条一门课（id = teachingmaterialId）
#   · 一门课的章节树：/zxx/ndrv2/national_lesson/trees/{课程id}.json（单元 → 阅读 / 习作… → 课）
#   · 一门课的全部课：/zxx/ndrs/national_lesson/teachingmaterials/{课程id}/resources/parts.json → part_*.json
#   · 一节课详情：/zxx/ndrv2/national_lesson/resources/details/{activityId}.json，ti_items 里是 m3u8
#     （r1/r2/r3-ndr-private 三个镜像 × 1920x1080 / 1280x720 / 852x480 / 640x360）
# 视频在 private 域名上：服务器带家长的 X-Nd-Auth 代取（孩子的设备上不放家长凭证），m3u8 里的分片 / 密钥地址改写成本站代理地址。
# 视频 / 分片 / 密钥只许平台域名（代理不做成开放代理）。
# ★ 2026-09-30 现场诊断：「取解密密钥 ❌ 不是平台的视频地址」—— 密钥地址不在原来的白名单里（http:// / 带端口 / 教育云域名），
#   密钥取不到，视频解不了密，播放器就一直转圈、存服务器也失败。放宽到国家平台这一家的全部域名：
#   cbern.com.cn（资源 CDN）、smartedu.cn（平台）、eduyun.cn（教育云，密钥服务常在这里）、zxx.edu.cn；允许 http 和端口。
MEDIA_HOST_RE = re.compile(r"^https?://[a-z0-9.-]+\.(cbern\.com\.cn|smartedu\.cn|eduyun\.cn|zxx\.edu\.cn)(:\d+)?/", re.I)
RES_PREF = ("852x480", "1280x720", "640x360", "1920x1080")      # 家里 Wi-Fi 看课 480P 够清楚，又省服务器流量


def _json_any(path, cred, hosts=None):
    last = None
    for h in hosts or HOSTS:
        try:
            return _json(h + path, cred)
        except Exception as e:                           # noqa: BLE001
            last = e
    raise SmartEduError(_why(last))


def _title(x):
    t = x.get("title") or (x.get("global_title") or {}).get("zh-CN") or x.get("rich_title") or ""
    return re.sub(r"<[^>]+>", "", str(t)).strip()


def sync_tree(mid, cred):
    last = SmartEduError("平台上没有这门课的章节树")
    for ver in ("ndrv2", "ndrs"):
        try:
            d = _json_any("/zxx/%s/national_lesson/trees/%s.json" % (ver, mid), cred)
            if isinstance(d, list):
                return d
        except SmartEduError as e:
            last = e
    raise last


def sync_lessons(mid, cred):
    """一门课的全部课（未排序）：[{id, title, chapters: [章节id…]}]。"""
    parts = _json_any("/zxx/ndrs/national_lesson/teachingmaterials/%s/resources/parts.json" % mid, cred)
    out = []
    for u in parts if isinstance(parts, list) else []:
        rows = _json(u if str(u).startswith("http") else HOSTS[0] + u, cred)
        for x in rows if isinstance(rows, list) else []:
            if not isinstance(x, dict) or not x.get("id"):
                continue
            ch = []
            for p in x.get("chapter_paths") or []:
                ch += [c for c in str(p).split("/") if c]
            ch += [c for c in x.get("chapter_ids") or [] if isinstance(c, str)]
            out.append(dict({"id": x["id"], "title": _title(x), "chapters": list(dict.fromkeys(ch))}, **_lesson_meta(x)))
    return out


def _lesson_meta(x):
    """★ 2026-09-30「做到跟国家平台一样更美观」：课的封面图、主讲老师、出版社、上线日期、播放量（平台字段不固定，尽量找，找不到就空）。"""
    meta = {"thumb": "", "teacher": "", "publisher": "", "date": "", "views": 0}

    def walk(v, key="", depth=0):
        if depth > 4:
            return
        if isinstance(v, dict):
            for k, vv in v.items():
                walk(vv, (key + "." if key else "") + str(k).lower(), depth + 1)   # 带上父级键：teacher_list.name 这种才认得出
        elif isinstance(v, list):
            for vv in v[:6]:
                walk(vv, key, depth + 1)
        elif isinstance(v, str):
            lv = v.lower()
            if not meta["thumb"] and re.search(r"\.(jpg|jpeg|png|webp)(\?|$)", lv) and lv.startswith("http") and \
                    any(w in key for w in ("thumb", "preview", "cover", "front", "image", "pic")):
                meta["thumb"] = v
            elif not meta["teacher"] and ("teacher" in key or "lecturer" in key or "speaker" in key) and key.endswith("name") and 1 < len(v) < 20 and "http" not in lv:
                meta["teacher"] = v
            elif not meta["publisher"] and ("provider" in key or "publisher" in key or "press" in key) and "出版" in v:
                meta["publisher"] = v
            elif not meta["date"] and key.split(".")[-1] in ("online_time", "create_time", "update_time", "publish_time") and re.match(r"\d{4}-\d{2}-\d{2}", v):
                meta["date"] = v[:10].replace("-", "/")
        elif isinstance(v, (int, float)) and not meta["views"] and any(w in key for w in ("view", "play_count", "hits", "browse")):
            meta["views"] = int(v)
    walk(x)
    return meta


def sync_structure(tree, lessons):
    """章节树 + 课 → 按单元排好的课表：[{title: 单元, lessons: [{id, title, path: 「阅读 · 6 秋天的雨」}]}]。
    课挂到它最深的那个章节下；按章节树的顺序排；挂不上的放到最后「其他」。"""
    order, info = [], {}

    def walk(nodes, top, trail):
        for n in nodes or []:
            if not isinstance(n, dict) or not n.get("id"):
                continue
            t = _title(n)
            order.append(n["id"])
            info[n["id"]] = (top if top is not None else t, trail + ([t] if top is not None else []))
            walk(n.get("child_nodes"), top if top is not None else t, trail + ([t] if top is not None else []))
    walk(tree, None, [])
    rank = {cid: i for i, cid in enumerate(order)}
    units, other = {}, []
    for ls in lessons or []:
        known = [c for c in ls.get("chapters") or [] if c in rank]
        if not known:
            other.append(dict(ls, path=""))
            continue
        c = max(known, key=lambda k: len(info[k][1]))
        top, trail = info[c]
        units.setdefault(top, []).append((rank[c], dict(id=ls["id"], title=ls["title"], path=" · ".join(trail),
                                                        **{k: ls.get(k) for k in ("thumb", "teacher", "publisher", "date", "views") if ls.get(k)})))
    tops = [info[c][0] for c in order if not info[c][1]]
    out = [{"title": t, "lessons": [x for _r, x in sorted(units[t], key=lambda z: z[0])]} for t in tops if t in units]
    if other:
        out.append({"title": "其他", "lessons": [dict(id=x["id"], title=x["title"], path="") for x in other]})
    return out


def sync_detail(aid, cred):
    last = SmartEduError("平台上没有这节课")
    for ver in ("ndrv2", "ndrs"):
        try:
            d = _json_any("/zxx/%s/national_lesson/resources/details/%s.json" % (ver, aid), cred)
            if isinstance(d, dict):
                return d
        except SmartEduError as e:
            last = e
    raise last


def parse_videos(detail):
    """一节课详情 → 视频（一个课时一段）：[{key, urls: [按镜像排的 m3u8]}]，每段挑 480P（没有就按 RES_PREF 往下）。"""
    urls = []

    def walk(d, depth=0):
        if depth > 10:
            return
        if isinstance(d, dict):
            for v in d.values():
                walk(v, depth + 1)
        elif isinstance(d, list):
            for v in d:
                walk(v, depth + 1)
        elif isinstance(d, str) and d.startswith("http") and ".m3u8" in d and d not in urls:
            urls.append(d)
    walk((detail or {}).get("ti_items") or detail)
    groups = {}
    for u in urls:
        m = re.search(r"/(?:video_courses|assets)/([0-9a-f-]{20,})", u)
        groups.setdefault(m.group(1) if m else u, []).append(u)
    out = []
    for key, us in groups.items():
        best = None
        for r in RES_PREF:
            hit = [u for u in us if "-%s-" % r in u]
            if hit:
                best = hit
                break
        best = sorted(best or us, key=lambda u: re.sub(r"^https://r(\d)", r"\1", u))
        out.append({"key": key, "urls": best})
    return out


def fetch_raw(url, cred, timeout=30):
    """代取一个视频地址（m3u8 / 分片 / 密钥）：只许平台域名；返回 (响应对象)。"""
    if not MEDIA_HOST_RE.match(url or ""):
        _u = urllib.parse.urlsplit(url or "")
        raise SmartEduError("不是平台的视频地址（%s://%s%s）" % (_u.scheme or "?", _u.netloc or "?", (_u.path or "")[:40]))
    return _open(url, cred, timeout=timeout)


def rewrite_m3u8(text, base, mk):
    """m3u8 里的地址（分片、子列表、#EXT-X-KEY / #EXT-X-MAP 的 URI）→ mk(绝对地址) 给出的本站代理地址。"""
    out = []
    for line in str(text).splitlines():
        s = line.strip()
        if s and not s.startswith("#"):
            out.append(mk(urllib.parse.urljoin(base, s)))
        elif 'URI="' in s:
            out.append(re.sub(r'URI="([^"]+)"', lambda m: 'URI="%s"' % mk(urllib.parse.urljoin(base, m.group(1))), line))
        else:
            out.append(line)
    return "\n".join(out) + "\n"



# ───────────── 平台凭证自动续期（2026-10-01 现场：「系统发现凭证过期了，自动获取」→ 用户回「做」）─────────────
# 不用账号密码去登录（平台登录有滑块验证码，自动化等于对抗人机验证，不做）；只做平台网页自己也在做的事：
# 用登录时一起发的「刷新令牌」换新令牌。平台没公开文档，这套登录体系（网龙 UC）常见的续期写法逐个试，
# 试成功的那个记下来下次先用；都不行就交给提醒，家长点一下书签。
REFRESH_URLS = [
    "https://uc-gateway.ykt.eduyun.cn/v1.1/tokens/{rt}/actions/refresh",
    "https://uc-gateway.ykt.eduyun.cn/v0.93/tokens/{rt}/actions/refresh",
    "https://ucapi.ykt.eduyun.cn/v0.93/tokens/{rt}/actions/refresh",
    "https://uc-gateway.ykt.eduyun.cn/v1.1/tokens/actions/refresh",
]


def refresh_credential(cred, prefer=""):
    """用 refresh_token 换新凭证。返回 (新凭证 或 None, 用成功的地址模板 / 失败原因)。"""
    rt = (cred or {}).get("refresh_token") or ""
    if not rt:
        return None, "没有刷新令牌（请在平台上重新点一次「📥 保存平台凭证」书签，新书签会一起带上）"
    urls = ([prefer] if prefer in REFRESH_URLS else []) + [u for u in REFRESH_URLS if u != prefer]
    last = ""
    for tpl in urls:
        url = tpl.format(rt=urllib.parse.quote(rt, safe=""))
        body = json.dumps({"refresh_token": rt} if "{rt}" not in tpl else {}).encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST",
                                     headers={"User-Agent": UA, "Content-Type": "application/json", "Accept": "application/json",
                                              "Origin": "https://basic.smartedu.cn", "Referer": "https://basic.smartedu.cn/"})
        try:
            with urllib.request.urlopen(req, timeout=12) as r:
                d = json.loads(r.read().decode("utf-8", "replace") or "{}")
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            continue
        except Exception as e:                                   # noqa: BLE001
            last = type(e).__name__
            continue
        tok = str(d.get("access_token") or "").strip()
        if tok:
            return {"access_token": tok, "mac_key": str(d.get("mac_key") or cred.get("mac_key") or ""),
                    "refresh_token": str(d.get("refresh_token") or rt), "expires_at": str(d.get("expires_at") or "")}, tpl
        last = "回应里没有新令牌"
    return None, "自动续期没成功（%s）" % last


def cred_expires(cred):
    """凭证到期时间（时间戳，秒）。书签带了 expires_at 就按它；没有就按保存时间 + 7 天估。认不出返回 None。"""
    import datetime as _dt
    ea = (cred or {}).get("expires_at") or ""
    m = re.match(r"(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})", ea)
    if m:
        try:
            return _dt.datetime.strptime(m.group(1) + " " + m.group(2), "%Y-%m-%d %H:%M:%S").timestamp()
        except ValueError:
            pass
    sv = (cred or {}).get("saved") or ""
    try:
        return _dt.datetime.strptime(sv, "%Y-%m-%d %H:%M").timestamp() + 7 * 86400
    except ValueError:
        return None
