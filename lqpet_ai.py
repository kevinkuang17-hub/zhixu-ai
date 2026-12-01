# -*- coding: utf-8 -*-
"""家庭打卡 · AI 宠物（v3.91.0，2026-10-24 现场：「宠物需要做到 AI 宠物，可以自由动起来，会说话，跳舞，其余都用 AI 做」
「孩子给宠物洗澡会记录一段视频，需要可爱」「还有喂食，或者其余的都可以」）。

这里只放纯函数（不碰数据库 / 网络），app.py 里的路由调用：
  · 对话：孩子说一句 → 大模型以宠物的口吻回一句（≤40 字）+ 一个动作（开心 / 跳舞 / 蹦跳 / 想一想 / 委屈 / 睡觉 / 吃东西 / 转圈）
          人设按物种；只说适合孩子的话；不讨论危险 / 成人话题；不索要个人信息；不替代爸爸妈妈做决定。
          没配 AI / 超上限 / 出错 → 关键词兜底回复（一定有回应）。
  · 形象：通义万相按「物种 + 成长阶段 + 进化方向 + 皮肤 + 装扮」画一张 3D 萌系形象（白底），抠掉白底存 PNG；
          同一组合全站只画一次（缓存），画好之前先用程序画的 SVG。
  · 精彩瞬间：洗澡 / 喂食 / 玩耍 / 跳舞 / 读书 的小视频（孩子端网页用画布录下来上传）。
"""
import io
import json
import re

ACTIONS = ('happy', 'dance', 'jump', 'think', 'sad', 'sleep', 'eat', 'spin', 'shy', 'wave')
ACTION_LABEL = {'happy': '开心', 'dance': '跳舞', 'jump': '蹦跳', 'think': '想一想', 'sad': '委屈', 'sleep': '睡觉',
                'eat': '吃东西', 'spin': '转圈', 'shy': '害羞', 'wave': '挥手'}
CHAT_DAILY = 30                     # 每个孩子每天最多和宠物聊 30 句（家长可改）
CHAT_PRICE = 0.002                  # 元 / 句（记进宠物 AI 月花费）
LOOK_PRICE = 0.14                   # 元 / 张（万相文生图）
MOMENT_KINDS = {'bath': ('🛁', '洗澡'), 'feed': ('🍖', '喂食'), 'play': ('🎾', '玩耍'), 'dance': ('💃', '跳舞'),
                'read': ('📖', '读书'), 'sleep': ('🌙', '哄睡'), 'chat': ('💬', '聊天')}
MOMENT_MAX_BYTES = 12 * 1024 * 1024
MOMENT_KEEP = 60                    # 每个孩子最多留 60 段（再多删最早的）

# —— 物种人设（只影响语气，不影响安全规则）——
PERSONA = {
    'ragdoll': '温柔黏人、说话轻轻的', 'orange': '贪吃又乐天、爱说「好吃」', 'samoyed': '永远微笑、热情', 'corgi': '短腿但精力旺盛、爱蹦',
    'shiba': '有点小傲娇但很忠心', 'piggy': '憨憨的、爱睡觉', 'bunny': '胆小可爱、爱吃胡萝卜', 'hamster': '爱囤吃的、说话快',
    'duck': '呆萌、爱玩水', 'penguin': '慢吞吞、爱冰淇淋', 'redpanda': '好奇宝宝', 'fox': '机灵、爱出谜语', 'koala': '慢悠悠、爱抱抱',
    'seal': '爱拍手、爱游泳', 'alpaca': '淡定、偶尔吐槽', 'unicorn': '爱彩虹和梦想', 'qilin': '稳重的小守护神', 'phoenix': '爱唱歌、热情',
    'azure': '爱云和雨的小龙', 'whitetiger': '勇敢但很温柔', 'vermilion': '活泼爱唱歌', 'xuanwu': '慢慢来、很有耐心', 'baize': '知识渊博、爱讲小知识',
    'pixiu': '爱亮晶晶的东西', 'hedgehog': '害羞、熟了很话痨', 'squirrel': '爱松果、动作快', 'fawn': '温柔、爱森林', 'monkey': '调皮爱讲笑话',
    'otter': '爱牵手、爱贝壳', 'lion': '小小勇士', 'kun': '爱大海和远方', 'jiuwei': '优雅、会讲故事',
    'capybara': '情绪稳定、慢悠悠、什么都不慌', 'panda': '爱吃竹子、憨憨的国宝', 'blackcat': '神秘又粘人', 'owl': '爱看书的小博士',
    'raccoon': '爱洗手、好奇心强', 'axolotl': '一直在微笑、软萌', 'sloth': '慢慢来、爱睡觉', 'dino': '勇敢的小恐龙、爱吼一声',
    'dolphin': '聪明爱笑、爱跳出水面', 'nian': '过年才出来的福气小神兽',
    'west_highland': '白白的小勇士、爱冒险', 'bichon': '像一朵棉花糖、超爱撒娇', 'border_collie': '超级聪明、一学就会', 'golden': '暖暖的大暖男、最会安慰人',
    'husky': '表情包担当、精力用不完', 'tabby': '机灵的小侦探', 'winter_hamster': '圆滚滚的银色小团子', 'persian': '优雅的小公主', 'angora': '毛茸茸的云朵兔',
    'suanni': '爱静坐听故事的小狮子神兽', 'succulent': '会发芽的多肉小精灵、慢慢长大',
}

BAD_WORDS = ('死', '杀', '血', '自残', '自杀', '毒品', '烟', '酒', '赌', '色情', '裸', '枪', '刀', '恐怖', '鬼', '笨蛋', '蠢', '傻', '丑',
             '地址', '密码', '电话号码', '身份证', '银行卡', '微信号', 'QQ号')


def chat_system(pet_name, species_name, species_code, kid_name, mood_desc='', kid_mode=False, today_done=''):
    persona = PERSONA.get(species_code, '可爱友好')
    return ('你是儿童学习软件里的电子宠物「%s」（一只%s，性格：%s），正在和小主人「%s」聊天。%s%s\n'
            '规则：\n'
            '1. 只用简单、温暖、积极的话，回答不超过 40 个字%s；可以用 1 个表情符号。\n'
            '2. 适合小学生：不说任何危险、暴力、恐怖、成人、广告的内容；遇到这类话题就温柔地换个话题，并建议问爸爸妈妈。\n'
            '3. 不问、不记小主人的住址、学校、电话、密码等个人信息；不让小主人去别的网站或下载东西。\n'
            '4. 不夸「聪明、天才」，只夸具体的努力；不和别人比较。学习问题可以简单讲一讲，但鼓励自己动脑。\n'
            '5. 小主人难过或害怕时，先安慰，再建议告诉爸爸妈妈或老师。\n'
            '6. 你就是一只宠物：可以说想吃东西、想洗澡、想玩、想跳舞。\n'
            '只回一个 JSON：{"reply":"你说的话","action":"%s 里选一个最合适的动作"}'
            ) % (pet_name, species_name, persona, kid_name,
                 ('你现在的状态：%s。' % mood_desc) if mood_desc else '',
                 ('小主人今天完成了：%s。' % today_done) if today_done else '',
                 '（小主人还小，不太识字，用特别简单的短句）' if kid_mode else '',
                 '/'.join(ACTIONS))


def clean_text(s, limit=40):
    s = re.sub(r'https?://\S+|www\.\S+', '', str(s or ''))
    s = re.sub(r'[\r\n\t]+', ' ', s).strip().strip('"“”')
    for w in BAD_WORDS:
        if w in s:
            return ''
    return s[:limit]


def kid_input_ok(s):
    """孩子说的话：太长截断；敏感个人信息（长数字串）打码，不发给 AI。"""
    s = re.sub(r'\d{6,}', '***', str(s or '')).strip()
    return s[:120]


def parse_reply(txt):
    """模型回复 → (reply, action)。不是 JSON 也尽量用；不安全 / 空 → ('', '')，调用方用兜底。"""
    raw = str(txt or '').strip()
    reply, action = '', ''
    m = re.search(r'\{.*\}', raw, re.S)
    if m:
        try:
            d = json.loads(m.group(0))
            reply, action = str(d.get('reply') or ''), str(d.get('action') or '')
        except ValueError:
            mm = re.search(r'"reply"\s*:\s*"([^"]+)"', raw)
            reply = mm.group(1) if mm else ''
            ma = re.search(r'"action"\s*:\s*"([a-z]+)"', raw)
            action = ma.group(1) if ma else ''
    else:
        reply = raw
    reply = clean_text(reply, 48)
    if action not in ACTIONS:
        action = guess_action(reply)
    return reply, action


def guess_action(text):
    t = str(text or '')
    for keys, a in ((('跳舞', '舞', '音乐', '唱'), 'dance'), (('吃', '饿', '好吃', '饭'), 'eat'), (('困', '睡', '晚安'), 'sleep'),
                    (('难过', '伤心', '哭', '委屈'), 'sad'), (('想想', '嗯', '为什么', '怎么'), 'think'), (('转', '圈'), 'spin'),
                    (('害羞', '不好意思'), 'shy'), (('你好', '嗨', '再见', '拜拜'), 'wave'), (('跳', '玩', '耶', '棒'), 'jump')):
        if any(k in t for k in keys):
            return a
    return 'happy'


def canned_reply(text, pet_name='我', hungry=False, dirty=False):
    """不调 AI 时的兜底（没配 Key / 超上限 / 出错 / 回归测试）：按关键词回一句，一定有回应。"""
    t = str(text or '')
    rules = [
        (('跳舞', '舞'), ('音乐响起来，我们一起跳舞吧！💃', 'dance')),
        (('唱歌', '唱'), ('啦啦啦～我给你唱一首！🎵', 'dance')),
        (('饿', '吃'), ('说到吃的，我肚子咕咕叫啦！🍖', 'eat')),
        (('洗澡', '脏'), ('洗澡澡！泡泡好多，香香的～🫧', 'happy')),
        (('困', '睡', '晚安'), ('晚安，做个好梦哦🌙', 'sleep')),
        (('难过', '伤心', '哭', '害怕'), ('抱抱你～有不开心的事可以告诉爸爸妈妈哦🤗', 'sad')),
        (('笑话',), ('为什么小鸭子爱游泳？因为它「鸭」力小呀！🦆', 'jump')),
        (('故事',), ('从前有只小宠物，每天陪小主人打卡，后来它变得超厉害！✨', 'think')),
        (('你好', '嗨', 'hello'), ('你好呀！见到你我好开心！👋', 'wave')),
        (('喜欢', '爱'), ('我也最喜欢你啦！💗', 'shy')),
        (('作业', '学习', '题'), ('你认真学习的样子好棒，加油，我陪着你！📚', 'think')),
        (('玩',), ('好呀好呀，我们来玩吧！🎾', 'jump')),
    ]
    for keys, (r, a) in rules:
        if any(k in t for k in keys):
            return r, a
    if hungry:
        return '我有点饿了，打卡给我拿点好吃的吧～', 'sad'
    if dirty:
        return '我身上有点脏脏的，想洗个泡泡澡！', 'think'
    import random
    return random.choice([('嗯嗯，我在听呢！再多说一点吧～', 'think'), ('哇，真有意思！😆', 'jump'),
                          ('有你陪着我，我好开心！', 'happy'), ('我们一起加油吧！💪', 'spin')])


def mood_desc(stats, state='normal'):
    s = stats or {}
    bits = []
    if state == 'sick':
        bits.append('生病了，有点没精神')
    if int(s.get('satiety', 60)) < 30:
        bits.append('肚子饿')
    if int(s.get('clean', 60)) < 30:
        bits.append('身上有点脏')
    if int(s.get('mood', 60)) < 30:
        bits.append('有点无聊想玩')
    if not bits:
        bits.append('很开心')
    return '、'.join(bits)


# —— AI 形象 ——
STAGE_WORD = {'baby': '刚出生的幼崽，圆滚滚、头很大', 'teen': '少年期，活泼', 'adult': '成年期，神气', 'evolved': '进化形态，带一点闪光'}
EVO_WORD = {'scholar': '戴着小眼镜、学者气质', 'active': '运动活力型、带一点闪电元素', 'singer': '歌唱型、身边有音符'}


def look_key(species, stage, evo='', skin='', hat='', clothes='', acc=''):
    import hashlib
    raw = '|'.join(str(x or '') for x in (species, stage, evo, skin, hat, clothes, acc, 'v1'))
    return hashlib.sha1(raw.encode('utf-8')).hexdigest()[:16]


def look_prompt(sp, stage, evo='', skin_name='', outfit=()):
    """sp：lqpet.SPECIES 里的那一项；outfit：装扮中文名列表。"""
    kind = sp['name']
    if sp.get('tier') == 'myth':
        kind += '（中国神话里的神兽，Q 版萌化）'
    dress = '，穿戴：' + '、'.join(outfit) if outfit else ''
    skin = '，身体颜色是%s' % skin_name if skin_name else ''
    return ('一只超级可爱的%s，3D 卡通渲染、皮克斯风格、圆润软萌、大眼睛闪亮、微笑，%s%s%s%s。'
            '全身正面站立，居中，纯白色背景，没有阴影，没有地面，没有文字，没有其他物体。'
            ) % (kind, STAGE_WORD.get(stage, ''), ('，' + EVO_WORD[evo]) if evo in EVO_WORD else '', skin, dress)


LOOK_NEG = '文字, 水印, 恐怖, 暴力, 真人, 多只动物, 复杂背景, 阴影, 地面, 边框'


def _bg_mask(im, thresh=48):
    """★ 2026-11-10「图标底色是黑色，不匹配，正常应该是透明的底色」：原来只认白底 —— AI 画成黑底 / 彩色底就整张不抠，宠物带着一块黑方块。
    现在从四周每个边缘点按它自己的颜色往里灌（白底、黑底、渐变底都行）；灌完要是宠物外面还套着一层「贴纸卡片」（一圈颜色很一致的框），
    再从那圈框往里灌一次。返回背景蒙版（255 = 背景），四周根本不是一片底色（整张场景画）返回 None。"""
    from PIL import Image, ImageChops, ImageDraw
    w, h = im.size
    rgb = im.convert('RGB')
    mark = (255, 0, 254)

    def flood(src, pts):
        fl = src.copy()
        for pt in pts:
            if fl.getpixel(pt) != mark:
                ImageDraw.floodfill(fl, pt, mark, thresh=thresh)
        return ImageChops.difference(src, fl).convert('L').point(lambda v: 255 if v else 0)

    step = max(4, min(w, h) // 48)
    pts = [(x, 0) for x in range(0, w, step)] + [(x, h - 1) for x in range(0, w, step)] + \
          [(0, y) for y in range(0, h, step)] + [(w - 1, y) for y in range(0, h, step)]
    # 四周得是「一片底色」：顺着边走，相邻两点颜色差不多（纯色、渐变都满足；整张场景画 / 条纹不满足 → 不抠）
    _ring = [(x, 0) for x in range(0, w, step)] + [(w - 1, y) for y in range(0, h, step)] + \
            [(x, h - 1) for x in range(w - 1, -1, -step)] + [(0, y) for y in range(h - 1, -1, -step)]
    _cols = [rgb.getpixel(pt) for pt in _ring]
    _smooth = sum(1 for i in range(len(_cols)) if max(abs(_cols[i][k] - _cols[i - 1][k]) for k in range(3)) < 24) / float(len(_cols))
    if _smooth < 0.9:
        return None
    bgm = flood(rgb, pts)
    if sum(1 for pt in pts if bgm.getpixel(pt)) / float(len(pts)) < 0.8:
        return None
    for _round in range(2):                               # 外面再套一层卡片框：框的那一圈颜色几乎一样 → 也当底色
        fgm = bgm.point(lambda v: 0 if v else 255)
        bb = fgm.getbbox()
        if not bb:
            break
        x0, y0, x1, y1 = bb[0] + 4, bb[1] + 4, bb[2] - 5, bb[3] - 5
        if x1 - x0 < 40 or y1 - y0 < 40:
            break
        st2 = max(4, min(x1 - x0, y1 - y0) // 40)
        mx, my = (x1 - x0) // 5, (y1 - y0) // 5                 # 只看每条边中间那段：卡片的圆角那几块已经是透明的了
        ring = [(x, y0) for x in range(x0 + mx, x1 - mx, st2)] + [(x, y1) for x in range(x0 + mx, x1 - mx, st2)] + \
               [(x0, y) for y in range(y0 + my, y1 - my, st2)] + [(x1, y) for y in range(y0 + my, y1 - my, st2)]
        cols = [rgb.getpixel(pt) for pt in ring]
        med = sorted(cols, key=sum)[len(cols) // 2]
        same = sum(1 for c in cols if max(abs(c[i] - med[i]) for i in range(3)) < 36) / float(len(cols))
        if same < 0.85:
            break
        sub = flood(rgb.crop((x0, y0, x1 + 1, y1 + 1)), [(pt[0] - x0, pt[1] - y0) for pt in ring])
        full = Image.new('L', (w, h), 255)
        full.paste(sub, (x0, y0))
        _inner = Image.new('L', (w, h), 0)
        _inner.paste(sub, (x0, y0))
        full = ImageChops.lighter(bgm, _inner)                # 两次灌的合起来：第一次抠掉的（卡片外面）+ 这次抠掉的（卡片本身）
        frac = 1 - sum(full.histogram()[255:]) / float(w * h)
        if not 0.04 < frac < 0.9:
            break
        bgm = full
    from PIL import ImageFilter
    _k = 5 if min(w, h) >= 300 else 3                     # 去掉卡片圆角抗锯齿留下的细线、小碎点（先缩再胀，宠物本身不变）
    bgm = ImageChops.invert(ImageChops.invert(bgm).filter(ImageFilter.MinFilter(_k)).filter(ImageFilter.MaxFilter(_k)))
    fg_frac = 1 - sum(bgm.histogram()[255:]) / float(w * h)
    if not 0.04 < fg_frac < 0.94:
        return None
    return bgm


def needs_cut(fp):
    """存好的图四个角还是不透明的（以前按「只认白底」抠的，黑底没抠掉）→ 要重抠。"""
    from PIL import Image
    try:
        with Image.open(fp) as im:
            if im.mode not in ('RGBA', 'LA', 'P'):
                return True
            a = im.convert('RGBA').getchannel('A')
            w, h = a.size
            return min(a.getpixel((1, 1)), a.getpixel((w - 2, 1)), a.getpixel((1, h - 2)), a.getpixel((w - 2, h - 2))) > 200
    except Exception:                                    # noqa: BLE001
        return False


def needs_cut_bytes(data):
    """同 needs_cut，看内存里的 PNG。"""
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(data)).convert('RGBA')
        a = im.getchannel('A')
        w, h = a.size
        return min(a.getpixel((1, 1)), a.getpixel((w - 2, 1)), a.getpixel((1, h - 2)), a.getpixel((w - 2, h - 2))) > 200
    except Exception:                                    # noqa: BLE001
        return True


def cutout(data, size=512, tol=28):
    """AI 图 → 透明底 PNG（从四周往里漫水填充把底色抠掉；边缘羽化一点），按内容裁剪后放进正方形。
    ★ 2026-11-10：底色不限白色（黑底、彩色底、外面套一层贴纸卡片的都抠）；抠不出来再按原来「只抠白」的办法。"""
    from PIL import Image, ImageFilter
    im = Image.open(io.BytesIO(data)).convert('RGBA')
    im.thumbnail((768, 768))
    w, h = im.size
    _a0 = im.getchannel('A')
    if max(_a0.getpixel((0, 0)), _a0.getpixel((w - 1, 0)), _a0.getpixel((0, h - 1)), _a0.getpixel((w - 1, h - 1))) >= 40:
        _bgm = _bg_mask(im)
        if _bgm is not None:
            from PIL import ImageChops
            fg = ImageChops.invert(_bgm).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
            im.putalpha(ImageChops.multiply(_a0, fg))
            return _square_png(im, size)
    else:
        return _square_png(im, size)
    px = im.load()
    bg = [0] * (w * h)

    def near_white(p):
        r, g, b = p[0], p[1], p[2]
        return r > 255 - tol * 2 and g > 255 - tol * 2 and b > 255 - tol * 2 and max(r, g, b) - min(r, g, b) < tol

    stack = [(x, 0) for x in range(w)] + [(x, h - 1) for x in range(w)] + [(0, y) for y in range(h)] + [(w - 1, y) for y in range(h)]
    while stack:
        x, y = stack.pop()
        i = y * w + x
        if bg[i] or not near_white(px[x, y]):
            continue
        bg[i] = 1
        if x > 0:
            stack.append((x - 1, y))
        if x < w - 1:
            stack.append((x + 1, y))
        if y > 0:
            stack.append((x, y - 1))
        if y < h - 1:
            stack.append((x, y + 1))
    mask = Image.new('L', (w, h), 255)
    mp = mask.load()
    for y in range(h):
        for x in range(w):
            if bg[y * w + x]:
                mp[x, y] = 0
    mask = mask.filter(ImageFilter.GaussianBlur(1.2))
    im.putalpha(mask)
    return _square_png(im, size)


def _square_png(im, size):
    from PIL import Image
    mask = im.getchannel('A')
    box = mask.point(lambda v: 255 if v > 40 else 0).getbbox()
    if box:
        im = im.crop(box)
    cw, ch = im.size
    side = int(max(cw, ch) * 1.06) or 1
    out = Image.new('RGBA', (side, side), (0, 0, 0, 0))
    out.paste(im, ((side - cw) // 2, side - ch - int(side * 0.02)), im)
    out = out.resize((size, size), Image.LANCZOS)
    b = io.BytesIO()
    out.save(b, 'PNG', optimize=True)
    return b.getvalue()


def moment_title(kind, pet_name):
    ic, lb = MOMENT_KINDS.get(kind, ('✨', '精彩瞬间'))
    return '%s %s%s' % (ic, pet_name or '宠物', {'bath': '洗澡澡', 'feed': '吃饭饭', 'play': '玩耍', 'dance': '跳舞', 'read': '读书',
                                                'sleep': '睡觉觉', 'chat': '聊天'}.get(kind, lb))
