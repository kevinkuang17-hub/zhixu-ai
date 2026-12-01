# -*- coding: utf-8 -*-
"""家庭答题 · 每日 AI 老师课（2026-10-25 现场：「AI 老师视频的课程也可以；需要自动生成，每天课程不一样，根据系统的书本出作业，就跟每天出题一样的」）。

和每天出题同一个口径：按孩子课本的进度（日期估页码）找到正在学的单元，把这个单元的内容切成几份，
**每天讲一份**（单词 / 句子 / 生字 / 古诗 / 知识点轮着来，最后带几个上一单元的复习），所以每天的课都不一样。

视频做法（便宜、快、每天都能出）：讲解词逐页用通义语音合成读出来 + 程序画的课件页（大字、拼音 / 中文意思、老师头像），
ffmpeg 合成 H.264 MP4。一节课 1~3 分钟，只花语音合成的钱（几分钱）；不走数字人（EMO 一节二十来块，每天出不起）。

本文件只放纯逻辑（选内容、写讲解词、画课件、合成视频），调 AI / 语音 / 存文件由 app.py 传进来的函数做 —— 回归里可整个替换。
"""
import hashlib
import json
import os
import re
import subprocess
import tempfile

VERSION = 1                      # 讲解稿 / 课件版式改了就加一，旧视频自动重做
W, H = 1280, 720
FONTS = ['/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', '/usr/share/fonts/wqy-zenhei/wqy-zenhei.ttc',
         '/usr/share/fonts/truetype/arphic/uming.ttc', '/System/Library/Fonts/PingFang.ttc', 'C:/Windows/Fonts/msyh.ttc']


# ───────────── 选今天讲什么 ─────────────
def _words(unit):
    out = []
    w = unit.get('words')
    if isinstance(w, str):
        for x in w.split(';'):
            if '=' in x:
                en, zh = x.split('@')[0].split('=', 1)
                en, zh = en.strip(), re.sub(r'[（(][^）)]*[）)]', '', zh.split('；')[0]).strip()
                if en:
                    out.append((en, zh))
    return out


def _sents(unit):
    out = []
    for s in unit.get('sents') or []:
        if isinstance(s, (list, tuple)) and len(s) >= 2 and s[0]:
            out.append((str(s[0]), str(s[1])))
    for r in unit.get('read') or []:
        if isinstance(r, dict) and r.get('s') and not str(r['s']).startswith('《') and (r['s'], r.get('zh', '')) not in out:
            out.append((str(r['s']), str(r.get('zh') or '')))
    return out


def _chars(unit):
    """生字串「春chūn 风fēng …」或「春 风 …」→ [(字, 拼音)]。"""
    c = unit.get('chars')
    out = []
    if isinstance(c, str):
        for tok in c.split():
            m = re.match(r'^([\u4e00-\u9fff]+)(.*)$', tok)
            if m:
                out.append((m.group(1), m.group(2).strip('()（）')))
    return out


def _chunks(seq, n):
    return [seq[i:i + n] for i in range(0, len(seq), n)] if seq else []


def key_of(book_key, unit_title, part, variant=''):
    """同一本书、同一单元、同一份 → 同一节课（做一次反复用）；variant 不空时每天单独一节（数学等 AI 每天换例题）。"""
    return hashlib.sha1(('%s|%s|%s|%s|v%d' % (book_key, unit_title, part, variant, VERSION)).encode('utf-8')).hexdigest()[:16]


def pick(book_key, book, unit, prev_unit, day_no):
    """今天讲这个单元的第几份、讲什么。day_no = 日期序号（date.toordinal()），每天加一 → 份数轮着换。
    返回 {part, parts, kind, words, sents, chars, poems, facts, topics, review, sub_unit}；sub_unit 给小测用（只含今天讲的内容）。"""
    subj = book.get('subject', '')
    if subj == '英语':
        wc, sc = _chunks(_words(unit), 5), _chunks(_sents(unit), 3)
        n = max(len(wc), len(sc), 1)
        p = day_no % n
        ws = wc[p % len(wc)] if wc else []
        ss = sc[p % len(sc)] if sc else []
        rv = [w for w, _z in _words(prev_unit or {})]
        rv = rv[(day_no * 3) % len(rv):][:3] if rv else []
        sub = dict(unit, words=';'.join('%s=%s' % (a, b) for a, b in ws), sents=[list(x) for x in ss], read=[])
        return {'part': p + 1, 'parts': n, 'kind': 'en', 'words': ws, 'sents': ss, 'review': rv, 'sub_unit': sub}
    if subj == '语文':
        cc = _chunks(_chars(unit), 6)
        poems = list(unit.get('poems') or [])
        facts = [f for f in unit.get('facts') or [] if isinstance(f, (list, tuple)) and len(f) >= 2]
        reads = [r for r in unit.get('reads') or [] if isinstance(r, (list, tuple)) and len(r) >= 3]
        sents = _chunks(_sents(unit), 3)
        n = max(len(cc), len(poems), len(sents), 1)
        p = day_no % n
        out = {'part': p + 1, 'parts': n, 'kind': 'cn', 'chars': cc[p % len(cc)] if cc else [],
               'poems': [poems[p % len(poems)]] if poems else [], 'sents': sents[p % len(sents)] if sents else [],
               'reads': reads[(p * 2) % len(reads):][:2] if reads else [], 'facts': facts[(p * 2) % len(facts):][:2] if facts else []}
        sub = dict(unit, read=[{'s': s, 'zh': z} for s, z in out['sents']] or unit.get('read') or [],
                   items=[it for it in unit.get('items') or []])
        out['sub_unit'] = sub
        return out
    topics = [t for t in unit.get('topics') or [] if t != 'review']
    kp = [x for x in re.split(r'[;；,，\s]+', re.sub(r'[=@][^;；]*', '', str(unit.get('chars') or unit.get('words') or ''))) if x]
    focus = topics or kp or [unit.get('title', '')]
    n = max(len(focus), 1)
    p = day_no % n
    # 数学 / 科学等：重点就那几个，按份轮换会天天一样 —— 每天单独一节（AI 每天换例题和小测），variant = 日期序号
    return {'part': p + 1, 'parts': n, 'kind': 'other', 'focus': focus[p % len(focus)], 'all': focus[:12], 'sub_unit': dict(unit),
            'variant': str(day_no)}


# ───────────── 写讲解词（一页一段）─────────────
def slides_for(book, unit, pk, topic_name=None, ai=None):
    """返回 [{'h': 小标题, 'big': 大字, 'sub': 小字, 'say': 讲解词}]，以及 AI 出的选择题（其它科目）。
    ai(prompt) → 文本（可为 None：没配 AI 就用兜底稿）。"""
    subj, title = book.get('subject', ''), unit.get('title', '')
    S = []
    tag = '第 %d / %d 课' % (pk['part'], pk['parts']) if pk['parts'] > 1 else ''
    if pk['kind'] == 'en':
        S.append({'h': '今日英语课' + (' · ' + tag if tag else ''), 'big': title, 'sub': '跟着老师一起读',
                  'say': 'Hello, boys and girls! 今天我们学习 %s%s。' % (title, ('，' + tag.replace(' ', '')) if tag else '')})
        for en, zh in pk['words']:
            S.append({'h': '学单词', 'big': en, 'sub': zh, 'say': '%s。%s，%s。跟我读：%s，%s。' % (en, en, zh, en, en)})
        for en, zh in pk['sents']:
            S.append({'h': '学句子', 'big': en, 'sub': zh, 'say': '%s 意思是：%s。再读一遍：%s' % (en, zh, en)})
        if pk['review']:
            S.append({'h': '复习上一单元', 'big': ' / '.join(pk['review']), 'sub': '还记得吗？',
                      'say': '我们来复习一下上一单元的单词：%s。' % '，'.join(pk['review'])})
        S.append({'h': '今天学完啦', 'big': 'Great job!', 'sub': '看完做个小测，拿积分！', 'say': 'Great job! 今天的课就到这里，看完做个小测吧，加油！'})
        return S, []
    if pk['kind'] == 'cn':
        S.append({'h': '今日语文课' + (' · ' + tag if tag else ''), 'big': title, 'sub': '认真听，跟着读',
                  'say': '同学们好！今天我们学习《%s》%s。' % (title, ('，' + tag.replace(' ', '')) if tag else '')})
        for ch, py in pk['chars']:
            S.append({'h': '学生字', 'big': ch, 'sub': py, 'say': '这个字读%s，%s。跟老师读三遍：%s，%s，%s。' % (py or ch, ch, ch, ch, ch)})
        for r in pk.get('reads') or []:
            S.append({'h': '多音字', 'big': str(r[0]), 'sub': '%s 读 %s' % (r[1], r[2]), 'say': '%s 这个字是多音字，在「%s」里读 %s。' % (r[0], r[1], r[2])})
        for p_ in pk.get('poems') or []:
            body = str(p_[2]) if len(p_) > 2 else ''
            lines = [x for x in re.split(r'[|，。？！；\n]', body) if x.strip()]
            S.append({'h': '读古诗', 'big': '《%s》' % p_[0], 'sub': str(p_[1]) if len(p_) > 1 else '',
                      'say': '我们来读古诗《%s》，作者%s。%s。' % (p_[0], p_[1] if len(p_) > 1 else '', '，'.join(lines[:8]))})
            for ln in lines[:8]:
                S.append({'h': '《%s》' % p_[0], 'big': ln, 'sub': '', 'say': ln + '。'})
        for s, z in pk.get('sents') or []:
            S.append({'h': '读句子', 'big': s, 'sub': z, 'say': s})
        for f in pk.get('facts') or []:
            S.append({'h': '课文小知识', 'big': str(f[1]), 'sub': str(f[0]), 'say': '%s 答案是：%s。' % (f[0], f[1])})
        S.append({'h': '今天学完啦', 'big': '真棒！', 'sub': '看完做个小测，拿积分！', 'say': '今天的课就到这里。看完做个小测吧，加油！'})
        return S, []
    # 其它科目（数学 / 科学 / 道法……）：AI 按今天的重点写 4~6 页课件 + 3 道选择题；没 AI 用兜底稿
    focus = topic_name(pk['focus']) if topic_name else pk['focus']
    items = []
    if ai:
        prompt = ('你是小学%s老师，给小学生上一节 2 分钟的视频课。课题：《%s》，今天只讲这个重点：%s。\n'
                  '只输出 JSON：{"slides":[{"h":"小标题","big":"屏幕上的大字（例题 / 公式 / 关键词，≤20 字）","say":"老师这一页说的话（40~90 字，口语）"}...4~6 页],'
                  '"quiz":[{"t":"题目","o":["选项1","选项2","选项3","选项4"],"a":"正确选项原文","e":"一句话解析"}...3 道]}\n'
                  '数学题必须算对；例题和小测的数字每次都换新的（今天是第 %s 天）；不要多余文字。') % (subj, title, focus, pk.get('variant', ''))
        try:
            txt = ai(prompt) or ''
            m = re.search(r'\{.*\}', txt, re.S)
            d = json.loads(m.group(0)) if m else {}
        except (ValueError, TypeError):
            d = {}
        for s in d.get('slides') or []:
            if isinstance(s, dict) and s.get('say'):
                S.append({'h': str(s.get('h') or focus)[:20], 'big': str(s.get('big') or '')[:30], 'sub': '', 'say': str(s['say'])[:200]})
        for q in d.get('quiz') or []:
            if isinstance(q, dict) and isinstance(q.get('o'), list) and len(q['o']) >= 2 and q.get('a') in q['o']:
                items.append({'t': str(q.get('t') or '')[:200], 'o': [str(x)[:60] for x in q['o'][:4]], 'a': str(q['a'])[:60], 'e': str(q.get('e') or '')[:120]})
    if not S:
        S = [{'h': '今日%s课' % subj, 'big': title, 'sub': focus, 'say': '同学们好！今天我们学习%s《%s》，重点是：%s。' % (subj, title, focus)},
             {'h': '今天的重点', 'big': focus, 'sub': '', 'say': '我们把课本翻到这一课，跟着老师把「%s」认真学一遍，有不懂的地方多看几遍。' % focus}]
    S.insert(0, {'h': '今日%s课' % subj + (' · ' + tag if tag else ''), 'big': title, 'sub': focus, 'say': '同学们好！今天我们学习%s《%s》。' % (subj, title)}) \
        if not S[0]['h'].startswith('今日') else None
    S.append({'h': '今天学完啦', 'big': '真棒！', 'sub': '看完做个小测，拿积分！', 'say': '今天的课就到这里，看完做个小测吧，加油！'})
    return S, items


# ───────────── 画课件 + 合成视频 ─────────────
def _font(size):
    from PIL import ImageFont
    for p in FONTS:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except OSError:
                continue
    return ImageFont.load_default()


def _fit(draw, text, max_w, start, min_size=28):
    s = start
    while s > min_size:
        f = _font(s)
        if draw.textlength(text, font=f) <= max_w:
            return f
        s -= 6
    return _font(min_size)


def _wrap(draw, text, font, max_w):
    lines, cur = [], ''
    for ch in text:
        if draw.textlength(cur + ch, font=font) > max_w and cur:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines[:4]


THEMES = [((255, 244, 230), (255, 214, 165), (232, 120, 40)), ((232, 245, 255), (176, 216, 255), (40, 110, 200)),
          ((236, 250, 238), (180, 232, 190), (40, 150, 80)), ((248, 238, 255), (214, 190, 255), (130, 80, 200))]


def render(slide, idx, total, path, subject='', avatar=None, theme=0):
    from PIL import Image, ImageDraw
    bg, band, ink = THEMES[theme % len(THEMES)]
    im = Image.new('RGB', (W, H), bg)
    d = ImageDraw.Draw(im)
    for y in range(H):                                   # 轻微渐变
        k = y / float(H)
        d.line([(0, y), (W, y)], fill=tuple(int(bg[i] * (1 - k * 0.15) + band[i] * k * 0.15) for i in range(3)))
    d.rounded_rectangle([40, 30, W - 40, 110], radius=24, fill=band)
    d.text((70, 48), 'AI 老师 · %s' % (slide.get('h') or ''), font=_font(36), fill=ink)
    d.text((W - 190, 56), '%d / %d' % (idx + 1, total), font=_font(28), fill=ink)
    big = str(slide.get('big') or '')
    if big:
        f = _fit(d, big, W - 260, 150 if len(big) <= 4 else 110)
        lines = _wrap(d, big, f, W - 260) if d.textlength(big, font=f) > W - 260 else [big]
        lh = f.size + 18
        y0 = 330 - lh * len(lines) // 2
        for i, ln in enumerate(lines):
            d.text(((W - d.textlength(ln, font=f)) / 2, y0 + i * lh), ln, font=f, fill=(40, 40, 50))
    sub = str(slide.get('sub') or '')
    if sub:
        f2 = _fit(d, sub, W - 300, 52, 26)
        for i, ln in enumerate(_wrap(d, sub, f2, W - 300)[:2]):
            d.text(((W - d.textlength(ln, font=f2)) / 2, 520 + i * (f2.size + 10)), ln, font=f2, fill=ink)
    if avatar and os.path.exists(avatar):
        try:
            av = Image.open(avatar).convert('RGB').resize((150, 150))
            mask = Image.new('L', (150, 150), 0)
            ImageDraw.Draw(mask).ellipse([0, 0, 150, 150], fill=255)
            im.paste(av, (W - 190, H - 190), mask)
        except Exception:                                # noqa: BLE001  头像坏了不影响出课
            pass
    im.save(path, 'PNG')


def _ff():
    import shutil
    return shutil.which('ffmpeg') or 'ffmpeg'


def build_video(slides, tts, out_path, subject='', avatar=None, theme=0, workdir=None):
    """slides → MP4。tts(text) → 音频字节（wav / mp3 都行）。返回总秒数。"""
    wd = workdir or tempfile.mkdtemp(prefix='lqd_')
    os.makedirs(wd, exist_ok=True)
    segs = []
    for i, s in enumerate(slides):
        img = os.path.join(wd, 's%02d.png' % i)
        render(s, i, len(slides), img, subject, avatar, theme)
        au = os.path.join(wd, 'a%02d.audio' % i)
        with open(au, 'wb') as f:
            f.write(tts(s['say']))
        seg = os.path.join(wd, 'v%02d.mp4' % i)
        r = subprocess.run([_ff(), '-y', '-v', 'error', '-loop', '1', '-framerate', '5', '-i', img, '-i', au,
                            '-af', 'apad=pad_dur=0.7', '-c:v', 'libx264', '-tune', 'stillimage', '-pix_fmt', 'yuv420p', '-r', '5',
                            '-c:a', 'aac', '-b:a', '96k', '-ar', '44100', '-ac', '1', '-shortest', seg], capture_output=True, timeout=300)
        if r.returncode != 0 or not os.path.exists(seg):
            raise RuntimeError('合成第 %d 页失败：%s' % (i + 1, (r.stderr or b'').decode('utf-8', 'replace')[-200:]))
        segs.append(seg)
    lst = os.path.join(wd, 'list.txt')
    with open(lst, 'w', encoding='utf-8') as f:
        f.write(''.join("file '%s'\n" % p.replace("'", "'\\''") for p in segs))
    part = out_path + '.part.mp4'
    r = subprocess.run([_ff(), '-y', '-v', 'error', '-f', 'concat', '-safe', '0', '-i', lst, '-c', 'copy', '-movflags', '+faststart', part],
                       capture_output=True, timeout=600)
    if r.returncode != 0 or not os.path.exists(part):
        raise RuntimeError('拼接视频失败：%s' % (r.stderr or b'').decode('utf-8', 'replace')[-200:])
    os.replace(part, out_path)
    return duration(out_path)


def duration(path):
    import shutil
    fp = shutil.which('ffprobe') or 'ffprobe'
    try:
        r = subprocess.run([fp, '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', path],
                           capture_output=True, text=True, timeout=30)
        return float((r.stdout or '0').strip() or 0)
    except (OSError, ValueError, subprocess.SubprocessError):
        return 0.0
