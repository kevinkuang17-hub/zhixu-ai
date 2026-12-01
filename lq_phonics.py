# -*- coding: utf-8 -*-
# ★ 本文件由 LockQuiz 电脑端 phonics.py 原样同步（只改了 import 名）—— 网页版答题（iPad/手机）服务端出题用。
#   题库/出题/判题/解题过程的口径以电脑端为准：改动请在电脑端改，再用 tools/lq_sync_engine.py 同步过来，不要只改这一份。
"""英语自然拼读课（2026-09-25）：三年级起步，按人教 PEP 学过的词举例。

★ 课的键（LESSON_ORDER）必须与网页后台 lockquiz_rules.PHONICS_LESSONS 一致 —— 网页上传视频时按键「挂到某一课」。

发音分两层：
  · 单个音（c 读 /k/）：Windows 语音只会读字母名（see），必须用家长/老师录的音 —— SOUNDS 里每个音一个 id，
    在「家长设置 → 拼读录音」里录；没录的就只显示音标、不出声；
  · 整个单词：用 Windows 英语语音读，读得准。
"""
import random

# (音 id, 写法, 音标, 举例词) —— 家长录音的清单
SOUNDS = [
    ("a", "a", "/æ/", "cat"), ("b", "b", "/b/", "bag"), ("c", "c", "/k/", "cup"), ("d", "d", "/d/", "dog"),
    ("e", "e", "/e/", "bed"), ("f", "f", "/f/", "fan"), ("g", "g", "/g/", "go"), ("h", "h", "/h/", "hat"),
    ("i", "i", "/ɪ/", "pig"), ("j", "j", "/dʒ/", "jam"), ("k", "k", "/k/", "kid"), ("l", "l", "/l/", "leg"),
    ("m", "m", "/m/", "map"), ("n", "n", "/n/", "nose"), ("o", "o", "/ɒ/", "dog"), ("p", "p", "/p/", "pen"),
    ("q", "qu", "/kw/", "quiet"), ("r", "r", "/r/", "red"), ("s", "s", "/s/", "sun"), ("t", "t", "/t/", "ten"),
    ("u", "u", "/ʌ/", "cup"), ("v", "v", "/v/", "van"), ("w", "w", "/w/", "wet"), ("x", "x", "/ks/", "box"),
    ("y", "y", "/j/", "yes"), ("z", "z", "/z/", "zoo"),
    ("sh", "sh", "/ʃ/", "ship"), ("ch", "ch", "/tʃ/", "chick"), ("th", "th", "/θ/", "three"), ("ck", "ck", "/k/", "duck"),
    ("a_e", "a_e", "/eɪ/", "cake"), ("i_e", "i_e", "/aɪ/", "bike"), ("o_e", "o_e", "/əʊ/", "home"), ("u_e", "u_e", "/juː/", "cute"),
    ("ee", "ee", "/iː/", "tree"), ("ea", "ea", "/iː/", "tea"), ("oo", "oo", "/uː/", "zoo"), ("ai", "ai", "/eɪ/", "rain"),
]
SOUND_BY_ID = {s[0]: s for s in SOUNDS}


def part_sound(part):
    """单词里的一块 → 音 id（没有就 None）。magic-e 的块写成 'a_e' 这种。"""
    p = part.lower()
    if p in SOUND_BY_ID:
        return p
    if p == "qu":
        return "q"
    return None


# 每课：标题、讲解（中文，给孩子看的）、这课的音、例词 (单词, 拆块, 中文)
LESSONS = {
    "letters_1": ("字母发音 ①：a b c d e f g",
                  "字母有两个「名字」：一个是字母名（A 读 ei），一个是它在单词里发的音（a 在 cat 里读 /æ/）。拼读用的是发音！",
                  ["a", "b", "c", "d", "e", "f", "g"],
                  [("bag", ["b", "a", "g"], "包"), ("cat", ["c", "a", "t"], "猫"), ("dog", ["d", "o", "g"], "狗"),
                   ("fan", ["f", "a", "n"], "风扇"), ("egg", ["e", "g", "g"], "蛋")]),
    "letters_2": ("字母发音 ②：h i j k l m n",
                  "先把每个字母的音读准，再把音连起来，就能读出没见过的单词。",
                  ["h", "i", "j", "k", "l", "m", "n"],
                  [("hat", ["h", "a", "t"], "帽子"), ("jam", ["j", "a", "m"], "果酱"), ("kid", ["k", "i", "d"], "小孩"),
                   ("leg", ["l", "e", "g"], "腿"), ("map", ["m", "a", "p"], "地图")]),
    "letters_3": ("字母发音 ③：o p q r s t u",
                  "q 总是和 u 一起出现，qu 读 /kw/。",
                  ["o", "p", "q", "r", "s", "t", "u"],
                  [("pen", ["p", "e", "n"], "钢笔"), ("red", ["r", "e", "d"], "红色"), ("sun", ["s", "u", "n"], "太阳"),
                   ("ten", ["t", "e", "n"], "十"), ("pot", ["p", "o", "t"], "锅")]),
    "letters_4": ("字母发音 ④：v w x y z",
                  "x 在词尾读 /ks/，像 box；y 在词首读 /j/，像 yes。",
                  ["v", "w", "x", "y", "z"],
                  [("van", ["v", "a", "n"], "面包车"), ("wet", ["w", "e", "t"], "湿的"), ("box", ["b", "o", "x"], "盒子"),
                   ("yes", ["y", "e", "s"], "是的"), ("zip", ["z", "i", "p"], "拉链")]),
    "short_a": ("短元音 a：cat bag map", "a 夹在两个辅音中间，读短短的 /æ/，嘴巴张大。",
                ["a"], [("cat", ["c", "a", "t"], "猫"), ("bag", ["b", "a", "g"], "包"), ("map", ["m", "a", "p"], "地图"),
                        ("hat", ["h", "a", "t"], "帽子"), ("dad", ["d", "a", "d"], "爸爸")]),
    "short_e": ("短元音 e：bed pen red", "e 夹在中间读 /e/，嘴巴半张。",
                ["e"], [("bed", ["b", "e", "d"], "床"), ("pen", ["p", "e", "n"], "钢笔"), ("red", ["r", "e", "d"], "红色"),
                        ("leg", ["l", "e", "g"], "腿"), ("ten", ["t", "e", "n"], "十")]),
    "short_i": ("短元音 i：pig six big", "i 夹在中间读短短的 /ɪ/，不是字母名 ai。",
                ["i"], [("pig", ["p", "i", "g"], "猪"), ("six", ["s", "i", "x"], "六"), ("big", ["b", "i", "g"], "大的"),
                        ("sit", ["s", "i", "t"], "坐"), ("fish", ["f", "i", "sh"], "鱼")]),
    "short_o": ("短元音 o：dog box hot", "o 夹在中间读 /ɒ/，嘴巴圆圆的。",
                ["o"], [("dog", ["d", "o", "g"], "狗"), ("box", ["b", "o", "x"], "盒子"), ("hot", ["h", "o", "t"], "热的"),
                        ("pot", ["p", "o", "t"], "锅"), ("mom", ["m", "o", "m"], "妈妈")]),
    "short_u": ("短元音 u：cup bus sun", "u 夹在中间读 /ʌ/，像轻轻地「啊」。",
                ["u"], [("cup", ["c", "u", "p"], "杯子"), ("bus", ["b", "u", "s"], "公共汽车"), ("sun", ["s", "u", "n"], "太阳"),
                        ("run", ["r", "u", "n"], "跑"), ("duck", ["d", "u", "ck"], "鸭子")]),
    "digraphs": ("字母组合 sh ch th ck", "两个字母站在一起只发一个音：sh /ʃ/、ch /tʃ/、th /θ/、ck /k/。",
                 ["sh", "ch", "th", "ck"], [("ship", ["sh", "i", "p"], "船"), ("fish", ["f", "i", "sh"], "鱼"),
                                            ("chick", ["ch", "i", "ck"], "小鸡"), ("three", ["th", "r", "ee"], "三"),
                                            ("duck", ["d", "u", "ck"], "鸭子")]),
    "magic_e": ("不发音的 e：cake bike home cute",
                "词尾的 e 自己不出声，但它有魔法：让前面的元音读字母名。cap → cape，kit → kite。",
                ["a_e", "i_e", "o_e", "u_e"], [("cake", ["c", "a_e", "k"], "蛋糕"), ("bike", ["b", "i_e", "k"], "自行车"),
                                               ("home", ["h", "o_e", "m"], "家"), ("cute", ["c", "u_e", "t"], "可爱的"),
                                               ("name", ["n", "a_e", "m"], "名字")]),
    "vowel_teams": ("元音组合 ee ea oo ai", "两个元音走在一起，常常第一个读字母名：ee/ea 读 /iː/，ai 读 /eɪ/；oo 读 /uː/。",
                    ["ee", "ea", "oo", "ai"], [("tree", ["t", "r", "ee"], "树"), ("tea", ["t", "ea"], "茶"),
                                               ("zoo", ["z", "oo"], "动物园"), ("rain", ["r", "ai", "n"], "雨"),
                                               ("green", ["g", "r", "ee", "n"], "绿色")]),
}
LESSON_ORDER = ["letters_1", "letters_2", "letters_3", "letters_4", "short_a", "short_e", "short_i", "short_o",
                "short_u", "digraphs", "magic_e", "vowel_teams"]
GRADE3 = LESSON_ORDER[:9]          # 三年级：字母音 + 短元音
GRADE4 = LESSON_ORDER              # 四年级起：加组合、magic e、元音组合


def show_word(parts):
    """拆块的显示：magic e 的块 'a_e' 显示成 a…e。"""
    return [p.replace("_e", "…e") for p in parts]


def lesson_for_word(word):
    """一个单词该看哪一课（答错时「看讲解」用）。"""
    w = (word or "").lower().strip()
    for key in ("digraphs", "vowel_teams", "magic_e"):
        for ex in LESSONS[key][3]:
            if ex[0] == w:
                return key
    if any(t in w for t in ("sh", "ch", "th", "ck")):
        return "digraphs"
    if any(t in w for t in ("ee", "ea", "oo", "ai")):
        return "vowel_teams"
    if len(w) == 4 and w.endswith("e") and w[1] in "aiou" and w[0] not in "aeiou":
        return "magic_e"
    if len(w) == 3 and w[1] in "aeiou" and w[0] not in "aeiou" and w[2] not in "aeiou":
        return "short_" + w[1]
    if w:
        c = w[0]
        for key, letters in (("letters_1", "abcdefg"), ("letters_2", "hijklmn"), ("letters_3", "opqrstu"),
                             ("letters_4", "vwxyz")):
            if c in letters:
                return key
    return "letters_1"


def practice(grade_idx, progress=1.0):
    """拼读练习题（三年级 gi=5、四年级 gi=6 用）。返回 dict，由 questions.py 包成 Q。
    只出学到的课：三年级按进度取前几课（至少 2 课）；四年级 = 三年级全部 + 新课按进度取。"""
    import math as _m
    if grade_idx <= 5:
        keys = GRADE3[:max(2, _m.ceil(len(GRADE3) * progress))]
    else:
        extra = GRADE4[len(GRADE3):]
        keys = GRADE3 + extra[:max(1, _m.ceil(len(extra) * progress))]
    key = random.choice(keys)
    word, parts, cn = random.choice(LESSONS[key][3])
    pool = [ex[0] for k in keys for ex in LESSONS[k][3] if ex[0] != word]
    kind = random.choice(["listen", "blend", "missing"])
    if kind == "listen":
        # 优先挑只差一个音的词当干扰项（cat / cap / cut），练耳朵
        near = [w for w in pool if len(w) == len(word) and sum(a != b for a, b in zip(w, word)) == 1]
        wrongs = (near + [w for w in pool if w not in near])[:3]
        return {"kind": "choice", "text": "听一听，选出你听到的单词（点「朗读题目」再听一遍）",
                "answer": word, "wrongs": wrongs, "speak": word, "lesson": key, "explain": "%s：%s" % (word, cn)}
    if kind == "blend":
        return {"kind": "choice", "text": "拼一拼：%s 连起来是哪个词？" % "  -  ".join(show_word(parts)),
                "answer": word, "wrongs": random.sample(pool, 3), "speak": "", "lesson": key,
                "explain": "%s 读 %s，意思是「%s」" % (" + ".join(show_word(parts)), word, cn)}
    i = random.randrange(len(word))
    masked = " ".join("_" if j == i else ch for j, ch in enumerate(word))
    return {"kind": "fill", "text": "听读音补字母（%s）：\n\n%s" % (cn, masked), "answer": word[i], "speak": word,
            "lesson": key, "explain": "完整单词是 %s" % word, "hint": "只填缺少的那一个字母"}
