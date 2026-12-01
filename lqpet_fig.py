"""家庭打卡 · AI 公仔形象（2026-11-01「孩子说现在的宠物一点都不好看，我截图这些才好看」「需要大小差不多，需要是动画，可以动，也可以说话」
「跟我截图的还不一样，需要重新做，表情、头上头饰、装饰都要带上」→ 定：AI 画图（截图同画风）+ 程序 3D（转一转看三面）两个都要）。

画风：潮玩盲盒 / 搪胶公仔 —— Q 版大头、超大亮晶晶眼睛（白眼眶、蓝瞳孔、高光）、粉腮红、小眉毛、张嘴笑露小虎牙、白肚皮、短腿，柔和影棚光。
只学画风，不照抄任何现成 IP 角色（截图里的角色是别人家的）。

怎么保证「同一只」：每个物种（+ 换色皮肤）先文生图画一张「基础形象」，之后的等级装扮、衣服帽子、表情都用「改图」在这张上面改，
不重新画 → 脸、身材、颜色都不变。穿什么和 3D 用同一份 lqpet.look3d（等级形态装扮逐级累加 + 自己穿的按部位顶替），两边永远一致。

一套形象 = 正常（张嘴笑）+ 闭嘴（说话时和正常来回切 = 嘴巴一张一合）+ 闭眼（眨眼、睡觉）+ 难过（饿了 / 生病时才画）。
"""
import hashlib
import json

STYLE = ('潮玩盲盒公仔，3D 渲染，哑光软陶 / 植绒质感（绒感质地，不要塑料反光），Q 版二头身：大圆头、小胖身子、短短的腿、短短的小手，'
         '%s，粉色腮红，米白色的嘴筒，开心地笑，'
         '米白色圆肚皮，配色柔和好看，全身正面站立、身体微微侧一点，居中，占画面八成高，纯白色背景，柔和影棚灯光，干净，高清，C4D，OC 渲染')
EYES_PLAIN = '黑亮的圆圆大眼睛、每只眼睛两个白色高光'
EYES_MYTH = '超大圆眼睛（白色眼眶、蓝色瞳孔、亮晶晶的高光）、一对软软的小眉毛、张嘴笑露出两颗小虎牙'
NEG = '文字, 水印, logo, 签名, 真实照片, 恐怖, 暴力, 多只动物, 复杂背景, 阴影, 地面, 边框, 畸形, 多余的手脚, 模糊'
KEEP = '保持角色的脸、身材、颜色、画风完全不变，纯白色背景，全身正面站立，不要加文字。'

T2I_MODEL = 'wanx2.1-t2i-plus'
EDIT_MODEL = 'qwen-image-edit'
T2I_PRICE = 0.2                 # 元 / 张（估算偏高一点，按这个记账控上限）
EDIT_PRICE = 0.3

# 物种的样子（给 AI 的描述；颜色按 lqpet.SPECIES 的配色说）
LOOKS = {
    'ragdoll': '布偶猫，奶白色长毛，脸和耳朵是浅灰棕色，蓝眼睛', 'orange': '橘猫，橘黄色毛，额头有深橘色条纹', 'samoyed': '萨摩耶小狗，雪白蓬松的毛',
    'corgi': '柯基小狗，橘黄色毛、白色嘴巴和肚皮、大尖耳朵', 'shiba': '柴犬，橙黄色毛、白色脸颊和肚皮、卷尾巴', 'piggy': '小香猪，粉色，圆圆的猪鼻子',
    'bunny': '小白兔，长耳朵，耳朵里是粉色', 'hamster': '仓鼠，奶黄色毛，圆鼓鼓的腮帮子', 'duck': '小黄鸭，嫩黄色，橙色小扁嘴', 'penguin': '小企鹅，深蓝灰色背、白色脸和肚皮、橙色小嘴',
    'redpanda': '小熊猫，橙红色毛、白色眉斑和脸颊、环纹大尾巴', 'fox': '小狐狸，橙色毛、白色脸颊和尾巴尖、大尖耳朵', 'koala': '考拉，浅灰色毛、毛茸茸的大圆耳朵、大黑鼻子',
    'seal': '小海豹，浅灰白色，圆滚滚', 'alpaca': '羊驼，奶油色卷毛', 'unicorn': '小独角兽，白色、金色的角、彩虹色鬃毛',
    'qilin': '小麒麟（中国神兽），薄荷绿色身体、金色小鳞片、果冻质感的金色鹿角', 'phoenix': '小凤凰（中国神兽），红色和金黄色羽毛、漂亮的羽冠',
    'azure': '小青龙（中国神兽），天蓝色身体、粉色果冻质感的龙角和发冠、白色卷云形的脸颊毛', 'whitetiger': '小白虎（中国神兽），白色毛、灰色虎纹',
    'vermilion': '小朱雀（中国神兽），朱红色羽毛、金色羽冠', 'xuanwu': '小玄武（中国神兽），绿色小乌龟、背着带花纹的龟壳',
    'baize': '小白泽（中国神兽），雪白色、淡紫色小角、身边飘着一本发光的书', 'pixiu': '小貔貅（中国神兽），金黄色、一只小角、圆滚滚',
    'hedgehog': '小刺猬，浅棕色脸、背上软软的小刺', 'squirrel': '小松鼠，橙棕色、蓬松的大尾巴', 'fawn': '小鹿，浅棕色、背上有白色小斑点',
    'monkey': '小猴子，棕色毛、浅色脸', 'otter': '小海獭，棕色毛、浅色脸', 'lion': '小狮子，金黄色、橙色蓬蓬的鬃毛', 'kun': '小鲲（中国神兽），浅蓝色像小鲸鱼、带小鳞片',
    'jiuwei': '小九尾狐（中国神兽），奶白色、九条蓬松的尾巴、粉色耳朵', 'capybara': '卡皮巴拉，棕色，一脸淡定', 'panda': '大熊猫，黑白色、黑眼圈、黑耳朵',
    'blackcat': '小黑猫，黑色毛、金色眼睛', 'owl': '小猫头鹰，棕色羽毛、浅色脸盘', 'raccoon': '小浣熊，灰色毛、黑色眼罩、环纹尾巴',
    'axolotl': '六角恐龙，粉色、头两边有粉色的羽状鳃', 'sloth': '小树懒，浅棕色、眼睛周围深色', 'dino': '小恐龙，嫩绿色、背上一排小尖刺',
    'dolphin': '小海豚，浅蓝色', 'nian': '小年兽（中国神兽），红色身体、金色的角、喜庆', 'west_highland': '西高地小狗，雪白色', 'bichon': '比熊小狗，雪白色卷毛、圆脑袋',
    'border_collie': '边牧小狗，黑白色', 'golden': '金毛小狗，金黄色毛', 'husky': '哈士奇小狗，灰白色、蓝眼睛', 'tabby': '虎斑猫，浅棕色、深棕色条纹',
    'winter_hamster': '银狐仓鼠，银白色', 'persian': '波斯猫，奶白色长毛、扁扁的脸', 'angora': '安哥拉兔，雪白蓬松的长毛、长耳朵', 'suanni': '小狻猊（中国神兽），金黄色、橙红色蓬蓬的鬃毛',
    'succulent': '多肉精灵，嫩绿色像多肉植物、头上长着多肉叶片',
}

# 部位 + 造型 → 中文（和 3D 的 lqpet.look3d 用同一份 wear）
SHAPE_WORD = {
    'hat_bow': '头上戴一个蝴蝶结发卡', 'hat_grad': '头上戴一顶学士帽', 'hat_chef': '头上戴一顶白色厨师帽', 'hat_crown': '头上戴一顶金色小皇冠',
    'hat_gold_crown': '头上戴一顶镶宝石的华丽金冠', 'hat_straw': '头上戴一顶插着小白花的草帽', 'hat_helmet': '头上戴一顶小头盔', 'hat_bunny': '头上戴一个兔耳朵发箍',
    'hat_beanie': '头上戴一顶带毛球的毛线帽', 'hat_flower': '头上戴一圈彩色小花环', 'hat_party': '头上戴一顶尖尖的派对帽',
    'cl_tee': '穿一件小 T 恤', 'cl_school': '穿一套小学生校服', 'cl_space': '穿一套白色宇航服（胸前有控制面板、背着氧气背包）', 'cl_hanfu': '穿一件古风汉服',
    'cl_soccer': '穿一件印着数字 10 的足球服', 'cl_rain': '穿一件亮亮的小雨衣', 'cl_pajama': '穿一套印满小星星的睡衣', 'cl_hoodie': '穿一件连帽卫衣',
    'cl_suit': '穿一件小礼服、打着领结', 'cape': '背后披一件小披风',
    'ac_scarf': '脖子上围一条小围巾', 'ac_bowtie': '脖子上系一个小领结', 'ac_bell': '脖子上挂一个金色小铃铛', 'ac_star': '脖子上戴一个星星项圈',
    'ac_glasses': '戴一副圆圆的小眼镜', 'ac_flower': '胸前别一朵小花', 'ac_bag': '斜挎一个小包', 'badge': '胸前别一枚金色星星徽章',
    'fx_stars': '身边环绕着小星星', 'fx_bubbles': '身边飘着泡泡', 'fx_sakura': '身边飘着樱花花瓣', 'fx_halo': '头顶有一个金色光环', 'fx_hearts': '身边飘着小爱心',
    'sparkle': '身边闪着金色小星光',
}
EVO_WORD = {'scholar': '手里捧着一本小书', 'active': '额头戴一条运动发带', 'singer': '手里拿着一个小麦克风'}
VARIANTS = {
    'closed': '把嘴巴改成闭着嘴、嘴角上扬的微笑，其它地方完全不变。',
    'blink': '把两只眼睛改成闭上的弯弯眼（像在甜甜地睡觉），其它地方完全不变。',
    'sad': '把表情改成委屈难过：眉毛八字往下、眼睛含着一滴小泪珠、嘴巴扁扁的，其它地方完全不变。',
    # ★ 2026-11-10「宠物转圈给我展示的就是一张纸」「宠物形态需要刚从蛋里面出来就要有，不能是一张纸」：
    #   同一只再画两个角度（四分之三侧面、背面），转圈时一帧帧换角度 —— 是真的转过去看到侧面、后背，不是一张纸在转
    'turn': ('把这个角色转个身：身体和脸转向画面左边大约 45 度（四分之三侧面），能看到一边的侧脸、耳朵和身子侧面，'
             '还是同一只（脸、身材、颜色、衣服、配饰、画风都完全不变），纯白色背景，全身站立，不要加文字。'),
    'back': ('画这个角色的背面：完全转过身去背对我们，看到后脑勺、后背和尾巴（衣服、配饰的背面也画出来），'
             '还是同一只（身材、颜色、衣服、画风都完全不变），纯白色背景，全身站立，不要加文字。'),
}
TURN_VARS = ('turn', 'back')


def color_word(hexc):
    """#RRGGBB → 大概的中文颜色（给 AI 说衣服颜色）。"""
    try:
        h = hexc.lstrip('#')
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except (ValueError, AttributeError, IndexError):
        return ''
    import colorsys
    hh, ll, ss = colorsys.rgb_to_hls(r / 255.0, g / 255.0, b / 255.0)
    if ll > 0.9:
        return '白色'
    if ll < 0.22:
        return '黑色'
    if ss < 0.18:
        return '灰色'
    deg = hh * 360
    for lim, nm in ((15, '红色'), (40, '橙色'), (65, '黄色'), (160, '绿色'), (200, '青蓝色'), (255, '蓝色'), (290, '紫色'), (335, '粉色'), (361, '红色')):
        if deg < lim:
            if nm == '红色' and ll > 0.72:
                return '粉色'
            return ('浅' + nm) if ll > 0.75 and nm not in ('粉色',) else nm
    return ''


def base_prompt(code, name, skin='', myth=False):
    look = LOOKS.get(code) or name
    sk = '，全身是%s' % color_word(skin) if skin else ''
    return '一只超级可爱的%s%s。%s。' % (look, sk, STYLE % (EYES_MYTH if myth else EYES_PLAIN))


def wear_words(wear, evo=''):
    out = []
    for layer in ('head', 'face', 'neck', 'chest', 'torso', 'back', 'bag', 'wings', 'halo', 'aura', 'fx'):
        w = (wear or {}).get(layer)
        if not w:
            continue
        if layer == 'wings':
            out.append('背后长出一对%s小翅膀' % ('金色' if w.get('gold') else '白色'))
            continue
        if layer == 'halo':
            out.append('头顶飘着一个金色光环')
            continue
        if layer == 'aura':
            out.append('全身散发淡淡的金色光芒')
            continue
        word = SHAPE_WORD.get(w.get('s') or '')
        if not word:
            continue
        cw = color_word(w.get('c') or '') if w.get('c') and layer in ('head', 'torso', 'neck', 'back', 'bag') and w.get('s') not in ('hat_crown', 'hat_gold_crown', 'hat_chef') else ''
        if cw:
            for k in ('一顶', '一件', '一套', '一条', '一个', '一副'):
                if k in word:
                    word = word.replace(k, k + cw, 1)
                    break
        out.append(word)
    if evo in EVO_WORD:
        out.append(EVO_WORD[evo])
    return out


def edit_prompt(wear, evo=''):
    ws = wear_words(wear, evo)
    if not ws:
        return ''
    return '给这个角色加上：%s。%s' % ('；'.join(ws), KEEP)


def base_key(code, skin=''):
    return hashlib.sha1(('base|%s|%s' % (code, skin or '')).encode()).hexdigest()[:20]


def look_key(look):
    """同一套形象的编号：物种 + 皮肤 + 穿的（不含表情 / 状态 / 阶段：公仔大小统一，表情另出变体）。"""
    sp = (look or {}).get('sp') or {}
    k = {'c': sp.get('code'), 'sk': look.get('skin') or '', 'w': look.get('wear') or {}}
    if look.get('ref'):                                 # ★ 2026-11-10 家长给了参考图 / 要求：这只单独一套图
        k['ref'] = look['ref']
    return hashlib.sha1(json.dumps(k, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:20]


def variant_for(look):
    """look → 主图用哪个表情变体：睡觉 = 闭眼；难过 / 饿 / 生病 = 难过；其它 = 正常。"""
    ex = (look or {}).get('expr') or 'happy'
    if ex == 'sleep':
        return 'blink'
    if ex == 'sad' or (look or {}).get('state') in ('hungry', 'sick', 'stunted'):
        return 'sad'
    return ''
