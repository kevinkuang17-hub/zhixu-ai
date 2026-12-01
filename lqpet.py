# -*- coding: utf-8 -*-
"""家庭答题 · 打卡养宠物（PRD 2026-10-23「家庭答题 · 打卡养宠物」一期）—— 纯规则 + 目录 + 画图，不碰数据库。

app.py 的「家庭打卡」段落调这里：
  · 目录：32 个原创物种（普通 14 / 稀有 8 / 神兽 10）、物资、装扮、收藏玩具、房间、好表现、鼓励语、商城预置商品与素材库
  · 规则：等级曲线、成长阶段、装扮位、打卡→物资映射（同来源同日取最高分补差）、表情、衰减与饥饿 / 生病 / 停止成长、
          电脑停用天数、时长券限制、零食限制、进化方向
  · 画图：宠物按图层拼成一组基本图形（椭圆 / 多边形 / 折线），同一份图形既能出 SVG（网页、带 CSS 呼吸眨眼动画）
          也能用 Pillow 出 PNG（电脑壁纸、锁屏背景）—— 两端长得一模一样，不依赖 cairo。
全部形象原创：大头小身、圆滚滚、大圆眼睛带高光、粉腮红、短小四肢（PRD 第九节萌系规范），不使用任何已有动画 / 游戏角色。
"""
import math
import random
from datetime import datetime, timedelta

# ═══════════════════════════ 物种 ═══════════════════════════
# body 主色 / belly 肚皮 / accent 点缀（耳内、斑纹）；ears 耳朵形状；tail 尾巴；extra 额外部件；sound 叫声（前端合成音色用）
SPECIES = [
    # —— 普通 10（首次进入任选；之后每满 Lv10 再领养一只）——
    dict(code='ragdoll', name='布偶猫', tier='normal', body='#F7F1EA', belly='#FFFFFF', accent='#9C8577', ears='cat', tail='cat', extra='mask', sound='meow', eye='#5B8BD9'),
    dict(code='orange', name='橘猫', tier='normal', body='#FFB561', belly='#FFF0D9', accent='#F08A2C', ears='cat', tail='cat', extra='stripe', sound='meow'),
    dict(code='samoyed', name='萨摩耶', tier='normal', body='#FFFFFF', belly='#FFFFFF', accent='#F2D7D9', ears='pointy', tail='puff', extra='fluff', sound='woof'),
    dict(code='corgi', name='柯基', tier='normal', body='#F6A55B', belly='#FFF6EA', accent='#FFFFFF', ears='bigpointy', tail='stub', extra='muzzle', sound='woof'),
    dict(code='shiba', name='柴犬', tier='normal', body='#E9A15A', belly='#FFF4E3', accent='#FFFFFF', ears='pointy', tail='curl', extra='muzzle', sound='woof'),
    dict(code='piggy', name='小香猪', tier='normal', body='#FFC4CF', belly='#FFE1E7', accent='#FF97AB', ears='pig', tail='curl', extra='snout', sound='oink'),
    dict(code='bunny', name='小兔', tier='normal', body='#FFFFFF', belly='#FFF5F7', accent='#FFB3C6', ears='bunny', tail='puffball', extra='', sound='squeak'),
    dict(code='hamster', name='仓鼠', tier='normal', body='#F5C98E', belly='#FFF7EA', accent='#FFB3A7', ears='round', tail='none', extra='cheek', sound='squeak'),
    dict(code='duck', name='小鸭', tier='normal', body='#FFE566', belly='#FFF4AE', accent='#FF9F2E', ears='tuft', tail='none', extra='beak', sound='quack'),
    dict(code='penguin', name='小企鹅', tier='normal', body='#3D4A66', belly='#FFFFFF', accent='#FFB03B', ears='none', tail='none', extra='beak_pen', sound='coo'),
    # —— 稀有 6（连续打卡 7 天解锁第一只，之后每满 7 天一只；也可 800 积分兑换）——
    dict(code='redpanda', name='小熊猫', tier='rare', body='#E0703A', belly='#3B2B26', accent='#FFFFFF', ears='round', tail='ringed', extra='redmask', sound='chirp'),
    dict(code='fox', name='小狐狸', tier='rare', body='#FF8A3D', belly='#FFFFFF', accent='#FFFFFF', ears='bigpointy', tail='fox', extra='muzzle', sound='yip'),
    dict(code='koala', name='考拉', tier='rare', body='#B7BCC7', belly='#E9ECF2', accent='#FFFFFF', ears='koala', tail='none', extra='nose', sound='grunt'),
    dict(code='seal', name='小海豹', tier='rare', body='#E8EEF6', belly='#FFFFFF', accent='#C9D6E8', ears='none', tail='flipper', extra='whisker', sound='bark'),
    dict(code='alpaca', name='羊驼', tier='rare', body='#FFF6E8', belly='#FFFFFF', accent='#F3D9B5', ears='alpaca', tail='puff', extra='fluff', sound='hum'),
    dict(code='unicorn', name='独角兽', tier='rare', body='#FFFFFF', belly='#FFFFFF', accent='#C9A8FF', ears='unicorn', tail='rainbow', extra='mane', sound='neigh'),
    # —— 神兽 8（Q 版小萌兽，取材中国传统神话；连续打卡 30 天，或主宠 Lv18，二选一解锁一只；之后每再满 30 天一只）——
    dict(code='qilin', name='麒麟', tier='myth', body='#8FD3B0', belly='#FFF4D6', accent='#F5C24B', ears='qilin', tail='flame', extra='scale', sound='bell', fx='cloud'),
    dict(code='phoenix', name='凤凰', tier='myth', body='#FF6B6B', belly='#FFD36B', accent='#FFB23B', ears='crest', tail='phoenix', extra='beak', sound='song', fx='fire'),
    dict(code='azure', name='青龙', tier='myth', body='#5DB7E8', belly='#E6F7FF', accent='#2F7FC0', ears='dragon', tail='dragon', extra='whisker_long', sound='hum_low', fx='swirl'),
    dict(code='whitetiger', name='白虎', tier='myth', body='#FFFFFF', belly='#FFFFFF', accent='#5A5F73', ears='round', tail='tiger', extra='tigerstripe', sound='roar_soft', fx='wind'),
    dict(code='vermilion', name='朱雀', tier='myth', body='#FF5A4E', belly='#FFC2A8', accent='#FFD166', ears='crest', tail='phoenix', extra='beak', sound='song', fx='fire'),
    dict(code='xuanwu', name='玄武', tier='myth', body='#6FBF8E', belly='#F2E7C6', accent='#3E7D5C', ears='none', tail='stub', extra='shell', sound='hum_low', fx='water'),
    dict(code='baize', name='白泽', tier='myth', body='#F5F7FF', belly='#FFFFFF', accent='#9AA8FF', ears='qilin', tail='fluffy', extra='glowbook', sound='bell', fx='glow'),
    dict(code='pixiu', name='貔貅', tier='myth', body='#F2C14E', belly='#FFF1C7', accent='#C98A17', ears='pixiu', tail='fluffy', extra='scale', sound='roar_soft', fx='coin'),
    # —— 三期新增 8 个（普通 4 / 稀有 2 / 神兽 2）——
    dict(code='hedgehog', name='小刺猬', tier='normal', body='#D8B08C', belly='#FFF3E4', accent='#8C6A55', ears='none', tail='none', extra='spikes', sound='squeak'),
    dict(code='squirrel', name='小松鼠', tier='normal', body='#D9894A', belly='#FFF0DD', accent='#A8602C', ears='pointy', tail='fluffy', extra='cheek', sound='chirp'),
    dict(code='fawn', name='小鹿', tier='normal', body='#E0A56E', belly='#FFF4E6', accent='#FFFFFF', ears='pointy', tail='puffball', extra='spots', sound='hum'),
    dict(code='monkey', name='小猴', tier='normal', body='#B98258', belly='#F7DCC0', accent='#F7DCC0', ears='round', tail='cat', extra='muzzle', sound='yip'),
    dict(code='otter', name='小海獭', tier='rare', body='#9C7A64', belly='#E9D8C8', accent='#E9D8C8', ears='round', tail='stub', extra='whisker', sound='chirp'),
    dict(code='lion', name='小狮子', tier='rare', body='#F2C25B', belly='#FFF1C7', accent='#D9822B', ears='round', tail='cat', extra='mane2', sound='roar_soft'),
    dict(code='kun', name='鲲', tier='myth', body='#7FD3E8', belly='#E6FAFF', accent='#3F9FC0', ears='crest', tail='flipper', extra='scale', sound='hum_low', fx='water'),
    dict(code='jiuwei', name='九尾狐', tier='myth', body='#FFF1E6', belly='#FFFFFF', accent='#FFB3A7', ears='bigpointy', tail='ninetail', extra='muzzle', sound='song', fx='cloud'),
    # —— v3.93 新增 10 个（2026-10-24 现场「领养页宠物要有动画、AI 宠物，现在小孩喜欢的多加点」）：普通 5 / 稀有 4 / 神兽 1 ——
    dict(code='capybara', name='卡皮巴拉', tier='normal', body='#C69466', belly='#E2BE97', accent='#8C6142', ears='round', tail='none', extra='nose', sound='grunt'),
    dict(code='panda', name='大熊猫', tier='normal', body='#FFFFFF', belly='#FFFFFF', accent='#2F2F3A', ears='round', tail='stub', extra='mask', sound='grunt', eye='#2F2F3A'),
    dict(code='blackcat', name='小黑猫', tier='normal', body='#3B3B4A', belly='#55556A', accent='#FFB3C6', ears='cat', tail='cat', extra='', sound='meow', eye='#FFD24D'),
    dict(code='owl', name='猫头鹰', tier='normal', body='#B98A5E', belly='#F3DEC2', accent='#FFB03B', ears='tuft', tail='none', extra='beak', sound='coo'),
    dict(code='raccoon', name='小浣熊', tier='normal', body='#A3A8B3', belly='#E6E8EE', accent='#4A4E5A', ears='round', tail='ringed', extra='redmask', sound='chirp'),
    dict(code='axolotl', name='六角恐龙', tier='rare', body='#FFB8CE', belly='#FFE1EA', accent='#FF7FA6', ears='crest', tail='flipper', extra='cheek', sound='squeak'),
    dict(code='sloth', name='树懒', tier='rare', body='#B59A7C', belly='#E9DCC8', accent='#6B5442', ears='none', tail='none', extra='redmask', sound='hum'),
    dict(code='dino', name='小恐龙', tier='rare', body='#8FD3A0', belly='#E9FBEA', accent='#4FA36A', ears='none', tail='dragon', extra='scale', sound='roar_soft'),
    dict(code='dolphin', name='小海豚', tier='rare', body='#8CC8FF', belly='#EAF6FF', accent='#4F9BE0', ears='none', tail='flipper', extra='', sound='chirp'),
    dict(code='nian', name='年兽', tier='myth', body='#FF6B5E', belly='#FFE3A8', accent='#FFC93C', ears='qilin', tail='flame', extra='scale', sound='roar_soft', fx='fire'),
    # —— v3.96 新增 11 个（2026-10-24「打卡宠物根据 class-pet-garden 优化」：带 8 级形态插画的品种）——
    dict(code='west_highland', name='西高地', tier='normal', body='#FFFFFF', belly='#FFFFFF', accent='#F2D7D9', ears='pointy', tail='stub', extra='fluff', sound='woof'),
    dict(code='bichon', name='比熊', tier='normal', body='#FFFFFF', belly='#FFFFFF', accent='#F7E6E9', ears='round', tail='puff', extra='fluff', sound='woof'),
    dict(code='border_collie', name='边牧', tier='normal', body='#2F2F3A', belly='#FFFFFF', accent='#FFFFFF', ears='pointy', tail='puff', extra='muzzle', sound='woof'),
    dict(code='golden', name='金毛', tier='normal', body='#F2B65E', belly='#FFE9C4', accent='#D9913B', ears='round', tail='fluffy', extra='muzzle', sound='woof'),
    dict(code='husky', name='哈士奇', tier='normal', body='#8E97A8', belly='#FFFFFF', accent='#FFFFFF', ears='pointy', tail='curl', extra='mask', sound='woof', eye='#5BA4E6'),
    dict(code='tabby', name='虎斑猫', tier='normal', body='#C9A27A', belly='#F5E6D3', accent='#7A5A40', ears='cat', tail='cat', extra='stripe', sound='meow'),
    dict(code='winter_hamster', name='银狐仓鼠', tier='normal', body='#E9ECF2', belly='#FFFFFF', accent='#9AA0AE', ears='round', tail='none', extra='cheek', sound='squeak'),
    dict(code='persian', name='波斯猫', tier='rare', body='#FFF6F0', belly='#FFFFFF', accent='#F2C9D2', ears='cat', tail='fluffy', extra='fluff', sound='meow', eye='#F2A33C'),
    dict(code='angora', name='安哥拉兔', tier='rare', body='#FFFFFF', belly='#FFFFFF', accent='#FFC8D6', ears='bunny', tail='puffball', extra='fluff', sound='squeak'),
    dict(code='suanni', name='狻猊', tier='myth', body='#F2B23C', belly='#FFE9B0', accent='#E0582F', ears='round', tail='flame', extra='mane2', sound='roar_soft', fx='fire'),
    dict(code='succulent', name='多肉精灵', tier='myth', body='#8FD38F', belly='#DDF5D4', accent='#4FA35A', ears='crest', tail='none', extra='spots', sound='hum', fx='glow'),
]

# —— v3.96 8 级形态插画（static/pets/<物种>/lv1..8.webp，来自开源项目 class-pet-garden，MIT）——
#   宠物等级 1–30 对应 8 个形态：每个形态都换一身更神气的样子（围巾 → 披风 → 皇冠 → 翅膀 → 光环……），孩子能看到下一个形态在几级。
ART_SPECIES = {'west_highland', 'bichon', 'border_collie', 'shiba', 'golden', 'samoyed', 'husky', 'tabby', 'persian', 'ragdoll', 'orange', 'bunny',
               'angora', 'hamster', 'winter_hamster', 'duck', 'alpaca', 'redpanda', 'corgi', 'whitetiger', 'unicorn', 'azure', 'vermilion', 'succulent',
               'pixiu', 'suanni'}
ART_TIER_LEVELS = [1, 3, 6, 9, 13, 18, 23, 28]           # 第 n 个形态从几级开始
ART_TIER_NAMES = ['初生', '成长', '优秀', '进阶', '稀有', '精英', '史诗', '传说']


def art_tier(level, evolved=False):
    """宠物等级 → 第几个形态（1–8）。进化了至少第 7 形态。"""
    lv = int(level or 1)
    t = 1
    for i, start in enumerate(ART_TIER_LEVELS, 1):
        if lv >= start:
            t = i
    return max(t, 7) if evolved else t


def art_next(level, evolved=False):
    """下一个形态：(第几形态, 从几级开始)；已经是最后一个返回 None。"""
    t = art_tier(level, evolved)
    return (t + 1, ART_TIER_LEVELS[t]) if t < 8 else None

SP = {s['code']: s for s in SPECIES}


# ═══════════════ 3D 形象（static/pet3d.js 画；2026-11-01「宠物做成 3D 展示动画；衣服、玩具跟宠物要匹配；等级和衣服要匹配」）═══════════════
# 等级形态的装扮：8 个形态逐级「只加不减」（以前的插画第 3 级戴皇冠、第 4 级又没了，孩子看不懂）。
# 孩子自己穿的装扮按部位顶替同部位的形态装扮（戴了草帽就不再叠皇冠），换哪个物种都挂在同样的部位上。
TIER_WEAR = [
    ('初生', {'neck': {'s': 'ac_bowtie', 'c': '#FF8FB1'}}),
    ('成长', {'neck': {'s': 'ac_scarf', 'c': '#FF6B6B'}}),
    ('优秀', {'chest': {'s': 'badge', 'c': '#FFC93C'}}),
    ('进阶', {'back': {'s': 'cape', 'c': '#E9514F'}}),
    ('稀有', {'head': {'s': 'hat_crown', 'c': '#FFD24D'}}),
    ('精英', {'fx': {'s': 'sparkle'}}),
    ('史诗', {'wings': {'c': '#FFFFFF'}}),
    ('传说', {'head': {'s': 'hat_gold_crown', 'c': '#FFC93C'}, 'halo': {'c': '#FFE27A'}, 'aura': {'c': '#FFE27A'}, 'wings': {'c': '#FFFFFF', 'gold': 1}}),
]
LAYER_OF_ACC = {'ac_scarf': 'neck', 'ac_bowtie': 'neck', 'ac_bell': 'neck', 'ac_star': 'neck', 'ac_glasses': 'face', 'ac_flower': 'chest',
                'ac_bag': 'bag', 'ac_wings': 'wings'}
LOOK3D_SP_KEYS = ('body', 'belly', 'accent', 'ears', 'tail', 'extra', 'eye', 'fx', 'tier')


def deco_layer(d):
    """装扮 → (3D 部位, 造型编码)。节日限定的按它的模板造型（render）。"""
    if not d:
        return None, None
    shape = d.get('render') or d.get('code') or ''
    slot = d.get('slot')
    if slot == 'skin':
        return 'skin', shape
    if slot == 'hat':
        return 'head', shape
    if slot == 'clothes':
        return ('back', 'cape') if shape == 'cl_cape30' else ('torso', shape)
    if slot == 'acc':
        return LAYER_OF_ACC.get(shape, 'neck'), shape
    if slot == 'fx':
        return 'fx', shape
    return None, None


def tier_wear(form):
    """第 form 个形态（1–8）的装扮（逐级累加）。"""
    w = {}
    for _n, add in TIER_WEAR[:max(1, min(8, int(form or 1)))]:
        for k, v in add.items():
            w[k] = dict(v)
    return w


def look3d(code, level=1, hatched=True, evolved=False, evo='', equip=None, expr='happy', state='normal', form=None):
    """给 static/pet3d.js 的「这只宠物现在什么样」：物种参数 + 阶段 + 形态装扮（按等级）+ 自己穿的（按部位顶替）。"""
    sp = species(code)
    lv = int(level or 1)
    form = int(form or art_tier(lv, evolved))
    wear = tier_wear(form)
    skin = ''
    for slot, c in (equip or {}).items():
        if not c:
            continue
        d = deco_info(c)
        layer, shape = deco_layer(d)
        if not layer:
            continue
        if layer == 'skin':
            skin = d.get('color') or ''
        elif layer == 'wings':
            wear['wings'] = {'c': d.get('color') or '#FFFFFF', 'gold': (wear.get('wings') or {}).get('gold', 0)}
        else:
            wear[layer] = {'s': shape, 'c': d.get('color') or ''}
    if evolved and evo:
        wear['evo'] = {'s': evo}
    out = {'sp': dict({k: sp.get(k) for k in LOOK3D_SP_KEYS if sp.get(k)}, code=sp['code']), 'stage': stage_of(lv, hatched, evolved),
           'form': form, 'expr': expr or 'happy', 'state': state or 'normal', 'glow': level_skin(lv), 'wear': wear}
    if skin:
        out['skin'] = skin
    return out


def forms3d(code, evolved=False):
    """8 个形态的样子（长大预告用：不带孩子自己穿的）。"""
    return [{'tier': i, 'name': ART_TIER_NAMES[i - 1], 'level': ART_TIER_LEVELS[i - 1],
             'look': look3d(code, ART_TIER_LEVELS[i - 1], True, evolved and i >= 7, '', {}, 'happy', form=i)} for i in range(1, 9)]
TIER_LABEL = {'normal': '普通', 'rare': '稀有', 'myth': '神兽'}
RARE_PRICE = 800                                 # 稀有宠物积分兑换价


def species(code):
    return SP.get(code) or SPECIES[0]


# ═══════════════════════════ 物资（背包里的消耗品）═══════════════════════════
ITEMS = {
    'food':  dict(name='粮食', icon='🍎', act='feed', stat='satiety', amt=20, verb='喂食'),
    'feast': dict(name='大餐', icon='🍱', act='feed', stat='satiety', amt=60, verb='喂食'),
    'toy':   dict(name='玩具', icon='🧸', act='play', stat='mood', amt=30, verb='陪玩'),
    'book':  dict(name='书本', icon='📘', act='read', stat='wisdom', amt=30, verb='读书'),
    'soap':  dict(name='肥皂', icon='🫧', act='bath', stat='clean', amt=30, verb='洗澡'),
    'stone': dict(name='进化石', icon='💎', act='', stat='', amt=0, verb=''),
    'makeup': dict(name='补签卡', icon='🎫', act='', stat='', amt=0, verb=''),
    'fruit': dict(name='智慧果', icon='🍇', act='read', stat='wisdom', amt=25, verb='吃智慧果'),   # 二期：错题复习答对得
}
STATS = [('satiety', '饱食'), ('mood', '心情'), ('wisdom', '智慧'), ('clean', '清洁')]
DECAY_DEFAULT = {'satiety': 30, 'mood': 25, 'wisdom': 20, 'clean': 20}

# ═══════════════════════════ 打卡 → 物资（PRD 3.3 默认值，后台可改）═══════════════════════════
# 每条：source → 规则；quiz / exam 按分数档。exp = 经验；items = {物资: 数量}
SUPPLY_DEFAULT = {
    'quiz': {'label': '每日锁屏答题', 'tiers': [
        {'min': 90, 'items': {'food': 3}, 'exp': 30},
        {'min': 80, 'items': {'food': 2}, 'exp': 20},
        {'min': 70, 'items': {'food': 1}, 'exp': 10},
        {'min': 0, 'items': {}, 'exp': 5}]},
    'exam': {'label': '单元测', 'items': {'feast': 1}, 'exp': 50, 'bonus_min': 90, 'bonus': {'stone': 1}},
    'sport': {'label': '运动打卡', 'items': {'toy': 1}, 'exp': 15},
    'english': {'label': '英语跟读 / 视频课', 'items': {'toy': 1, 'book': 1}, 'exp': 20},
    'lesson': {'label': '看课（满时长）', 'items': {'book': 1}, 'exp': 15},
    'reading': {'label': '朗读 / 背诵打卡', 'items': {'book': 1}, 'exp': 15},
    'homework': {'label': '作业打卡', 'items': {'food': 1}, 'exp': 10},
    'custom': {'label': '家长自定义打卡', 'items': {'soap': 1}, 'exp': 10},
    'review': {'label': '错题复习', 'items': {'fruit': 1}, 'exp': 10},
}
REVIEW_DAILY_CAP = 5                     # 错题复习喂宠：每天最多 5 次有物资（防刷）
SOURCE_LABEL = dict({k: v['label'] for k, v in SUPPLY_DEFAULT.items()}, praise='好表现', gift='礼包', makeup='补签', bonus='奖励')
CHECKIN_SOURCES = ('quiz', 'exam', 'sport', 'english', 'lesson', 'reading', 'homework', 'custom')


def supply_for(source, score=None, cfg=None):
    """某来源这次打卡该得的物资和经验 → (items, exp, label)。"""
    sup = (cfg or {}).get('supply') or SUPPLY_DEFAULT
    rule = sup.get(source) or SUPPLY_DEFAULT.get(source)
    if not rule:
        return {}, 0, ''
    if source == 'quiz':
        s = int(score or 0)
        for t in sorted(rule.get('tiers') or [], key=lambda x: -int(x.get('min') or 0)):
            if s >= int(t.get('min') or 0):
                return dict(t.get('items') or {}), int(t.get('exp') or 0), '%d 分' % s
        return {}, 0, '%d 分' % s
    items, exp = dict(rule.get('items') or {}), int(rule.get('exp') or 0)
    if source == 'exam' and score is not None and int(score) >= int(rule.get('bonus_min') or 90):
        for k, n in (rule.get('bonus') or {}).items():
            items[k] = items.get(k, 0) + int(n)
    return items, exp, ('%d 分' % int(score)) if score is not None else ''


def supply_diff(target, granted):
    """同来源同日：已经发过 granted，这次按更高分该得 target → 只补差（只补不扣）。"""
    items = {}
    for k, n in (target[0] or {}).items():
        d = int(n) - int((granted[0] or {}).get(k, 0))
        if d > 0:
            items[k] = d
    return items, max(0, int(target[1]) - int(granted[1]))


# ═══════════════════════════ 等级 / 阶段 / 装扮位 ═══════════════════════════
MAX_LEVEL = 30


def exp_need(level):
    """从 level 升到 level+1 要多少经验（PRD 3.4：Lv1–5 每级 30、Lv5–10 每级 50、Lv10–20 每级 80、Lv20–30 每级 200）。"""
    if level < 5:
        return 30
    if level < 10:
        return 50
    if level < 20:
        return 80
    return 200


def add_exp(level, exp, gain):
    """加经验并处理连升 → (新等级, 新经验, 升了几级)。"""
    level, exp, up = int(level or 1), int(exp or 0) + int(gain or 0), 0
    while level < MAX_LEVEL and exp >= exp_need(level):
        exp -= exp_need(level)
        level += 1
        up += 1
    if level >= MAX_LEVEL:
        exp = min(exp, exp_need(MAX_LEVEL))
    return level, exp, up


STAGES = [('egg', '蛋'), ('baby', '幼崽'), ('teen', '少年'), ('adult', '成年'), ('evolved', '进化形态')]
STAGE_LABEL = dict(STAGES)


def stage_of(level, hatched=True, evolved=False):
    if not hatched:
        return 'egg'
    if evolved and level >= 25:
        return 'evolved'
    if level >= 18:
        return 'adult'
    if level >= 8:
        return 'teen'
    return 'baby'


STAGE_START = {'baby': 1, 'teen': 8, 'adult': 18, 'evolved': 25}
SLOTS = [('hat', '帽子', 1), ('clothes', '衣服', 5), ('acc', '配饰', 8), ('fx', '特效', 18), ('evo', '进化专属', 25)]
SLOT_LABEL = {k: v for k, v, _l in SLOTS}


def slots_open(level):
    return [k for k, _n, lv in SLOTS if level >= lv]


def level_skin(level):
    """等级皮肤：Lv1-4 基础色 / 5-7 ① / 8-17 ② / 18-24 ③ / 25+ 进化。返回 0..4（越高毛色越亮、越有光泽）。"""
    return 0 if level < 5 else 1 if level < 8 else 2 if level < 18 else 3 if level < 25 else 4


EVO_DIR = {'scholar': '学者型', 'active': '活力型', 'singer': '歌唱型'}


def evolution_dir(counts):
    """近 30 天打卡构成 → 进化方向（答题 / 单元测多 → 学者；运动多 → 活力；英语多 → 歌唱）。counts: {source: 次数}"""
    sch = int(counts.get('quiz', 0)) + int(counts.get('exam', 0)) + int(counts.get('lesson', 0)) + int(counts.get('homework', 0)) + int(counts.get('reading', 0))
    act = int(counts.get('sport', 0))
    sing = int(counts.get('english', 0))
    best = max((sch, 'scholar'), (act, 'active'), (sing, 'singer'))
    return best[1] if best[0] > 0 else 'scholar'


# ═══════════════════════════ 表情 / 状态 ═══════════════════════════
def expression(p, rest=False):
    """happy / normal / sad / sleep —— 四项都 ≥60 开心；任一 <30 难过；休息时间睡着。"""
    if rest:
        return 'sleep'
    if (p.get('state') or 'normal') in ('sick', 'stunted', 'hungry'):
        return 'sad'
    vals = [int(p.get(k) or 0) for k, _n in STATS]
    if min(vals) < 30:
        return 'sad'
    if min(vals) >= 60:
        return 'happy'
    return 'normal'


STATE_LABEL = {'normal': '正常', 'hungry': '饥饿', 'sick': '生病', 'stunted': '停止成长'}


def state_for_missed(missed, cur_state='normal'):
    """连续未有效打卡（开放日）→ 状态：1 天饥饿、2–3 天生病、4 天及以上停止成长。"""
    if missed >= 4:
        return 'stunted'
    if missed >= 2:
        return 'sick'
    if missed >= 1:
        return 'hungry'
    return 'normal'


def ban_days_for_missed(missed, first=3, step=2, days=2):
    """连续未打卡 → 电脑停用天数：1–2 天不停；3–4 停 2；5–6 停 4；7–8 停 6 …（阈值后台可改）。"""
    if missed < first:
        return 0
    return days + ((missed - first) // step) * days


def hearts(v):
    """幼儿模式：0~100 → 0~5 颗爱心（不显示数字）。"""
    return max(0, min(5, int(round(int(v or 0) / 20.0))))


# ═══════════════════════════ 甜头 / 里程碑 ═══════════════════════════
NEWBIE_GIFT = {'deco': ['hat_bow', 'cl_tee'], 'toys': ['ct_yarn', 'ct_ball'], 'points': 100}
NEWBIE_DOUBLE_DAYS = 7
GIFT7 = {1: {'food': 1}, 2: {'food': 2}, 3: {'toy': 1, 'food': 1}, 4: {'book': 1, 'food': 2}, 5: {'feast': 1},
         6: {'toy': 1, 'book': 1, 'soap': 1}, 7: {'feast': 1, 'stone': 1}}
STREAK_MILESTONES = [(3, '新表情：害羞捂脸'), (7, '新动作 + 补签卡 ×1'), (14, '宠物屋家具「小窝」'), (30, '专属称号 + 限定披风'), (100, '金冠 + 纪念相框')]
PROGRESS_BONUS = {'items': {'food': 1}, 'exp': 10}          # 答题比上次进步 ≥10 分


def level_reward(level):
    """每级都有奖励：偶数级送一件装扮，奇数级送 30 积分或一个收藏玩具；进入新阶段送一整套衣服。"""
    if level in (8, 18, 25):
        return {'deco': [{8: 'cl_hoodie', 18: 'cl_suit', 25: 'cl_hanfu'}[level]], 'note': '进入新成长阶段，送一整套衣服'}
    if level % 2 == 0:
        pool = [d['code'] for d in DECOS if d['slot'] in ('hat', 'acc') and not d.get('milestone') and d['level'] <= level and d['price'] <= 300]
        return {'deco': [pool[(level // 2) % len(pool)]] if pool else [], 'note': '偶数级送一件装扮'}
    if level % 4 == 1:
        return {'toys': [COLLECT_TOYS[(level // 4) % len(COLLECT_TOYS)]['code']], 'note': '奇数级送一个收藏玩具'}
    return {'points': 30, 'note': '奇数级送 30 积分'}


# ═══════════════════════════ 装扮 / 收藏玩具 / 房间 ═══════════════════════════
# slot：skin 配色皮肤 / hat / clothes / acc / fx；level 等级门槛（只有特效、金色、进化有门槛）；milestone 只能靠连续打卡
DECOS = [
    # 配色皮肤（每个物种都能用；金色 Lv18）
    dict(code='sk_sakura', slot='skin', name='樱花粉', price=200, level=0, color='#FFC6D9'),
    dict(code='sk_star', slot='skin', name='星空蓝', price=200, level=0, color='#9DB8FF'),
    dict(code='sk_mint', slot='skin', name='薄荷绿', price=200, level=0, color='#A8E6CF'),
    dict(code='sk_taro', slot='skin', name='香芋紫', price=200, level=0, color='#CDB4FF'),
    dict(code='sk_gold', slot='skin', name='金色', price=500, level=18, color='#FFD96B'),
    # 帽子
    dict(code='hat_bow', slot='hat', name='蝴蝶结发卡', price=60, level=0, color='#FF8FB1'),
    dict(code='hat_grad', slot='hat', name='学士帽', price=120, level=0, color='#3D4A66'),
    dict(code='hat_chef', slot='hat', name='厨师帽', price=100, level=0, color='#FFFFFF'),
    dict(code='hat_crown', slot='hat', name='小皇冠', price=300, level=0, color='#FFD24D'),
    dict(code='hat_straw', slot='hat', name='草帽', price=80, level=0, color='#F4D58D'),
    dict(code='hat_helmet', slot='hat', name='小头盔', price=120, level=0, color='#7FB8FF'),
    dict(code='hat_bunny', slot='hat', name='兔耳发箍', price=90, level=0, color='#FFFFFF'),
    dict(code='hat_beanie', slot='hat', name='毛线帽', price=80, level=0, color='#FF9F7A'),
    dict(code='hat_flower', slot='hat', name='小花环', price=90, level=0, color='#FFB3C6'),
    dict(code='hat_party', slot='hat', name='派对帽', price=70, level=0, color='#9B8CFF'),
    dict(code='hat_gold_crown', slot='hat', name='100 天金冠', price=0, level=0, color='#FFC93C', milestone=100),
    # 衣服
    dict(code='cl_tee', slot='clothes', name='小 T 恤', price=60, level=0, color='#7FD1FF'),
    dict(code='cl_school', slot='clothes', name='校服', price=120, level=0, color='#4A78D6'),
    dict(code='cl_space', slot='clothes', name='宇航服', price=300, level=0, color='#E9EEF7'),
    dict(code='cl_hanfu', slot='clothes', name='汉服', price=260, level=0, color='#FF8A8A'),
    dict(code='cl_soccer', slot='clothes', name='足球服', price=150, level=0, color='#3CC27A'),
    dict(code='cl_rain', slot='clothes', name='小雨衣', price=100, level=0, color='#FFD84D'),
    dict(code='cl_pajama', slot='clothes', name='星星睡衣', price=100, level=0, color='#B9A6FF'),
    dict(code='cl_hoodie', slot='clothes', name='卫衣', price=120, level=0, color='#FFA6C9'),
    dict(code='cl_suit', slot='clothes', name='小礼服', price=200, level=0, color='#2F3A55'),
    dict(code='cl_cape30', slot='clothes', name='30 天勋章披风', price=0, level=0, color='#E9514F', milestone=30),
    # 配饰
    dict(code='ac_bag', slot='acc', name='小书包', price=120, level=0, color='#FF8F6B'),
    dict(code='ac_scarf', slot='acc', name='围巾', price=80, level=0, color='#FF6B6B'),
    dict(code='ac_glasses', slot='acc', name='圆眼镜', price=80, level=0, color='#3D4A66'),
    dict(code='ac_wings', slot='acc', name='小翅膀', price=260, level=0, color='#FFFFFF'),
    dict(code='ac_bowtie', slot='acc', name='领结', price=60, level=0, color='#E9514F'),
    dict(code='ac_bell', slot='acc', name='小铃铛', price=60, level=0, color='#FFD24D'),
    dict(code='ac_flower', slot='acc', name='胸前小花', price=60, level=0, color='#FF9EC7'),
    dict(code='ac_star', slot='acc', name='星星项圈', price=100, level=0, color='#FFC93C'),
    # 特效（Lv18 起）
    dict(code='fx_stars', slot='fx', name='星星环绕', price=300, level=18, color='#FFD24D'),
    dict(code='fx_bubbles', slot='fx', name='泡泡', price=300, level=18, color='#9FDBFF'),
    dict(code='fx_sakura', slot='fx', name='樱花雨', price=360, level=18, color='#FFB3C6'),
    dict(code='fx_halo', slot='fx', name='光环', price=400, level=18, color='#FFE27A'),
    dict(code='fx_hearts', slot='fx', name='爱心飘飘', price=300, level=18, color='#FF7FA6'),
]
DECO = {d['code']: d for d in DECOS}
EARLY_LEVEL_GAP = 3                    # 差 3 级以内可以 1.5 倍积分提前兑换
EARLY_FACTOR = 1.5

COLLECT_TOYS = [dict(code='ct_' + c, name=n, icon=i, price=p) for c, n, i, p in [
    ('yarn', '毛线球', '🧶', 60), ('ball', '皮球', '⚽', 60), ('frisbee', '飞盘', '🥏', 80), ('bone', '骨头玩具', '🦴', 60),
    ('wand', '逗猫棒', '🪄', 60), ('drum', '小鼓', '🥁', 100), ('kite', '风筝', '🪁', 120), ('bubble', '泡泡机', '🫧', 100),
    ('blocks', '积木', '🧱', 120), ('skate', '滑板', '🛹', 150), ('swing', '秋千', '🎠', 200), ('train', '小火车', '🚂', 180),
    ('puzzle', '拼图', '🧩', 100), ('top', '陀螺', '🪀', 80), ('jump', '跳跳球', '🔴', 80), ('dragonfly', '竹蜻蜓', '🎐', 80),
    ('horn', '小喇叭', '📯', 100), ('slide', '滑梯', '🛝', 220), ('sand', '沙堆', '🏖️', 150), ('tramp', '蹦床', '🤸', 260)]]
CTOY = {t['code']: t for t in COLLECT_TOYS}

ROOMS = [dict(code=c, name=n, price=p, sky=s, floor=f) for c, n, p, s, f in [
    ('room_home', '梦幻小屋', 0, ('#BFDDFF', '#EEF6FF'), '#DCEBFC'),          # v3.110 默认改成截图那种浅蓝展示台（2026-11-01「背景没有截图好看」）
    ('room_forest', '森林', 200, ('#DDF7E3', '#B8EBD0'), '#9CD49B'),
    ('room_beach', '海边', 200, ('#D6F1FF', '#FFF3C9'), '#FFE2A6'),
    ('room_space', '太空', 300, ('#2B2E5A', '#5B4B8A'), '#3D3F70'),
    ('room_class', '教室', 200, ('#FFF8E1', '#E8F4FF'), '#D8B98F'),
    ('room_castle', '城堡', 300, ('#F3E8FF', '#FFE3F1'), '#D9C2F0'),
    ('room_snow', '雪山', 300, ('#EAF4FF', '#FFFFFF'), '#F4F8FF')]]
ROOM = {r['code']: r for r in ROOMS}

# ═══════════════════════════ 好表现（PRD 3.6）═══════════════════════════
PRAISE_DEFAULT = [
    dict(code='hw', name='按时完成学校作业', icon='📝', items={'food': 1}, exp=10),
    dict(code='recite', name='背诵课文 / 古诗', icon='📜', items={'book': 1}, exp=15),
    dict(code='read20', name='主动阅读 20 分钟', icon='📖', items={'book': 1}, exp=10),
    dict(code='tidy', name='整理书包 / 书桌', icon='🎒', items={'soap': 1}, exp=5),
    dict(code='chore', name='做家务、值日', icon='🧹', items={'soap': 1}, exp=10),
    dict(code='sleep', name='按时睡觉', icon='🌙', items={'toy': 1}, exp=5),
    dict(code='kind', name='主动帮忙、礼貌待人', icon='🤝', items={'toy': 1}, exp=5),
]
PRAISE_EXP_CAP = 60
PRAISE_THANKS = {'hw': '谢谢你按时写完作业！', 'recite': '你背得好流利呀！', 'read20': '今天读书真认真！', 'tidy': '谢谢你把书包整理好！',
                 'chore': '你帮家里做事，好能干！', 'sleep': '按时睡觉，明天精神满满！', 'kind': '你对别人真友善！'}

# ═══════════════════════════ 鼓励语库（预置 50 条：只夸具体行为，不说「你真聪明」）═══════════════════════════
CHEERS = [
    '今天答题好认真，我吃得饱饱的！', '你跳绳的样子真帅，我也想跳！', '英语读得真清楚，我都听懂啦！', '看完一整节课，好有耐心！',
    '谢谢你把书包整理好！', '你按时完成作业，我好开心！', '错题又做对了一道，进步看得见！', '今天比昨天多答对了几题，加油！',
    '你主动读书的样子真好看！', '我们一起坚持，明天也来看我哦！', '你洗手又刷牙，我也要干干净净！', '今天的运动做完啦，身体棒棒！',
    '你慢慢想、认真写，真棒！', '读课文声音好响亮！', '你帮妈妈做家务，好能干！', '你的字写得越来越工整啦！',
    '今天也准时来看我，好感动！', '你没有放弃那道难题，好厉害！', '一起去郊游前，先把作业写完吧！', '你把玩具收好了，房间好整齐！',
    '跟读一遍又一遍，越来越准了！', '你今天喝水了吗？我陪你一起喝！', '谢谢你喂我，我长高了一点点！', '你认真听课的样子，我都记住了！',
    '答完题再玩，安排得真好！', '你整理书桌，桌面亮晶晶！', '今天读了新故事，讲给我听好吗？', '跳绳又多跳了几个，真不错！',
    '你用心写每一笔，我看到啦！', '早点睡觉，明天我们继续冒险！', '你对妹妹（哥哥）真友好！', '你主动说谢谢，好有礼貌！',
    '连续打卡好几天了，我们一起加油！', '你遇到不会的题会去问，真会学习！', '今天背会了一首古诗，好棒！', '英语单词又记住几个啦！',
    '你把作业检查了一遍，好细心！', '谢谢你陪我玩，我心情超好！', '你洗澡后香香的，我也想洗！', '你按时起床，一整天都有精神！',
    '你做完运动还会拉伸，真专业！', '你今天说话好温柔！', '你一直坚持练习，进步好大！', '读完一本书啦，下一本读什么？',
    '你主动收拾碗筷，好贴心！', '你的计算越来越快啦！', '今天的打卡全部完成，太棒了！', '你分享了好吃的，好大方！',
    '你今天很专心，没有分神！', '明天见，我会想你的！']
CARE_LINES = ['我有点饿了，先答题吧～', '好几天没见你，我好想你！', '我生病了，打两次卡我就能好起来！', '今天还没打卡哦，一起加油！']

# ═══════════════════════════ 商城预置（PRD 5.3）═══════════════════════════
STATIONERY = [('橡皮（2 块）', 20, '🧽'), ('卡通贴纸（一张）', 20, '🌟'), ('尺子套装', 40, '📏'), ('2B 铅笔（一盒 10 支）', 50, '✏️'),
              ('修正带', 50, '🩹'), ('便利贴', 50, '🗒️'), ('中性笔（3 支）', 60, '🖊️'), ('卷笔刀', 60, '🔧'), ('荧光笔（4 色）', 70, '🖍️'),
              ('自动铅笔', 80, '✒️'), ('作业本 / 笔记本', 80, '📓'), ('书签套装', 80, '🔖'), ('超轻黏土（12 色）', 100, '🎨'),
              ('水彩笔（24 色）', 120, '🖌️'), ('跳绳（计数款）', 120, '🪢'), ('彩色铅笔（24 色）', 150, '🌈'), ('三阶魔方', 150, '🧊'),
              ('文具盒', 200, '🎁'), ('小拼装积木', 250, '🧱'), ('课外书一本（家长选）', 300, '📚')]
SNACKS = [('水果切盒', '健康', 30, '🍉'), ('酸奶', '健康', 30, '🥛'), ('海苔（小包）', '适量', 30, '🍙'), ('果冻（2 个）', '甜食', 30, '🍮'),
          ('小饼干（小包）', '适量', 40, '🍪'), ('棒棒糖', '甜食', 40, '🍭'), ('牛奶布丁', '适量', 40, '🍮'), ('坚果小包', '健康', 50, '🥜'),
          ('果干 / 山楂条', '适量', 50, '🍒'), ('小块巧克力', '甜食', 50, '🍫'), ('牛肉干（小包）', '适量', 60, '🥩'), ('薯片（小包）', '零食', 60, '🥔'),
          ('冰淇淋', '甜食', 80, '🍦'), ('奶茶 / 果汁（周末）', '甜食', 100, '🧋'), ('一次儿童套餐（家长安排）', '零食', 500, '🍔')]
PRIVILEGES = [('晚睡 15 分钟（周五、周六）', 100, '🌙'), ('和爸爸妈妈玩一局桌游', 80, '🎲'), ('选周末一顿晚饭的菜', 120, '🍲'),
              ('免做一次家务', 100, '🧺'), ('周末去公园 / 游乐场（家长安排）', 400, '🎡'), ('邀请同学来家里玩', 300, '🏠')]
PC_VOUCHERS = [(10, 100), (20, 180), (30, 250)]
CATEGORY_LABEL = {'stationery': '学习用品', 'snack': '零食', 'privilege': '家庭特权', 'book': '课外书', 'gift': '礼物',
                  'pc_time': '电脑时长', 'pet_decor': '宠物装扮', 'toy': '玩具'}
PHYSICAL = ('stationery', 'snack', 'privilege', 'book', 'gift', 'toy')
DEFAULT_STOCK = {'stationery': 5, 'snack': 3, 'privilege': 2, 'book': 1, 'gift': 3, 'toy': 3}
HEALTH_TAGS = ('健康', '适量', '甜食', '零食')

# 素材库（约 200 项：预置 + 常见学习用品 / 零食 / 玩具 / 家庭特权，按分类浏览或搜索）
_LIB_MORE = {
    'stationery': [('橡皮擦笔', 40, '✏️'), ('A4 文件夹', 30, '📁'), ('错题本', 60, '📒'), ('英语单词本', 50, '📗'), ('田字格本', 40, '📔'),
                   ('拼音本', 40, '📕'), ('计算器', 150, '🧮'), ('圆规', 60, '📐'), ('量角器', 30, '📐'), ('三角尺', 30, '📐'), ('剪刀（儿童款）', 50, '✂️'),
                   ('胶棒', 20, '🧴'), ('双面胶', 20, '🩹'), ('订书机', 80, '📎'), ('回形针一盒', 20, '📎'), ('笔袋', 120, '👝'), ('台历', 80, '📅'),
                   ('印章套装', 100, '🔖'), ('马克笔（12 色）', 120, '🖍️'), ('油画棒', 80, '🖍️'), ('素描本', 80, '📓'), ('手账本', 120, '📔'),
                   ('钢笔', 150, '🖋️'), ('墨囊一盒', 40, '🖋️'), ('字帖', 60, '📜'), ('放大镜', 80, '🔍'), ('地球仪', 300, '🌏'), ('小台灯', 400, '💡'),
                   ('书立', 80, '📚'), ('姓名贴', 60, '🏷️'), ('水杯', 150, '🥤'), ('书包挂件', 60, '🎐'), ('橡皮泥工具', 60, '🛠️'), ('折纸套装', 60, '🦢'),
                   ('拼音卡片', 80, '🔤'), ('数字卡片', 80, '🔢'), ('英语绘本', 200, '📘'), ('科普绘本', 200, '📙'), ('字典', 250, '📖'), ('小白板', 150, '🧾')],
    'snack': [('香蕉', 20, '🍌'), ('苹果', 20, '🍎'), ('小番茄一盒', 30, '🍅'), ('玉米棒', 30, '🌽'), ('烤红薯', 30, '🍠'), ('鲜榨橙汁', 60, '🍊'),
              ('小蛋糕', 60, '🧁'), ('甜甜圈', 60, '🍩'), ('爆米花', 50, '🍿'), ('棉花糖', 40, '🍬'), ('软糖', 40, '🍬'), ('饭团', 40, '🍙'),
              ('寿司小份', 80, '🍣'), ('奶酪棒', 40, '🧀'), ('小面包', 30, '🥐'), ('华夫饼', 50, '🧇'), ('蛋挞', 50, '🥧'), ('芒果干', 50, '🥭'),
              ('葡萄干', 30, '🍇'), ('核桃', 50, '🌰'), ('豆浆', 20, '🥛'), ('鸡蛋仔', 60, '🧇'), ('冰糖葫芦', 50, '🍡'), ('西瓜一块', 30, '🍉')],
    'toy': [('拼图 100 片', 150, '🧩'), ('乐高小盒', 300, '🧱'), ('遥控小车', 500, '🚗'), ('毛绒玩偶', 300, '🧸'), ('飞盘', 80, '🥏'),
            ('泡泡水', 50, '🫧'), ('风筝', 150, '🪁'), ('溜溜球', 80, '🪀'), ('弹力球', 40, '🔴'), ('跳棋', 120, '🎲'), ('五子棋', 100, '⚫'),
            ('飞行棋', 100, '🎲'), ('扑克牌', 40, '🃏'), ('画板', 200, '🖼️'), ('沙画套装', 120, '🏖️'), ('积木大盒', 400, '🧱'),
            ('磁力片', 300, '🧲'), ('小提琴贴纸', 30, '🎻'), ('口琴', 150, '🎵'), ('水枪', 80, '🔫'), ('篮球', 200, '🏀'), ('足球', 200, '⚽'),
            ('羽毛球拍', 200, '🏸'), ('跳绳（彩色）', 60, '🪢'), ('呼啦圈', 100, '⭕'), ('轮滑护具', 300, '🛼'), ('魔术道具', 150, '🎩'),
            ('科学实验盒', 300, '🧪'), ('望远镜（儿童）', 400, '🔭'), ('指尖陀螺', 50, '🌀')],
    'privilege': [('选一部周末电影', 150, '🎬'), ('周末多玩 30 分钟户外', 100, '🌳'), ('当一天「小家长」', 300, '👑'), ('点一首睡前故事', 50, '📖'),
                  ('早餐自己点菜', 80, '🍳'), ('和爸爸去钓鱼（家长安排）', 400, '🎣'), ('周末野餐（家长安排）', 400, '🧺'), ('去图书馆借书', 100, '🏛️'),
                  ('洗澡多玩 10 分钟水', 50, '🛁'), ('和妈妈一起做蛋糕', 200, '🎂'), ('给房间换个布置', 200, '🛋️'), ('晚饭后散步选路线', 50, '🚶')],
    'book': [('童话故事书', 200, '📕'), ('漫画科普', 250, '📗'), ('百科全书（儿童）', 400, '📘'), ('古诗绘本', 200, '📙'), ('英语分级读物', 250, '📒'),
             ('数学思维书', 250, '📓'), ('恐龙图鉴', 300, '🦕'), ('宇宙图鉴', 300, '🪐'), ('动物百科', 300, '🦁'), ('成语故事', 200, '📜')],
}


def shop_presets():
    """开箱即有：20 学习用品 + 15 零食 + 6 家庭特权 + 3 电脑时长券（都带图片）。"""
    out = []
    for i, (n, p, ic) in enumerate(STATIONERY):
        cat = 'book' if n.startswith('课外书') else 'stationery'
        out.append(dict(category=cat, name=n, price=p, icon=ic, stock=DEFAULT_STOCK[cat], sort=i))
    for i, (n, tag, p, ic) in enumerate(SNACKS):
        out.append(dict(category='snack', name=n, price=p, icon=ic, health=tag, stock=DEFAULT_STOCK['snack'], sort=100 + i))
    for i, (n, p, ic) in enumerate(PRIVILEGES):
        out.append(dict(category='privilege', name=n, price=p, icon=ic, stock=DEFAULT_STOCK['privilege'], sort=200 + i))
    for i, (m, p) in enumerate(PC_VOUCHERS):
        out.append(dict(category='pc_time', name='开电脑 %d 分钟' % m, price=p, icon='⏰', minutes=m, stock=None, sort=300 + i))
    return out


def library():
    """内置商品素材库：预置 + 扩充，每项 {category, name, price, icon, keywords}。"""
    seen, out = set(), []
    for it in shop_presets():
        if it['category'] == 'pc_time':
            continue
        out.append(dict(category=it['category'], name=it['name'], price=it['price'], icon=it['icon'], health=it.get('health', '')))
        seen.add(it['name'])
    for cat, rows in _LIB_MORE.items():
        for n, p, ic in rows:
            if n in seen:
                continue
            seen.add(n)
            out.append(dict(category=cat, name=n, price=p, icon=ic, health=('健康' if cat == 'snack' and ic in '🍌🍎🍅🌽🍠🍊🥛🍇🌰🍉' else ('甜食' if cat == 'snack' and ic in '🧁🍩🍬🍡🧇🥧' else ('适量' if cat == 'snack' else '')))))
    for i, it in enumerate(out):
        it['id'] = i + 1
        it['keywords'] = it['name']
    return out


def guess_from_name(name, lib=None):
    """按名字（文件名 / AI 识别出的名字）在素材库里找最像的 → (素材, 把握 0~1)。"""
    nm = (name or '').strip().lower()
    if not nm:
        return None, 0.0
    best, sc = None, 0.0
    for it in (lib or library()):
        k = it['name'].lower()
        core = k.split('（')[0].split('(')[0].strip()
        if nm == k or nm == core:
            return it, 1.0
        s = 0.0
        if core and (core in nm or nm in core):
            s = 0.85 * min(len(core), len(nm)) / max(len(core), len(nm)) + 0.15
        else:
            common = len(set(core) & set(nm))
            s = common / float(max(len(set(core)), 1)) * 0.6
        if s > sc:
            best, sc = it, s
    return best, round(sc, 2)


# ═══════════════════════════ 零食 / 实物限制 ═══════════════════════════
SNACK_RULES = {'daily_max': 2, 'weekly_sweet_max': 5, 'sweet_after': '19:30', 'healthy_discount': 0.9}
REPEAT_DAYS = 7


def snack_check(item, now, today_snacks, week_sweets, rules=None):
    """零食限制 → (能不能兑, 原因)。today_snacks 今天已兑零食件数；week_sweets 本周「甜食 / 零食」件数。"""
    r = dict(SNACK_RULES, **(rules or {}))
    if item.get('category') != 'snack':
        return True, ''
    if today_snacks >= int(r['daily_max']):
        return False, '今天已经换了 %d 件零食啦，明天再来～' % today_snacks
    tag = item.get('health') or ''
    if tag in ('甜食', '零食') and week_sweets >= int(r['weekly_sweet_max']):
        return False, '这周甜食和零食已经换了 %d 件，换个健康的吧～' % week_sweets
    if tag == '甜食' and now.strftime('%H:%M') >= str(r['sweet_after']):
        return False, '%s 以后不能换甜食啦，保护牙齿～' % r['sweet_after']
    return True, ''


def snack_price(item, rules=None):
    r = dict(SNACK_RULES, **(rules or {}))
    if item.get('category') == 'snack' and (item.get('health') or '') == '健康':
        return int(math.ceil(int(item.get('price') or 0) * float(r['healthy_discount'])))
    return int(item.get('price') or 0)


# ═══════════════════════════ 电脑时长券（PRD 5.4）═══════════════════════════
VOUCHER_RULES = {'gap_min': 30, 'daily_uses': 2, 'daily_minutes': 30, 'weekly_buy': 5, 'start': '08:00', 'end': '20:30', 'valid_days': 7}


def voucher_check(now, uses_today, minutes_today, last_end, rules=None, banned=False, resume=False):
    """开始使用一张券前的检查 → (能不能用, 原因, 今天还能用几分钟)。
    uses_today 今天已用次数（同一张券续用不算新次数 → resume=True 时不查次数和间隔）；minutes_today 今天已用分钟；last_end 上次结束时间。"""
    r = dict(VOUCHER_RULES, **(rules or {}))
    if banned:
        return False, '电脑停用期间不能用时长券（打卡可以照常做）', 0
    hm = now.strftime('%H:%M')
    if hm < r['start'] or hm >= r['end']:
        return False, '时长券只能在 %s–%s 使用' % (r['start'], r['end']), 0
    left = int(r['daily_minutes']) - int(minutes_today)
    if left <= 0:
        return False, '今天的时长券已经用满 %d 分钟了' % int(r['daily_minutes']), 0
    if not resume:
        if uses_today >= int(r['daily_uses']):
            return False, '今天已经用了 %d 次时长券（每天最多 %d 次）' % (uses_today, int(r['daily_uses'])), 0
        if last_end and (now - last_end).total_seconds() < int(r['gap_min']) * 60:
            nxt = last_end + timedelta(minutes=int(r['gap_min']))
            return False, '两次使用要隔 %d 分钟，%s 以后再用' % (int(r['gap_min']), nxt.strftime('%H:%M')), 0
    end_dt = datetime.combine(now.date(), datetime.strptime(r['end'], '%H:%M').time())
    left = min(left, max(0, int((end_dt - now).total_seconds() // 60)))
    if left <= 0:
        return False, '快到 %s 了，今天不能再用' % r['end'], 0
    return True, '', left


# ═══════════════════════════ 每周合作目标模板（PRD 5.2，只显示合计）═══════════════════════════
COOP_TEMPLATES = [('days', '本周两人合计打卡 %d 天', 10), ('sport', '一起完成 %d 次运动打卡', 6), ('quiz90', '合计 %d 次答题 90 分以上', 5),
                  ('praise', '合计获得 %d 次好表现', 8)]


def coop_for_week(monday):
    i = (monday.toordinal() // 7) % len(COOP_TEMPLATES)
    c, t, n = COOP_TEMPLATES[i]
    return {'kind': c, 'title': t % n, 'target': n}


# ═══════════════════════════ 节假日（法定节假日自动标记为不衰减日；家长可补）═══════════════════════════
HOLIDAYS = {
    2026: ['01-01', '01-02', '01-03', '02-15', '02-16', '02-17', '02-18', '02-19', '02-20', '02-21', '02-22', '02-23', '04-04', '04-05', '04-06',
           '05-01', '05-02', '05-03', '05-04', '05-05', '06-19', '06-20', '06-21', '09-25', '09-26', '09-27', '10-01', '10-02', '10-03',
           '10-04', '10-05', '10-06', '10-07'],
    2027: ['01-01', '01-02', '01-03', '02-05', '02-06', '02-07', '02-08', '02-09', '02-10', '02-11', '04-04', '04-05', '04-06',
           '05-01', '05-02', '05-03', '05-04', '05-05', '06-09', '06-10', '06-11', '09-15', '09-16', '09-17', '10-01', '10-02', '10-03',
           '10-04', '10-05', '10-06', '10-07'],
}


def is_holiday(d):
    return d.strftime('%m-%d') in HOLIDAYS.get(d.year, [])


# ═══════════════════════════ 画图：基本图形 → SVG / PNG ═══════════════════════════
def _lighten(hexc, k):
    """颜色变亮（k>0）/ 变暗（k<0），k ∈ [-1, 1]。"""
    h = hexc.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    if k >= 0:
        r, g, b = [int(c + (255 - c) * k) for c in (r, g, b)]
    else:
        r, g, b = [int(c * (1 + k)) for c in (r, g, b)]
    return '#%02X%02X%02X' % (max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)))


def _rgb(hexc, a=255):
    h = hexc.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def _qpts(p0, p1, p2, n=12):
    """二次贝塞尔取点（折线近似），嘴巴、尾巴弧线用。"""
    out = []
    for i in range(n + 1):
        t = i / float(n)
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        out.append((round(x, 1), round(y, 1)))
    return out


def _ell_pts(cx, cy, rx, ry, rot=0.0, n=40):
    a = math.radians(rot)
    ca, sa = math.cos(a), math.sin(a)
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        out.append((round(cx + x * ca - y * sa, 1), round(cy + x * sa + y * ca, 1)))
    return out


class Fig:
    """一组基本图形。g = 动画分组（body / eyes / tail / fx），SVG 里同组包一个 <g class>，PNG 里忽略。"""

    def __init__(self):
        self.items = []

    def ell(self, cx, cy, rx, ry, fill, stroke=None, sw=0, rot=0, g='body', op=1.0):
        self.items.append(('ell', g, dict(cx=cx, cy=cy, rx=rx, ry=ry, fill=fill, stroke=stroke, sw=sw, rot=rot, op=op)))

    def poly(self, pts, fill, stroke=None, sw=0, g='body', op=1.0):
        self.items.append(('poly', g, dict(pts=pts, fill=fill, stroke=stroke, sw=sw, op=op)))

    def line(self, pts, stroke, sw=3, g='body', op=1.0):
        self.items.append(('line', g, dict(pts=pts, stroke=stroke, sw=sw, op=op)))

    # —— SVG ——
    def svg_inner(self):
        out, cur = [], None
        for kind, g, a in self.items:
            if g != cur:
                if cur is not None:
                    out.append('</g>')
                out.append('<g class="pg-%s">' % g)
                cur = g
            op = (' opacity="%.2f"' % a['op']) if a.get('op', 1) < 1 else ''
            st = (' stroke="%s" stroke-width="%s"' % (a['stroke'], a['sw'])) if a.get('stroke') else ''
            if kind == 'ell':
                tr = (' transform="rotate(%s %s %s)"' % (a['rot'], a['cx'], a['cy'])) if a['rot'] else ''
                out.append('<ellipse cx="%s" cy="%s" rx="%s" ry="%s" fill="%s"%s%s%s/>' % (a['cx'], a['cy'], a['rx'], a['ry'], a['fill'], st, tr, op))
            elif kind == 'poly':
                out.append('<polygon points="%s" fill="%s"%s stroke-linejoin="round"%s/>' % (' '.join('%s,%s' % p for p in a['pts']), a['fill'], st, op))
            else:
                out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round"%s/>'
                           % (' '.join('%s,%s' % p for p in a['pts']), a['stroke'], a['sw'], op))
        if cur is not None:
            out.append('</g>')
        return ''.join(out)

    # —— PNG（Pillow，4 倍超采样抗锯齿）——
    def draw(self, img, ox=0, oy=0, scale=1.0):
        from PIL import Image, ImageDraw
        W, H = img.size
        ss = 3
        layer = Image.new('RGBA', (W * ss, H * ss), (0, 0, 0, 0))
        d = ImageDraw.Draw(layer)
        k = scale * ss

        def P(x, y):
            return ((ox + x * scale) * ss, (oy + y * scale) * ss)
        for kind, _g, a in self.items:
            alpha = int(255 * a.get('op', 1))
            if alpha < 255:                                  # 半透明：画在单独一层再叠上去（ImageDraw 直接画是「替换」不是「混合」）
                tmp = Image.new('RGBA', layer.size, (0, 0, 0, 0))
                _sub = Fig()
                _sub.items = [(kind, _g, dict(a, op=1.0))]
                _sub._raw(ImageDraw.Draw(tmp), P, k)
                r_, g_, b_, a_ = tmp.split()
                a_ = a_.point(lambda v, _al=alpha: v * _al // 255)
                tmp.putalpha(a_)
                layer.alpha_composite(tmp)
                continue
            self._raw1(d, P, k, kind, a, alpha)
        layer = layer.resize((W, H), Image.LANCZOS)
        img.alpha_composite(layer)
        return img

    def _raw(self, d, P, k):
        for kind, _g, a in self.items:
            self._raw1(d, P, k, kind, a, 255)

    @staticmethod
    def _raw1(d, P, k, kind, a, alpha):
        if True:
            if kind == 'ell':
                if a['rot']:
                    pts = [P(x, y) for x, y in _ell_pts(a['cx'], a['cy'], a['rx'], a['ry'], a['rot'])]
                    if a.get('stroke'):
                        d.polygon(pts, fill=_rgb(a['stroke'], alpha))
                        inner = [P(x, y) for x, y in _ell_pts(a['cx'], a['cy'], max(0.5, a['rx'] - a['sw'] / 2.0), max(0.5, a['ry'] - a['sw'] / 2.0), a['rot'])]
                        d.polygon(inner, fill=_rgb(a['fill'], alpha))
                    else:
                        d.polygon(pts, fill=_rgb(a['fill'], alpha))
                else:
                    x0, y0 = P(a['cx'] - a['rx'], a['cy'] - a['ry'])
                    x1, y1 = P(a['cx'] + a['rx'], a['cy'] + a['ry'])
                    d.ellipse([x0, y0, x1, y1], fill=_rgb(a['fill'], alpha),
                              outline=_rgb(a['stroke'], alpha) if a.get('stroke') else None, width=int(max(1, a['sw'] * k)) if a.get('stroke') else 0)
            elif kind == 'poly':
                pts = [P(x, y) for x, y in a['pts']]
                d.polygon(pts, fill=_rgb(a['fill'], alpha))
                if a.get('stroke'):
                    d.line(pts + [pts[0]], fill=_rgb(a['stroke'], alpha), width=int(max(1, a['sw'] * k)), joint='curve')
            else:
                pts = [P(x, y) for x, y in a['pts']]
                w = int(max(1, a['sw'] * k))
                d.line(pts, fill=_rgb(a['stroke'], alpha), width=w, joint='curve')
                r = w / 2.0
                for x, y in (pts[0], pts[-1]):
                    d.ellipse([x - r, y - r, x + r, y + r], fill=_rgb(a['stroke'], alpha))


OUTLINE = '#5A4A5E'          # 统一的柔和描边色（不用纯黑，更萌）


def pet_fig(code, stage='baby', expr='normal', equip=None, state='normal', lvskin=0, evo='', fig=None, skin_color=None):
    """拼一只宠物（200×200 坐标）。equip = {slot: 装扮编码}。"""
    s = species(code)
    f = fig or Fig()
    eq = equip or {}
    body = skin_color or (get_deco(eq.get('skin') or '') or {}).get('color') or s['body']
    if lvskin:
        body = _lighten(body, 0.05 * lvskin) if body.upper() not in ('#FFFFFF',) else body
    belly, acc = s['belly'], s['accent']
    if stage == 'egg':
        _egg(f, s)
        return f
    sc = {'baby': 0.86, 'teen': 0.94, 'adult': 1.0, 'evolved': 1.04}.get(stage, 0.9)
    cx, base = 100.0, 178.0

    def S(v):
        return v * sc
    hy = base - S(96)                      # 头中心
    by = base - S(36)                      # 身体中心
    hr, hry = S(54), S(47)
    br, bry = S(40), S(33)
    # —— 特效（身后）——
    fx = eq.get('fx')
    if s.get('fx') and stage in ('adult', 'evolved'):
        _myth_fx(f, s['fx'], cx, hy, sc)
    if fx and (get_deco(fx) or {}).get('code') == 'fx_halo':
        f.ell(cx, hy - hry - S(10), S(30), S(7), '#FFFFFF', (get_deco(fx) or {}).get('color') or '#FFE27A', 4, g='fx', op=0.9)
    if eq.get('acc') == 'ac_wings' or s['ears'] == 'crest' or s['code'] in ('phoenix', 'vermilion', 'duck'):
        wc = '#FFFFFF' if eq.get('acc') == 'ac_wings' else _lighten(body, -0.08)
        for sgn in (-1, 1):
            f.ell(cx + sgn * S(48), by - S(8), S(26), S(15), wc, OUTLINE, 2.4, rot=sgn * -30, g='tail')
    # —— 尾巴（身后）——
    _tail(f, s, cx, by, sc, body, acc)
    # —— 身体 + 四肢 ——
    for sgn in (-1, 1):                                         # 脚
        f.ell(cx + sgn * S(20), base - S(4), S(13), S(8), body, OUTLINE, 2.4)
    f.ell(cx, by, br, bry, body, OUTLINE, 2.6)
    f.ell(cx, by + S(5), br * 0.62, bry * 0.66, belly)
    if s['extra'] == 'spots':
        for dx, dy, r in ((-22, -6, 4), (20, -10, 3.5), (-16, 10, 3), (24, 6, 3.5)):
            f.ell(cx + S(dx), by + S(dy), S(r), S(r), '#FFFFFF', op=0.9)
    if s['extra'] == 'shell':
        f.ell(cx, by - S(2), br * 0.95, bry * 0.85, acc, OUTLINE, 2.2)
        for dx, dy in ((0, -10), (-14, 2), (14, 2), (0, 12)):
            f.ell(cx + S(dx), by + S(dy), S(8), S(6), _lighten(acc, 0.25))
    # 衣服
    cl = eq.get('clothes')
    if cl and get_deco(cl):
        _clothes(f, get_deco(cl), cx, by, br, bry, sc)
    for sgn in (-1, 1):                                         # 小手
        f.ell(cx + sgn * S(37), by - S(2), S(10), S(13), body, OUTLINE, 2.4, rot=sgn * 25)
    # —— 耳朵（头后面那部分）——
    _ears(f, s, cx, hy, hr, hry, sc, body, acc, back=True)
    # —— 头 ——
    f.ell(cx, hy, hr, hry, body, OUTLINE, 2.8)
    _face_pattern(f, s, cx, hy, hr, hry, sc, body, acc, belly)
    _ears(f, s, cx, hy, hr, hry, sc, body, acc, back=False)
    # —— 五官 ——
    _face(f, s, cx, hy, sc, expr, state)
    # —— 配饰 / 帽子 ——
    ac = eq.get('acc')
    if ac and get_deco(ac):
        _acc(f, get_deco(ac), cx, hy, by, hry, bry, sc)
    if state == 'sick':
        f.poly([(cx - S(22), hy - hry + S(4)), (cx + S(22), hy - hry + S(4)), (cx + S(18), hy - hry + S(18)), (cx - S(18), hy - hry + S(18))],
               '#BFE6FF', OUTLINE, 2, g='fx')                    # 头上的冰袋
        f.line([(cx - S(12), hy - hry + S(11)), (cx + S(12), hy - hry + S(11))], '#FFFFFF', 2.5, g='fx')
    hat = eq.get('hat')
    if hat and get_deco(hat) and state != 'sick':
        _hat(f, get_deco(hat), cx, hy, hry, sc, s['ears'])
    if stage == 'evolved':
        _evo_mark(f, evo, cx, hy, hry, by, sc)
    if fx and get_deco(fx) and get_deco(fx)['code'] != 'fx_halo':
        _fx(f, get_deco(fx), cx, hy, sc)
    if state == 'stunted':
        f.ell(cx, by + S(10), S(70), S(80), '#9AA3B2', g='fx', op=0.18)
    if expr == 'sleep':
        for i, (dx, dy, z) in enumerate(((44, -40, 7), (54, -54, 9), (66, -70, 11))):
            x0, y0 = cx + S(dx), hy + S(dy)
            f.line([(x0, y0), (x0 + z, y0), (x0, y0 + z), (x0 + z, y0 + z)], '#8FA3D9', 2.4, g='fx')
    return f


def _egg(f, s):
    f.ell(100, 180, 38, 7, '#000000', op=0.08)
    f.ell(100, 118, 50, 62, s['belly'] if s['belly'] != '#FFFFFF' else '#FFF8EE', OUTLINE, 3)
    for dx, dy, r in ((-18, 98, 10), (16, 128, 13), (-10, 148, 8), (22, 92, 7)):
        f.ell(100 + dx, dy, r, r * 0.8, s['body'] if s['body'] != '#FFFFFF' else s['accent'])
    f.line([(76, 112), (86, 104), (94, 114), (104, 104), (114, 114), (124, 106)], OUTLINE, 2.4, op=0.55)
    f.ell(82, 92, 6, 10, '#FFFFFF', op=0.7, rot=20)


def _ears(f, s, cx, hy, hr, hry, sc, body, acc, back):
    S = lambda v: v * sc  # noqa: E731
    e = s['ears']
    top = hy - hry
    if back:
        if s['extra'] == 'mane2':                                 # 小狮子：头后一圈鬃毛
            for i in range(12):
                a = 2 * math.pi * i / 12
                f.ell(cx + math.cos(a) * hr * 0.98, hy + math.sin(a) * hry * 0.98, S(16), S(16), acc, OUTLINE, 2)
        if s['extra'] == 'spikes':                                # 小刺猬：头顶后面一排软刺
            for i in range(7):
                a = math.pi * (1.05 + 0.9 * i / 6.0)
                x0, y0 = cx + math.cos(a) * hr * 0.9, hy + math.sin(a) * hry * 0.9
                x1, y1 = cx + math.cos(a) * hr * 1.45, hy + math.sin(a) * hry * 1.45
                f.poly([(x0 - S(8) * math.sin(a), y0 + S(8) * math.cos(a)), (x1, y1), (x0 + S(8) * math.sin(a), y0 - S(8) * math.cos(a))], acc, OUTLINE, 2)
        if e in ('cat', 'pointy', 'bigpointy'):
            big = {'cat': 1.0, 'pointy': 1.05, 'bigpointy': 1.3}[e]
            for sgn in (-1, 1):
                x0 = cx + sgn * S(40)
                f.poly([(x0 - sgn * S(18), top + S(18)), (x0 + sgn * S(8 * big), top - S(22 * big)), (x0 + sgn * S(16), top + S(24))], body, OUTLINE, 2.6)
                f.poly([(x0 - sgn * S(8), top + S(16)), (x0 + sgn * S(6 * big), top - S(12 * big)), (x0 + sgn * S(10), top + S(18))], acc if e != 'cat' or s['code'] != 'ragdoll' else '#FFC7D1')
        elif e in ('round', 'koala', 'tiger'):
            rr = S(24) if e == 'koala' else S(17)
            for sgn in (-1, 1):
                f.ell(cx + sgn * S(42), top + S(10), rr, rr, body, OUTLINE, 2.6)
                f.ell(cx + sgn * S(42), top + S(12), rr * 0.55, rr * 0.55, acc if e == 'koala' else _lighten(acc, 0.3) if s['code'] != 'redpanda' else '#FFFFFF')
        elif e == 'bunny':
            for sgn in (-1, 1):
                f.ell(cx + sgn * S(20), top - S(22), S(12), S(34), body, OUTLINE, 2.6, rot=sgn * 12)
                f.ell(cx + sgn * S(20), top - S(20), S(6), S(25), acc, rot=sgn * 12)
        elif e == 'pig':
            for sgn in (-1, 1):
                f.poly([(cx + sgn * S(26), top + S(12)), (cx + sgn * S(48), top - S(10)), (cx + sgn * S(50), top + S(20))], body, OUTLINE, 2.6)
        elif e == 'alpaca':
            for sgn in (-1, 1):
                f.ell(cx + sgn * S(36), top - S(6), S(9), S(20), body, OUTLINE, 2.4, rot=sgn * 20)
        elif e in ('unicorn', 'qilin', 'dragon', 'pixiu'):
            for sgn in (-1, 1):
                f.ell(cx + sgn * S(44), top + S(14), S(10), S(16), body, OUTLINE, 2.4, rot=sgn * 50)
        elif e == 'crest':
            for i, (dx, h) in enumerate(((-12, 26), (0, 34), (12, 26))):
                f.ell(cx + S(dx), top - S(h / 2.0), S(6), S(h / 2.0 + 4), acc, OUTLINE, 2, rot=dx * 1.5)
        return
    # —— 前面的部分（角、头顶毛、羽冠）——
    if e == 'unicorn':
        f.poly([(cx - S(9), top + S(6)), (cx, top - S(30)), (cx + S(9), top + S(6))], '#FFE27A', OUTLINE, 2.4)
        f.line([(cx - S(5), top - S(2)), (cx + S(5), top - S(6))], '#F5B83D', 2)
        f.line([(cx - S(3), top - S(12)), (cx + S(4), top - S(16))], '#F5B83D', 2)
    elif e in ('qilin', 'pixiu'):
        offs = (0,) if e == 'pixiu' else (-1, 1)
        for sgn in offs:
            x0 = cx + sgn * S(16)
            f.poly([(x0 - S(6), top + S(6)), (x0 + sgn * S(4), top - S(20)), (x0 + S(6), top + S(6))], acc, OUTLINE, 2.2)
    elif e == 'dragon':
        for sgn in (-1, 1):
            x0 = cx + sgn * S(18)
            f.line([(x0, top + S(4)), (x0 + sgn * S(6), top - S(16)), (x0 + sgn * S(14), top - S(26))], '#FFE9A8', 5)
            f.line([(x0 + sgn * S(6), top - S(14)), (x0 + sgn * S(16), top - S(14))], '#FFE9A8', 4)
    elif e == 'alpaca':
        for dx, dy, r in ((-14, 2, 14), (0, -4, 16), (14, 2, 14)):
            f.ell(cx + S(dx), top + S(dy) + S(6), S(r), S(r * 0.8), '#FFFFFF', OUTLINE, 2)
    elif e == 'tuft':
        f.line([(cx, top + S(4)), (cx - S(4), top - S(12)), (cx + S(6), top - S(18))], OUTLINE, 3)
    if s['extra'] == 'mane':
        for i, c in enumerate(('#FFB3C6', '#C9A8FF', '#9FDBFF')):
            f.ell(cx + S(30 + i * 6), top + S(12 + i * 12), S(11), S(16), c, rot=30)


def _face_pattern(f, s, cx, hy, hr, hry, sc, body, acc, belly):
    S = lambda v: v * sc  # noqa: E731
    x = s['extra']
    if x == 'mask':                                             # 布偶猫：脸中间浅、两侧深
        for sgn in (-1, 1):
            f.ell(cx + sgn * S(30), hy - S(6), S(20), S(24), acc, op=0.45)
        f.ell(cx, hy + S(14), S(24), S(18), '#FFFFFF')
    elif x == 'stripe':
        for dx in (-12, 0, 12):
            f.line([(cx + S(dx), hy - hry + S(4)), (cx + S(dx * 0.7), hy - hry + S(16))], acc, 4)
    elif x == 'tigerstripe':
        for dx in (-12, 0, 12):
            f.line([(cx + S(dx), hy - hry + S(4)), (cx + S(dx * 0.7), hy - hry + S(16))], acc, 4)
        for sgn in (-1, 1):
            f.line([(cx + sgn * S(52), hy - S(4)), (cx + sgn * S(40), hy)], acc, 3.5)
    elif x == 'redmask':
        for sgn in (-1, 1):
            f.ell(cx + sgn * S(22), hy - S(16), S(9), S(6), '#FFFFFF')
            f.ell(cx + sgn * S(26), hy + S(14), S(16), S(12), '#FFFFFF')
    elif x in ('muzzle', 'fluff'):
        f.ell(cx, hy + S(16), S(26), S(18), '#FFFFFF' if body.upper() != '#FFFFFF' else '#FFF8F0')
    elif x == 'cheek':
        for sgn in (-1, 1):
            f.ell(cx + sgn * S(34), hy + S(14), S(18), S(14), belly)
    elif x == 'scale':
        f.ell(cx, hy + S(16), S(24), S(16), belly)
    if s['code'] == 'penguin':
        f.ell(cx, hy + S(8), S(40), S(34), '#FFFFFF')


def _face(f, s, cx, hy, sc, expr, state):
    S = lambda v: v * sc  # noqa: E731
    ey, ex = hy + S(2), S(20)
    eye_c = s.get('eye') or '#3B2F3F'
    if expr in ('happy',):
        for sgn in (-1, 1):
            x0 = cx + sgn * ex
            f.line(_qpts((x0 - S(9), ey + S(3)), (x0, ey - S(9)), (x0 + S(9), ey + S(3)), 8), '#3B2F3F', 3.6, g='eyes')
    elif expr == 'sleep' or state == 'sick':
        for sgn in (-1, 1):
            x0 = cx + sgn * ex
            f.line(_qpts((x0 - S(9), ey - S(1)), (x0, ey + S(6)), (x0 + S(9), ey - S(1)), 8), '#3B2F3F', 3.4, g='eyes')
    else:
        for sgn in (-1, 1):
            x0 = cx + sgn * ex
            f.ell(x0, ey, S(10), S(11.5), eye_c if eye_c != '#3B2F3F' else '#3B2F3F', g='eyes')
            if eye_c != '#3B2F3F':
                f.ell(x0, ey + S(1), S(5.5), S(6.5), '#2B2238', g='eyes')
            f.ell(x0 + S(3.5), ey - S(4.5), S(4), S(4.2), '#FFFFFF', g='eyes')
            f.ell(x0 - S(3.5), ey + S(4), S(1.8), S(1.8), '#FFFFFF', g='eyes')
        if expr == 'sad':
            for sgn in (-1, 1):
                x0 = cx + sgn * ex
                f.line([(x0 - sgn * S(10), ey - S(16)), (x0 + sgn * S(4), ey - S(13))], '#3B2F3F', 2.6, g='eyes')
            f.ell(cx + ex + S(8), ey + S(12), S(3.2), S(5), '#8CCBFF', g='eyes')
    # 腮红
    for sgn in (-1, 1):
        f.ell(cx + sgn * S(34), hy + S(16), S(9), S(5.5), '#FF9FB3', op=0.75)
    # 鼻子 / 嘴 / 喙
    my = hy + S(18)
    x = s['extra']
    if x in ('beak', 'beak_pen'):
        f.poly([(cx - S(9), my - S(5)), (cx + S(9), my - S(5)), (cx, my + S(5))], s['accent'] if x == 'beak' else '#FFB03B', OUTLINE, 2)
    elif x == 'snout':
        f.ell(cx, my - S(2), S(12), S(8.5), '#FFA7B8', OUTLINE, 2)
        f.ell(cx - S(4), my - S(2), S(2), S(2.6), '#C9667A')
        f.ell(cx + S(4), my - S(2), S(2), S(2.6), '#C9667A')
    elif x == 'nose':
        f.ell(cx, my - S(6), S(9), S(7), '#4A4458')
    else:
        f.ell(cx, my - S(6), S(4.2), S(3), '#E8798E' if s['code'] not in ('samoyed', 'shiba', 'corgi', 'fox') else '#3B2F3F')
    if x not in ('beak', 'beak_pen'):
        if expr == 'happy':
            f.poly(_qpts((cx - S(8), my - S(1)), (cx, my + S(11)), (cx + S(8), my - S(1)), 8), '#FF7F98', OUTLINE, 2)
        elif expr == 'sad':
            f.line(_qpts((cx - S(7), my + S(4)), (cx, my - S(2)), (cx + S(7), my + S(4)), 8), '#3B2F3F', 2.6)
        elif expr == 'sleep':
            f.ell(cx, my + S(2), S(3), S(2.4), '#3B2F3F')
        else:
            f.line([(cx - S(8), my), (cx - S(4), my + S(3)), (cx, my), (cx + S(4), my + S(3)), (cx + S(8), my)], '#3B2F3F', 2.4)
    if x in ('whisker', 'whisker_long'):
        L = 22 if x == 'whisker' else 34
        for sgn in (-1, 1):
            f.line([(cx + sgn * S(14), my - S(2)), (cx + sgn * S(14 + L), my - S(6))], '#7A6A80', 1.8)
            f.line([(cx + sgn * S(14), my + S(2)), (cx + sgn * S(14 + L), my + S(4))], '#7A6A80', 1.8)


def _tail(f, s, cx, by, sc, body, acc):
    S = lambda v: v * sc  # noqa: E731
    t = s['tail']
    x0, y0 = cx + S(34), by + S(6)
    if t == 'cat':
        f.line(_qpts((x0, y0), (x0 + S(40), y0 + S(4)), (x0 + S(30), y0 - S(36)), 12), OUTLINE, S(13), g='tail')
        f.line(_qpts((x0, y0), (x0 + S(40), y0 + S(4)), (x0 + S(30), y0 - S(36)), 12), body, S(9), g='tail')
    elif t in ('fox', 'fluffy', 'ringed', 'tiger'):
        f.ell(x0 + S(22), y0 - S(14), S(18), S(30), body, OUTLINE, 2.6, rot=35, g='tail')
        if t == 'fox':
            f.ell(x0 + S(34), y0 - S(32), S(9), S(12), '#FFFFFF', rot=35, g='tail')
        if t in ('ringed', 'tiger'):
            for k in (0, 1):
                f.ell(x0 + S(18 + k * 10), y0 - S(8 + k * 14), S(15), S(4), acc if t == 'tiger' else '#8A3A1C', rot=-55, g='tail')
    elif t in ('puff', 'puffball'):
        f.ell(x0 + S(6), y0, S(14), S(13), '#FFFFFF' if t == 'puffball' else body, OUTLINE, 2.4, g='tail')
    elif t == 'curl':
        f.line([(x0, y0), (x0 + S(12), y0 - S(4)), (x0 + S(14), y0 - S(14)), (x0 + S(6), y0 - S(14)), (x0 + S(8), y0 - S(6))], OUTLINE, S(6), g='tail')
        f.line([(x0, y0), (x0 + S(12), y0 - S(4)), (x0 + S(14), y0 - S(14)), (x0 + S(6), y0 - S(14)), (x0 + S(8), y0 - S(6))], body, S(3.6), g='tail')
    elif t == 'stub':
        f.ell(x0 + S(2), y0 - S(2), S(8), S(7), body, OUTLINE, 2.2, g='tail')
    elif t == 'flipper':
        f.ell(x0 + S(10), y0 + S(16), S(14), S(7), body, OUTLINE, 2.2, rot=20, g='tail')
    elif t == 'rainbow':
        for i, c in enumerate(('#FFB3C6', '#FFE27A', '#A8E6CF', '#9FDBFF', '#C9A8FF')):
            f.ell(x0 + S(14 + i * 2), y0 - S(6 + i * 5), S(16 - i), S(8), c, rot=30, g='tail')
    elif t == 'flame':
        for i, c in enumerate(('#FFB23B', '#FFD166', '#FFF1A8')):
            f.ell(x0 + S(18), y0 - S(10 + i * 4), S(14 - i * 4), S(22 - i * 6), c, rot=30, g='tail')
    elif t == 'phoenix':
        for i, c in enumerate((s['accent'], '#FFD166', s['body'])):
            f.ell(x0 + S(18 + i * 4), y0 + S(6 - i * 10), S(10), S(30), c, OUTLINE, 1.8, rot=60 - i * 20, g='tail')
    elif t == 'ninetail':                                         # 九尾狐：扇形展开的几条尾巴
        for ang in (10, 40, 140, 170):
            a = math.radians(ang)
            tx, ty = cx + math.cos(a) * S(74), by - S(18) - math.sin(a) * S(70)
            f.ell(tx, ty, S(15), S(32), body, OUTLINE, 2.2, rot=90 - ang, g='tail')
            f.ell(cx + math.cos(a) * S(94), by - S(18) - math.sin(a) * S(90), S(8), S(11), acc, rot=90 - ang, g='tail')
    elif t == 'dragon':
        pts = _qpts((x0, y0), (x0 + S(60), y0 + S(10)), (x0 + S(40), y0 - S(50)), 14)
        f.line(pts, OUTLINE, S(15), g='tail')
        f.line(pts, body, S(11), g='tail')
        f.poly([(pts[-1][0] - S(6), pts[-1][1]), (pts[-1][0] + S(4), pts[-1][1] - S(14)), (pts[-1][0] + S(8), pts[-1][1] + S(2))], acc, OUTLINE, 1.6, g='tail')


def _clothes(f, d, cx, by, br, bry, sc):
    S = lambda v: v * sc  # noqa: E731
    c = d['color']
    code = d['code']
    if code == 'cl_cape30':
        f.poly([(cx - br * 0.8, by - bry * 0.7), (cx + br * 0.8, by - bry * 0.7), (cx + br * 1.1, by + bry), (cx - br * 1.1, by + bry)], c, OUTLINE, 2)
        f.ell(cx, by - bry * 0.55, S(8), S(8), '#FFD24D', OUTLINE, 1.6)
        return
    f.ell(cx, by + S(6), br * 0.98, bry * 0.82, c, OUTLINE, 2.2)
    if code == 'cl_school':
        f.poly([(cx - S(10), by - S(20)), (cx, by - S(4)), (cx + S(10), by - S(20))], '#FFFFFF')
        f.poly([(cx - S(4), by - S(8)), (cx + S(4), by - S(8)), (cx, by + S(10))], '#E9514F')
    elif code == 'cl_space':
        f.ell(cx, by + S(4), S(12), S(9), '#7FB8FF', OUTLINE, 1.6)
        f.ell(cx - S(18), by + S(14), S(4), S(4), '#FF6B6B')
    elif code == 'cl_hanfu':
        f.poly([(cx - S(16), by - S(24)), (cx, by + S(6)), (cx + S(16), by - S(24))], '#FFF1D6', OUTLINE, 1.6)
        f.line([(cx - br * 0.8, by + S(12)), (cx + br * 0.8, by + S(12))], '#FFD24D', 4)
    elif code == 'cl_soccer':
        f.ell(cx, by + S(6), S(10), S(10), '#FFFFFF')
    elif code == 'cl_pajama':
        for dx, dy in ((-16, 0), (14, 8), (0, 18)):
            f.poly(_star(cx + S(dx), by + S(dy), S(5)), '#FFE27A')
    elif code in ('cl_suit',):
        f.poly([(cx - S(8), by - S(20)), (cx, by + S(8)), (cx + S(8), by - S(20))], '#FFFFFF')
        f.poly([(cx - S(7), by - S(16)), (cx, by - S(12)), (cx + S(7), by - S(16)), (cx, by - S(20))], '#E9514F')
    elif code == 'cl_hoodie':
        f.ell(cx, by + S(14), S(16), S(7), _lighten(c, -0.12))
    elif code == 'cl_tee':
        f.ell(cx, by + S(6), S(8), S(7), '#FFFFFF')
        f.ell(cx, by + S(6), S(4), S(3.5), '#FF8FB1')
    elif code == 'cl_rain':
        for dx in (-10, 10):
            f.ell(cx + S(dx), by + S(10), S(3), S(3), '#FFFFFF')


def _star(cx, cy, r, n=5):
    pts = []
    for i in range(n * 2):
        a = math.pi / n * i - math.pi / 2
        rr = r if i % 2 == 0 else r * 0.45
        pts.append((round(cx + rr * math.cos(a), 1), round(cy + rr * math.sin(a), 1)))
    return pts


def _heart(cx, cy, r):
    pts = []
    for i in range(30):
        t = 2 * math.pi * i / 30
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((round(cx + x * r / 16.0, 1), round(cy + y * r / 16.0, 1)))
    return pts


def _hat(f, d, cx, hy, hry, sc, ears):
    S = lambda v: v * sc  # noqa: E731
    top = hy - hry
    c, code = d['color'], d['code']
    if code == 'hat_bow':
        x0, y0 = cx + S(26), top + S(10)
        f.poly([(x0, y0), (x0 - S(14), y0 - S(9)), (x0 - S(14), y0 + S(9))], c, OUTLINE, 2)
        f.poly([(x0, y0), (x0 + S(14), y0 - S(9)), (x0 + S(14), y0 + S(9))], c, OUTLINE, 2)
        f.ell(x0, y0, S(4.5), S(4.5), _lighten(c, -0.15), OUTLINE, 1.6)
    elif code == 'hat_grad':
        f.ell(cx, top + S(6), S(26), S(9), c, OUTLINE, 2)
        f.poly([(cx - S(34), top - S(4)), (cx, top - S(16)), (cx + S(34), top - S(4)), (cx, top + S(8))], c, OUTLINE, 2)
        f.line([(cx, top - S(4)), (cx + S(26), top + S(2)), (cx + S(26), top + S(16))], '#FFD24D', 2.6)
    elif code == 'hat_chef':
        f.poly([(cx - S(22), top + S(10)), (cx + S(22), top + S(10)), (cx + S(20), top - S(6)), (cx - S(20), top - S(6))], c, OUTLINE, 2)
        for dx in (-14, 0, 14):
            f.ell(cx + S(dx), top - S(14), S(13), S(13), c, OUTLINE, 2)
    elif code in ('hat_crown', 'hat_gold_crown'):
        k = 1.3 if code == 'hat_gold_crown' else 1.0
        w = S(22 * k)
        f.poly([(cx - w, top + S(8)), (cx - w, top - S(12 * k)), (cx - w / 2, top - S(2)), (cx, top - S(18 * k)), (cx + w / 2, top - S(2)),
                (cx + w, top - S(12 * k)), (cx + w, top + S(8))], c, OUTLINE, 2)
        for dx in (-w * 0.6, 0, w * 0.6):
            f.ell(cx + dx, top + S(2), S(3.2), S(3.2), '#FF6B9A')
    elif code == 'hat_straw':
        f.ell(cx, top + S(8), S(46), S(10), c, OUTLINE, 2)
        f.ell(cx, top - S(2), S(24), S(15), c, OUTLINE, 2)
        f.line([(cx - S(23), top + S(4)), (cx + S(23), top + S(4))], '#FF6B6B', 4)
    elif code == 'hat_helmet':
        f.ell(cx, top + S(10), S(44), S(26), c, OUTLINE, 2)
        f.line([(cx - S(30), top + S(4)), (cx + S(30), top + S(4))], '#FFFFFF', 3, op=0.7)
    elif code == 'hat_bunny':
        f.line(_qpts((cx - S(40), top + S(16)), (cx, top - S(8)), (cx + S(40), top + S(16)), 10), '#FF8FB1', 5)
        for sgn in (-1, 1):
            f.ell(cx + sgn * S(18), top - S(18), S(8), S(22), c, OUTLINE, 2, rot=sgn * 12)
            f.ell(cx + sgn * S(18), top - S(16), S(4), S(15), '#FFC7D6', rot=sgn * 12)
    elif code == 'hat_beanie':
        f.ell(cx, top + S(8), S(40), S(20), c, OUTLINE, 2)
        f.ell(cx, top + S(18), S(42), S(8), _lighten(c, 0.3), OUTLINE, 1.6)
        f.ell(cx, top - S(14), S(8), S(8), '#FFFFFF', OUTLINE, 1.6)
    elif code == 'hat_flower':
        for i in range(7):
            a = math.pi * (0.1 + 0.8 * i / 6.0)
            x0, y0 = cx - math.cos(a) * S(42), top + S(18) - math.sin(a) * S(20)
            f.ell(x0, y0, S(6), S(6), ('#FFB3C6', '#FFE27A', '#A8E6CF')[i % 3], OUTLINE, 1.4)
    elif code == 'hat_party':
        f.poly([(cx - S(16), top + S(8)), (cx + S(4), top - S(34)), (cx + S(20), top + S(8))], c, OUTLINE, 2)
        f.ell(cx + S(4), top - S(36), S(5), S(5), '#FFE27A', OUTLINE, 1.4)
        f.line([(cx - S(10), top - S(4)), (cx + S(14), top - S(8))], '#FFFFFF', 3)


def _acc(f, d, cx, hy, by, hry, bry, sc):
    S = lambda v: v * sc  # noqa: E731
    c, code = d['color'], d['code']
    ny = by - bry + S(9)                                        # 脖子
    if code == 'ac_scarf':
        f.ell(cx, ny, S(36), S(9), c, OUTLINE, 2)
        f.poly([(cx + S(14), ny), (cx + S(26), ny + S(26)), (cx + S(14), ny + S(28)), (cx + S(6), ny + S(4))], c, OUTLINE, 2)
    elif code == 'ac_bowtie':
        f.poly([(cx, ny + S(2)), (cx - S(14), ny - S(7)), (cx - S(14), ny + S(11))], c, OUTLINE, 2)
        f.poly([(cx, ny + S(2)), (cx + S(14), ny - S(7)), (cx + S(14), ny + S(11))], c, OUTLINE, 2)
        f.ell(cx, ny + S(2), S(4), S(4), _lighten(c, -0.2))
    elif code == 'ac_bell':
        f.line(_qpts((cx - S(30), ny - S(4)), (cx, ny + S(8)), (cx + S(30), ny - S(4)), 10), '#FF6B6B', 5)
        f.ell(cx, ny + S(10), S(8), S(8), c, OUTLINE, 2)
        f.line([(cx - S(4), ny + S(12)), (cx + S(4), ny + S(12))], OUTLINE, 1.6)
    elif code == 'ac_star':
        f.line(_qpts((cx - S(30), ny - S(4)), (cx, ny + S(8)), (cx + S(30), ny - S(4)), 10), '#9B8CFF', 5)
        f.poly(_star(cx, ny + S(10), S(9)), c, OUTLINE, 1.6)
    elif code == 'ac_glasses':
        for sgn in (-1, 1):
            f.ell(cx + sgn * S(20), hy + S(2), S(14), S(14), '#FFFFFF', c, 3, op=0.55)
        f.line([(cx - S(6), hy), (cx + S(6), hy)], c, 3)
    elif code == 'ac_bag':
        f.line([(cx - S(26), ny), (cx - S(34), by + S(10))], '#B5563B', 4)
        f.poly([(cx - S(50), by - S(8)), (cx - S(30), by - S(8)), (cx - S(28), by + S(16)), (cx - S(52), by + S(16))], c, OUTLINE, 2)
        f.line([(cx - S(48), by + S(2)), (cx - S(30), by + S(2))], '#FFFFFF', 2.4)
    elif code == 'ac_flower':
        for i in range(5):
            a = 2 * math.pi * i / 5
            f.ell(cx - S(18) + math.cos(a) * S(5), ny + S(12) + math.sin(a) * S(5), S(4), S(4), c)
        f.ell(cx - S(18), ny + S(12), S(3), S(3), '#FFE27A')


def _fx(f, d, cx, hy, sc):
    S = lambda v: v * sc  # noqa: E731
    code, c = d['code'], d['color']
    rnd = random.Random(code)
    for i in range(6):
        a = 2 * math.pi * i / 6 + 0.4
        x0, y0 = cx + math.cos(a) * S(78), hy + S(40) + math.sin(a) * S(60)
        if code == 'fx_stars':
            f.poly(_star(x0, y0, S(7 + rnd.random() * 4)), c, g='fx')
        elif code == 'fx_bubbles':
            f.ell(x0, y0, S(6 + rnd.random() * 6), S(6 + rnd.random() * 6), '#FFFFFF', c, 2, g='fx', op=0.8)
        elif code == 'fx_sakura':
            f.ell(x0, y0, S(6), S(4), c, rot=rnd.random() * 180, g='fx')
        elif code == 'fx_hearts':
            f.poly(_heart(x0, y0, S(7)), c, g='fx')


def _myth_fx(f, kind, cx, hy, sc):
    S = lambda v: v * sc  # noqa: E731
    if kind == 'cloud':
        for dx in (-50, -26, 26, 50):
            f.ell(cx + S(dx), 176, S(20), S(9), '#FFFFFF', '#CFE7FF', 2, g='fx')
    elif kind == 'fire':
        for i, dx in enumerate((-60, 60)):
            f.ell(cx + S(dx), hy + S(40), S(9), S(16), '#FFB23B', g='fx', op=0.8)
            f.ell(cx + S(dx), hy + S(44), S(5), S(9), '#FFF1A8', g='fx')
    elif kind == 'swirl':
        f.line(_qpts((cx - S(70), hy + S(80)), (cx, hy - S(60)), (cx + S(70), hy + S(80)), 16), '#BFE6FF', 6, g='fx', op=0.7)
    elif kind == 'glow':
        f.ell(cx, hy + S(30), S(84), S(84), '#FFF6C8', g='fx', op=0.45)
        f.poly([(cx + S(46), hy + S(70)), (cx + S(70), hy + S(62)), (cx + S(72), hy + S(80)), (cx + S(48), hy + S(88))], '#FFFFFF', '#9AA8FF', 2, g='fx')
    elif kind == 'coin':
        for dx, dy in ((-64, 40), (66, 30), (-56, 90)):
            f.ell(cx + S(dx), hy + S(dy), S(8), S(8), '#FFD24D', '#C98A17', 2, g='fx')
    elif kind == 'wind':
        for dy in (20, 46):
            f.line(_qpts((cx - S(80), hy + S(dy)), (cx - S(60), hy + S(dy - 10)), (cx - S(44), hy + S(dy)), 8), '#CFE7FF', 3, g='fx')
    elif kind == 'water':
        for dx in (-62, 62):
            f.ell(cx + S(dx), hy + S(70), S(7), S(10), '#9FDBFF', g='fx', op=0.85)


def _evo_mark(f, evo, cx, hy, hry, by, sc):
    S = lambda v: v * sc  # noqa: E731
    if evo == 'active':
        f.line([(cx - S(44), hy - S(12)), (cx + S(44), hy - S(12))], '#FF6B6B', 6)
    elif evo == 'singer':
        f.ell(cx + S(58), hy - S(30), S(6), S(5), '#9B8CFF', g='fx')
        f.line([(cx + S(63), hy - S(30)), (cx + S(63), hy - S(50)), (cx + S(72), hy - S(46))], '#9B8CFF', 2.6, g='fx')
    else:
        f.poly([(cx - S(52), by + S(10)), (cx - S(30), by + S(2)), (cx - S(30), by + S(22)), (cx - S(52), by + S(30))], '#FFFFFF', OUTLINE, 2, g='fx')
        f.line([(cx - S(41), by + S(6)), (cx - S(41), by + S(26))], OUTLINE, 1.6, g='fx')


SVG_STYLE = ('<style>.pet-svg .pg-body,.pet-svg .pg-eyes,.pet-svg .pg-tail{transform-box:fill-box}'
             '.pet-svg.anim .pg-body{animation:pbreath 3.2s ease-in-out infinite;transform-origin:50% 100%}'
             '.pet-svg.anim .pg-eyes{animation:pblink 4.6s infinite;transform-origin:50% 50%}'
             '.pet-svg.anim .pg-tail{animation:pwag 1.6s ease-in-out infinite;transform-origin:0% 100%}'
             '.pet-svg.anim .pg-fx{animation:pfloat 3s ease-in-out infinite}'
             '@keyframes pbreath{0%,100%{transform:scale(1,1)}50%{transform:scale(1.02,.975)}}'
             '@keyframes pblink{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.1)}}'
             '@keyframes pwag{0%,100%{transform:rotate(0)}50%{transform:rotate(8deg)}}'
             '@keyframes pfloat{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}'
             '@media (prefers-reduced-motion:reduce){.pet-svg.anim *{animation:none!important}}</style>')


def pet_svg(code, stage='baby', expr='normal', equip=None, state='normal', lvskin=0, evo='', size=200, anim=True, shadow=True):
    f = Fig()
    if shadow:
        f.ell(100, 182, 46, 8, '#000000', op=0.08, g='shadow')
    pet_fig(code, stage, expr, equip, state, lvskin, evo, f)
    return ('<svg class="pet-svg%s" xmlns="http://www.w3.org/2000/svg" viewBox="-10 -20 220 220" width="%d" height="%d" role="img" aria-label="%s">%s%s</svg>'
            % (' anim' if anim else '', size, size, species(code)['name'], SVG_STYLE if anim else '', f.svg_inner()))


def pet_png(code, stage='baby', expr='normal', equip=None, state='normal', lvskin=0, evo='', size=256):
    from PIL import Image
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    f = Fig()
    f.ell(100, 182, 46, 8, '#000000', op=0.08)
    pet_fig(code, stage, expr, equip, state, lvskin, evo, f)
    k = size / 220.0
    f.draw(img, ox=10 * k, oy=20 * k, scale=k)
    return img


# ═══════════════════════════ 电脑壁纸（PRD 第六节：宠物在右、左边留给桌面图标）═══════════════════════════
def _font(sz):
    from PIL import ImageFont
    for fp in ('/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc', '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
               '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc', '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
               'C:/Windows/Fonts/msyh.ttc', '/System/Library/Fonts/PingFang.ttc'):
        try:
            return ImageFont.truetype(fp, sz)
        except Exception:                                    # noqa: BLE001
            continue
    return ImageFont.load_default()


WALL_TPLS = [('room', '宠物屋', 0), ('task', '今日任务卡', 3), ('big', '宠物大图', 5), ('badge', '成就徽章墙', 10)]   # (code, 名字, 解锁等级)


def wall_tpl_ok(tpl, level):
    lv = {c: l for c, _n, l in WALL_TPLS}
    return tpl if tpl in lv and int(level or 1) >= lv[tpl] else 'room'


def wallpaper_png(w, h, pet, info, tpl='room'):
    """pet = {species, stage, expr, equip, state, lvskin, evo, name, level}；info = {streak, tasks_done, tasks_total, wish, line, room, kid,
    tasks: [(名字, 完成)], badges: [(名字, 有没有)], fest: 节日宠物屋（节日期间自动换上）}；tpl = room / task / big / badge"""
    from PIL import Image, ImageDraw
    w, h = max(640, min(7680, int(w or 1920))), max(480, min(4320, int(h or 1080)))
    room = info.get('fest') or ROOM.get(info.get('room') or '') or ROOMS[0]
    img = Image.new('RGBA', (w, h), _rgb(room['sky'][0]))
    d = ImageDraw.Draw(img)
    top, bot = _rgb(room['sky'][0]), _rgb(room['sky'][1])
    for y in range(h):                                        # 柔和渐变背景
        t = y / float(h)
        d.line([(0, y), (w, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,))
    fl = int(h * 0.74)
    if room.get('img_path'):                                  # 节日 AI 背景图：铺满（按比例裁），地板仍是纯色带
        try:
            bg = Image.open(room['img_path']).convert('RGBA')
            k = max(w / float(bg.size[0]), h / float(bg.size[1]))
            bg = bg.resize((int(bg.size[0] * k) + 1, int(bg.size[1] * k) + 1))
            img.alpha_composite(bg.crop((0, 0, w, h)), (0, 0))
            d = ImageDraw.Draw(img)
        except Exception:                                    # noqa: BLE001
            pass
    d.rectangle([0, fl, w, h], fill=_rgb(room['floor']) if not room.get('img_path') else _rgb(room['floor'], 150))
    rnd = random.Random(room['code'])
    if room['code'] == 'room_space':
        for _i in range(120):
            x, y, r = rnd.randint(0, w), rnd.randint(0, fl), rnd.choice((1, 1, 2, 3))
            d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, 200))
    else:
        for _i in range(5):                                   # 云朵 / 小装饰
            x, y = rnd.randint(int(w * 0.05), int(w * 0.4)), rnd.randint(int(h * 0.04), int(h * 0.3))
            for dx, r in ((0, 40), (40, 52), (90, 38)):
                rr = r * h / 1080.0
                d.ellipse([x + dx * h / 1080.0 - rr, y - rr, x + dx * h / 1080.0 + rr, y + rr], fill=(255, 255, 255, 150))
    if room.get('emblem'):                                    # 节日：顶上一串小灯笼 / 星星 / 蛋糕
        n_em = 7
        for i in range(n_em):
            x = int(w * (0.12 + 0.30 * (i + 0.5) / n_em))
            y = int(h * (0.035 + 0.02 * (i % 2)))
            r = int(h * 0.028)
            d.line([(x, 0), (x, y - r)], fill=(120, 90, 80, 200), width=max(1, int(h / 540)))
            if room['emblem'] == 'lantern':
                d.ellipse([x - r, y - int(r * 0.8), x + r, y + int(r * 0.8)], fill=_rgb('#E8423F'))
                d.rectangle([x - int(r * 0.5), y - int(r * 0.95), x + int(r * 0.5), y - int(r * 0.75)], fill=_rgb('#F5C24B'))
                d.line([(x, y + int(r * 0.8)), (x, y + int(r * 1.4))], fill=_rgb('#F5C24B'), width=max(1, int(h / 360)))
            elif room['emblem'] == 'cake':
                d.rectangle([x - r, y - int(r * 0.4), x + r, y + int(r * 0.6)], fill=_rgb('#FFB3C6'))
                d.rectangle([x - 2, y - int(r * 0.9), x + 2, y - int(r * 0.4)], fill=_rgb('#FFD166'))
            else:
                d.polygon(_star(x, y, r), fill=_rgb(rnd.choice(('#FFD166', '#FFFFFF', '#FF9FB3'))))
    big, side = tpl == 'big', tpl in ('task', 'badge')
    ps = int(h * (0.86 if big else (0.52 if side else 0.62)))
    pimg = pet_png(pet.get('species'), pet.get('stage') or 'baby', pet.get('expr') or 'normal', pet.get('equip'), pet.get('state') or 'normal',
                   int(pet.get('lvskin') or 0), pet.get('evo') or '', size=ps)
    px, py = int(w * (0.68 if big else (0.81 if side else 0.70)) - ps / 2), int(fl - ps * 0.9)
    img.alpha_composite(pimg, (max(0, min(w - ps, px)), max(0, py)))
    # 右上角的信息卡（左边留给桌面图标）
    s = h / 1080.0
    cx0, cy0 = int(w * 0.46), int(h * 0.06)
    cw, ch = int(w * 0.5), int(150 * s)
    card = Image.new('RGBA', (cw, ch), (255, 255, 255, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle([0, 0, cw - 1, ch - 1], radius=int(28 * s), fill=(255, 255, 255, 205))
    img.alpha_composite(card, (cx0, cy0))
    d = ImageDraw.Draw(img)
    f1, f2 = _font(int(40 * s)), _font(int(28 * s))
    name = '%s · Lv%s' % (pet.get('name') or species(pet.get('species'))['name'], pet.get('level') or 1) if not info.get('kid_mode') else (pet.get('name') or '')
    d.text((cx0 + int(30 * s), cy0 + int(20 * s)), name, font=f1, fill=(90, 74, 94, 255))
    line2 = []
    if info.get('streak') is not None and not info.get('kid_mode'):
        line2.append('连续打卡 %d 天' % int(info['streak']))
    if info.get('tasks_total'):
        line2.append('今日任务 %d/%d' % (int(info.get('tasks_done') or 0), int(info['tasks_total'])))
    if info.get('state_label'):
        line2.append(info['state_label'])
    d.text((cx0 + int(30 * s), cy0 + int(80 * s)), '   '.join(line2) or (info.get('line') or ''), font=f2, fill=(122, 106, 128, 255))
    wish = info.get('wish')
    if wish and wish.get('target'):
        bx, by2, bw, bh = cx0, cy0 + ch + int(18 * s), cw, int(64 * s)
        bar = Image.new('RGBA', (bw, bh), (0, 0, 0, 0))
        bd = ImageDraw.Draw(bar)
        bd.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=int(bh / 2), fill=(255, 255, 255, 190))
        pct = max(0.0, min(1.0, float(wish.get('have') or 0) / float(wish['target'])))
        if pct > 0:
            bd.rounded_rectangle([4, 4, max(int(bh), int((bw - 8) * pct)), bh - 5], radius=int(bh / 2) - 4, fill=(255, 159, 179, 230))
        img.alpha_composite(bar, (bx, by2))
        d = ImageDraw.Draw(img)
        d.text((bx + int(24 * s), by2 + int(14 * s)), '心愿：%s  %d%%' % (wish.get('name') or '', int(pct * 100)), font=f2, fill=(90, 74, 94, 255))
    if tpl == 'task' and info.get('tasks'):                  # 今日任务卡：信息卡下面列出今天的任务，完成的打勾
        tx, ty = cx0, cy0 + ch + int(110 * s)
        rows = info['tasks'][:7]
        tc = Image.new('RGBA', (min(int(w * 0.2), int(340 * s)), int((40 + 46 * len(rows)) * s)), (0, 0, 0, 0))
        ImageDraw.Draw(tc).rounded_rectangle([0, 0, tc.size[0] - 1, tc.size[1] - 1], radius=int(24 * s), fill=(255, 255, 255, 200))
        img.alpha_composite(tc, (tx, ty))
        d = ImageDraw.Draw(img)
        for i, (lab, done) in enumerate(rows):
            yy = ty + int((20 + 46 * i) * s)
            bx = tx + int(22 * s)
            d.rounded_rectangle([bx, yy + int(4 * s), bx + int(26 * s), yy + int(30 * s)], radius=int(6 * s), outline=(90, 74, 94, 255), width=max(1, int(2 * s)),
                                fill=(46, 196, 132, 255) if done else (255, 255, 255, 255))
            if done:
                d.line([(bx + int(6 * s), yy + int(17 * s)), (bx + int(12 * s), yy + int(24 * s)), (bx + int(22 * s), yy + int(9 * s))], fill=(255, 255, 255, 255), width=max(2, int(3 * s)))
            d.text((bx + int(40 * s), yy), lab, font=f2, fill=(90, 74, 94, 255) if not done else (122, 160, 130, 255))
    if tpl == 'badge' and info.get('badges'):                # 成就徽章墙：拿到的金色、没拿到的灰色
        bs = info['badges'][:30]
        cols, r = 6, int(20 * s)
        bx0, by0 = cx0, cy0 + ch + int(150 * s)
        have = sum(1 for _n, hv in bs if hv)
        d.text((bx0, by0 - int(44 * s)), '成就徽章 %d / %d' % (have, len(bs)), font=f2, fill=(90, 74, 94, 255))
        for i, (_nm, hv) in enumerate(bs):
            x = bx0 + r + (i % cols) * int(r * 2.5)
            y = by0 + r + (i // cols) * int(r * 2.5)
            d.ellipse([x - r, y - r, x + r, y + r], fill=_rgb('#F5C24B' if hv else '#DDD6E2'), outline=_rgb('#C98A17' if hv else '#BEB4C6'), width=max(1, int(3 * s)))
            d.polygon(_star(x, y, int(r * 0.6)), fill=(255, 255, 255, 235 if hv else 160))
    if room.get('banner'):                                    # 节日横幅
        fb = _font(int(56 * s))
        d.text((int(w * 0.46), int(fl + (h - fl) * 0.08)), room['banner'], font=fb, fill=_rgb(_lighten(room.get('color') or '#FF5A5F', -0.2)))
    if info.get('line'):
        d.text((int(w * 0.46), int(fl + (h - fl) * (0.55 if room.get('banner') else 0.35))), '“%s”' % info['line'], font=f2, fill=(90, 74, 94, 230))
    return img.convert('RGB')


# ═══════════════════════════ 商品图（统一风格的插图：马卡龙底 + 大图标）═══════════════════════════
_PASTEL = ['#FFE3EC', '#FFF4D6', '#DDF7E3', '#E3F0FF', '#EFE6FF', '#FFE9DC']


def item_svg(name, icon, category=''):
    bg = _PASTEL[sum(ord(c) for c in (name or '')) % len(_PASTEL)]
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120"><defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1">'
            '<stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="%s"/></linearGradient></defs>'
            '<rect x="4" y="4" width="112" height="112" rx="28" fill="url(#g)" stroke="%s" stroke-width="3"/>'
            '<circle cx="92" cy="26" r="6" fill="#FFFFFF" opacity=".9"/>'
            '<text x="60" y="78" font-size="58" text-anchor="middle" font-family="Apple Color Emoji,Segoe UI Emoji,Noto Color Emoji,sans-serif">%s</text></svg>'
            % (bg, _lighten(bg, -0.12), icon or '🎁'))



# ═══════════════════════════ 二期（2026-10-23）═══════════════════════════
# —— 节日：内置日历（农历节日已换算成公历），每年一套限定装扮（固定模板 + 当年配色 + 生肖 / 年份，年年不一样）——
LUNAR_FEST = {   # 春节 / 元宵 / 端午 / 中秋 / 冬至 的公历日期
    2026: {'spring': '02-17', 'lantern': '03-03', 'dragonboat': '06-19', 'midautumn': '09-25', 'winter': '12-22'},
    2027: {'spring': '02-06', 'lantern': '02-20', 'dragonboat': '06-09', 'midautumn': '09-15', 'winter': '12-22'},
    2028: {'spring': '01-26', 'lantern': '02-09', 'dragonboat': '05-28', 'midautumn': '10-03', 'winter': '12-21'},
    2029: {'spring': '02-13', 'lantern': '02-27', 'dragonboat': '06-16', 'midautumn': '09-22', 'winter': '12-21'},
    2030: {'spring': '02-03', 'lantern': '02-17', 'dragonboat': '06-05', 'midautumn': '09-12', 'winter': '12-22'},
}
ZODIAC = '鼠牛虎兔龙蛇马羊猴鸡狗猪'
FESTIVALS = [   # code, 名称, 固定日期（农历的留空查 LUNAR_FEST）, 默认开, 限定装扮模板 [(slot, 形状, 名字)]（三期：每个节日 3–5 款）, 台词
    ('newyear', '元旦', '01-01', True, [('hat', 'hat_party', '新年派对帽'), ('acc', 'ac_star', '新年星星项圈'), ('fx', 'fx_stars', '新年烟花'), ('clothes', 'cl_hoodie', '新年卫衣')], '新年快乐！新的一年一起加油！'),
    ('spring', '春节', '', True, [('clothes', 'cl_hanfu', '唐装'), ('hat', 'hat_beanie', '虎头帽'), ('acc', 'ac_bell', '红包铃铛'), ('fx', 'fx_stars', '鞭炮火花'), ('skin', 'sk_sakura', '新春红')], '过年好！给你拜年啦！'),
    ('lantern', '元宵', '', True, [('acc', 'ac_flower', '花灯胸针'), ('hat', 'hat_flower', '元宵花环'), ('fx', 'fx_halo', '花灯光环')], '元宵节快乐，一起吃汤圆！'),
    ('labor', '劳动节', '05-01', True, [('clothes', 'cl_rain', '小工装'), ('hat', 'hat_helmet', '劳动小头盔'), ('acc', 'ac_scarf', '劳动毛巾')], '劳动最光荣，谢谢你帮忙做家务！'),
    ('children', '儿童节', '06-01', True, [('acc', 'ac_bowtie', '六一领结'), ('hat', 'hat_party', '六一气球帽'), ('fx', 'fx_bubbles', '六一泡泡'), ('clothes', 'cl_tee', '六一T恤')], '儿童节快乐！今天你是主角！'),
    ('dragonboat', '端午', '', True, [('acc', 'ac_scarf', '五彩绳围巾'), ('hat', 'hat_straw', '龙舟草帽'), ('clothes', 'cl_soccer', '龙舟队服')], '端午安康，一起划龙舟！'),
    ('school', '开学日', '09-01', True, [('acc', 'ac_bag', '开学小书包'), ('clothes', 'cl_school', '新学期校服'), ('acc', 'ac_glasses', '学霸眼镜')], '新学期开始啦，我陪你一起上学！'),
    ('teacher', '教师节', '09-10', True, [('acc', 'ac_flower', '谢师小花'), ('hat', 'hat_grad', '小老师学士帽'), ('fx', 'fx_hearts', '感恩爱心')], '教师节快乐，记得谢谢老师哦！'),
    ('midautumn', '中秋', '', True, [('hat', 'hat_bunny', '玉兔发箍'), ('fx', 'fx_halo', '月光环'), ('clothes', 'cl_pajama', '赏月睡衣'), ('acc', 'ac_bell', '兔灯铃铛')], '中秋快乐，一起赏月吃月饼！'),
    ('national', '国庆', '10-01', True, [('acc', 'ac_star', '国庆五星项圈'), ('clothes', 'cl_suit', '国庆小礼服'), ('fx', 'fx_stars', '国庆烟花')], '国庆快乐！'),
    ('halloween', '万圣节', '10-31', False, [('hat', 'hat_party', '南瓜帽'), ('clothes', 'cl_hoodie', '小幽灵卫衣'), ('acc', 'ac_wings', '小蝙蝠翅膀')], '不给糖就捣蛋！'),
    ('winter', '冬至', '', True, [('hat', 'hat_beanie', '冬至毛线帽'), ('acc', 'ac_scarf', '暖暖围巾'), ('clothes', 'cl_hoodie', '暖暖卫衣')], '冬至到了，吃饺子暖暖的！'),
    ('examend', '期末考试结束', '', True, [('hat', 'hat_grad', '考完啦学士帽'), ('fx', 'fx_stars', '放假星光'), ('acc', 'ac_bag', '放假小背包')], '考试结束啦，辛苦了！好好放松一下吧！'),
    ('christmas', '圣诞', '12-25', False, [('hat', 'hat_beanie', '圣诞帽'), ('fx', 'fx_stars', '圣诞星光'), ('acc', 'ac_bell', '圣诞铃铛'), ('acc', 'ac_scarf', '圣诞围巾')], '圣诞快乐！'),
]
FEST = {f[0]: f for f in FESTIVALS}
FEST_PALETTES = ['#FF5A5F', '#FF9F1C', '#2EC4B6', '#9B5DE5', '#F15BB5', '#00BBF9', '#FEE440', '#00F5D4', '#F94144', '#43AA8B', '#577590', '#F8961E']
FEST_WINDOW = 3                          # 节日当天及前后各 3 天：打卡送限定装扮、双倍经验
FEST_PREVIEW = 7                         # 节前 7 天出现「即将到来」预告


def zodiac(year):
    return ZODIAC[(year - 2020) % 12]


def fest_date(code, year):
    f = FEST.get(code)
    if not f:
        return None
    md = f[2] or (LUNAR_FEST.get(year) or {}).get(code)
    if not md:
        return None
    try:
        return datetime.strptime('%d-%s' % (year, md), '%Y-%m-%d').date()
    except ValueError:
        return None


ALT_SHAPES = {   # 「换一套」：同槽位换一个形状（配合换色），保证换完和原来明显不一样
    'hat_party': 'hat_flower', 'hat_beanie': 'hat_bunny', 'hat_flower': 'hat_bow', 'hat_straw': 'hat_bow', 'hat_helmet': 'hat_chef',
    'hat_bunny': 'hat_beanie', 'hat_grad': 'hat_crown', 'hat_crown': 'hat_party', 'hat_bow': 'hat_flower', 'hat_chef': 'hat_helmet',
    'ac_star': 'ac_bell', 'ac_bell': 'ac_star', 'ac_flower': 'ac_bowtie', 'ac_scarf': 'ac_bowtie', 'ac_bowtie': 'ac_flower',
    'ac_bag': 'ac_glasses', 'ac_glasses': 'ac_bag', 'ac_wings': 'ac_star',
    'cl_hanfu': 'cl_suit', 'cl_rain': 'cl_hoodie', 'cl_tee': 'cl_hoodie', 'cl_soccer': 'cl_tee', 'cl_school': 'cl_suit',
    'cl_pajama': 'cl_hoodie', 'cl_suit': 'cl_hanfu', 'cl_hoodie': 'cl_pajama',
    'fx_stars': 'fx_sakura', 'fx_bubbles': 'fx_hearts', 'fx_halo': 'fx_stars', 'fx_hearts': 'fx_bubbles', 'fx_sakura': 'fx_stars',
    'sk_sakura': 'sk_taro', 'sk_taro': 'sk_mint', 'sk_mint': 'sk_star', 'sk_star': 'sk_sakura'}
SEED_TAG = ['', '新款', '闪亮', '甜心', '星光', '彩虹', '梦幻', '萌萌']
# 节日专属任务（PRD 3.9）：节日期间完成指定打卡 N 次 → 再送 1 件任务限定装扮（编号 9）
FEST_TASKS = {
    'newyear': (('quiz',), 3, '新年答题 3 次', ('fx', 'fx_sakura', '新年愿望光环')),
    'spring': (('reading',), 3, '每天背一首新年古诗：朗读 / 背诵打卡 3 次', ('hat', 'hat_crown', '新春小金冠')),
    'lantern': (('reading', 'quiz'), 2, '猜灯谜：答题或朗读打卡 2 次', ('fx', 'fx_stars', '灯谜星光')),
    'labor': (('praise',), 2, '帮家里做 2 次家务（好表现）', ('acc', 'ac_star', '劳动小奖章')),
    'children': (('sport',), 2, '儿童节运动打卡 2 次', ('acc', 'ac_wings', '六一小翅膀')),
    'dragonboat': (('sport',), 2, '划龙舟：运动打卡 2 次', ('fx', 'fx_bubbles', '龙舟水花')),
    'school': (('homework', 'lesson'), 2, '开学准备：作业 / 看课打卡 2 次', ('hat', 'hat_grad', '开学学士帽')),
    'teacher': (('praise', 'homework'), 1, '谢谢老师：好表现或作业打卡 1 次', ('acc', 'ac_bowtie', '谢师领结')),
    'midautumn': (('reading',), 2, '背一首月亮古诗：朗读打卡 2 次', ('acc', 'ac_bell', '玉兔灯笼')),
    'national': (('english', 'lesson'), 2, '国庆学习：英语 / 看课打卡 2 次', ('hat', 'hat_crown', '国庆小金冠')),
    'halloween': (('quiz',), 2, '万圣答题 2 次', ('fx', 'fx_stars', '南瓜星光')),
    'winter': (('sport',), 2, '冬至锻炼：运动打卡 2 次', ('clothes', 'cl_pajama', '冬至暖暖睡衣')),
    'christmas': (('english',), 2, '圣诞英语跟读 2 次', ('fx', 'fx_sakura', '圣诞雪花')),
    'examend': (('reading', 'english'), 2, '考完读读书：朗读 / 英语打卡 2 次', ('hat', 'hat_crown', '考试结束小皇冠')),
}
TASK_IDX = 9


def _fest_code(code, year, seed, idx=None):
    base = 'fs_%s%s_%d' % (code, ('.%d' % seed) if seed else '', year)
    return base if idx is None else '%s_%d' % (base, idx)


def fest_decos(code, year, seed=0):
    """这个节日这一年的限定装扮：形状用固定模板，颜色按年份换（和上一年同节日不一样），名字带年份 / 生肖。
    seed = 家长点「换一套」的次数：换配色 + 换同槽位形状 + 换名字前缀（编号里带 .seed，已得到的永远不变）。"""
    f = FEST.get(code)
    if not f:
        return []
    out = []
    seed = int(seed or 0)
    for i, (slot, shape, nm) in enumerate(f[4]):
        color = FEST_PALETTES[(year * 7 + i * 3 + sum(map(ord, code)) + seed * 5) % len(FEST_PALETTES)]
        if seed % 2 == 1:
            shape = ALT_SHAPES.get(shape, shape)
        tag = '%s年' % zodiac(year) if code in ('spring', 'lantern') else str(year)
        out.append(dict(code=_fest_code(code, year, seed, i), slot=slot, name='%s %s%s' % (tag, SEED_TAG[seed % len(SEED_TAG)], nm), price=0, level=0,
                        color=color, render=shape, festival=code, year=year, limited=True, seed=seed))
    return out


def fest_task(code, year, seed=0):
    """节日专属任务 + 完成奖励（任务限定装扮，编号 9）。没有任务的节日返回 None。"""
    t = FEST_TASKS.get(code)
    if not t:
        return None
    slot, shape, nm = t[3]
    color = FEST_PALETTES[(year * 3 + sum(map(ord, code)) + int(seed or 0) * 5 + 7) % len(FEST_PALETTES)]
    tag = '%s年' % zodiac(year) if code in ('spring', 'lantern') else str(year)
    deco = dict(code=_fest_code(code, year, seed, TASK_IDX), slot=slot, name='%s %s' % (tag, nm), price=0, level=0, color=color,
                render=shape, festival=code, year=year, limited=True, task=True)
    return {'sources': list(t[0]), 'n': int(t[1]), 'label': t[2], 'deco': deco}


def fest_room(code, year, seed=0):
    """节日宠物屋背景（孩子端和电脑壁纸节日期间自动换上）：当年配色的渐变天空 + 地板 + 横幅 + 节日小装饰。"""
    c1 = FEST_PALETTES[(year * 7 + sum(map(ord, code or 'x')) + int(seed or 0) * 5) % len(FEST_PALETTES)]
    c2 = FEST_PALETTES[(year * 7 + sum(map(ord, code or 'x')) + int(seed or 0) * 5 + 4) % len(FEST_PALETTES)]
    name = '生日' if code == 'birthday' else (FEST.get(code) or (0, ''))[1]
    emb = 'lantern' if code in ('spring', 'lantern', 'midautumn', 'national', 'newyear') else ('cake' if code == 'birthday' else 'star')
    return {'code': 'room_fest', 'name': '%s宠物屋' % name, 'sky': [_lighten(c1, 0.78), _lighten(c2, 0.62)], 'floor': _lighten(c1, 0.45),
            'banner': ('%s快乐' % name) if code not in ('examend',) else '考试结束啦', 'emblem': emb, 'color': c1}


def birthday_decos(year):
    return [dict(code='fs_bday_%d_0' % year, slot='hat', name='%d 生日王冠' % year, price=0, level=0, color=FEST_PALETTES[year % 12],
                 render='hat_crown', festival='birthday', year=year, limited=True),
            dict(code='fs_bday_%d_1' % year, slot='fx', name='%d 生日彩带' % year, price=0, level=0, color='#FF7FA6',
                 render='fx_hearts', festival='birthday', year=year, limited=True),
            dict(code='fs_bday_%d_2' % year, slot='clothes', name='%d 生日小礼服' % year, price=0, level=0, color=FEST_PALETTES[(year + 5) % 12],
                 render='cl_suit', festival='birthday', year=year, limited=True)]


def get_deco(code):
    """装扮编码 → 画图用的定义（节日限定的按模板现生成；code 换成形状编码，颜色用当年的）。"""
    if not code:
        return None
    d = DECO.get(code)
    if d is not None:
        return d
    if code.startswith('fs_'):
        parts = code.split('_')
        try:
            year, idx = int(parts[-2]), int(parts[-1])
        except (ValueError, IndexError):
            return None
        fcode = '_'.join(parts[1:-2])
        seed = 0
        if '.' in fcode:
            fcode, _s = fcode.split('.', 1)
            seed = int(_s) if _s.isdigit() else 0
        if idx == TASK_IDX and fcode != 'bday':
            t = fest_task(fcode, year, seed)
            if t is None:
                return None
            x = dict(t['deco'])
            x['code'], x['own_code'] = x['render'], code
            return x
        lst = birthday_decos(year) if fcode == 'bday' else fest_decos(fcode, year, seed)
        if idx < len(lst):
            x = dict(lst[idx])
            x['code'], x['own_code'] = x['render'], code
            return x
    return None


def deco_info(code):
    """展示用（名字 / 槽位 / 价格），节日限定的也认。"""
    d = DECO.get(code)
    if d is not None:
        return d
    x = get_deco(code)
    if x is None:
        return None
    return dict(x, code=code)


def festival_now(d, enabled=None, birthdays=None, seeds=None, exam_end=None):
    """今天：正在过的节日（窗口内）和即将到来的（7 天内预告）。birthdays = {kid_id: 'MM-DD'}；seeds = {'code:year': 换一套次数}；
    exam_end = ['YYYY-MM-DD', ...] 家长填的期末考试结束日。返回 (active[], upcoming[])。"""
    active, upcoming = [], []
    seeds = seeds or {}

    def add(code, name, fd, line):
        delta = (fd - d).days
        sd = int(seeds.get('%s:%d' % (code, fd.year)) or 0)
        item = {'code': code, 'name': name, 'date': fd.isoformat(), 'year': fd.year, 'line': line, 'decos': fest_decos(code, fd.year, sd),
                'days': delta, 'seed': sd, 'task': fest_task(code, fd.year, sd), 'room': fest_room(code, fd.year, sd),
                'sound': fest_sound(code, fd.year, sd)}
        if -FEST_WINDOW <= delta <= FEST_WINDOW:
            active.append(item)
        elif FEST_WINDOW < delta <= FEST_WINDOW + FEST_PREVIEW:
            upcoming.append(item)
    for f in FESTIVALS:
        on = (enabled or {}).get(f[0], f[3])
        if not on:
            continue
        if f[0] == 'examend':
            for ds in exam_end or []:
                try:
                    add(f[0], f[1], datetime.strptime(str(ds)[:10], '%Y-%m-%d').date(), f[5])
                except ValueError:
                    continue
            continue
        for y in (d.year - 1, d.year, d.year + 1):
            fd = fest_date(f[0], y)
            if fd is not None:
                add(f[0], f[1], fd, f[5])
    for kid_id, md in (birthdays or {}).items():
        try:
            bd = datetime.strptime('%d-%s' % (d.year, md), '%Y-%m-%d').date()
        except ValueError:
            continue
        if bd == d:
            active.append({'code': 'birthday', 'kid_id': int(kid_id), 'name': '生日', 'date': bd.isoformat(), 'year': d.year,
                           'line': '生日快乐！今天我给你开派对！', 'decos': birthday_decos(d.year), 'days': 0, 'seed': 0, 'task': None,
                           'room': fest_room('birthday', d.year), 'sound': fest_sound('birthday', d.year)})
    return active, upcoming


def fest_year_list(year, enabled=None, seeds=None, exam_end=None):
    """家长端预览：今年每个节日的日期、限定装扮、专属任务（能不能「换一套」：还没开始发放的才能换）。"""
    out = []
    seeds = seeds or {}
    for f in FESTIVALS:
        dates = []
        if f[0] == 'examend':
            for ds in exam_end or []:
                try:
                    dt = datetime.strptime(str(ds)[:10], '%Y-%m-%d').date()
                except ValueError:
                    continue
                if dt.year == year:
                    dates.append(dt)
        else:
            dt = fest_date(f[0], year)
            if dt:
                dates.append(dt)
        for dt in dates:
            sd = int(seeds.get('%s:%d' % (f[0], year)) or 0)
            t = fest_task(f[0], year, sd)
            out.append({'code': f[0], 'name': f[1], 'date': dt.isoformat(), 'year': year, 'on': (enabled or {}).get(f[0], f[3]), 'seed': sd,
                        'decos': [{'name': x['name'], 'color': x['color'], 'code': x['code']} for x in fest_decos(f[0], year, sd)],
                        'task': ({'label': t['label'], 'deco': t['deco']['name']} if t else None)})
    return sorted(out, key=lambda x: x['date'])


# —— 假期模式：寒暑假（默认按春节前后推寒假、7–8 月暑假；家长可改）——
def vacation_default(year):
    sp = fest_date('spring', year)
    out = [('%d-07-05' % year, '%d-08-31' % year)]
    if sp:
        out.append(((sp - timedelta(days=16)).isoformat(), (sp + timedelta(days=16)).isoformat()))
    return out


def in_vacation(d, ranges=None):
    ds = d.isoformat()
    for a, b in (ranges or vacation_default(d.year)):
        if a <= ds <= b:
            return True
    return False


# —— 进化：Lv25 + 进化石，方向按近 30 天打卡构成自动决定 ——
EVO_LEVEL = 25

# —— 宠物屋家具（30 款，积分兑换，宠物屋 3 个摆件位 + 地毯 + 小窝）——
FURNITURE = [dict(code='fu_' + c, name=n, icon=i, price=p, place=pl) for c, n, i, p, pl in [
    ('bed', '小窝', '🛏️', 150, 'bed'), ('shelf', '书架', '📚', 120, 'left'), ('rug', '地毯', '🧺', 80, 'rug'), ('lamp', '台灯', '💡', 80, 'right'),
    ('tank', '鱼缸', '🐠', 200, 'right'), ('slide', '小滑梯', '🛝', 260, 'left'), ('plant', '盆栽', '🪴', 60, 'right'), ('sofa', '小沙发', '🛋️', 180, 'left'),
    ('clock', '挂钟', '🕰️', 80, 'wall'), ('picture', '挂画', '🖼️', 80, 'wall'), ('globe', '地球仪', '🌍', 120, 'right'), ('piano', '小钢琴', '🎹', 260, 'left'),
    ('tent', '小帐篷', '⛺', 220, 'left'), ('balloon', '气球', '🎈', 50, 'wall'), ('star', '星星灯', '⭐', 90, 'wall'), ('rainbow', '彩虹', '🌈', 120, 'wall'),
    ('cake', '蛋糕台', '🎂', 100, 'right'), ('teddy', '大熊公仔', '🧸', 150, 'right'), ('castle', '玩具城堡', '🏰', 260, 'left'), ('rocket', '小火箭', '🚀', 200, 'left'),
    ('tree', '小树', '🌳', 100, 'left'), ('flower', '花瓶', '💐', 70, 'right'), ('bath', '小浴缸', '🛁', 160, 'right'), ('swing', '秋千架', '🎠', 220, 'left'),
    ('drum', '架子鼓', '🥁', 180, 'right'), ('easel', '画架', '🎨', 120, 'left'), ('mailbox', '小邮箱', '📮', 80, 'right'), ('window', '窗户', '🪟', 90, 'wall'),
    ('moon', '月亮灯', '🌙', 90, 'wall'), ('trophy', '奖杯柜', '🏆', 200, 'right')]]
FURN = {x['code']: x for x in FURNITURE}
ROOM_SLOTS = [('bed', '小窝'), ('rug', '地毯'), ('left', '左边'), ('right', '右边'), ('wall', '墙上')]

# —— 成就徽章墙（30 枚，自动颁发）——
BADGES = [
    ('first_quiz', '第一次答题', '✏️', 'quiz', 1), ('first_full', '第一次满分', '💯', 'quiz_full', 1), ('quiz90_10', '10 次 90 分以上', '🌟', 'quiz90', 10),
    ('quiz90_50', '50 次 90 分以上', '🏅', 'quiz90', 50), ('streak3', '连续 3 天', '🔥', 'streak_best', 3), ('streak7', '连续 7 天', '🔥', 'streak_best', 7),
    ('streak14', '连续 14 天', '🔥', 'streak_best', 14), ('streak30', '连续 30 天', '🏆', 'streak_best', 30), ('streak100', '连续 100 天', '👑', 'streak_best', 100),
    ('sport10', '运动打卡 10 次', '🏃', 'sport', 10), ('sport50', '运动打卡 50 次', '🤸', 'sport', 50), ('english10', '英语跟读 10 次', '🔤', 'english', 10),
    ('english50', '英语跟读 50 次', '🎤', 'english', 50), ('lesson10', '看课 10 次', '📺', 'lesson', 10), ('reading10', '朗读背诵 10 次', '📜', 'reading', 10),
    ('exam1', '第一次单元测', '📝', 'exam', 1), ('exam90_5', '单元测 5 次 90+', '🎓', 'exam90', 5), ('hw10', '作业打卡 10 次', '📒', 'homework', 10),
    ('praise10', '好表现 10 次', '⭐', 'praise', 10), ('praise50', '好表现 50 次', '🌈', 'praise', 50), ('review20', '错题复习答对 20 道', '🍇', 'review', 20),
    ('feed50', '喂食 50 次', '🍎', 'feed', 50), ('lv10', '宠物 Lv10', '🐣', 'level', 10), ('lv18', '宠物长成成年', '🦁', 'level', 18),
    ('lv30', '宠物满级', '🌠', 'level', 30), ('evolve', '第一次进化', '💎', 'evolved', 1), ('rare', '领养稀有宠物', '🦊', 'rare', 1),
    ('myth', '领养神兽', '🐉', 'myth', 1), ('wish', '实现一个心愿', '🎁', 'wish', 1), ('saver', '储蓄罐攒到 500', '🐷', 'saving', 500)]
BADGE = {b[0]: b for b in BADGES}


def badges_due(counts, have):
    """按累计数据算出该发的新徽章（已有的不重复发）。counts = {指标: 数}。"""
    return [b for b in BADGES if b[0] not in have and int(counts.get(b[3]) or 0) >= b[4]]


# —— 宠物台词的儿童安全过滤：只夸具体行为，不说「你真聪明」类评价，不出现不适合孩子的词 ——
_BAD_WORDS = ('聪明', '天才', '笨', '傻', '蠢', '死', '杀', '打你', '滚', '丑', '胖', '最棒的孩子', '比哥哥', '比妹妹', '比别人', '第一名', '排名')


def safe_line(text, limit=32):
    t = (text or '').strip().strip('"“”「」').replace('\n', ' ')
    if not t or len(t) > limit * 2 or any(w in t for w in _BAD_WORDS):
        return ''
    return t[:limit]


def weekly_diary(name, pet_name, w):
    """每周成长报告的「宠物日记」口吻（只说做了什么，不比较、不评价聪明）。w = 本周统计。"""
    lines = ['亲爱的%s：' % name]
    if w.get('days'):
        lines.append('这周你有 %d 天来看我，我每天都吃得饱饱的。' % w['days'])
    else:
        lines.append('这周你好像很忙，我一直在等你哦。')
    acts = []
    if w.get('quiz'):
        acts.append('答题 %d 次' % w['quiz'])
    if w.get('sport'):
        acts.append('运动 %d 次' % w['sport'])
    if w.get('english'):
        acts.append('英语跟读 %d 次' % w['english'])
    if w.get('lesson'):
        acts.append('看课 %d 次' % w['lesson'])
    if w.get('praise'):
        acts.append('好表现 %d 次' % w['praise'])
    if acts:
        lines.append('你做了：' + '、'.join(acts) + '。')
    if w.get('level_up'):
        lines.append('我长大了 %d 级，现在是 Lv%d 啦！' % (w['level_up'], w.get('level') or 1))
    if w.get('badges'):
        lines.append('我们一起拿到了新徽章：' + '、'.join(w['badges']) + '。')
    lines.append('下周也一起加油吧！—— 你的 %s' % pet_name)
    return '\n'.join(lines)


# ═══════════════════════════ 三期（2026-10-23）═══════════════════════════
# —— 节日物资：节日期间每天第一次打卡送 1 份（春节红包粮、端午粽子、中秋月饼……），喂了加饱食也加心情 ——
FEST_ITEMS = {
    'redpack': dict(name='红包粮', icon='🧧', act='feed', stat='satiety', amt=40, verb='喂食', mood=10),
    'tangyuan': dict(name='汤圆', icon='🍡', act='feed', stat='satiety', amt=40, verb='喂食', mood=10),
    'zongzi': dict(name='粽子', icon='🍙', act='feed', stat='satiety', amt=40, verb='喂食', mood=10),
    'mooncake': dict(name='月饼', icon='🥮', act='feed', stat='satiety', amt=40, verb='喂食', mood=10),
    'dumpling': dict(name='饺子', icon='🥟', act='feed', stat='satiety', amt=40, verb='喂食', mood=10),
    'candy': dict(name='节日糖果', icon='🍬', act='play', stat='mood', amt=30, verb='分享', mood=0),
    'cake': dict(name='生日蛋糕', icon='🎂', act='feed', stat='satiety', amt=50, verb='一起吃', mood=20),
}
ITEMS.update(FEST_ITEMS)
FEST_ITEM_OF = {'newyear': 'candy', 'spring': 'redpack', 'lantern': 'tangyuan', 'labor': 'candy', 'children': 'candy', 'dragonboat': 'zongzi',
                'school': 'candy', 'teacher': 'candy', 'midautumn': 'mooncake', 'national': 'candy', 'halloween': 'candy', 'winter': 'dumpling',
                'christmas': 'candy', 'birthday': 'cake'}

# —— 声音（PRD 3.8「孩子自己选声音」）：叫声风格 3 种、说话音色 4 种、音效主题包 12 个、升级音 4 种；选好立即生效 ——
VOICE_STYLES = [('orig', '原声', 0), ('cartoon', '卡通', 5), ('cute', '萌化', 5)]            # (code, 名字, 解锁等级)
TIMBRES = [('soft', '软萌', 0), ('lively', '活泼', 120), ('honest', '憨厚', 120), ('calm', '沉稳', 120)]   # (code, 名字, 积分；0 = 默认)
TIMBRE_VOICE = {'soft': (1.6, 1.0), 'lively': (1.35, 1.15), 'honest': (0.85, 0.9), 'calm': (1.0, 0.85)}  # 语音合成 (pitch, rate)
TIMBRE_TTS = {'soft': 'Cherry', 'lively': 'Serena', 'honest': 'Ethan', 'calm': 'Chelsie'}   # 通义语音合成的音色
UP_STYLES = [('horn', '号角'), ('piano', '钢琴'), ('firework', '烟花'), ('magic', '魔法铃')]
# 音效主题包：wave 波形、mul 音高倍数、notes 获得 / 升级的音阶、dur 时长倍数、echo 回声；ms = 连续打卡里程碑天数免费获得
SOUND_PACKS = [
    dict(code='snd_forest', name='森林', icon='🌲', price=0, wave='sine', mul=1.0, notes=[660, 990, 1320], dur=1.0, echo=0),
    dict(code='snd_ocean', name='海洋', icon='🌊', price=200, wave='sine', mul=0.8, notes=[392, 523, 659], dur=1.5, echo=0.25),
    dict(code='snd_space', name='太空', icon='🚀', price=250, wave='triangle', mul=1.3, notes=[880, 1320, 1760], dur=1.3, echo=0.35),
    dict(code='snd_magic', name='魔法', icon='🪄', price=0, ms=30, wave='sine', mul=1.5, notes=[1047, 1319, 1568], dur=1.2, echo=0.3),
    dict(code='snd_music', name='乐器', icon='🎹', price=200, wave='triangle', mul=1.0, notes=[523, 659, 784], dur=1.0, echo=0.1),
    dict(code='snd_robot', name='机器人', icon='🤖', price=200, wave='square', mul=0.9, notes=[440, 440, 880], dur=0.8, echo=0),
    dict(code='snd_candy', name='糖果', icon='🍭', price=150, wave='sine', mul=1.7, notes=[988, 1175, 1480], dur=0.8, echo=0.1),
    dict(code='snd_zoo', name='动物园', icon='🦁', price=150, wave='sawtooth', mul=0.9, notes=[392, 494, 587], dur=1.0, echo=0),
    dict(code='snd_rain', name='雨天', icon='🌧', price=150, wave='sine', mul=0.9, notes=[587, 698, 880], dur=1.4, echo=0.2),
    dict(code='snd_park', name='游乐场', icon='🎡', price=200, wave='triangle', mul=1.2, notes=[659, 784, 1047], dur=0.9, echo=0.1),
    dict(code='snd_china', name='中国风', icon='🏮', price=250, wave='triangle', mul=1.0, notes=[587, 659, 880], dur=1.3, echo=0.2),   # 宫商角徵羽
    dict(code='snd_fest', name='节日', icon='🎉', price=0, ms=14, wave='square', mul=1.1, notes=[784, 988, 1175], dur=1.0, echo=0.15),
]
SOUND_PACK = {x['code']: x for x in SOUND_PACKS}
SOUND_DEFAULT = {'voice': 'orig', 'timbre': 'soft', 'pack': 'snd_forest', 'up': 'horn', 'volume': 80, 'mute': False}


def fest_sound(code, year, seed=0):
    """节日限定音效：每个节日每年一套（按年份换音阶起点，年年不一样），节日期间自动启用，节后切回孩子自己选的。"""
    base = [523, 587, 659, 698, 784, 880, 988][(year + sum(map(ord, code or '')) + int(seed or 0) * 3) % 7]
    return dict(code='sf_%s%s_%d' % (code, ('.%d' % seed) if seed else '', year), name='%d %s音效' % (year, (FEST.get(code) or (0, '生日'))[1]), icon='🎊', price=0,
                wave='triangle' if code in ('spring', 'lantern', 'midautumn', 'dragonboat', 'winter') else 'square',
                mul=1.1, notes=[base, int(base * 1.25), int(base * 1.5)], dur=1.1, echo=0.2, festival=code, year=year)


def sound_view(cfg, owned, level, fest=None):
    """孩子端声音设置：当前选择 + 可选项（拥有 / 锁住 / 价格）。fest = 正在过的节日音效（自动启用，不改孩子的选择）。"""
    cur = dict(SOUND_DEFAULT, **(cfg or {}))
    if cur['voice'] != 'orig' and level < 5:
        cur['voice'] = 'orig'
    if cur['pack'] not in SOUND_PACK or (SOUND_PACK[cur['pack']]['price'] and cur['pack'] not in owned) or \
            (SOUND_PACK[cur['pack']].get('ms') and cur['pack'] not in owned):
        cur['pack'] = 'snd_forest'
    if cur['timbre'] != 'soft' and 'tb_' + cur['timbre'] not in owned:
        cur['timbre'] = 'soft'
    packs = [dict(p, owned=(p['price'] == 0 and not p.get('ms')) or p['code'] in owned) for p in SOUND_PACKS]
    active = fest or SOUND_PACK[cur['pack']]
    return {'cur': cur, 'packs': packs, 'active': active, 'fest': bool(fest),
            'voices': [{'code': c, 'name': n, 'level': l, 'locked': level < l} for c, n, l in VOICE_STYLES],
            'timbres': [{'code': c, 'name': n, 'price': pr, 'owned': pr == 0 or ('tb_' + c) in owned, 'pv': TIMBRE_VOICE[c]} for c, n, pr in TIMBRES],
            'ups': [{'code': c, 'name': n} for c, n in UP_STYLES]}


# —— 纪念相框（PRD 4.1：100 天纪念相框；三期再加 30 天、满级、进化、生日）——
FRAME_KINDS = [('streak30', '连续打卡 30 天', '🔥'), ('streak100', '连续打卡 100 天', '👑'), ('lv30', '宠物满级 Lv30', '🌟'),
               ('evolve', '宠物进化', '✨'), ('birthday', '生日派对', '🎂'), ('hatch', '第一次见面', '🥚')]
FRAME = {k[0]: k for k in FRAME_KINDS}


def frame_png(kind, pet, kid_name, date_str, extra='', size=1080):
    """生成纪念相框 PNG（方形，可保存 / 打印）：彩色相框 + 宠物 + 标题 + 日期。pet 同 wallpaper_png。"""
    from PIL import Image, ImageDraw
    k = FRAME.get(kind) or FRAME_KINDS[0]
    pal = {'streak30': ('#FFB561', '#FFE3C2'), 'streak100': ('#F5C24B', '#FFF4D6'), 'lv30': ('#9B5DE5', '#EFE6FF'),
           'evolve': ('#00BBF9', '#E3F0FF'), 'birthday': ('#F15BB5', '#FFE3EC'), 'hatch': ('#43AA8B', '#DDF7E3')}.get(k[0], ('#FF9F1C', '#FFF4D6'))
    W = H = max(480, min(2400, int(size or 1080)))
    s = W / 1080.0
    img = Image.new('RGBA', (W, H), _rgb(pal[1]))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([int(30 * s), int(30 * s), W - int(30 * s), H - int(30 * s)], radius=int(60 * s), outline=_rgb(pal[0]), width=int(26 * s))
    d.rounded_rectangle([int(80 * s), int(80 * s), W - int(80 * s), H - int(80 * s)], radius=int(40 * s), outline=_rgb(_lighten(pal[0], 0.35)), width=int(6 * s))
    rnd = random.Random(kind + (kid_name or ''))
    per = 2 * (W + H)
    for _i in range(28):                                    # 相框边上一圈小星星 / 爱心（沿边框均匀摆）
        t = (_i + rnd.random() * 0.4) / 28.0 * per
        m = 43 * s
        if t < W:
            x, y = t, m
        elif t < W + H:
            x, y = W - m, t - W
        elif t < 2 * W + H:
            x, y = W - (t - W - H), H - m
        else:
            x, y = m, H - (t - 2 * W - H)
        x, y = max(m, min(W - m, x)), max(m, min(H - m, y))
        pts = _star(x, y, 15 * s * rnd.choice((0.8, 1, 1.15))) if _i % 2 else _heart(x, y, 12 * s)
        d.polygon(pts, fill=_rgb(rnd.choice(('#FFFFFF', '#FFD166', '#FF9FB3'))))
    ps = int(700 * s)
    pimg = pet_png(pet.get('species'), pet.get('stage') or 'baby', 'happy', pet.get('equip'), 'normal', int(pet.get('lvskin') or 0), pet.get('evo') or '', size=ps)
    img.alpha_composite(pimg, (int((W - ps) / 2), int(190 * s)))
    d = ImageDraw.Draw(img)
    f1, f2, f3 = _font(int(64 * s)), _font(int(40 * s)), _font(int(34 * s))

    def ctext(y, t, f, c):
        try:
            tw = d.textlength(t, font=f)
        except Exception:                                    # noqa: BLE001
            tw = len(t) * f.size
        d.text(((W - tw) / 2, y), t, font=f, fill=c)
    ctext(int(130 * s), '— %s —' % k[1], f1, _rgb(_lighten(pal[0], -0.25)))
    ctext(int(880 * s), '%s 和 %s%s' % (kid_name or '', pet.get('name') or species(pet.get('species'))['name'], ('  ' + extra) if extra else ''), f2, (90, 74, 94, 255))
    ctext(int(940 * s), date_str or '', f3, (122, 106, 128, 255))
    return img.convert('RGB')


# —— 难度自动调节（PRD 3.5）：近 7 天完成率 < 50% 自动放宽为「任意 1 项打卡」，回到 80% 以上恢复 ——
DIFF_LOW, DIFF_HIGH, DIFF_DAYS = 0.5, 0.8, 7


def difficulty_next(relaxed, rate):
    """relaxed = 现在是否放宽中；rate = 近 7 天按家长原规则的完成率 → 返回新的 relaxed（None = 不变）。"""
    if not relaxed and rate < DIFF_LOW:
        return True
    if relaxed and rate >= DIFF_HIGH:
        return False
    return None


# —— 商城价格自动校准（PRD 第一节：按孩子近 4 周平均每日积分，每月 1 日调一次；家长改过价格的不动）——
PRICE_REF_DAILY = 30                     # 预置价格按「每天约 30 积分」设计（文具 1–3 天、课外书约 1 周）
PRICE_FACTOR_MIN, PRICE_FACTOR_MAX = 0.5, 3.0


def calibrated_price(base, avg_daily):
    if not base or not avg_daily:
        return base
    f = max(PRICE_FACTOR_MIN, min(PRICE_FACTOR_MAX, float(avg_daily) / PRICE_REF_DAILY))
    v = int(round(base * f / 5.0)) * 5
    return max(5, v)


# —— 电脑端声音（LockQuiz 锁屏弹层、悬浮球用）：服务器按孩子选的叫声风格 / 音效包合成 WAV，和网页同一套参数 ——
SPECIES_TONE = {'meow': ([700, 1100, 520], .32, 'triangle'), 'woof': ([260, 180, 160], .22, 'square'), 'oink': ([200, 260, 180], .25, 'sawtooth'),
                'squeak': ([1200, 1600, 1400], .18, 'sine'), 'quack': ([500, 380, 420], .22, 'square'), 'coo': ([420, 520, 380], .3, 'sine'),
                'chirp': ([1500, 1900, 1700], .15, 'sine'), 'yip': ([900, 1300, 800], .18, 'triangle'), 'grunt': ([180, 160, 140], .25, 'sawtooth'),
                'bark': ([350, 280, 300], .2, 'square'), 'hum': ([300, 360, 330], .4, 'sine'), 'neigh': ([600, 900, 500], .45, 'triangle'),
                'bell': ([1320, 1320, 1320], .8, 'sine'), 'song': ([880, 1175, 1568], .5, 'sine'), 'hum_low': ([110, 140, 120], .7, 'sine'),
                'roar_soft': ([180, 240, 150], .45, 'sawtooth')}


def _wave(kind, ph):
    x = ph % 1.0
    if kind == 'square':
        return 0.6 if x < 0.5 else -0.6
    if kind == 'sawtooth':
        return (2 * x - 1) * 0.6
    if kind == 'triangle':
        return 4 * x - 1 if x < 0.5 else 3 - 4 * x
    return math.sin(2 * math.pi * x)


def sound_wav(kind, cur=None, pack=None, species_sound='meow', rate=16000):
    """kind = get（获得物资）/ up（升级）/ eat / pop / cry（饿了、生病）/ happy（病好了）/ pet（叫一声）→ WAV 字节。"""
    import struct
    cur = dict(SOUND_DEFAULT, **(cur or {}))
    pk = pack or SOUND_PACK['snd_forest']
    vol = max(0, min(100, int(cur.get('volume') or 0))) / 100.0
    n0, dmul, wave, echo = pk.get('notes') or [660, 990, 1320], float(pk.get('dur') or 1), pk.get('wave') or 'sine', float(pk.get('echo') or 0)
    notes = []                                                # (起始秒, [f0, f1, f2], 时长, 波形, 颤音)

    def species(m=1.0, du=1.0, w=None, vib=0, t0=0.0):
        f, dur, wv = SPECIES_TONE.get(species_sound, SPECIES_TONE['meow'])
        if cur['voice'] == 'cartoon':
            m, du, wv = m * 1.35, du * 0.75, ('square' if wv == 'sawtooth' else ('triangle' if wv == 'sine' else wv))
        elif cur['voice'] == 'cute':
            m, du, wv, vib = m * 1.8, du * 0.85, 'sine', 9
        notes.append((t0, [x * m for x in f], dur * du, w or wv, vib))
    if kind == 'get':
        notes.append((0, [n0[0], n0[1], n0[2]], .35 * dmul, wave, 0))
        species(t0=.4)
    elif kind == 'up':
        st = cur.get('up') or 'horn'
        if st == 'piano':
            notes += [(i * .14, [f, f, f], .35 * dmul, 'triangle', 0) for i, f in enumerate(n0)]
        elif st == 'firework':
            notes.append((0, [200, 1600, 900], .5 * dmul, 'sawtooth', 0))
            notes += [(.45 + i * .08, [f, f * .8, f * .6], .2, 'sine', 0) for i, f in enumerate((1200, 1500, 1800))]
        elif st == 'magic':
            notes += [(i * .09, [f, f, f], .25, 'sine', 7) for i, f in enumerate((n0[2], n0[1] * 1.5, n0[2] * 1.5, n0[2] * 2))]
        else:
            notes += [(i * .16, [f, f, f * 1.01], .3 * dmul, 'triangle' if wave == 'sine' else wave, 0) for i, f in enumerate(n0)]
    elif kind == 'eat':
        notes.append((0, [n0[0] * .5, n0[0] * .75, n0[0] * .5], .2 * dmul, 'square' if wave == 'sine' else wave, 0))
    elif kind == 'cry':
        species(m=0.8, du=1.6, vib=5)
    elif kind == 'happy':
        species(m=1.15)
        species(m=1.3, t0=.35)
    elif kind == 'pet':
        species()
    else:
        notes.append((0, [n0[2] * .7, n0[0] * .5, n0[0] * .3], .12 * dmul, wave, 0))
    total = max(t0 + d for t0, _f, d, _w, _v in notes) + (0.25 if echo else 0.08)
    buf = [0.0] * int(rate * total)
    for t0, f, dur, wv, vib in notes:
        s0, ln = int(rate * t0), int(rate * dur)
        ph = 0.0
        for k in range(ln):
            t = k / float(rate)
            q = t / dur
            fr = f[0] + (f[1] - f[0]) * (q / .45) if q < .45 else f[1] + (f[2] - f[1]) * ((q - .45) / .55)
            if vib:
                fr *= 1 + 0.04 * math.sin(2 * math.pi * vib * t)
            ph += fr / rate
            env = min(1.0, t / 0.02) * min(1.0, (dur - t) / 0.05 if dur - t < 0.05 else 1.0)
            i = s0 + k
            if i < len(buf):
                buf[i] += _wave(wv, ph) * env * 0.5
    if echo:
        e = int(rate * 0.18)
        for i in range(e, len(buf)):
            buf[i] += buf[i - e] * echo
    peak = max(1e-6, max(abs(x) for x in buf))
    g = 0.8 * vol / peak
    frames = b''.join(struct.pack('<h', int(max(-1.0, min(1.0, x * g)) * 32767)) for x in buf)
    return struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF', 36 + len(frames), b'WAVE', b'fmt ', 16, 1, 1, rate, rate * 2, 2, 16, b'data', len(frames)) + frames
