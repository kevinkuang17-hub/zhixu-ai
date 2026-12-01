# -*- coding: utf-8 -*-
"""语文默写（2026-11-09 现场「打卡增加默写，就是系统根据课堂学习的内容读出来，孩子根据系统读出来的字或者组词写在屏幕上，
支持手写，拼音打字」「听写支持暂停，继续，提示，提示不能告知孩子具体答案」）。

  · 出题：课本写字表里学过的生字（+ 正在预习的那一课），一半默写单字（读「春，春天的春」，组词帮孩子分清同音字），
    一半默写词语（用这个字组的常用词，读两遍）；写错的按艾宾浩斯过几天再考（和英语听写同一套复习计划）。
  · 没录写字表的课本：按年级的常用生字兜底（lq_bank.SHENGZI）。幼儿园不出默写。
  · 提示：一级一级给，**永远不出现要写的字**：① 拼音 ② 挖空组词（换一个词，把这个字挖成 □）③ 哪一课学的 / 几个字。
"""
import random
import re

import lq_cizu
import lq_words as LQW

MODE_NAME = {'cn_char': '听写生字', 'cn_word': '听写词语'}
DICT_N = 10
HINT_MAX = 3
_HAN = re.compile(r'[一-鿿]')


def _w(ch):
    return (lq_cizu.DATA.get('w') or {}).get(ch) or []


def _py1(ch):
    return (lq_cizu.DATA.get('p') or {}).get(ch, '')


def words_of(ch, py=''):
    """这个字的常用组词 [(词, 拼音)]；给了读音就只要这个字在词里读这个音的（多音字不组错词）。"""
    out = []
    for w, wp in _w(ch):
        parts = wp.split()
        if len(parts) != len(w):
            continue
        if py and parts[w.index(ch)] != py:
            continue
        out.append((w, wp))
    return out


def py_of(w):
    """一个字 / 词的拼音（词按词典里整词的读音，多音字不读错；查不到按单字常用读音拼）。"""
    for ch in w[:1]:
        for ww, wp in _w(ch):
            if ww == w:
                return wp
    return ' '.join(_py1(c) for c in w if _py1(c))


def pool(units, fallback=None):
    """课本单元（按顺序）→ 默写词库 [(要写的, 拼音, 课名)]：每个生字出一个「字」、再出一个用它组的「词」。
    fallback：没有写字表时的 [(字, 拼音)]（按年级常用生字）。"""
    out, seen = [], set()

    def add(w, py, les):
        if w and w not in seen:
            seen.add(w)
            out.append((w, py, les))
    rows = []
    for u in units or []:
        for tok in (u.get('chars') or '').split():
            rows.append((tok[0], tok[1:].lstrip('*'), u.get('title') or ''))
    if not rows:
        rows = [(c, p, '') for c, p in (fallback or [])]
    for ch, py, les in rows:
        add(ch, py or _py1(ch), les)
        ws = words_of(ch, py) or words_of(ch)
        if ws:
            add(ws[0][0], ws[0][1], les)
    return out


def pick_today(items, state, today, n=DICT_N, rnd=None):
    """今天默写哪几个（复习到期的优先，再按课本顺序出新的）→ [{'w', 'cn'(拼音), 'mode', 'les'}]。"""
    les = {w: l for w, _p, l in items}
    got = LQW.pick_today([(w, p) for w, p, _l in items], state, today, n, rnd)
    out = []
    for it in got:
        w = it['w']
        out.append({'w': w, 'cn': it['cn'], 'mode': 'cn_char' if len(w) == 1 else 'cn_word', 'les': les.get(w, '')})
    return out


def say_text(it):
    """读给孩子听的话：单字带组词（「春，春天的春」），词语读两遍。"""
    w = it['w']
    if len(w) == 1:
        ws = words_of(w, it.get('cn') or '') or words_of(w)
        return ('%s，%s的%s' % (w, ws[0][0], w)) if ws else w
    return '%s，%s' % (w, w)


def norm(s):
    return ''.join(_HAN.findall(str(s or '')))


def check(it, ans):
    return norm(ans) == it['w']


def _mask(text, w):
    for ch in set(w):
        text = text.replace(ch, '□')
    return text


def hint(it, level):
    """第 level 级提示（1~3）。保证不出现要写的字（最后再统一挖一遍）。"""
    w, py = it['w'], it.get('cn') or ''
    level = max(1, min(HINT_MAX, int(level or 1)))
    if level == 1:
        txt = '读音：%s' % py if py else '再仔细听一遍读音'
    elif level == 2:
        others = []
        for ch in w:
            for ww, _p in words_of(ch):
                if ww != w and not any(c in ww for c in w if c != ch):
                    others.append(ww)
                    break
        txt = ('想一想这些词：' + '、'.join(_mask(x, w) for x in others[:2])) if others else '想想它能组什么词'
    else:
        parts = ['一共 %d 个字' % len(w)]
        if it.get('les'):
            parts.append('在《%s》这一课学过' % re.sub(r'^\d+\s*', '', it['les']))
        txt = '，'.join(parts)
    return _mask(txt, w)


def en_hint(it, d, level):
    """英语听写的提示（不出现要写的单词 / 中文意思）。it: {'w','cn','mode'}；d: 单词详情（ipa / pos / ex / ex_cn / pic）。"""
    w, cn, mode = it['w'], it.get('cn') or '', it['mode']
    level = max(1, min(HINT_MAX, int(level or 1)))
    d = d or {}

    def mask_en(s):
        return re.sub(r'(?i)\b' + re.escape(w) + r'\w*', '____', s or '')

    def mask_cn(s):
        for m in LQW.cn_meanings(cn) or []:
            if m:
                s = s.replace(m, '□' * len(m))
        return s
    if mode == 'e2c':                                         # 看英文写中文：答案是中文意思
        if level == 1:
            txt = ('它是 %s ' % d.get('pic') if d.get('pic') else '') + ('（词性 %s）' % d['pos'] if d.get('pos') else '读一读例句猜猜意思')
        elif level == 2:
            txt = '例句：%s' % (d.get('ex') or '想想在哪一课见过它')
        else:
            core = (LQW.cn_meanings(cn) or [cn])[0]
            txt = '中文意思有 %d 个字' % len(core) + ('，例句的意思：%s' % mask_cn(d['ex_cn']) if d.get('ex_cn') else '')
        return mask_cn(txt)
    if level == 1:
        txt = (('意思是：%s' % cn) if cn else '再仔细听一遍读音') if mode == 'listen' else (('它是 %s ' % d['pic']) if d.get('pic') else '') + ('（词性 %s）' % d.get('pos') if d.get('pos') else '再想想读音')
    elif level == 2:
        txt = ('例句：%s' % mask_en(d['ex'])) if d.get('ex') else '读音：%s' % (d.get('ipa') or '再听一遍')
    else:
        txt = '一共 %d 个字母，第一个字母是 %s' % (sum(1 for c in w if c.isalpha()), w[0])
    return mask_en(txt) if mode != 'listen' or level != 1 else txt
