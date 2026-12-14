"""班级宠物养成、宠物互动/投票/排行与激励体系路由模块。"""
import json
import os
import re
import time
from datetime import datetime
from flask import jsonify, render_template, request
from flask_login import current_user, login_required


def register_class_pets_routes(app, ctx):
    IntegrityError = ctx['IntegrityError']
    Response = ctx['Response']
    ZhixuClass = ctx['ZhixuClass']
    ZhixuClassBoardConfig = ctx['ZhixuClassBoardConfig']
    ZhixuClassCadre = ctx['ZhixuClassCadre']
    ZhixuClassCycleReward = ctx['ZhixuClassCycleReward']
    ZhixuClassGroup = ctx['ZhixuClassGroup']
    ZhixuClassPetExtension = ctx['ZhixuClassPetExtension']
    ZhixuClassPoll = ctx['ZhixuClassPoll']
    ZhixuClassRule = ctx['ZhixuClassRule']
    ZhixuClassSeatPlan = ctx['ZhixuClassSeatPlan']
    ZhixuCustomPet = ctx['ZhixuCustomPet']
    ZhixuEvaluation = ctx['ZhixuEvaluation']
    ZhixuPointLedger = ctx['ZhixuPointLedger']
    ZhixuShopItem = ctx['ZhixuShopItem']
    ZhixuShopOrder = ctx['ZhixuShopOrder']
    ZhixuStudent = ctx['ZhixuStudent']
    _HERE = ctx['_HERE']
    _fig_file = ctx['_fig_file']
    _fig_save = ctx['_fig_save']
    _fig_t2i = ctx['_fig_t2i']
    _fig_url = ctx['_fig_url']
    _lq_asr_cfg = ctx['_lq_asr_cfg']
    abort = ctx['abort']
    db = ctx['db']
    e = ctx['e']
    ex = ctx['ex']
    get_local_now = ctx['get_local_now']
    get_setting = ctx['get_setting']
    io = ctx['io']
    secrets = ctx['secrets']
    set_setting = ctx['set_setting']
    threading = ctx['threading']
    timedelta = ctx['timedelta']

    @app.route('/zhixu/class-pets', methods=['GET', 'POST'])
    @login_required
    def zhixu_class_pets():
        """全新班级宠物积分中心：班级/学生、评价及可撤回积分流水、排行榜、可爱小卖部和兑换记录。"""
        if current_user.role == 'student':
            abort(403)
        from sqlalchemy import desc
        import random as _rnd
        import lqpet as _lqpet
        owner_id = int(current_user.id)

        _TIER_LABELS = {'normal': '普通', 'rare': '稀有', 'myth': '神兽'}
        _LEGACY_PET_MAP = {
            'dragon': ('azure', '小祥云'),
            'fox': ('corgi', '星星狐'),
            'cat': ('ragdoll', '奶油猫'),
            'panda': ('redpanda', '竹竹熊'),
            'unicorn': ('unicorn', '彩虹独角兽'),
            'whale': ('samoyed', '泡泡鲸'),
            'rabbit': ('bunny', '棉花兔'),
            'deer': ('alpaca', '森林鹿'),
        }
        _PET_GROUPS = {
            'west_highland': ('dog', '萌犬天团'), 'bichon': ('dog', '萌犬天团'), 'border_collie': ('dog', '萌犬天团'),
            'shiba': ('dog', '萌犬天团'), 'golden': ('dog', '萌犬天团'), 'samoyed': ('dog', '萌犬天团'),
            'husky': ('dog', '萌犬天团'), 'corgi': ('dog', '萌犬天团'),
            'tabby': ('cat', '软萌喵星'), 'persian': ('cat', '软萌喵星'), 'ragdoll': ('cat', '软萌喵星'), 'orange': ('cat', '软萌喵星'),
            'bunny': ('forest', '绿野部落'), 'angora': ('forest', '绿野部落'), 'hamster': ('forest', '绿野部落'),
            'winter_hamster': ('forest', '绿野部落'), 'alpaca': ('forest', '绿野部落'),
            'redpanda': ('forest', '绿野部落'), 'succulent': ('forest', '绿野部落'),
            'duck': ('water', '水中伙伴'),
            'unicorn': ('shanhai', '山海灵宠'), 'suanni': ('shanhai', '山海灵宠'),
            'azure': ('myth', '国风神兽'), 'whitetiger': ('myth', '国风神兽'),
            'vermilion': ('myth', '国风神兽'), 'pixiu': ('myth', '国风神兽'),
        }
        _ZODIAC_CODES = {'hamster', 'winter_hamster', 'whitetiger', 'bunny', 'angora', 'azure', 'shiba', 'corgi', 'golden', 'husky', 'samoyed', 'bichon'}
        _OT_CAT_MAP = {
            'guofeng': ('myth', '国风神兽', 'myth', '神兽'),
            'wild': ('forest', '绿野部落', 'normal', '普通'),
            'dog': ('dog', '萌犬天团', 'normal', '普通'),
            'cat': ('cat', '软萌喵星', 'normal', '普通'),
            'shanhai': ('shanhai', '山海灵宠', 'rare', '稀有'),
            'water': ('water', '水中伙伴', 'rare', '稀有'),
            'zodiac': ('zodiac', '生肖萌宝', 'rare', '稀有'),
            'secret': ('myth', '盲盒隐藏', 'myth', '隐藏款'),
        }
        ot_pet_by_code = {}
        ot_pet_by_name = {}
        community_buildings = []
        _ot_json_path = os.path.join(_HERE, 'static', 'pets', 'ot_catalog.json')
        _ot_pets_raw = []
        if os.path.isfile(_ot_json_path):
            try:
                with open(_ot_json_path, 'r', encoding='utf-8') as _f:
                    _ot_data = json.load(_f)
                community_buildings = _ot_data.get('buildings') or []
                _ot_pets_raw = _ot_data.get('pets') or []
                for _op in _ot_pets_raw:
                    _ocode = str(_op.get('code') or '').strip()
                    _oname = str(_op.get('name') or '').strip()
                    if _ocode:
                        ot_pet_by_code[_ocode] = _op
                    if _oname:
                        ot_pet_by_name[_oname] = _op
            except Exception:
                pass

        pet_catalog = []
        pet_name_by_code = {}
        _seen_pet_names = set()
        for _sp in _lqpet.SPECIES:
            if _sp['code'] in _lqpet.ART_SPECIES:
                _code = _sp['code']
                _nm = _sp['name']
                pet_name_by_code[_code] = _nm
                _seen_pet_names.add(_nm)
                _gk, _gl = _PET_GROUPS.get(_code, ('forest', '绿野部落'))
                _ot_match = ot_pet_by_name.get(_nm) or {}
                pet_catalog.append({
                    'code': _code,
                    'name': _nm,
                    'tier': _sp.get('tier', 'normal'),
                    'tier_label': _TIER_LABELS.get(_sp.get('tier', 'normal'), '普通'),
                    'group_key': _gk,
                    'group_label': _gl,
                    'is_zodiac': _code in _ZODIAC_CODES,
                    'img_lv1': '/static/pets/%s/lv1.webp?v=20261209' % _code,
                    'img_lv8': '/static/pets/%s/lv8.webp?v=20261209' % _code,
                    'card_img': '/static/pets/%s/card.webp?v=20261209' % _code,
                    'description': str(_ot_match.get('description') or ('软萌可爱的「%s」陪伴你一起认真学习、记录每一次进步成长。' % _nm)),
                    'stages': ['/static/pets/%s/lv%d.webp?v=20261209' % (_code, lv) for lv in range(1, 9)],
                    'has_8_stages': True,
                })

        for _op in _ot_pets_raw:
            _ocode = str(_op.get('code') or '').strip()
            _oname = str(_op.get('name') or '').strip()
            _oimg = str(_op.get('img') or '').strip()
            if not _ocode or not _oname or not _oimg:
                continue
            if _oname in _seen_pet_names:
                continue
            _seen_pet_names.add(_oname)
            pet_name_by_code[_ocode] = _oname
            _gk, _gl, _tk, _tl = _OT_CAT_MAP.get(_op.get('category') or 'wild', ('forest', '绿野部落', 'normal', '普通'))
            _ostages = [u for u in (_op.get('stages') or []) if u] or [_oimg]
            pet_catalog.append({
                'code': _ocode,
                'name': _oname,
                'tier': _tk,
                'tier_label': _tl,
                'group_key': _gk,
                'group_label': _gl,
                'is_zodiac': (_op.get('category') == 'zodiac'),
                'is_blind': bool(_op.get('is_blind')),
                'img_lv1': _oimg,
                'img_lv8': _ostages[-1],
                'card_img': str(_op.get('card_img') or ''),
                'description': str(_op.get('description') or ('软萌可爱的「%s」陪伴你一起认真学习、记录每一次进步成长。' % _oname)),
                'stages': _ostages,
                'has_8_stages': len(_ostages) >= 2,
            })

        def _ensure_custom_pet_card(fk, nm, theme_tag='custom'):
            card_fp = _fig_file(fk, 'card')
            if os.path.exists(card_fp):
                return _fig_url(fk, 'card')
            src_fp = _fig_file(fk, '')
            if not os.path.exists(src_fp):
                return ''
            try:
                from PIL import Image as _Img, ImageDraw as _Draw, ImageFont as _Font, ImageFilter as _Filter
                import math as _math
                W, H = 357, 480
                pal = {
                    'holiday':  ((76, 20, 28),  (168, 52, 46),  (255, 224, 148), '节假日'),
                    'school':   ((18, 42, 78),  (44, 102, 152), (246, 220, 152), '校园限定'),
                    'trending': ((48, 28, 66),  (124, 72, 148), (255, 218, 156), '热门限定'),
                }.get(theme_tag, ((46, 32, 18), (128, 86, 44), (252, 218, 142), '专属守护'))
                c_top, c_mid, c_glow, virtue = pal
                canvas = _Img.new('RGBA', (W, H), (28, 20, 14, 255))
                px = canvas.load()
                cx, cy = W * 0.5, H * 0.43
                max_d = _math.hypot(W * 0.65, H * 0.55)
                for y in range(H):
                    ty = y / (H - 1)
                    for x in range(W):
                        d = _math.hypot(x - cx, y - cy) / max_d
                        glow = max(0.0, 1.0 - d * 1.15) ** 1.8
                        r = c_top[0] * (1 - ty) + c_mid[0] * ty
                        g = c_top[1] * (1 - ty) + c_mid[1] * ty
                        b = c_top[2] * (1 - ty) + c_mid[2] * ty
                        r = int(min(255, r * (1 - glow * 0.72) + c_glow[0] * glow * 0.85))
                        g = int(min(255, g * (1 - glow * 0.72) + c_glow[1] * glow * 0.85))
                        b = int(min(255, b * (1 - glow * 0.72) + c_glow[2] * glow * 0.85))
                        vig = max(0.55, 1.0 - max(0.0, d - 0.55) * 0.75)
                        px[x, y] = (int(r * vig), int(g * vig), int(b * vig), 255)
                halo = _Img.new('RGBA', (W, H), (0, 0, 0, 0))
                hd = _Draw.Draw(halo)
                hd.ellipse((cx - 122, cy - 122, cx + 122, cy + 122), outline=(255, 224, 142, 140), width=4)
                halo = halo.filter(_Filter.GaussianBlur(2))
                canvas = _Img.alpha_composite(canvas, halo)
                pet = _Img.open(src_fp).convert('RGBA')
                sc = min(256 / max(1, pet.width), 266 / max(1, pet.height))
                nw, nh = max(1, int(pet.width * sc)), max(1, int(pet.height * sc))
                pet = pet.resize((nw, nh), _Img.Resampling.LANCZOS)
                canvas.alpha_composite(pet, (int(cx - nw / 2), int(cy - nh / 2 + 16)))
                bd = _Draw.Draw(canvas)
                gold_hi, gold_mid, bronze = (242, 206, 126, 255), (196, 148, 68, 255), (66, 42, 20, 235)
                bd.rounded_rectangle((4, 4, W - 5, H - 5), radius=18, outline=bronze, width=7)
                bd.rounded_rectangle((8, 8, W - 9, H - 9), radius=15, outline=gold_hi, width=2)
                bd.rounded_rectangle((14, 14, W - 15, H - 15), radius=11, outline=gold_mid, width=1)
                font_path = next((p for p in (
                    '/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',
                    '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
                    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
                    r'C:\Windows\Fonts\msyhbd.ttc',
                ) if os.path.exists(p)), None)
                f_name = _Font.truetype(font_path, 22) if font_path else _Font.load_default()
                f_v = _Font.truetype(font_path, 22) if font_path else _Font.load_default()
                label_nm = (nm or 'AI萌宠')[:8]
                nb = bd.textbbox((0, 0), label_nm, font=f_name)
                px1, py1 = 22, 22
                px2, py2 = min(W - 22, px1 + (nb[2] - nb[0]) + 42), py1 + (nb[3] - nb[1]) + 18
                bd.rounded_rectangle((px1, py1, px2, py2), radius=18, fill=(62, 38, 18, 235), outline=gold_hi, width=2)
                bd.ellipse((px1 + 10, (py1 + py2) // 2 - 6, px1 + 22, (py1 + py2) // 2 + 6), fill=gold_hi)
                bd.text((px1 + 30, py1 + 6), label_nm, font=f_name, fill=(255, 244, 214, 255))
                vb = bd.textbbox((0, 0), virtue, font=f_v)
                mw = max(124, (vb[2] - vb[0]) + 48)
                mx1, my1, mx2, my2 = int(cx - mw / 2), H - 70, int(cx + mw / 2), H - 24
                bd.rounded_rectangle((mx1, my1, mx2, my2), radius=23, fill=(76, 48, 22, 242), outline=gold_hi, width=2)
                bd.text((cx - (vb[2] - vb[0]) / 2, my1 + 8), virtue, font=f_v, fill=(255, 244, 210, 255))
                os.makedirs(os.path.dirname(card_fp), exist_ok=True)
                canvas.convert('RGB').save(card_fp, 'PNG')
                return _fig_url(fk, 'card')
            except Exception:
                return ''

        def _ensure_custom_pet_stages(fk):
            """为所有既有与新建 AI 定制宠物自动合成并永久缓存 8 阶进化图（Lv.1 幼态 → Lv.8 黄金神兽满阶），零额外 API 费用。"""
            base_fp = _fig_file(fk, '')
            fallback_url = _fig_url(fk)
            if not fallback_url or not os.path.isfile(base_fp):
                return [fallback_url] * 8 if fallback_url else []
            urls = []
            # 8 阶视觉成长参数：(体型缩放, 光环色RGB, 星星数, 是否有光环, 是否有金冠, 是否有圣光射线)
            specs = [
                (0.68, (254, 243, 199), 0,  False, False, False),  # Lv.1 萌芽幼态
                (0.74, (147, 197, 253), 4,  True,  False, False),  # Lv.2 灵动成长
                (0.80, (110, 231, 183), 7,  True,  False, False),  # Lv.3 闪耀进阶
                (0.86, (196, 181, 253), 10, True,  False, False),  # Lv.4 璀璨蜕变
                (0.91, (252, 211, 77),  14, True,  False, True),   # Lv.5 星辉觉醒
                (0.95, (251, 146, 60),  18, True,  True,  True),   # Lv.6 圣光守护
                (0.99, (244, 114, 182), 22, True,  True,  True),   # Lv.7 苍穹神兽
                (1.03, (250, 204, 21),  28, True,  True,  True),   # Lv.8 银河传说满阶
            ]
            src_img = None
            for idx, (sc, col, star_cnt, has_ring, has_crown, has_rays) in enumerate(specs, start=1):
                st_key = f'lv{idx}'
                st_fp = _fig_file(fk, st_key)
                if not (os.path.isfile(st_fp) and os.path.getsize(st_fp) > 2048):
                    try:
                        import math as _m
                        from PIL import Image as _Img, ImageDraw as _IDraw, ImageFilter as _IFilt
                        if src_img is None:
                            src_img = _Img.open(base_fp).convert('RGBA')
                        S = 512
                        canvas = _Img.new('RGBA', (S, S), (255, 255, 255, 0))
                        # 1. 背景柔光晕 & 圣光射线
                        glow = _Img.new('RGBA', (S, S), (0, 0, 0, 0))
                        gd = _IDraw.Draw(glow)
                        cx, cy = S // 2, int(S * 0.54)
                        if has_rays:
                            for k in range(16):
                                ang = (k * 22.5) * _m.pi / 180.0
                                r_in, r_out = 90, 238
                                a1, a2 = ang - 0.06, ang + 0.06
                                pts = [
                                    (cx + r_in * _m.cos(a1), cy + r_in * _m.sin(a1)),
                                    (cx + r_out * _m.cos(a1), cy + r_out * _m.sin(a1)),
                                    (cx + r_out * _m.cos(a2), cy + r_out * _m.sin(a2)),
                                    (cx + r_in * _m.cos(a2), cy + r_in * _m.sin(a2)),
                                ]
                                gd.polygon(pts, fill=col + (52 if idx < 8 else 78,))
                        if has_ring:
                            rad = int(148 + idx * 9)
                            gd.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=col + (48,), outline=col + (185,), width=4 + (idx // 3))
                            if idx >= 6:
                                rad2 = rad + 18
                                gd.ellipse((cx - rad2, cy - rad2, cx + rad2, cy + rad2), outline=(255, 226, 120, 210), width=3)
                        glow = glow.filter(_IFilt.GaussianBlur(radius=6 if idx < 5 else 4))
                        canvas.alpha_composite(glow)
                        # 2. 按阶位等比缩放并居中放置 AI 定制宠物主体
                        pet_box = int(S * 0.78 * sc)
                        pet_im = src_img.copy()
                        pet_im.thumbnail((pet_box, pet_box), _Img.LANCZOS)
                        px = (S - pet_im.width) // 2
                        py = int(S * 0.56 - pet_im.height // 2)
                        canvas.alpha_composite(pet_im, (px, max(44, py)))
                        # 3. 阶位星芒粒子 & 高阶黄金皇冠
                        fg = _Img.new('RGBA', (S, S), (0, 0, 0, 0))
                        fd = _IDraw.Draw(fg)
                        for k in range(star_cnt):
                            ang = (k * 137.5) * _m.pi / 180.0
                            rr = 140 + ((k * 29) % 92)
                            sx, sy = int(cx + rr * _m.cos(ang)), int(cy + rr * _m.sin(ang))
                            sr = 4 + (k % 5)
                            fd.polygon([(sx, sy - sr * 2), (sx + sr, sy), (sx, sy + sr * 2), (sx - sr, sy)], fill=(255, 245, 180, 225))
                        if has_crown:
                            cy_top = max(18, py - 24)
                            cw = 48 + (idx - 6) * 10
                            c_pts = [
                                (cx - cw, cy_top + 36), (cx - cw + 8, cy_top + 6),
                                (cx - cw // 2, cy_top + 22), (cx, cy_top),
                                (cx + cw // 2, cy_top + 22), (cx + cw - 8, cy_top + 6),
                                (cx + cw, cy_top + 36),
                            ]
                            fd.polygon(c_pts, fill=(250, 204, 21, 245), outline=(180, 83, 9, 255))
                            for gx in (cx - cw // 2, cx, cx + cw // 2):
                                fd.ellipse((gx - 5, cy_top + 22, gx + 5, cy_top + 32), fill=(239, 68, 68, 255) if gx == cx else (56, 189, 248, 255))
                        canvas.alpha_composite(fg)
                        # 纯白底合并以便 mix-blend-mode:multiply 在卡片中无缝融合
                        white_bg = _Img.new('RGBA', (S, S), (255, 255, 255, 255))
                        white_bg.alpha_composite(canvas)
                        os.makedirs(os.path.dirname(st_fp), exist_ok=True)
                        white_bg.convert('RGB').save(st_fp, 'PNG')
                    except Exception:
                        pass
                u = _fig_url(fk, st_key) or fallback_url
                urls.append(u)
            return urls

        custom_pets = ZhixuCustomPet.query.filter_by(owner_id=owner_id).order_by(ZhixuCustomPet.id.desc()).limit(40).all()
        custom_pet_by_code = {cp.code: cp for cp in custom_pets}
        custom_stages_by_code = {}
        for cp in custom_pets:
            if cp.status == 'ready' and cp.fig_key:
                _c_url = _fig_url(cp.fig_key)
                if not _c_url:
                    continue
                _c_card = _ensure_custom_pet_card(cp.fig_key, cp.name, cp.theme_tag)
                _c_stages = _ensure_custom_pet_stages(cp.fig_key)
                custom_stages_by_code[cp.code] = _c_stages
                pet_name_by_code[cp.code] = cp.name
                pet_catalog.insert(0, {
                    'code': cp.code,
                    'name': cp.name,
                    'tier': 'myth' if cp.theme_tag == 'holiday' else 'rare',
                    'tier_label': '节假日限定' if cp.theme_tag == 'holiday' else ('校园主题' if cp.theme_tag == 'school' else ('流行定制' if cp.theme_tag == 'trending' else 'AI 定制')),
                    'group_key': 'ai_custom',
                    'group_label': '✨ AI 定制萌宠',
                    'img_lv1': _c_stages[0] if _c_stages else _c_url,
                    'img_lv8': _c_stages[-1] if _c_stages else _c_url,
                    'card_img': _c_card,
                    'description': cp.prompt_text or ('专属 AI 定制守护宠物「%s」（支持 8 阶进化成长）' % cp.name),
                    'stages': _c_stages or [_c_url],
                    'has_8_stages': True,
                    'is_custom': True,
                    'custom_id': cp.id,
                })

        _AI_STYLE_PROMPTS = {
            'plush3d': '3D 毛绒手办公仔质感（皮克斯 / 泡泡玛特盲盒风），蓬松柔软毛发，大圆亮晶晶眼睛，柔和棚拍光，纯白色背景，全身居中，无文字无水印',
            'blindbox': '潮玩哑光搪胶盲盒公仔，Q版二头身，细腻丝绒磨砂材质，可爱粉腮红，柔和影棚光，纯白色背景，全身居中，无文字无水印',
            'guofeng': '国风3D萌系瑞兽手办，玉石与丝绒质感，祥云点缀，柔和光晕，纯白色背景，全身居中，无文字无水印',
            'cyber': '未来萌系轻机甲3D手办，圆润流线型外壳配发光小耳朵，柔和棚拍光，纯白色背景，全身居中，无文字无水印',
        }
        _now_m = get_local_now().month
        _SEASONAL_HOLIDAYS = {
            12: ('圣诞季限定', [
                ('圣诞小驯鹿', '戴着红色圣诞帽与金色小铃铛的毛绒小驯鹿，怀抱小礼物盒'),
                ('暖冬圣诞雪人', '戴着红白条纹围巾和针织帽的圆滚滚3D毛绒小雪人'),
            ]),
            1: ('新春限定', [
                ('新春小醒狮', '红金配色喜庆可爱的3D毛绒小醒狮，额头有小金元宝'),
                ('好运锦鲤龙', '红白渐变带金色小龙角的Q版吉祥锦鲤小神兽'),
            ]),
            2: ('新春元宵限定', [
                ('新春小醒狮', '红金配色喜庆可爱的3D毛绒小醒狮，提着迷你红灯笼'),
                ('元宵汤圆兔', '软糯雪白抱着小灯笼的圆滚滚元宵小兔'),
            ]),
            3: ('春日樱花限定', [
                ('樱花小狐狸', '粉白毛色、耳畔别着樱花花瓣的3D毛绒小狐狸'),
                ('春游小花兔', '背着迷你草编小书包、戴着雏菊花环的毛绒小兔'),
            ]),
            4: ('春日踏青限定', [
                ('青团小青蛙', '嫩绿色软萌毛绒小青蛙，头顶一片小荷叶'),
                ('风筝小柴犬', '系着天蓝色小领巾、元气满满的春日毛绒小柴犬'),
            ]),
            5: ('端午六一限定', [
                ('端午小龙粽', '披着翠绿粽叶小斗篷的3D毛绒小青龙'),
                ('六一气球熊', '抱着彩色气球的奶油色毛绒小熊'),
            ]),
            6: ('六一仲夏限定', [
                ('六一气球熊', '戴着派对小帽、抱着星星抱枕的3D毛绒小熊'),
                ('仲夏西瓜猫', '戴着绿色西瓜帽子的圆滚滚毛绒小橘猫'),
            ]),
            7: ('夏日海滩限定', [
                ('冲浪小海獭', '戴着太阳镜抱着迷你冲浪板的3D毛绒小海獭'),
                ('冰沙小企鹅', '圆滚滚戴着泳圈的浅蓝色3D毛绒小企鹅'),
            ]),
            8: ('夏日星空限定', [
                ('星空独角兽', '淡紫色带着星光小翅膀的3D毛绒小独角兽'),
                ('向日葵仓鼠', '戴着向日葵花瓣头套的圆滚滚毛绒小仓鼠'),
            ]),
            9: ('开学中秋限定', [
                ('中秋桂花玉兔', '雪白毛绒怀抱金色小月饼与桂花枝的玉兔'),
                ('开学状元猫头鹰', '戴着迷你学士帽和圆眼镜的聪明小猫头鹰'),
            ]),
            10: ('金秋国庆限定', [
                ('红旗小熊猫', '挥舞迷你小红旗、戴着星星徽章的3D毛绒小熊猫'),
                ('金秋枫叶小鹿', '棕橘色毛绒、鹿角点缀红枫叶的小梅花鹿'),
            ]),
            11: ('暖冬围巾限定', [
                ('暖冬围巾雪豹', '蓬松灰白毛发、围着格子厚围巾的3D毛绒小雪豹'),
                ('栗子松鼠宝宝', '抱着大颗糖炒栗子的蓬松尾巴3D毛绒小松鼠'),
            ]),
        }
        _season_label, _season_items = _SEASONAL_HOLIDAYS.get(_now_m, _SEASONAL_HOLIDAYS[12])
        ai_pet_presets = {
            'season_label': _season_label,
            'holidays': [{'name': n, 'desc': ds, 'theme_tag': 'holiday'} for n, ds in _season_items],
            'all_holidays': [
                {'name': '新春小醒狮', 'desc': '红金配色喜庆可爱的3D毛绒小醒狮，提着迷你红灯笼', 'theme_tag': 'holiday'},
                {'name': '元宵花灯兔', 'desc': '软糯雪白抱着发亮元宵花灯的圆滚滚3D毛绒小兔', 'theme_tag': 'holiday'},
                {'name': '端午小龙粽', 'desc': '披着翠绿粽叶小斗篷、系着五彩绳的3D毛绒小青龙', 'theme_tag': 'holiday'},
                {'name': '六一气球熊', 'desc': '戴着派对小礼帽、抱着彩色气球的奶油色3D毛绒小熊', 'theme_tag': 'holiday'},
                {'name': '中秋桂花玉兔', 'desc': '雪白毛绒怀抱金色小月饼与桂花枝的3D毛绒玉兔', 'theme_tag': 'holiday'},
                {'name': '教师节感恩猫头鹰', 'desc': '戴着圆眼镜、手捧鲜花贺卡的温暖3D毛绒小猫头鹰', 'theme_tag': 'holiday'},
                {'name': '国庆红星熊猫', 'desc': '挥舞迷你小红旗、戴着金色五角星徽章的3D毛绒小熊猫', 'theme_tag': 'holiday'},
                {'name': '圣诞小驯鹿', 'desc': '戴着红色圣诞帽与金色小铃铛的毛绒小驯鹿，怀抱小礼物盒', 'theme_tag': 'holiday'},
            ],
            'school_themes': [
                {'name': '运动会健儿狮', 'desc': '穿着运动服、戴着金牌和运动发带的活力3D毛绒小狮子', 'theme_tag': 'school'},
                {'name': '毕业季学士熊', 'desc': '穿着迷你学士服、戴着流苏学士帽手拿毕业卷轴的3D毛绒小熊', 'theme_tag': 'school'},
                {'name': '开学元气小兔', 'desc': '背着可爱小书包、戴着小红花徽章的元气3D毛绒小兔', 'theme_tag': 'school'},
                {'name': '数学思维猫头鹰', 'desc': '戴着金丝圆眼镜、抱着迷你三角尺和魔方的聪明3D毛绒猫头鹰', 'theme_tag': 'school'},
                {'name': '英语环球小熊', 'desc': '戴着英伦小礼帽、抱着迷你地球仪和英文绘本的3D毛绒小熊', 'theme_tag': 'school'},
                {'name': '诗词国风小狐狸', 'desc': '穿着淡雅青衫、手持古风折扇和毛笔的3D毛绒小狐狸', 'theme_tag': 'school'},
                {'name': '科创机甲小龙', 'desc': '戴着科幻护目镜、背着迷你火箭喷射包的3D毛绒小青龙', 'theme_tag': 'school'},
                {'name': '校园阅读小柴犬', 'desc': '戴着贝雷帽、怀抱精装童话书的乖巧3D毛绒小柴犬', 'theme_tag': 'school'},
            ],
            'trending': [
                {'name': '佛系卡皮巴拉', 'desc': '淡定微笑、头顶一颗鲜亮小橘子的3D毛绒水豚卡皮巴拉', 'theme_tag': 'trending'},
                {'name': '太空宇航柴犬', 'desc': '穿着白色迷你宇航服、胸前带星星徽章的3D毛绒小柴犬', 'theme_tag': 'trending'},
                {'name': '珍珠奶茶水獭', 'desc': '怀里抱着一杯迷你珍珠奶茶的圆滚滚3D毛绒小水獭', 'theme_tag': 'trending'},
                {'name': '草莓甜心熊', 'desc': '淡粉色草莓香气的3D毛绒小熊，戴着绿色草莓蒂小帽', 'theme_tag': 'trending'},
                {'name': '功夫国宝熊猫', 'desc': '系着红色小发带、抱拳卖萌的3D毛绒大熊猫宝宝', 'theme_tag': 'trending'},
                {'name': '魔法猫头鹰', 'desc': '披着星月斗篷、戴着圆眼镜的3D毛绒小猫头鹰', 'theme_tag': 'trending'},
            ],
            'styles': [
                ('plush3d', '🧸 3D 毛绒手办'),
                ('blindbox', '🎁 潮玩盲盒'),
                ('guofeng', '🐉 国风瑞兽'),
                ('cyber', '🚀 未来萌机甲'),
            ],
        }

        def _student_pet_info(stu):
            pts = max(0, int(stu.points or 0))
            level = min(30, 1 + (pts // 15))
            tier = _lqpet.art_tier(level)
            tier_name = _lqpet.ART_TIER_NAMES[max(0, min(len(_lqpet.ART_TIER_NAMES) - 1, tier - 1))]
            raw_code = str(stu.pet_code or '').strip()
            stages_list = []
            if raw_code in custom_pet_by_code and custom_pet_by_code[raw_code].status == 'ready' and custom_pet_by_code[raw_code].fig_key:
                art_code = raw_code
                _cst = custom_stages_by_code.get(raw_code) or _ensure_custom_pet_stages(custom_pet_by_code[raw_code].fig_key)
                _sidx = max(0, min(len(_cst) - 1, int(level or 1) - 1)) if _cst else 0
                img_url = _cst[_sidx] if _cst else _fig_url(custom_pet_by_code[raw_code].fig_key)
                stages_list = _cst or [img_url] * 8
            elif raw_code in _lqpet.ART_SPECIES:
                art_code = raw_code
                lv_stage = max(1, min(8, int(level or 1)))
                img_url = '/static/pets/%s/lv%d.webp?v=20261209' % (art_code, lv_stage)
                stages_list = ['/static/pets/%s/lv%d.webp?v=20261209' % (art_code, i) for i in range(1, 9)]
            elif raw_code in ot_pet_by_code and (ot_pet_by_code[raw_code].get('stages') or ot_pet_by_code[raw_code].get('img')):
                art_code = raw_code
                _ot_stages = list(ot_pet_by_code[raw_code].get('stages') or [])
                if _ot_stages:
                    _sidx = max(0, min(len(_ot_stages) - 1, int(level or 1) - 1))
                    img_url = _ot_stages[_sidx]
                    stages_list = _ot_stages
                else:
                    img_url = ot_pet_by_code[raw_code]['img'] + '?v=20261209'
                    stages_list = [img_url] * 8
            else:
                art_code = _LEGACY_PET_MAP[raw_code][0] if raw_code in _LEGACY_PET_MAP else ''
                lv_stage = max(1, min(8, int(level or 1)))
                img_url = ('/static/pets/%s/lv%d.webp?v=20261209' % (art_code, lv_stage)) if art_code else ''
                stages_list = ['/static/pets/%s/lv%d.webp?v=20261209' % (art_code, i) for i in range(1, 9)] if art_code else []
            prog_in_lv = pts % 15
            return {
                'level': level,
                'tier': tier,
                'tier_name': tier_name,
                'art_code': art_code,
                'img_url': img_url,
                'stages': stages_list,
                'progress_pct': int(round((prog_in_lv / 15.0) * 100)),
                'to_next': 15 - prog_in_lv,
            }

        def owned_class(cid):
            row = ZhixuClass.query.filter_by(id=int(cid or 0), owner_id=owner_id).first()
            if row is None:
                raise ValueError('班级不存在或无权访问')
            return row

        def owned_student(sid):
            row = ZhixuStudent.query.filter_by(id=int(sid or 0), owner_id=owner_id).first()
            if row is None:
                raise ValueError('学生不存在或无权访问')
            return row

        if request.method == 'POST':
            d = request.get_json(silent=True) or request.form.to_dict()
            act = str(d.get('act') or '')
            try:
                if act == 'class_add':
                    name = str(d.get('name') or '').strip()[:60]
                    if not name:
                        raise ValueError('请填写班级名称')
                    row = ZhixuClass(owner_id=owner_id, name=name, grade=str(d.get('grade') or '')[:30], school=str(d.get('school') or '')[:100])
                    db.session.add(row); db.session.flush()
                    # 新班级预置一组可编辑的童趣奖励货架商品；不是旧数据迁移。
                    starter = [('免作业一次','🎁',1,20),('免周末作业一次','📚',1,20),('作业减半一次','✏️',1,20),('免值日一天','🌷',1,20),('免跑操一次','🏃',1,20),('出门条一张','🎟️',1,20),('看电影一次','🎬',1,20),('优先选座权','🪑',1,20),('家长群表扬一次','💌',1,20)]
                    for nm, ico, price, stock in starter:
                        db.session.add(ZhixuShopItem(owner_id=owner_id, class_id=row.id, name=nm, category='privilege', icon=ico, description='用课堂徽章兑换的班级奖励', price=price, stock=stock, enabled=True))
                    db.session.commit()
                    return jsonify(ok=True, msg='班级创建成功，已准备 9 件示例奖励商品', class_id=row.id)
                if act == 'student_add':
                    cls = owned_class(d.get('class_id'))
                    names = d.get('names') or d.get('name') or ''
                    if isinstance(names, list): names = '\n'.join(str(x) for x in names)
                    clean = list(dict.fromkeys(x.strip()[:60] for x in str(names).replace('，','\n').replace(',', '\n').splitlines() if x.strip()))
                    if not clean: raise ValueError('请输入至少一个学生姓名')
                    if len(clean) > 100: raise ValueError('一次最多添加 100 名学生')
                    existing = {x.name for x in ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).all()}
                    added = 0
                    for nm in clean:
                        if nm not in existing:
                            db.session.add(ZhixuStudent(owner_id=owner_id, class_id=cls.id, name=nm)); added += 1
                    db.session.commit()
                    return jsonify(ok=True, msg='已新增 %d 名学生' % added)
                if act == 'batch_points_adjust':
                    raw_ids = d.get('student_ids') or []
                    if not isinstance(raw_ids, list) or not raw_ids or len(raw_ids) > 100:
                        raise ValueError('请选择 1 至 100 名学生')
                    delta = int(d.get('delta') or 0)
                    note = str(d.get('note') or '').strip()[:200]
                    if delta == 0 or abs(delta) > 100:
                        raise ValueError('批量积分调整范围为 -100 至 100，且不能为 0')
                    rows = ZhixuStudent.query.filter(
                        ZhixuStudent.owner_id == owner_id,
                        ZhixuStudent.id.in_([int(x) for x in raw_ids])
                    ).all()
                    if len(rows) != len(set(int(x) for x in raw_ids)):
                        raise ValueError('部分学生不存在或无权操作')
                    if any(int(x.points or 0) + delta < 0 for x in rows):
                        raise ValueError('部分学生积分不足，本次批量操作未执行')
                    for stu in rows:
                        stu.points = int(stu.points or 0) + delta
                        db.session.add(ZhixuPointLedger(owner_id=owner_id, class_id=stu.class_id,
                            student_id=stu.id, delta=delta, balance_after=stu.points, kind='batch_manual',
                            note=note or '教师批量积分操作', created_by_id=owner_id))
                    db.session.commit()
                    return jsonify(ok=True, msg='已为 %d 名学生完成批量积分调整' % len(rows))
                if act == 'student_delete':
                    stu = owned_student(d.get('student_id'))
                    # Keep ledger/evaluation history; only remove the roster entry after explicit confirmation.
                    stu.name = '（已移除）' + stu.name[:45]
                    db.session.commit()
                    return jsonify(ok=True, msg='学生已从名单标记移除，历史记录保留')
                if act == 'student_edit':
                    stu = owned_student(d.get('student_id'))
                    name = str(d.get('name') or '').strip()[:60]
                    student_no = str(d.get('student_no') or '').strip()[:40]
                    if not name:
                        raise ValueError('学生姓名不能为空')
                    stu.name = name
                    stu.student_no = student_no
                    db.session.commit()
                    return jsonify(ok=True, msg='学生信息已更新')
                if act == 'student_transfer':
                    target_cls = owned_class(d.get('target_class_id'))
                    raw_ids = d.get('student_ids') or ([d.get('student_id')] if d.get('student_id') else [])
                    if not isinstance(raw_ids, list) or not raw_ids or len(raw_ids) > 100:
                        raise ValueError('请选择 1 至 100 名学生进行转班')
                    rows = ZhixuStudent.query.filter(
                        ZhixuStudent.owner_id == owner_id,
                        ZhixuStudent.id.in_([int(x) for x in raw_ids])
                    ).all()
                    if not rows:
                        raise ValueError('未找到可转班的学生')
                    for stu in rows:
                        stu.class_id = target_cls.id
                    db.session.commit()
                    return jsonify(ok=True, msg='已将 %d 名学生转入「%s」' % (len(rows), target_cls.name))
                if act == 'student_random_pets':
                    cls = owned_class(d.get('class_id'))
                    overwrite = bool(d.get('overwrite'))
                    rows = ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).filter(~ZhixuStudent.name.like('（已移除）%')).all()
                    assigned = 0
                    for stu in rows:
                        if overwrite or not (stu.pet_code or '').strip():
                            pick = _rnd.choice(pet_catalog)
                            stu.pet_code = pick['code']
                            stu.pet_name = pick['name']
                            assigned += 1
                    db.session.commit()
                    return jsonify(ok=True, msg=('已为 %d 名学生随机分配宠物伙伴' % assigned) if assigned else '全班学生都已有宠物伙伴啦')
                if act == 'student_pet':
                    stu = owned_student(d.get('student_id'))
                    code = str(d.get('pet_code') or '').strip()[:40]
                    name = str(d.get('pet_name') or '').strip()[:60]
                    if code in pet_name_by_code:
                        default_name = pet_name_by_code[code]
                    elif code in _LEGACY_PET_MAP:
                        default_name = _LEGACY_PET_MAP[code][1]
                    else:
                        raise ValueError('请选择有效的宠物形象')
                    stu.pet_code = code; stu.pet_name = name or default_name
                    db.session.commit()
                    return jsonify(ok=True, msg='已为 %s 领养/更换宠物「%s」' % (stu.name, stu.pet_name))
                if act == 'points_adjust':
                    stu = owned_student(d.get('student_id'))
                    delta = int(d.get('delta') or 0)
                    note = str(d.get('note') or '').strip()[:200]
                    if delta == 0 or abs(delta) > 500: raise ValueError('积分调整范围为 -500 至 500，且不能为 0')
                    bal = int(stu.points or 0) + delta
                    if bal < 0: raise ValueError('积分不足，不能扣至负数')
                    stu.points = bal
                    ledger = ZhixuPointLedger(owner_id=owner_id, class_id=stu.class_id, student_id=stu.id, delta=delta,
                                              balance_after=bal, kind='manual', note=note or '教师快速操作', created_by_id=owner_id)
                    db.session.add(ledger); db.session.commit()
                    return jsonify(ok=True, msg='积分已更新', balance=bal)
                if act == 'evaluation_add':
                    stu = owned_student(d.get('student_id'))
                    title = str(d.get('title') or '').strip()[:100]
                    note = str(d.get('note') or '').strip()[:200]
                    delta = int(d.get('delta') or 0)
                    if not title: raise ValueError('请填写评价内容')
                    if delta == 0 or abs(delta) > 100: raise ValueError('单次评价积分范围为 -100 至 100，且不能为 0')
                    old_info = _student_pet_info(stu)
                    bal = int(stu.points or 0) + delta
                    if bal < 0: raise ValueError('学生积分不足，不能扣至负数')
                    stu.points = bal
                    new_info = _student_pet_info(stu)
                    ev = ZhixuEvaluation(owner_id=owner_id, class_id=stu.class_id, student_id=stu.id, title=title, note=note,
                                         delta=delta, created_by_id=owner_id)
                    db.session.add(ev); db.session.flush()
                    ledger = ZhixuPointLedger(owner_id=owner_id, class_id=stu.class_id, student_id=stu.id, delta=delta,
                                              balance_after=bal, kind='evaluation', note=title + (('：' + note) if note else ''),
                                              ref_id=ev.id, created_by_id=owner_id)
                    db.session.add(ledger); db.session.flush(); ev.ledger_id = ledger.id
                    db.session.commit()
                    leveled_up = bool(stu.pet_code and new_info['level'] > old_info['level'])
                    return jsonify(
                        ok=True,
                        msg=('🎉 评价已记录，%s 的宠物进化到 Lv.%d！' % (stu.name, new_info['level'])) if leveled_up else '评价已记录，积分已更新',
                        leveled_up=leveled_up,
                        old_level=old_info['level'],
                        new_level=new_info['level'],
                        new_img_url=new_info['img_url'],
                        student_name=stu.name,
                        pet_name=stu.pet_name or '守护宠物',
                    )
                if act == 'evaluation_revoke':
                    ev = ZhixuEvaluation.query.filter_by(id=int(d.get('evaluation_id') or 0), owner_id=owner_id).first()
                    if ev is None: raise ValueError('评价记录不存在')
                    if ev.status != 'active': raise ValueError('该评价已经撤回，不能重复操作')
                    stu = owned_student(ev.student_id)
                    reverse = -int(ev.delta or 0)
                    # 冲销必须与原流水严格相反；若学生已花掉奖励积分，余额允许暂时为负，后续新积分先抵扣。
                    bal = int(stu.points or 0) + reverse
                    stu.points = bal
                    rev = ZhixuPointLedger(owner_id=owner_id, class_id=ev.class_id, student_id=stu.id, delta=reverse,
                                           balance_after=bal, kind='evaluation_reversal', note='撤回评价：' + ev.title,
                                           ref_id=ev.id, created_by_id=owner_id)
                    db.session.add(rev); db.session.flush()
                    ev.status = 'revoked'; ev.revoked_by_id = owner_id; ev.revoked_at = get_local_now()
                    original = db.session.get(ZhixuPointLedger, ev.ledger_id) if ev.ledger_id else None
                    if original: original.reversed_by_id = rev.id
                    db.session.commit()
                    return jsonify(ok=True, msg='评价已撤回，积分已反向冲销')
                if act == 'shop_item_add':
                    cls = owned_class(d.get('class_id'))
                    name = str(d.get('name') or '').strip()[:100]
                    price = int(d.get('price') or 0); stock = int(d.get('stock') or 0)
                    if not name or price < 1 or price > 100000 or stock < 0 or stock > 100000: raise ValueError('商品名称、积分价格或库存不正确')
                    it = ZhixuShopItem(owner_id=owner_id, class_id=cls.id, name=name, category=str(d.get('category') or 'privilege')[:30],
                                       icon=str(d.get('icon') or '🎁')[:16], description=str(d.get('description') or '')[:240], price=price, stock=stock)
                    db.session.add(it); db.session.commit()
                    return jsonify(ok=True, msg='商品已上架')
                if act == 'shop_item_duplicate':
                    src = ZhixuShopItem.query.filter_by(id=int(d.get('item_id') or 0), owner_id=owner_id).first()
                    if src is None:
                        raise ValueError('商品不存在或无权复制')
                    clone = ZhixuShopItem(owner_id=owner_id, class_id=src.class_id,
                        name=(src.name + '（副本）')[:100], category=src.category, icon=src.icon,
                        description=src.description, price=src.price, stock=src.stock, enabled=False)
                    db.session.add(clone); db.session.commit()
                    return jsonify(ok=True, msg='商品已复制为草稿，请检查后上架')
                if act == 'shop_item_edit':
                    it = ZhixuShopItem.query.filter_by(id=int(d.get('item_id') or 0), owner_id=owner_id).first()
                    if it is None:
                        raise ValueError('商品不存在或无权编辑')
                    name = str(d.get('name') or '').strip()[:100]
                    price = int(d.get('price') or 0); stock = int(d.get('stock') or 0)
                    if not name or price < 1 or price > 100000 or stock < 0 or stock > 100000:
                        raise ValueError('商品名称、积分价格或库存不正确')
                    it.name = name; it.price = price; it.stock = stock
                    it.icon = str(d.get('icon') or it.icon)[:16]
                    it.description = str(d.get('description') or '')[:240]
                    it.category = str(d.get('category') or it.category)[:30]
                    db.session.commit()
                    return jsonify(ok=True, msg='商品信息已保存')
                if act == 'shop_item_toggle':
                    it = ZhixuShopItem.query.filter_by(id=int(d.get('item_id') or 0), owner_id=owner_id).first()
                    if it is None: raise ValueError('商品不存在')
                    it.enabled = not bool(it.enabled); db.session.commit()
                    return jsonify(ok=True, msg='商品状态已更新')
                if act == 'redeem':
                    stu = owned_student(d.get('student_id'))
                    it = ZhixuShopItem.query.filter_by(id=int(d.get('item_id') or 0), owner_id=owner_id, class_id=stu.class_id, enabled=True).first()
                    if it is None: raise ValueError('商品不存在或已下架')
                    qty = max(1, min(10, int(d.get('quantity') or 1)))
                    if it.stock < qty: raise ValueError('库存不足')
                    total = int(it.price) * qty
                    if stu.points < total: raise ValueError('学生积分不足')
                    stu.points -= total; it.stock -= qty
                    order = ZhixuShopOrder(owner_id=owner_id, class_id=stu.class_id, student_id=stu.id, item_id=it.id,
                                           item_name=it.name, quantity=qty, points=total, status='pending')
                    db.session.add(order); db.session.flush()
                    db.session.add(ZhixuPointLedger(owner_id=owner_id, class_id=stu.class_id, student_id=stu.id, delta=-total,
                                                    balance_after=stu.points, kind='shop_redeem', note='兑换：%s × %d' % (it.name, qty),
                                                    ref_id=order.id, created_by_id=owner_id))
                    db.session.commit()
                    return jsonify(ok=True, msg='兑换申请已提交，等待教师确认')
                if act == 'order_handle':
                    order = ZhixuShopOrder.query.filter_by(id=int(d.get('order_id') or 0), owner_id=owner_id).first()
                    if order is None or order.status != 'pending': raise ValueError('订单不存在或已处理')
                    status = str(d.get('status') or '')
                    if status not in ('delivered', 'rejected'): raise ValueError('无效的订单状态')
                    order.status = status; order.handled_by_id = owner_id; order.handled_at = get_local_now()
                    if status == 'rejected':
                        stu = owned_student(order.student_id); stu.points += order.points
                        it = db.session.get(ZhixuShopItem, order.item_id)
                        if it: it.stock += order.quantity
                        db.session.add(ZhixuPointLedger(owner_id=owner_id, class_id=order.class_id, student_id=stu.id,
                                                        delta=order.points, balance_after=stu.points, kind='shop_refund',
                                                        note='兑换拒绝退款：' + order.item_name, ref_id=order.id, created_by_id=owner_id))
                    db.session.commit()
                    return jsonify(ok=True, msg='订单已处理')
                if act == 'group_save':
                    cls = owned_class(d.get('class_id'))
                    gid = int(d.get('group_id') or 0)
                    name = str(d.get('name') or '').strip()[:60]
                    color = str(d.get('color') or '#4f46e5').strip()[:24]
                    if not name:
                        raise ValueError('请填写小组名称')
                    raw_mids = d.get('member_ids') or []
                    valid_ids = {x.id for x in ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).all()}
                    clean_mids = [int(x) for x in raw_mids if str(x).isdigit() and int(x) in valid_ids]
                    if gid:
                        grp = ZhixuClassGroup.query.filter_by(id=gid, owner_id=owner_id, class_id=cls.id).first()
                        if grp is None:
                            raise ValueError('小组不存在')
                        grp.name = name; grp.color = color
                        grp.member_ids_json = json.dumps(list(dict.fromkeys(clean_mids)))
                    else:
                        grp = ZhixuClassGroup(
                            owner_id=owner_id, class_id=cls.id, name=name, color=color,
                            member_ids_json=json.dumps(list(dict.fromkeys(clean_mids))),
                        )
                        db.session.add(grp)
                    db.session.commit()
                    return jsonify(ok=True, msg='小组方案已保存')
                if act == 'group_delete':
                    grp = ZhixuClassGroup.query.filter_by(id=int(d.get('group_id') or 0), owner_id=owner_id).first()
                    if grp is None:
                        raise ValueError('小组不存在')
                    db.session.delete(grp); db.session.commit()
                    return jsonify(ok=True, msg='小组已删除')
                if act == 'group_points_adjust':
                    grp = ZhixuClassGroup.query.filter_by(id=int(d.get('group_id') or 0), owner_id=owner_id).first()
                    if grp is None:
                        raise ValueError('小组不存在')
                    delta = int(d.get('delta') or 0)
                    title = str(d.get('title') or '').strip()[:100] or ('小组集体' + ('表扬' if delta > 0 else '提醒'))
                    if delta == 0 or abs(delta) > 100:
                        raise ValueError('小组积分范围为 -100 至 100，且不能为 0')
                    mids = [int(x) for x in (json.loads(grp.member_ids_json or '[]') or [])]
                    if not mids:
                        raise ValueError('该小组暂无成员，请先分配成员')
                    rows = ZhixuStudent.query.filter(ZhixuStudent.owner_id == owner_id, ZhixuStudent.class_id == grp.class_id, ZhixuStudent.id.in_(mids)).all()
                    if any(int(x.points or 0) + delta < 0 for x in rows):
                        raise ValueError('组内部分学生积分不足，本次小组扣分未执行')
                    for stu in rows:
                        stu.points = int(stu.points or 0) + delta
                        ev = ZhixuEvaluation(owner_id=owner_id, class_id=stu.class_id, student_id=stu.id, title='[%s] %s' % (grp.name, title), note='小组集体操作', delta=delta, created_by_id=owner_id)
                        db.session.add(ev); db.session.flush()
                        lg = ZhixuPointLedger(owner_id=owner_id, class_id=stu.class_id, student_id=stu.id, delta=delta, balance_after=stu.points, kind='group_eval', note='[%s] %s' % (grp.name, title), ref_id=ev.id, created_by_id=owner_id)
                        db.session.add(lg); db.session.flush(); ev.ledger_id = lg.id
                    db.session.commit()
                    return jsonify(ok=True, msg='已为「%s」共 %d 名成员调整 %+d 积分' % (grp.name, len(rows), delta))
                if act == 'seat_save':
                    cls = owned_class(d.get('class_id'))
                    rows_cnt = max(3, min(10, int(d.get('rows_count') or 6)))
                    cols_cnt = max(3, min(12, int(d.get('cols_count') or 8)))
                    raw_seats = d.get('seats') or {}
                    if not isinstance(raw_seats, dict):
                        raise ValueError('座位数据格式错误')
                    valid_ids = {x.id for x in ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).all()}
                    clean_seats = {}
                    used_stus = set()
                    for k, v in raw_seats.items():
                        if not isinstance(k, str) or '-' not in k:
                            continue
                        try:
                            r_i, c_i = [int(p) for p in k.split('-', 1)]
                            sid_i = int(v)
                        except (TypeError, ValueError):
                            continue
                        if 0 <= r_i < rows_cnt and 0 <= c_i < cols_cnt and sid_i in valid_ids and sid_i not in used_stus:
                            clean_seats['%d-%d' % (r_i, c_i)] = sid_i
                            used_stus.add(sid_i)
                    plan = ZhixuClassSeatPlan.query.filter_by(owner_id=owner_id, class_id=cls.id).first()
                    if plan is None:
                        plan = ZhixuClassSeatPlan(owner_id=owner_id, class_id=cls.id)
                        db.session.add(plan)
                    plan.rows_count = rows_cnt; plan.cols_count = cols_cnt
                    plan.seats_json = json.dumps(clean_seats); plan.updated_at = get_local_now()
                    db.session.commit()
                    return jsonify(ok=True, msg='座位表已保存')
                if act == 'seat_auto_fill':
                    cls = owned_class(d.get('class_id'))
                    rows_cnt = max(3, min(10, int(d.get('rows_count') or 6)))
                    cols_cnt = max(3, min(12, int(d.get('cols_count') or 8)))
                    stus = ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).filter(~ZhixuStudent.name.like('（已移除）%')).order_by(ZhixuStudent.student_no, ZhixuStudent.name).all()
                    if bool(d.get('shuffle')):
                        _rnd.shuffle(stus)
                    seats_map = {}
                    idx = 0
                    for r_i in range(rows_cnt):
                        for c_i in range(cols_cnt):
                            if idx < len(stus):
                                seats_map['%d-%d' % (r_i, c_i)] = stus[idx].id
                                idx += 1
                    plan = ZhixuClassSeatPlan.query.filter_by(owner_id=owner_id, class_id=cls.id).first()
                    if plan is None:
                        plan = ZhixuClassSeatPlan(owner_id=owner_id, class_id=cls.id)
                        db.session.add(plan)
                    plan.rows_count = rows_cnt; plan.cols_count = cols_cnt
                    plan.seats_json = json.dumps(seats_map); plan.updated_at = get_local_now()
                    db.session.commit()
                    return jsonify(ok=True, msg='已自动排座（%d 人已入座）' % idx)
                if act == 'cadre_assign':
                    cls = owned_class(d.get('class_id'))
                    role_key = str(d.get('role_key') or '').strip()[:60]
                    category = str(d.get('category') or '常规班委').strip()[:30]
                    duty_note = str(d.get('duty_note') or '').strip()[:240]
                    if not role_key:
                        raise ValueError('请指定班干部岗位')
                    valid_ids = {x.id for x in ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).all()}
                    raw_sids = d.get('student_ids') or []
                    clean_sids = list(dict.fromkeys(int(x) for x in raw_sids if str(x).isdigit() and int(x) in valid_ids))[:12]
                    rec = ZhixuClassCadre.query.filter_by(owner_id=owner_id, class_id=cls.id, role_key=role_key).first()
                    if rec is None:
                        rec = ZhixuClassCadre(owner_id=owner_id, class_id=cls.id, role_key=role_key, category=category)
                        db.session.add(rec)
                    rec.category = category
                    rec.student_ids_json = json.dumps(clean_sids)
                    rec.duty_note = duty_note
                    rec.updated_at = get_local_now()
                    db.session.commit()
                    return jsonify(ok=True, msg='「%s」任职人员已更新' % role_key)
                if act == 'rule_save':
                    cls = owned_class(d.get('class_id'))
                    rid = int(d.get('rule_id') or 0)
                    title = str(d.get('title') or '').strip()[:80]
                    delta = int(d.get('delta') or 0)
                    icon = str(d.get('icon') or ('⭐' if delta > 0 else '⚠')).strip()[:16]
                    if not title or delta == 0 or abs(delta) > 100:
                        raise ValueError('请填写规则名称及 -100 至 100 之间的非零分值')
                    cat = 'positive' if delta > 0 else 'reminder'
                    if rid:
                        rl = ZhixuClassRule.query.filter_by(id=rid, owner_id=owner_id, class_id=cls.id).first()
                        if rl is None:
                            raise ValueError('规则不存在')
                        rl.title = title; rl.delta = delta; rl.category = cat; rl.icon = icon
                    else:
                        db.session.add(ZhixuClassRule(owner_id=owner_id, class_id=cls.id, title=title, delta=delta, category=cat, icon=icon))
                    db.session.commit()
                    return jsonify(ok=True, msg='评价规则已保存')
                if act == 'rule_delete':
                    rl = ZhixuClassRule.query.filter_by(id=int(d.get('rule_id') or 0), owner_id=owner_id).first()
                    if rl is None:
                        raise ValueError('规则不存在')
                    db.session.delete(rl); db.session.commit()
                    return jsonify(ok=True, msg='评价规则已删除')
                if act == 'board_save':
                    cls = owned_class(d.get('class_id'))
                    theme = str(d.get('theme') or 'indigo').strip().lower()
                    if theme not in ('indigo', 'ocean', 'forest', 'plum', 'warm', 'slate'):
                        theme = 'indigo'
                    rec = ZhixuClassBoardConfig.query.filter_by(owner_id=owner_id, class_id=cls.id).first()
                    if rec is None:
                        rec = ZhixuClassBoardConfig(owner_id=owner_id, class_id=cls.id)
                        db.session.add(rec)
                    rec.theme = theme
                    if 'shoutout' in d:
                        rec.shoutout = str(d.get('shoutout') or '').strip()[:240]
                    if 'timetable_text' in d:
                        rec.timetable_text = str(d.get('timetable_text') or '').strip()[:2000]
                    if 'homework_text' in d:
                        rec.homework_text = str(d.get('homework_text') or '').strip()[:3000]
                    if 'duty_text' in d:
                        rec.duty_text = str(d.get('duty_text') or '').strip()[:1500]
                    if 'exam_title' in d:
                        rec.exam_title = str(d.get('exam_title') or '').strip()[:120]
                    if 'exam_notice' in d:
                        rec.exam_notice = str(d.get('exam_notice') or '').strip()[:300]
                    if 'model_student_ids' in d:
                        valid_ids = {x.id for x in ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).all()}
                        raw_ids = d.get('model_student_ids') or []
                        clean_ids = list(dict.fromkeys(int(x) for x in raw_ids if str(x).isdigit() and int(x) in valid_ids))[:6]
                        rec.model_student_ids_json = json.dumps(clean_ids)
                    rec.updated_at = get_local_now()
                    db.session.commit()
                    return jsonify(ok=True, msg='班务大屏设置已保存')
                if act == 'class_all_points':
                    cls = owned_class(d.get('class_id'))
                    delta = int(d.get('delta') or 0)
                    title = str(d.get('title') or '').strip()[:100] or ('全班集体' + ('表扬' if delta > 0 else '提醒'))
                    if delta == 0 or abs(delta) > 50:
                        raise ValueError('全员评分范围为 -50 至 50，且不能为 0')
                    rows = ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).filter(~ZhixuStudent.name.like('（已移除）%')).all()
                    if not rows:
                        raise ValueError('本班暂无学生')
                    if any(int(x.points or 0) + delta < 0 for x in rows):
                        raise ValueError('部分学生积分不足，本次全员扣分未执行')
                    for stu in rows:
                        stu.points = int(stu.points or 0) + delta
                        ev = ZhixuEvaluation(owner_id=owner_id, class_id=cls.id, student_id=stu.id, title=title, note='全员评分', delta=delta, created_by_id=owner_id)
                        db.session.add(ev); db.session.flush()
                        lg = ZhixuPointLedger(owner_id=owner_id, class_id=cls.id, student_id=stu.id, delta=delta, balance_after=stu.points, kind='class_all', note=title, ref_id=ev.id, created_by_id=owner_id)
                        db.session.add(lg); db.session.flush(); ev.ledger_id = lg.id
                    db.session.commit()
                    return jsonify(ok=True, msg='已为全班 %d 名学生完成全员评分（%+d 分）' % (len(rows), delta))
                if act == 'poll_create':
                    cls = owned_class(d.get('class_id'))
                    title = str(d.get('title') or '').strip()[:120]
                    raw_opts = d.get('options') or ''
                    if isinstance(raw_opts, list):
                        opts = [str(x).strip()[:80] for x in raw_opts if str(x).strip()]
                    else:
                        opts = [x.strip()[:80] for x in str(raw_opts).splitlines() if x.strip()]
                    opts = list(dict.fromkeys(opts))[:10]
                    if not title or len(opts) < 2:
                        raise ValueError('请填写投票主题，并至少提供 2 个选项')
                    poll = ZhixuClassPoll(
                        owner_id=owner_id, class_id=cls.id, title=title,
                        options_json=json.dumps([{'text': o, 'votes': 0} for o in opts], ensure_ascii=False),
                        status='open',
                    )
                    db.session.add(poll); db.session.commit()
                    return jsonify(ok=True, msg='班级投票已发布')
                if act == 'poll_vote':
                    poll = ZhixuClassPoll.query.filter_by(id=int(d.get('poll_id') or 0), owner_id=owner_id).first()
                    if poll is None or poll.status != 'open':
                        raise ValueError('投票不存在或已结束')
                    idx = int(d.get('option_index') if d.get('option_index') is not None else -1)
                    opts = json.loads(poll.options_json or '[]')
                    if idx < 0 or idx >= len(opts):
                        raise ValueError('无效的投票选项')
                    opts[idx]['votes'] = int(opts[idx].get('votes') or 0) + 1
                    poll.options_json = json.dumps(opts, ensure_ascii=False)
                    db.session.commit()
                    return jsonify(ok=True, msg='已计票：%s（%d 票）' % (opts[idx]['text'], opts[idx]['votes']))
                if act == 'poll_toggle':
                    poll = ZhixuClassPoll.query.filter_by(id=int(d.get('poll_id') or 0), owner_id=owner_id).first()
                    if poll is None:
                        raise ValueError('投票不存在')
                    poll.status = 'closed' if poll.status == 'open' else 'open'
                    db.session.commit()
                    return jsonify(ok=True, msg='投票状态已更新')
                if act == 'poll_delete':
                    poll = ZhixuClassPoll.query.filter_by(id=int(d.get('poll_id') or 0), owner_id=owner_id).first()
                    if poll is None:
                        raise ValueError('投票不存在')
                    db.session.delete(poll); db.session.commit()
                    return jsonify(ok=True, msg='投票已删除')
                if act == 'cycle_reward_settle':
                    cls = owned_class(d.get('class_id'))
                    cycle_type = str(d.get('cycle_type') or 'week').strip().lower()
                    if cycle_type not in ('week', 'month'):
                        cycle_type = 'week'
                    top_n = max(1, min(10, int(d.get('top_n') or 3)))
                    reward_pts = max(1, min(50, int(d.get('reward_points') or 5)))
                    title = str(d.get('title') or '').strip()[:120] or (('本周' if cycle_type == 'week' else '本月') + '周期之星奖励')
                    stus = ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).filter(~ZhixuStudent.name.like('（已移除）%')).all()
                    if not stus:
                        raise ValueError('本班暂无学生')
                    now_c = get_local_now()
                    since_c = (now_c - timedelta(days=now_c.weekday())).replace(hour=0, minute=0, second=0, microsecond=0) if cycle_type == 'week' else now_c.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
                    deltas = {s.id: 0 for s in stus}
                    for lg in ZhixuPointLedger.query.filter(ZhixuPointLedger.owner_id == owner_id, ZhixuPointLedger.class_id == cls.id, ZhixuPointLedger.created_at >= since_c).all():
                        if lg.student_id in deltas and int(lg.delta or 0) > 0:
                            deltas[lg.student_id] += int(lg.delta or 0)
                    stus.sort(key=lambda s: (-deltas.get(s.id, 0), -int(s.points or 0), s.name))
                    winners = stus[:top_n]
                    summary = []
                    for stu in winners:
                        stu.points = int(stu.points or 0) + reward_pts
                        ev = ZhixuEvaluation(owner_id=owner_id, class_id=cls.id, student_id=stu.id, title=title, note='周期奖励结算', delta=reward_pts, created_by_id=owner_id)
                        db.session.add(ev); db.session.flush()
                        lg = ZhixuPointLedger(owner_id=owner_id, class_id=cls.id, student_id=stu.id, delta=reward_pts, balance_after=stu.points, kind='cycle_reward', note=title, ref_id=ev.id, created_by_id=owner_id)
                        db.session.add(lg); db.session.flush(); ev.ledger_id = lg.id
                        summary.append({'student_id': stu.id, 'name': stu.name, 'points_added': reward_pts})
                    db.session.add(ZhixuClassCycleReward(
                        owner_id=owner_id, class_id=cls.id, cycle_type=cycle_type, title=title,
                        top_n=top_n, reward_points=reward_pts, settled_count=len(winners),
                        summary_json=json.dumps(summary, ensure_ascii=False),
                    ))
                    db.session.commit()
                    return jsonify(ok=True, msg='已为 %d 名周期之星发放 +%d 积分奖励' % (len(winners), reward_pts))
                if act == 'ai_pet_generate':
                    if _lq_asr_cfg(False) is None:
                        raise ValueError('尚未配置 AI 图像生成密钥（DashScope），请先在系统设置中配置 AI 服务')
                    name = str(d.get('name') or '').strip()[:60]
                    desc = str(d.get('description') or '').strip()[:300]
                    style_key = str(d.get('style_key') or 'plush3d').strip()
                    if style_key not in _AI_STYLE_PROMPTS:
                        style_key = 'plush3d'
                    theme_tag = str(d.get('theme_tag') or 'custom').strip()
                    if theme_tag not in ('holiday', 'school', 'trending', 'custom'):
                        theme_tag = 'custom'
                    if not name:
                        raise ValueError('请填写要生成的宠物名称')
                    if not desc:
                        desc = name + '，圆润可爱、温暖治愈的守护小宠物'
                    code = 'ai_' + secrets.token_hex(4)
                    fig_key = 'cpg_' + code
                    full_prompt = '一只超级可爱的%s（%s）。%s。' % (name, desc, _AI_STYLE_PROMPTS[style_key])
                    cp = ZhixuCustomPet(
                        owner_id=owner_id, class_id=int(d.get('class_id') or 0) or None,
                        code=code, name=name, theme_tag=theme_tag, style_key=style_key,
                        prompt_text=desc, fig_key=fig_key, status='generating',
                    )
                    db.session.add(cp); db.session.commit()
                    _cp_id = cp.id
                    def _run_ai_pet_job(pid, pr, fk):
                        with app.app_context():
                            row_p = db.session.get(ZhixuCustomPet, pid)
                            if row_p is None:
                                return
                            try:
                                raw_img = _fig_t2i(pr)
                                _fig_save(fk, '', raw_img)
                                row_p.status = 'ready'
                                row_p.error_msg = ''
                            except Exception as ex:  # noqa: BLE001
                                row_p.status = 'failed'
                                row_p.error_msg = str(ex)[:220]
                            db.session.commit()
                    threading.Thread(target=_run_ai_pet_job, args=(_cp_id, full_prompt, fig_key), daemon=True).start()
                    return jsonify(ok=True, msg='AI 正在绘制「%s」（约 10~20 秒，自动抠图去底）…' % name, pet_id=_cp_id, code=code)
                if act == 'ai_pet_status':
                    rows_cp = ZhixuCustomPet.query.filter_by(owner_id=owner_id).order_by(ZhixuCustomPet.id.desc()).limit(24).all()
                    return jsonify(ok=True, pets=[{
                        'id': x.id, 'code': x.code, 'name': x.name, 'status': x.status,
                        'theme_tag': x.theme_tag, 'error_msg': x.error_msg or '',
                        'img_url': _fig_url(x.fig_key) if (x.status == 'ready' and x.fig_key) else '',
                    } for x in rows_cp])
                if act == 'ai_pet_delete':
                    cp = ZhixuCustomPet.query.filter_by(id=int(d.get('pet_id') or 0), owner_id=owner_id).first()
                    if cp is None:
                        raise ValueError('自定义宠物不存在')
                    db.session.delete(cp); db.session.commit()
                    return jsonify(ok=True, msg='已删除该 AI 定制宠物')
                if act in ('pet_dress_save', 'pet_graduate', 'community_building_save', 'student_checkin_save'):
                    cid_ext = int(d.get('class_id') or 0)
                    if not cid_ext and d.get('student_id'):
                        _st_tmp = owned_student(d.get('student_id'))
                        cid_ext = _st_tmp.class_id
                    cls_ext_obj = owned_class(cid_ext)
                    ext_row = ZhixuClassPetExtension.query.filter_by(owner_id=owner_id, class_id=cls_ext_obj.id).first()
                    if ext_row is None:
                        ext_row = ZhixuClassPetExtension(owner_id=owner_id, class_id=cls_ext_obj.id, data_json='{}')
                        db.session.add(ext_row)
                    try:
                        ext_data = json.loads(ext_row.data_json or '{}')
                        if not isinstance(ext_data, dict):
                            ext_data = {}
                    except Exception:
                        ext_data = {}
                    dress_map = ext_data.setdefault('dress_map', {})
                    community_map = ext_data.setdefault('community_map', {})
                    checkin_map = ext_data.setdefault('checkin_map', {})

                    if act == 'pet_dress_save':
                        stu = owned_student(d.get('student_id'))
                        skey = str(stu.id)
                        cur_d = dict(dress_map.get(skey) or {})
                        if 'accessory' in d:
                            cur_d['accessory'] = str(d.get('accessory') or '').strip()[:24]
                        if 'aura' in d:
                            cur_d['aura'] = str(d.get('aura') or '').strip()[:24]
                        if 'house' in d:
                            cur_d['house'] = str(d.get('house') or '').strip()[:24]
                        if 'car' in d:
                            cur_d['car'] = str(d.get('car') or '').strip()[:24]
                        if 'frame' in d:
                            cur_d['frame'] = str(d.get('frame') or '').strip()[:24]
                        if 'buy_item' in d and str(d.get('buy_item') or '').strip():
                            owned = list(cur_d.get('owned_items') or [])
                            bi = str(d.get('buy_item')).strip()[:32]
                            if bi not in owned:
                                owned.append(bi)
                            cur_d['owned_items'] = owned[-40:]
                        if isinstance(d.get('dress_prices'), dict):
                            ext_data['dress_prices'] = {str(k)[:32]: max(0, min(9999, int(v or 0))) for k, v in d['dress_prices'].items()}
                        if 'pet_name' in d and str(d.get('pet_name') or '').strip():
                            stu.pet_name = str(d.get('pet_name')).strip()[:24]
                        if 'birthday' in d:
                            cur_d['birthday'] = str(d.get('birthday') or '').strip()[:16]
                        if 'pass_challenge' in d and str(d.get('pass_challenge') or '').strip():
                            passed = list(cur_d.get('passed_challenges') or [])
                            pc = str(d.get('pass_challenge')).strip()[:80]
                            if pc not in passed:
                                passed.append(pc)
                            cur_d['passed_challenges'] = passed[-60:]
                        if d.get('interact') in ('feed', 'pet', 'bath'):
                            cur_d['intimacy'] = min(100, int(cur_d.get('intimacy') or 0) + 20)
                        msg_out = '已保存「%s」的宠物装扮与亲密度（%d%%）' % (stu.name, int(cur_d.get('intimacy') or 0))
                        if d.get('blind_box'):
                            if int(cur_d.get('intimacy') or 0) < 100:
                                return jsonify(ok=False, error='亲密度满 100% 才能拆一次神秘礼物盲盒哦！'), 400
                            import random as _rnd_g
                            gifts = list(cur_d.get('gifts') or [])
                            pool = ['👑 荣耀金冠', '🦋 幻彩蝶翼', '🏰 梦幻城堡小屋', '🚀 星空飞船座驾', '🌈 彩虹光环框', '📚 黄金百科典藏']
                            got = _rnd_g.choice(pool)
                            gifts.append({'name': got, 'at': get_local_now().strftime('%m-%d %H:%M')})
                            cur_d['gifts'] = gifts[-20:]
                            cur_d['intimacy'] = 0
                            msg_out = '🎁 恭喜拆出限定好礼：%s！' % got
                        dress_map[skey] = cur_d
                        ext_row.data_json = json.dumps(ext_data, ensure_ascii=False)
                        ext_row.updated_at = get_local_now()
                        db.session.commit()
                        return jsonify(ok=True, msg=msg_out, dress=cur_d)

                    if act == 'pet_graduate':
                        stu = owned_student(d.get('student_id'))
                        if not stu.pet_code:
                            raise ValueError('该学生尚未领养守护宠物，无法毕业')
                        skey = str(stu.id)
                        cur_d = dict(dress_map.get(skey) or {})
                        grads = list(cur_d.get('graduated') or [])
                        grads.append({
                            'code': stu.pet_code,
                            'name': stu.pet_name or pet_name_by_code.get(stu.pet_code, '守护宠物'),
                            'at': get_local_now().strftime('%Y-%m-%d'),
                        })
                        cur_d['graduated'] = grads[-20:]
                        cur_d['intimacy'] = 20
                        dress_map[skey] = cur_d
                        old_pet = stu.pet_name or pet_name_by_code.get(stu.pet_code, '守护宠物')
                        stu.pet_code = ''
                        stu.pet_name = ''
                        bal = int(stu.points or 0) + 10
                        stu.points = bal
                        db.session.add(ZhixuEvaluation(
                            owner_id=owner_id, class_id=cls_ext_obj.id, student_id=stu.id,
                            title='🎓 宠物荣耀毕业：%s' % old_pet, delta=10, note='已记入宠物荣誉勋章，可领养下一只新守护宠物',
                        ))
                        db.session.add(ZhixuPointLedger(
                            owner_id=owner_id, class_id=cls_ext_obj.id, student_id=stu.id,
                            delta=10, balance_after=bal, kind='graduate', note='宠物毕业奖励：%s' % old_pet,
                        ))
                        ext_row.data_json = json.dumps(ext_data, ensure_ascii=False)
                        ext_row.updated_at = get_local_now()
                        db.session.commit()
                        return jsonify(ok=True, msg='🎓 恭喜 %s 的「%s」光荣毕业！获得 +10 荣耀积分，现在可以领养新宠物啦！' % (stu.name, old_pet))

                    if act == 'community_building_save':
                        bcode = str(d.get('building_code') or '').strip()[:40]
                        if not bcode:
                            raise ValueError('请选择有效的社区建筑')
                        prev_b = dict(community_map.get(bcode) or {})
                        mgr_id = int(d.get('manager_student_id') if 'manager_student_id' in d else (prev_b.get('manager_student_id') or 0))
                        mgr_name = prev_b.get('manager_name') or ''
                        if mgr_id:
                            mgr_stu = owned_student(mgr_id)
                            mgr_name = mgr_stu.name
                        elif 'manager_student_id' in d:
                            mgr_name = ''
                        cur_lv = max(1, min(8, int(prev_b.get('level') or 1)))
                        if d.get('upgrade'):
                            cur_lv = min(8, cur_lv + 1)
                        elif d.get('level'):
                            cur_lv = max(1, min(8, int(d.get('level') or 1)))
                        community_map[bcode] = {
                            'opened': True,
                            'level': cur_lv,
                            'manager_student_id': mgr_id,
                            'manager_name': mgr_name,
                            'opened_at': prev_b.get('opened_at') or get_local_now().strftime('%Y-%m-%d'),
                        }
                        ext_row.data_json = json.dumps(ext_data, ensure_ascii=False)
                        ext_row.updated_at = get_local_now()
                        db.session.commit()
                        return jsonify(ok=True, msg=('🎉 建筑已升级至 Lv.%d（规模与高度全面扩大）！' % cur_lv) if d.get('upgrade') else '已更新社区建筑开业与小店长任命', building=community_map[bcode])

                    if act == 'student_checkin_save':
                        today_s = get_local_now().strftime('%Y-%m-%d')
                        statuses = d.get('statuses') if isinstance(d.get('statuses'), dict) else {}
                        award_present = bool(d.get('award_present'))
                        day_rec = {}
                        present_ids = []
                        for sid_str, st_val in statuses.items():
                            val = st_val if st_val in ('present', 'late', 'leave') else 'present'
                            day_rec[str(int(sid_str))] = val
                            if val == 'present':
                                present_ids.append(int(sid_str))
                        checkin_map[today_s] = day_rec
                        for old_k in sorted(checkin_map.keys())[:-30]:
                            checkin_map.pop(old_k, None)
                        awarded = 0
                        if award_present and present_ids:
                            stus = ZhixuStudent.query.filter(
                                ZhixuStudent.owner_id == owner_id,
                                ZhixuStudent.class_id == cls_ext_obj.id,
                                ZhixuStudent.id.in_(present_ids),
                            ).all()
                            for s_row in stus:
                                bal = int(s_row.points or 0) + 1
                                s_row.points = bal
                                db.session.add(ZhixuEvaluation(
                                    owner_id=owner_id, class_id=cls_ext_obj.id, student_id=s_row.id,
                                    title='✅ 每日按时签到', delta=1, note=today_s,
                                ))
                                db.session.add(ZhixuPointLedger(
                                    owner_id=owner_id, class_id=cls_ext_obj.id, student_id=s_row.id,
                                    delta=1, balance_after=bal, kind='checkin', note='每日签到 ' + today_s,
                                ))
                                awarded += 1
                        ext_row.data_json = json.dumps(ext_data, ensure_ascii=False)
                        ext_row.updated_at = get_local_now()
                        db.session.commit()
                        return jsonify(ok=True, msg='已保存今日签到（全勤 %d 人%s）' % (len(present_ids), ('，已为全勤学生 +1 分' if awarded else '')))
                raise ValueError('暂不支持该操作')
            except (ValueError, TypeError) as e:
                db.session.rollback()
                return jsonify(ok=False, error=str(e)), 400
            except IntegrityError:
                db.session.rollback()
                return jsonify(ok=False, error='数据冲突，请刷新后重试'), 409

        # Export class data as UTF-8-BOM CSV for spreadsheet compatibility.
        export_kind = request.args.get('export')
        if export_kind:
            import csv
            cls = owned_class(request.args.get('class_id'))
            buf = io.StringIO(newline='')
            writer = csv.writer(buf)
            if export_kind == 'students':
                writer.writerow(['学生姓名', '宠物名称', '宠物编号', '积分', '创建时间'])
                for x in ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).order_by(ZhixuStudent.name).all():
                    writer.writerow([x.name, x.pet_name or '', x.pet_code or '', x.points or 0, x.created_at or ''])
                filename = 'students'
            elif export_kind == 'evaluations':
                writer.writerow(['时间', '学生ID', '评价标题', '评价说明', '积分变化', '状态'])
                for x in ZhixuEvaluation.query.filter_by(owner_id=owner_id, class_id=cls.id).order_by(ZhixuEvaluation.id.desc()).all():
                    writer.writerow([x.created_at or '', x.student_id, x.title, x.note or '', x.delta, x.status])
                filename = 'evaluations'
            elif export_kind == 'orders':
                writer.writerow(['时间', '学生ID', '商品', '数量', '积分', '状态'])
                for x in ZhixuShopOrder.query.filter_by(owner_id=owner_id, class_id=cls.id).order_by(ZhixuShopOrder.id.desc()).all():
                    writer.writerow([x.created_at or '', x.student_id, x.item_name, x.quantity, x.points, x.status])
                filename = 'orders'
            elif export_kind == 'ledger':
                writer.writerow(['时间', '学生ID', '积分变化', '变动后余额', '类型', '说明'])
                for x in ZhixuPointLedger.query.filter_by(owner_id=owner_id, class_id=cls.id).order_by(ZhixuPointLedger.id.desc()).all():
                    writer.writerow([x.created_at or '', x.student_id, x.delta, x.balance_after, x.kind, x.note or ''])
                filename = 'points-ledger'
            elif export_kind == 'ranking':
                writer.writerow(['排名', '学号', '学生姓名', '宠物名称', '等级', '当前积分'])
                ranked_stus = ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=cls.id).filter(~ZhixuStudent.name.like('（已移除）%')).order_by(desc(ZhixuStudent.points), ZhixuStudent.name).all()
                for idx, x in enumerate(ranked_stus, 1):
                    info = _student_pet_info(x)
                    writer.writerow([idx, x.student_no or '', x.name, x.pet_name or '待领养', 'Lv.%d' % info['level'], x.points or 0])
                filename = 'ranking'
            else:
                raise ValueError('不支持的导出类型')
            payload = '\ufeff' + buf.getvalue()
            return Response(payload, mimetype='text/csv; charset=utf-8',
                            headers={'Content-Disposition': 'attachment; filename="zhixu-%s-%s.csv"' % (filename, cls.id)})

        classes = ZhixuClass.query.filter_by(owner_id=owner_id).order_by(ZhixuClass.id.desc()).all()
        selected_id = request.args.get('class_id', type=int) or (classes[0].id if classes else 0)
        selected = next((c for c in classes if c.id == selected_id), None)
        students, evaluations, items, orders, ledger = [], [], [], [], []
        sort_by = request.args.get('sort') or 'name'
        rank_range = request.args.get('rank_range') or 'all'
        rank_mode = request.args.get('rank_mode') or 'exp'
        if selected:
            q = ZhixuStudent.query.filter_by(owner_id=owner_id, class_id=selected.id).filter(~ZhixuStudent.name.like('（已移除）%'))
            if sort_by == 'points':
                students = q.order_by(desc(ZhixuStudent.points), ZhixuStudent.name).all()
            elif sort_by == 'student_no':
                students = q.order_by(ZhixuStudent.student_no, ZhixuStudent.name).all()
            else:
                students = q.order_by(ZhixuStudent.name).all()
            evaluations = ZhixuEvaluation.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuEvaluation.id.desc()).limit(100).all()
            items = ZhixuShopItem.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuShopItem.enabled.desc(), ZhixuShopItem.id.desc()).all()
            orders = ZhixuShopOrder.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuShopOrder.id.desc()).limit(100).all()
            ledger = ZhixuPointLedger.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuPointLedger.id.desc()).limit(200).all()

        pet_info_map = {s.id: _student_pet_info(s) for s in students}
        student_map = {s.id: s for s in students}
        now_dt = get_local_now()
        since_dt = None
        if rank_range == 'day':
            since_dt = now_dt.replace(hour=0, minute=0, second=0, microsecond=0)
        elif rank_range == 'week':
            since_dt = (now_dt - timedelta(days=now_dt.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        elif rank_range == 'month':
            since_dt = now_dt.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        period_delta = {s.id: 0 for s in students}
        period_pos = {s.id: 0 for s in students}
        if selected and since_dt is not None:
            period_rows = ZhixuPointLedger.query.filter(
                ZhixuPointLedger.owner_id == owner_id,
                ZhixuPointLedger.class_id == selected.id,
                ZhixuPointLedger.created_at >= since_dt,
            ).all()
            for lg in period_rows:
                if lg.student_id in period_delta:
                    period_delta[lg.student_id] += int(lg.delta or 0)
                    if int(lg.delta or 0) > 0:
                        period_pos[lg.student_id] += int(lg.delta or 0)

        ranking_rows = []
        for s in students:
            score = int(s.points or 0)
            if rank_mode == 'progress':
                metric = period_pos.get(s.id, 0) if since_dt is not None else max(0, score)
            elif since_dt is not None:
                metric = period_delta.get(s.id, 0)
            else:
                metric = score
            ranking_rows.append({
                'student': s,
                'pet': pet_info_map[s.id],
                'score': score,
                'metric': metric,
                'period_delta': period_delta.get(s.id, 0),
            })
        ranking_rows.sort(key=lambda r: (-r['metric'], -r['score'], r['student'].name))
        ranking = [r['student'] for r in ranking_rows]
        total_points = sum(max(0, int(s.points or 0)) for s in students)
        adopted_count = sum(1 for s in students if pet_info_map[s.id]['art_code'])

        # Phase 2 data: Groups, Seat Plan, 71 Standard Cadre Roles, Custom Evaluation Rules
        cadre_catalog = [
            ('常规班委', ['班长', '副班长', '团支书', '学习委员', '文艺委员', '生活委员', '体育委员', '劳动委员', '纪律委员', '安全委员', '心理委员', '宣传委员']),
            ('检查记录', ['红领巾检查员', '晨检记录员', '表扬员', '好人好事发现员']),
            ('学习岗位', ['领读员', '语文课代表', '数学课代表', '英语课代表', '组长', '硬笔书法管理员', '英语阅读管理员', '作业管理员', '课前小螺号', '体育课代表', '科学课代表', '劳动课代表', '道德与法治课代表', '音乐课代表', '美术课代表', '生物课代表', '地理课代表', '历史课代表', '思想政治课代表', '物理课代表', '化学课代表', '信息科技课代表', '通用技术课代表', '综合实践活动课代表', '心理健康教育课代表', '书法课代表', '地方课程课代表', '校本课程课代表']),
            ('秩序安全', ['路队长', '路队管理员', '课间活动监督员', '文明用语监督员', '文明行为监督员']),
            ('教室管理', ['节能管理员', '电脑管理员', '电灯风扇管理员', '门窗管理员', '窗户管理员', '课桌摆放监督员', '黑板管理员', '后黑板管理员', '讲台管理员', '墙面管理员']),
            ('卫生劳动', ['卫生委员', '卫生角管理员', '室内卫生管理员', '室外走道管理员', '地面卫生管理员', '垃圾管理员', '毛巾管理员']),
            ('物品与环境', ['图书角管理员', '眼保健操管理员', '雨伞管理员', '植物管理员', '营养餐管理员']),
        ]
        class_groups = []
        class_rules = []
        cadre_map = {}
        seat_plan = {'rows_count': 6, 'cols_count': 8, 'seats': {}}
        if selected:
            raw_groups = ZhixuClassGroup.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuClassGroup.sort_order, ZhixuClassGroup.id).all()
            for g in raw_groups:
                try:
                    mids = [int(x) for x in (json.loads(g.member_ids_json or '[]') or []) if int(x) in student_map]
                except (TypeError, ValueError):
                    mids = []
                members = [student_map[mid] for mid in mids]
                g_pts = sum(int(m.points or 0) for m in members)
                class_groups.append({'row': g, 'member_ids': mids, 'members': members, 'total_points': g_pts})

            class_rules = ZhixuClassRule.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuClassRule.sort_order, ZhixuClassRule.id).all()
            if not class_rules:
                starter_rules = [
                    ('积极回答问题', 2, 'positive', '🙋'),
                    ('认真听讲', 1, 'positive', '👂'),
                    ('作业书写工整', 3, 'positive', '✏️'),
                    ('主动帮助同学', 2, 'positive', '🤝'),
                    ('早读声音洪亮', 2, 'positive', '📖'),
                    ('卫生值日认真', 2, 'positive', '🧹'),
                    ('课堂纪律提醒', -1, 'reminder', '🔔'),
                    ('未按时交作业', -2, 'reminder', '📝'),
                ]
                for idx, (rt, rd, rc, ri) in enumerate(starter_rules):
                    db.session.add(ZhixuClassRule(owner_id=owner_id, class_id=selected.id, title=rt, delta=rd, category=rc, icon=ri, sort_order=idx))
                db.session.commit()
                class_rules = ZhixuClassRule.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuClassRule.sort_order, ZhixuClassRule.id).all()

            for c_row in ZhixuClassCadre.query.filter_by(owner_id=owner_id, class_id=selected.id).all():
                try:
                    sids = [int(x) for x in (json.loads(c_row.student_ids_json or '[]') or []) if int(x) in student_map]
                except (TypeError, ValueError):
                    sids = []
                cadre_map[c_row.role_key] = {
                    'student_ids': sids,
                    'students': [student_map[sid] for sid in sids],
                    'duty_note': c_row.duty_note or '',
                }

            sp_row = ZhixuClassSeatPlan.query.filter_by(owner_id=owner_id, class_id=selected.id).first()
            if sp_row:
                try:
                    loaded_seats = json.loads(sp_row.seats_json or '{}')
                except (TypeError, ValueError):
                    loaded_seats = {}
                seat_plan = {
                    'rows_count': int(sp_row.rows_count or 6),
                    'cols_count': int(sp_row.cols_count or 8),
                    'seats': {k: int(v) for k, v in loaded_seats.items() if str(v).isdigit() and int(v) in student_map},
                }

        board_config = {
            'theme': 'indigo',
            'shoutout': '认真听讲，积极思考，每天进步一点点！',
            'timetable_text': '1. 语文 08:00-08:40\n2. 数学 08:50-09:30\n3. 英语 09:50-10:30\n4. 科学 10:40-11:20',
            'homework_text': '语文：朗读课文第 5 课并背诵第 2 段\n数学：练习册 P24-P25\n英语：听读 Unit 3 单词 10 分钟',
            'duty_text': '黑板擦拭 · 地面清扫 · 图书角整理 · 门窗检查',
            'model_student_ids': [],
            'model_students': [],
            'exam_title': '课堂随堂检测',
            'exam_notice': '请保持安静，独立完成试卷；桌面仅留文具，检查姓名与学号。',
        }
        if selected:
            bc_row = ZhixuClassBoardConfig.query.filter_by(owner_id=owner_id, class_id=selected.id).first()
            if bc_row:
                try:
                    m_ids = [int(x) for x in (json.loads(bc_row.model_student_ids_json or '[]') or []) if int(x) in student_map]
                except (TypeError, ValueError):
                    m_ids = []
                board_config = {
                    'theme': bc_row.theme or 'indigo',
                    'shoutout': bc_row.shoutout or '',
                    'timetable_text': bc_row.timetable_text or '',
                    'homework_text': bc_row.homework_text or '',
                    'duty_text': bc_row.duty_text or '',
                    'model_student_ids': m_ids,
                    'model_students': [student_map[mid] for mid in m_ids],
                    'exam_title': bc_row.exam_title or '课堂随堂检测',
                    'exam_notice': bc_row.exam_notice or '请保持安静，独立完成试卷。',
                }

        class_polls = []
        cycle_rewards = []
        if selected:
            for p_row in ZhixuClassPoll.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuClassPoll.id.desc()).limit(30).all():
                try:
                    opts = json.loads(p_row.options_json or '[]')
                except (TypeError, ValueError):
                    opts = []
                tot = sum(int(o.get('votes') or 0) for o in opts)
                class_polls.append({'row': p_row, 'options': opts, 'total_votes': tot})
            for cr in ZhixuClassCycleReward.query.filter_by(owner_id=owner_id, class_id=selected.id).order_by(ZhixuClassCycleReward.id.desc()).limit(20).all():
                try:
                    sm = json.loads(cr.summary_json or '[]')
                except (TypeError, ValueError):
                    sm = []
                cycle_rewards.append({'row': cr, 'winners': sm})

        class_ext = {'dress_map': {}, 'community_map': {}, 'checkin_today': {}, 'today_str': get_local_now().strftime('%Y-%m-%d')}
        if selected:
            _ext_row = ZhixuClassPetExtension.query.filter_by(owner_id=owner_id, class_id=selected.id).first()
            if _ext_row and _ext_row.data_json:
                try:
                    _ed = json.loads(_ext_row.data_json)
                    if isinstance(_ed, dict):
                        class_ext['dress_map'] = _ed.get('dress_map') or {}
                        class_ext['community_map'] = _ed.get('community_map') or {}
                        class_ext['checkin_today'] = (_ed.get('checkin_map') or {}).get(class_ext['today_str']) or {}
                except Exception:
                    pass

        return render_template(
            'zhixu/class_pets.html',
            classes=classes, selected=selected, students=students, student_map=student_map,
            evaluations=evaluations, items=items, orders=orders, ledger=ledger,
            ranking=ranking, ranking_rows=ranking_rows,
            pet_catalog=pet_catalog, pet_info_map=pet_info_map,
            community_buildings=community_buildings,
            class_ext=class_ext,
            total_points=total_points, adopted_count=adopted_count,
            class_groups=class_groups, class_rules=class_rules,
            cadre_catalog=cadre_catalog, cadre_map=cadre_map, seat_plan=seat_plan,
            board_config=board_config, class_polls=class_polls, cycle_rewards=cycle_rewards,
            custom_pets=custom_pets, ai_pet_presets=ai_pet_presets,
            sort_by=sort_by, rank_range=rank_range, rank_mode=rank_mode,
            tab=request.args.get('tab') or 'students',
            shop_tab=request.args.get('shop_tab') or 'shelf',
        )


    # 知序 AI 教师应用广场（1:1 复刻 OurTeacher 全场景 370+ AI 教学应用）
    _OT_APPS_CATALOG_CACHE = None

    def _load_ot_apps_catalog():
        global _OT_APPS_CATALOG_CACHE
        if _OT_APPS_CATALOG_CACHE is not None:
            return _OT_APPS_CATALOG_CACHE
        path = os.path.join(_HERE, 'static', 'ai_apps', 'ot_apps_catalog.json')
        raw = {'scenes': [], 'apps': []}
        if os.path.isfile(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    raw = json.load(f)
            except Exception:
                raw = {'scenes': [], 'apps': []}

        apps = raw.get('apps') or []
        # Main Simplified Chinese scenes matching OurTeacher's 15-tab bar
        preferred_scene_ids = ['1', '14', '2', '9', '18', '12', '10', '15', '11', '4', '5', '7', '13', '8']
        raw_scene_map = {str(s.get('id')): s for s in (raw.get('scenes') or [])}

        # Build virtual 'en' ("英语") scene as the first tab just like OurTeacher
        en_keywords = ('英语', '英文', '单词', '读后续写', '完形', '听写', 'be动词', '听力', '语法')
        en_apps = [a for a in apps if any(k in (a.get('name') or '') for k in en_keywords) or a.get('name') in ('班级宠物积分', '班级作文报-英语版')]
        for a in en_apps:
            sids = list(a.get('scene_ids') or [])
            if 'en' not in sids:
                sids.insert(0, 'en')
                a['scene_ids'] = sids

        scenes = [{'id': 'en', 'name': '英语', 'count': len(en_apps)}]
        for sid in preferred_scene_ids:
            s = raw_scene_map.get(sid)
            if not s:
                continue
            cnt = sum(1 for a in apps if sid in (a.get('scene_ids') or []))
            scenes.append({'id': sid, 'name': s.get('name') or sid, 'count': cnt})

        # Also include any remaining scenes with apps under 'other' if needed (searchable in all)
        _OT_APPS_CATALOG_CACHE = {'scenes': scenes, 'apps': apps, 'total': len(apps)}
        return _OT_APPS_CATALOG_CACHE


    _OFFICIAL_PET_VOTE_POLLS = [
        {
            'id': 'mech_mount_season',
            'title': '给你最喜欢的投票！票数高的会上线哦',
            'subtitle': '神兽坐骑与机甲季 · 点击你最喜欢的方案投票，高票方案优先上线~',
            'status': 'open',
            'items': [
                {'key': 'polar_patrol', 'name': '极地巡逻车', 'img': '/static/pets/votes/polar_patrol.webp', 'base': 150},
                {'key': 'sword_dragon', 'name': '踏剑凌云', 'img': '/static/pets/votes/sword_dragon.webp', 'base': 280},
                {'key': 'snowcat', 'name': '雪地车', 'img': '/static/pets/votes/snowcat.webp', 'base': 100},
                {'key': 'mech_dragon', 'name': '极限单兵装甲', 'img': '/static/pets/votes/mech_dragon.webp', 'base': 50},
                {'key': 'star_throne', 'name': '星辉王座', 'img': '/static/pets/votes/star_throne.webp', 'base': 290},
                {'key': 'snow_wolf', 'name': '雪狼号', 'img': '/static/pets/votes/snow_wolf.webp', 'base': 140},
            ],
        },
        {
            'id': 'next_myth_pet',
            'title': '下期最想上线的新神兽投票（进行中）',
            'subtitle': '票数最高的 3D 毛绒神兽将作为下期限定盲盒主角上线！',
            'status': 'open',
            'items': [
                {'key': 'azure_dragon', 'name': '青龙幼崽', 'img': '/static/pets/ot/azure-dragon.webp', 'base': 240},
                {'key': 'jiu_wei_hu', 'name': '九尾灵狐', 'img': '/static/pets/ot/jiu-wei-hu.webp', 'base': 310},
                {'key': 'white_tiger', 'name': '雪域白虎', 'img': '/static/pets/ot/white-tiger.webp', 'base': 175},
                {'key': 'unicorn', 'name': '星梦独角兽', 'img': '/static/pets/ot/unicorn.webp', 'base': 210},
                {'key': 'pixiu', 'name': '招财小貔貅', 'img': '/static/pets/ot/pixiu.webp', 'base': 135},
                {'key': 'vermilion', 'name': '赤焰小朱雀', 'img': '/static/pets/ot/vermilion-bird.webp', 'base': 160},
            ],
        },
        {
            'id': 'community_building',
            'title': '最期待的社区新建筑投票（进行中）',
            'subtitle': '为你的宠物社区票选下一座满级地标建筑，全班共建解锁！',
            'status': 'open',
            'items': [
                {'key': 'observatory', 'name': '未来智慧校园', 'img': '/static/community/school.webp', 'base': 220},
                {'key': 'library', 'name': '魔法图书馆', 'img': '/static/community/library.webp', 'base': 265},
                {'key': 'market', 'name': '萌宠超级市场', 'img': '/static/community/supermarket.webp', 'base': 145},
                {'key': 'dessert', 'name': '梦幻甜品屋', 'img': '/static/community/dessert.webp', 'base': 190},
                {'key': 'florist', 'name': '阳光花房', 'img': '/static/community/florist.webp', 'base': 285},
                {'key': 'station', 'name': '星际列车站', 'img': '/static/community/train-station.webp', 'base': 115},
            ],
        },
    ]


    def _build_pet_votes_payload(user_id):
        raw = get_setting('pet_vote_state_v1', '') or '{}'
        try:
            state = json.loads(raw)
            if not isinstance(state, dict):
                state = {}
        except Exception:
            state = {}
        extra_counts = state.get('counts') if isinstance(state.get('counts'), dict) else {}
        user_votes = state.get('users') if isinstance(state.get('users'), dict) else {}
        uid = str(user_id or '0')
        my_map = user_votes.get(uid) if isinstance(user_votes.get(uid), dict) else {}
        polls_out = []
        for p in _OFFICIAL_PET_VOTE_POLLS:
            pid = p['id']
            p_extra = extra_counts.get(pid) if isinstance(extra_counts.get(pid), dict) else {}
            items_out = []
            total = 0
            for it in p['items']:
                v = int(it['base']) + int(p_extra.get(it['key'], 0) or 0)
                total += v
                items_out.append({
                    'key': it['key'],
                    'name': it['name'],
                    'img': it['img'],
                    'votes': v,
                })
            for it in items_out:
                it['pct'] = int(round((it['votes'] / total) * 100)) if total > 0 else 0
            polls_out.append({
                'id': pid,
                'title': p['title'],
                'subtitle': p['subtitle'],
                'status': p['status'],
                'total_votes': total,
                'my_vote': my_map.get(pid) or '',
                'items': items_out,
            })
        now_str = datetime.now().strftime('%Y年%m月%d日 %H:%M')
        return {'ok': True, 'summary_time': now_str, 'polls': polls_out}


    @app.route('/api/zhixu/class-pets/pet-votes', methods=['GET', 'POST'])
    @login_required
    def zhixu_class_pets_votes_api():
        if request.method == 'GET':
            return jsonify(_build_pet_votes_payload(current_user.id))
        data = request.get_json(silent=True) or {}
        poll_id = str(data.get('poll_id') or '').strip()
        item_key = str(data.get('item_key') or '').strip()
        poll_def = next((p for p in _OFFICIAL_PET_VOTE_POLLS if p['id'] == poll_id), None)
        if not poll_def or not any(it['key'] == item_key for it in poll_def['items']):
            return jsonify({'ok': False, 'error': '无效的投票选项'}), 400
        raw = get_setting('pet_vote_state_v1', '') or '{}'
        try:
            state = json.loads(raw)
            if not isinstance(state, dict):
                state = {}
        except Exception:
            state = {}
        counts = state.setdefault('counts', {})
        p_counts = counts.setdefault(poll_id, {})
        users = state.setdefault('users', {})
        uid = str(current_user.id)
        my_map = users.setdefault(uid, {})
        prev_key = my_map.get(poll_id)
        if prev_key == item_key:
            return jsonify(_build_pet_votes_payload(current_user.id))
        if prev_key:
            p_counts[prev_key] = max(0, int(p_counts.get(prev_key, 0) or 0) - 1)
        p_counts[item_key] = int(p_counts.get(item_key, 0) or 0) + 1
        my_map[poll_id] = item_key
        set_setting('pet_vote_state_v1', json.dumps(state, ensure_ascii=False))
        db.session.commit()
        return jsonify(_build_pet_votes_payload(current_user.id))

    # 保持向后兼容：将路由与辅助函数回写到 lq_app 模块命名空间
    ctx['zhixu_class_pets'] = zhixu_class_pets
    ctx['_load_ot_apps_catalog'] = _load_ot_apps_catalog
    ctx['_build_pet_votes_payload'] = _build_pet_votes_payload
    ctx['zhixu_class_pets_votes_api'] = zhixu_class_pets_votes_api
