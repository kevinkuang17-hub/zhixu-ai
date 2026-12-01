# -*- coding: utf-8 -*-
"""生成 lq_cizu.py：常用字 → 常用组词（带拼音），给语文默写读「春，春天的春」、出「词语默写」用。
离线跑一次（开发机：pip install pypinyin jieba），产物是纯数据 .py，服务器不需要这两个库。
  · 字：GB2312 一级常用字 3755 个 + 课本写字表 + 各年级生字；
  · 词：jieba 词频最高的两字词（两个字都得是常用字），每个字最多 4 个；去掉不适合小学生的词；
  · 拼音：pypinyin 按词注音（多音字在词里读音是对的）。"""
import json
import os
import sys

import jieba
from pypinyin import pinyin, Style

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import lq_bank      # noqa: E402
import lq_textbooks  # noqa: E402

common = set()
for hi in range(0xB0, 0xD8):
    for lo in range(0xA1, 0xFF):
        try:
            common.add(bytes([hi, lo]).decode('gb2312'))
        except UnicodeDecodeError:
            pass
want = set(common)
for b in lq_textbooks.all_books().values():
    for u in b['units']:
        for tok in (u.get('chars') or '').split():
            want.add(tok[0])
for g, lst in lq_bank.SHENGZI.items():
    for ch, _p in lst:
        want.add(ch)
BAD = set('死杀尸奸淫赌嫖娼妓枪毒屁屎尿骂贱婊屌乳裸性艾癌葬棺坟鬼魔妖腥罪囚狱刑凶暴骚欲贼匪')
freq = jieba.get_dict_file()
words = []
for line in jieba.get_dict_file():
    p = line.decode('utf-8').split()
    if len(p) >= 2 and len(p[0]) == 2 and all(c in common for c in p[0]) and not any(c in BAD for c in p[0]):
        words.append((int(p[1]), p[0]))
words.sort(reverse=True)
out = {}
for f, w in words:
    if f < 30:
        break
    for c in set(w):
        if c in want and len(out.setdefault(c, [])) < 4:
            py = ' '.join(x[0] for x in pinyin(w, style=Style.TONE))
            out[c].append([w, py])
single = {c: pinyin(c, style=Style.TONE)[0][0] for c in want}
body = json.dumps({'w': out, 'p': single}, ensure_ascii=False, separators=(',', ':'))
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lq_cizu.py'), 'w', encoding='utf-8') as fo:
    fo.write('# -*- coding: utf-8 -*-\n"""常用字组词 + 读音（tools/gen_cizu.py 生成，别手改）。w: 字 → [[词, 拼音]]；p: 字 → 常用读音。"""\n')
    fo.write('import json\n\nDATA = json.loads(%r)\n' % body)
print(len(out), 'chars with words;', sum(len(v) for v in out.values()), 'words;', len(single), 'chars')
