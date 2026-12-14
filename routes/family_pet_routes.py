"""家庭端宠物养成、宠物商城、成长墙、形象渲染与家长报告路由模块（/family-quiz/*）。"""
import json
import os
import re
import time
from datetime import datetime
from flask import jsonify, render_template, request
from flask_login import current_user, login_required


def register_family_pet_routes(app, ctx):
    BASE_DIR = ctx['BASE_DIR']
    INSTANCE = ctx['INSTANCE']
    LQF_MEDIA = ctx['LQF_MEDIA']
    LQP2 = ctx['LQP2']
    LQ_MEDIA_DIR = ctx['LQ_MEDIA_DIR']
    LqDevice = ctx['LqDevice']
    LqKid = ctx['LqKid']
    LqPointLog = ctx['LqPointLog']
    LqRecord = ctx['LqRecord']
    PcTimeLog = ctx['PcTimeLog']
    PcTimeVoucher = ctx['PcTimeVoucher']
    Pet = ctx['Pet']
    PetActionLog = ctx['PetActionLog']
    PetBadge = ctx['PetBadge']
    PetCalendar = ctx['PetCalendar']
    PetCoopGoal = ctx['PetCoopGoal']
    PetDailyStat = ctx['PetDailyStat']
    PetErr = ctx['PetErr']
    PetEvent = ctx['PetEvent']
    PetInventory = ctx['PetInventory']
    PetStreak = ctx['PetStreak']
    PetWardrobe = ctx['PetWardrobe']
    PetWeekly = ctx['PetWeekly']
    PraiseDef = ctx['PraiseDef']
    PraiseLog = ctx['PraiseLog']
    ShopItem = ctx['ShopItem']
    ShopItemDraft = ctx['ShopItemDraft']
    ShopOrder = ctx['ShopOrder']
    User = ctx['User']
    WallDevice = ctx['WallDevice']
    WishItem = ctx['WishItem']
    _ai_call = ctx['_ai_call']
    _ds_tts = ctx['_ds_tts']
    _kid_avail = ctx['_kid_avail']
    _kid_daily_avg = ctx['_kid_daily_avg']
    _license_ok = ctx['_license_ok']
    _lq_ai_call = ctx['_lq_ai_call']
    _lq_all = ctx['_lq_all']
    _lq_asr_cfg = ctx['_lq_asr_cfg']
    _lq_cfg = ctx['_lq_cfg']
    _lq_device_auth = ctx['_lq_device_auth']
    _lq_ds = ctx['_lq_ds']
    _lq_ds_file = ctx['_lq_ds_file']
    _lq_ds_task = ctx['_lq_ds_task']
    _lq_hw_cfg = ctx['_lq_hw_cfg']
    _lq_kid = ctx['_lq_kid']
    _lq_model = ctx['_lq_model']
    _lq_public_base = ctx['_lq_public_base']
    _lq_remind = ctx['_lq_remind']
    _lq_web_dev = ctx['_lq_web_dev']
    _math = ctx['_math']
    _pet_adopt = ctx['_pet_adopt']
    _pet_api_err = ctx['_pet_api_err']
    _pet_banned = ctx['_pet_banned']
    _pet_bump = ctx['_pet_bump']
    _pet_cfg = ctx['_pet_cfg']
    _pet_cfg_save = ctx['_pet_cfg_save']
    _pet_day_kind = ctx['_pet_day_kind']
    _pet_day_sources = ctx['_pet_day_sources']
    _pet_enabled = ctx['_pet_enabled']
    _pet_equip = ctx['_pet_equip']
    _pet_equip_set = ctx['_pet_equip_set']
    _pet_inv = ctx['_pet_inv']
    _pet_inv_add = ctx['_pet_inv_add']
    _pet_is_valid_day = ctx['_pet_is_valid_day']
    _pet_kid_ctx = ctx['_pet_kid_ctx']
    _pet_kid_mode = ctx['_pet_kid_mode']
    _pet_kids = ctx['_pet_kids']
    _pet_line = ctx['_pet_line']
    _pet_log = ctx['_pet_log']
    _pet_main = ctx['_pet_main']
    _pet_makeup = ctx['_pet_makeup']
    _pet_mp_notice_crm = ctx['_pet_mp_notice_crm']
    _pet_open_weekdays = ctx['_pet_open_weekdays']
    _pet_own = ctx['_pet_own']
    _pet_play_toy = ctx['_pet_play_toy']
    _pet_rest_now = ctx['_pet_rest_now']
    _pet_settle_kid = ctx['_pet_settle_kid']
    _pet_state = ctx['_pet_state']
    _pet_streak = ctx['_pet_streak']
    _pet_switch = ctx['_pet_switch']
    _pet_tasks_today = ctx['_pet_tasks_today']
    _pet_today = ctx['_pet_today']
    _pet_use = ctx['_pet_use']
    _pet_view = ctx['_pet_view']
    _saving_bal = ctx['_saving_bal']
    _saving_deposit = ctx['_saving_deposit']
    _saving_withdraw = ctx['_saving_withdraw']
    _shop_buy = ctx['_shop_buy']
    _shop_buy_decor = ctx['_shop_buy_decor']
    _shop_deliver = ctx['_shop_deliver']
    _shop_item_view = ctx['_shop_item_view']
    _shop_refund = ctx['_shop_refund']
    _shop_seed = ctx['_shop_seed']
    _swallow = ctx['_swallow']
    _vc_heartbeat = ctx['_vc_heartbeat']
    _vc_parent = ctx['_vc_parent']
    _vc_start = ctx['_vc_start']
    _vc_view = ctx['_vc_view']
    _wish_add = ctx['_wish_add']
    _wish_lock = ctx['_wish_lock']
    _wish_redeem = ctx['_wish_redeem']
    abort = ctx['abort']
    audit = ctx['audit']
    db = ctx['db']
    get_local_now = ctx['get_local_now']
    get_setting = ctx['get_setting']
    has_request_context = ctx['has_request_context']
    hashlib = ctx['hashlib']
    io = ctx['io']
    no_emoji = ctx['no_emoji']
    pet_award = ctx['pet_award']
    secrets = ctx['secrets']
    send_file = ctx['send_file']
    set_setting = ctx['set_setting']
    setting_json_update = ctx['setting_json_update']
    threading = ctx['threading']
    timedelta = ctx['timedelta']
    url_for = ctx['url_for']

    @app.route('/family-quiz/kid/<token>')
    def lqf_kid(token):
        """孩子端（iPad 网页 / 电脑锁屏里用受控 Edge 打开）：宠物、宠物屋、背包、衣柜、商城、心愿、我的订单、时长券。萌系。"""
        dev = _lq_web_dev(token)
        if dev is None:
            abort(404)
        members = [m.get('name') for m in (_lq_cfg(dev).get('members') or []) if m.get('name')]
        m = (request.args.get('m') or '').strip()
        if m and m not in members:
            m = ''
        return render_template('lqfam/kid.html', token=token, members=members, member=m, pc=bool(request.args.get('pc')),
                               tab=request.args.get('tab') or 'pet', dev_name=dev.name or '')


    @app.route('/family-quiz/kid-bye')
    def lqf_kid_bye():
        """孩子在受控窗口里点「回到锁屏 / 关掉宠物页」：跳到这个小页（标题「回到锁屏」），电脑端（2.74）看到标题就把窗口关掉、回到原来的界面。"""
        from flask import Response as _Rb
        return _Rb('<!doctype html><html><head><meta charset="utf-8"><title>回到锁屏</title></head>'
                   '<body style="margin:0;height:100vh;display:flex;align-items:center;justify-content:center;background:#2B2E5A;color:#fff;'
                   'font:24px Microsoft YaHei UI,sans-serif">正在回到锁屏……</body></html>', mimetype='text/html')


    @app.route('/family-quiz/pet/state')
    def lqf_pet_state():
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
        since = request.args.get('since', type=int)
        st = db.session.get(PetStreak, kid.id)
        if since is not None and st is not None and request.args.get('wait') and int(st.ver or 0) == since:
            st = _pet_wait_change(kid.id, since, min(25, max(1, request.args.get('wait', type=int) or 20))) or st   # 实时：有变化马上回（长轮询）
        if since is not None and st is not None and int(st.ver or 0) == since \
                and (st.settled_day or '') >= (_pet_today() - timedelta(days=1)).isoformat():
            return jsonify(ok=True, same=True, ver=since, wp=_pet_wp_sig(kid, since))   # 没变：页面不用重画（每 2 秒问一次，几乎不花资源）
        _shop_seed(kid.owner_id)
        if request.args.get('lite') == '1' and request.headers.get('X-LQ-Device'):
            _o = _pet_state(kid, full=False)
            _o['wp'] = _pet_wp_sig(kid, _o['ver'])
            return jsonify(_o)
        return jsonify(_pet_state(kid, full=request.args.get('lite') != '1'))


    # ═══════ 2026-11-10「宠物，游乐场，等加上权限，设置奖罚规则，比如有一天没有完成就关闭某些应用」═══════
    #   ① 权限：每个孩子单独开关 —— 宠物 / 游乐场 / 串门 / 商城 / 和宠物聊天（关了孩子端那一块显示「爸爸妈妈关掉了」）；
    #   ② 罚：前一天（开放日）没完成打卡 → 今天关掉家长选的功能（游乐场 / 串门 / 商城 / 聊天）和电脑上的应用（视频 / 游戏 / 家长填的程序），
    #      直到「今天把打卡补完」或「一整天」（家长选）；请假 / 节假日 / 非开放日不罚；
    #   ③ 奖：连续 N 天完成 → 送一份礼物（大餐 / 玩具…，每到 N 的倍数送一次），宠物撒娇谢谢。
    PET_FEATURES = [('pet', '宠物'), ('play', '游乐场'), ('visit', '串门 / 送礼物'), ('shop', '商城'), ('chat', '和宠物聊天')]
    PET_PC_APPS = [('pc_video', '电脑上的视频（爱奇艺、B 站、抖音…网站和软件）'), ('pc_game', '电脑上的游戏（我的世界、Steam、4399、Roblox…）'), ('pc_custom', '家长填的程序')]
    _PET_ACT_FEATURE = {'peek': 'visit', 'visit': 'visit', 'gift': 'visit', 'greet': 'visit', 'game_score': 'play', 'game_board': 'play',
                        'shop_buy': 'shop', 'decor_buy': 'shop', 'wish_redeem': 'shop', 'wish_add': 'shop', 'want': 'shop'}
    PET_RULES_DEFAULT = {'penalty_on': False, 'penalty_close': ['play', 'visit', 'pc_game'], 'penalty_until': 'done', 'pc_custom': '',
                         'reward_on': True, 'reward_days': 3, 'reward_items': {'feast': 1, 'toy': 1}}


    def _pet_rules(cfg):
        r = dict(PET_RULES_DEFAULT)
        r.update(cfg.get('rules') or {})
        return r


    def _pet_rule_state(kid, cfg=None):
        """这个孩子现在哪些功能关着、为什么、电脑上要关哪些应用。→ {closed, why_of, pc, why, lift, perm, penalty}"""
        cfg = cfg or _pet_cfg(kid.owner_id)
        perm = (cfg.get('perm') or {}).get(str(kid.id)) or {}
        closed, why_of = set(), {}
        for f, nm in PET_FEATURES:
            if perm.get(f) is False:
                closed.add(f)
                why_of[f] = '爸爸妈妈把「%s」关掉了' % nm
        if 'pet' in closed:                                       # 宠物都关了，其它跟着关
            for f, _nm in PET_FEATURES:
                closed.add(f)
                why_of.setdefault(f, why_of['pet'])
        rules = _pet_rules(cfg)
        pen = None
        if rules.get('penalty_on'):
            today = _pet_today()
            y = today - timedelta(days=1)
            try:
                y_open = _pet_day_kind(kid, y)[0]
            except Exception:                                    # noqa: BLE001
                y_open = False
            if y_open and not _pet_is_valid_day(kid.id, y.isoformat(), cfg):
                lifted = rules.get('penalty_until') == 'done' and _pet_is_valid_day(kid.id, today.isoformat(), cfg)
                if not lifted:
                    pen = {'day': y.isoformat(), 'close': [c for c in rules.get('penalty_close') or [] if c in dict(PET_FEATURES + PET_PC_APPS)],
                           'lift': '今天把打卡完成就恢复' if rules.get('penalty_until') == 'done' else '明天恢复'}
                    for f in pen['close']:
                        if f in dict(PET_FEATURES):
                            closed.add(f)
                            why_of.setdefault(f, '昨天（%s）的打卡没完成，「%s」今天先关着；%s' % (y.strftime('%m-%d'), dict(PET_FEATURES)[f], pen['lift']))
        pc = [c for c in (pen or {}).get('close', []) if c.startswith('pc_')]
        return {'closed': closed, 'why_of': why_of, 'pc': pc, 'pc_custom': [x.strip().lower() for x in re.split(r'[,，\s]+', rules.get('pc_custom') or '') if x.strip()],
                'penalty': pen, 'perm': perm, 'why': ('昨天（%s）的打卡没完成' % pen['day'][5:]) if pen else '', 'lift': (pen or {}).get('lift', '')}


    def _pet_rule_reward(kid, cfg=None):
        """连续 N 天完成 → 送礼物（每到 N 的倍数送一次，同一次连续只送一回）。返回说明文字或 ''。"""
        cfg = cfg or _pet_cfg(kid.owner_id)
        rules = _pet_rules(cfg)
        n = int(rules.get('reward_days') or 0)
        if not rules.get('reward_on') or n < 2:
            return ''
        st = _pet_streak(kid)
        cur = int(st.current or 0)
        if cur < n or cur % n:
            return ''
        key = 'lqpet_rw:%d' % kid.id
        if get_setting(key, '') == '%s:%d' % ((_pet_today() - timedelta(days=cur)).isoformat(), cur):
            return ''
        items = {k: int(v) for k, v in (rules.get('reward_items') or {}).items() if k in LQP2.ITEMS and int(v or 0) > 0}
        if not items:
            return ''
        for k, v in items.items():
            _pet_inv_add(kid, k, v)
        set_setting(key, '%s:%d' % ((_pet_today() - timedelta(days=cur)).isoformat(), cur))
        db.session.add(PetEvent(owner_id=kid.owner_id, kid_id=kid.id, status='play', source='pl_reward', source_id='rw:%d:%d:%s' % (kid.id, cur, _pet_today()),
                                day=_pet_today().isoformat(), items_json=json.dumps(items), note='连续 %d 天完成打卡的奖励' % cur))
        _pet_bump(kid.id)
        db.session.commit()
        return '连续 %d 天完成打卡！奖励：%s' % (cur, '、'.join('%s%s×%d' % (LQP2.ITEMS[k]['icon'], LQP2.ITEMS[k]['name'], v) for k, v in items.items()))


    def _pet_penalty_map(owner_id):
        """给电脑端：{孩子名: {'apps': [...], 'custom': [...], 'why': ..., 'lift': ...}}（只放现在在罚的）。60 秒缓存。"""
        ck = 'pen:%d' % int(owner_id or 0)
        hit = _PEN_CACHE.get(ck)
        if hit and time.time() - hit[0] < 60:
            return hit[1]
        out = {}
        try:
            cfg = _pet_cfg(owner_id)
            for k in _pet_kids(owner_id):
                rs = _pet_rule_state(k, cfg)
                if rs['pc']:
                    out[k.name] = {'apps': rs['pc'], 'custom': rs['pc_custom'] if 'pc_custom' in rs['pc'] else [], 'why': rs['why'], 'lift': rs['lift']}
        except Exception:                                        # noqa: BLE001
            _swallow()
        _PEN_CACHE[ck] = (time.time(), out)
        return out


    _PEN_CACHE = {}

    # ═══════ 2026-11-10「宠物需要会说话，会撒娇，卖萌，发脾气，等状态，根据孩子状态来表现」═══════
    _EMO_LINES = {
        'angry': ['哼！昨天你都没来打卡，我生气了！💢', '我饿扁啦！再不喂我就不理你了！哼！', '哼哼！说好的打卡呢？我要跺脚了！'],
        'clingy': ['抱抱嘛～你终于来看我啦，好想你呀🥺', '陪我一下嘛～先把今天的打卡做了好不好呀？', '身上痒痒的，帮我洗个澡嘛～🛁', '人家想你了嘛，摸摸头～'],
        'cute': ['今天你好棒！给你比个心 🫶', '嘿嘿，看我可不可爱～✨', '连续打卡好多天啦，我要给你跳个舞！', '你是全世界最好的主人💗'],
        'happy': ['今天任务都完成啦，陪我玩一会儿吧～', '耶！我又长大一点点了！', '和你在一起好开心呀💗'],
        'sad': ['好几天没见到你了……我好孤单💧', '你是不是忘了我呀……呜呜'],
        'sleepy': ['呼…好困呀，明天见～💤', '晚安，明天也要一起加油哦🌙'],
    }


    def _pet_sleep_times(cfg, kid):
        """(睡觉, 起床) 的分钟数：家长给这个孩子设的，没设用全家的，再没有 21:00 / 07:00。"""
        def hm(v, d):
            try:
                h, m = str(v).split(':')
                return int(h) % 24 * 60 + int(m) % 60
            except (ValueError, AttributeError):
                return d
        sl = (cfg.get('sleep') or {})
        one = sl.get(str(kid.id)) or {}
        return hm(one.get('bed') or sl.get('bed'), 21 * 60), hm(one.get('wake') or sl.get('wake'), 7 * 60)


    def _pet_emotion(kid, p, srcs, st, cfg):
        """→ {'kind': angry/clingy/cute/happy/sad/sleepy, 'line', 'why'}：宠物现在的情绪（孩子页一打开就表现出来）。"""
        if not p.hatched:
            return {'kind': 'happy', 'line': '', 'why': ''}
        now = get_local_now()
        today = _pet_today()
        done_today = _pet_is_valid_day(kid.id, today.isoformat(), cfg)
        missed = int(st.missed or 0)
        try:
            y_open = _pet_day_kind(kid, today - timedelta(days=1))[0]
        except Exception:                                        # noqa: BLE001
            y_open = False
        y_done = _pet_is_valid_day(kid.id, (today - timedelta(days=1)).isoformat(), cfg)
        sat, clean, mood = int(p.satiety or 0), int(p.clean or 0), int(p.mood or 0)
        # ★ 2026-11-10「困了 —— 根据家长设置的休息及起床时间」：每个孩子自己的睡觉 / 起床时间（宠物设置里填，默认 21:00 / 07:00）
        bed, wake = _pet_sleep_times(cfg, kid)
        nm = now.hour * 60 + now.minute
        asleep = (bed <= nm or nm < wake) if bed > wake else (bed <= nm < wake)
        soon = 0 < ((bed - nm) % 1440) <= 30
        morning = 0 <= ((nm - wake) % 1440) < 60
        if asleep:
            kind, why = 'sleepy', '睡觉时间'
        elif soon:
            return {'kind': 'sleepy', 'line': '快到睡觉时间（%02d:%02d）啦，收拾一下准备睡觉吧～🌙' % (bed // 60, bed % 60), 'why': '快睡觉了'}
        elif morning and done_today is False and missed < 2 and sat >= 25:
            return {'kind': 'cute', 'line': '早上好呀☀️ 睡得香不香？今天也一起加油哦！', 'why': '刚起床'}
        elif missed >= 2 and not done_today:
            kind, why = 'sad', '好几天没打卡'
        elif sat < 25:
            kind, why = 'angry', '饿了'
        elif y_open and not y_done and not done_today:
            kind, why = 'angry', '昨天没打卡'
        elif not done_today:
            kind, why = 'clingy', '今天还没打卡'
        elif clean < 30:
            kind, why = 'clingy', '要洗澡'
        elif int(st.current or 0) >= 3 or mood >= 80:
            kind, why = 'cute', '连续打卡' if int(st.current or 0) >= 3 else '心情好'
        else:
            kind, why = 'happy', '今天完成了'
        pool = _EMO_LINES[kind]
        if kind == 'angry' and why == '饿了':
            line = pool[1]
        elif kind == 'angry':
            line = pool[0]
        elif kind == 'clingy' and why == '要洗澡':
            line = pool[2]
        elif kind == 'clingy' and missed:
            line = pool[0]
        elif kind == 'clingy':
            line = pool[1]
        else:
            line = pool[(today.toordinal() + kid.id) % len(pool)]
        return {'kind': kind, 'line': (p.name + '：' if False else '') + line, 'why': why}


    # ═══════ 2026-11-10 兄弟姐妹一起玩：串门送礼物、打招呼、游乐场小游戏（比一比今天谁最厉害）═══════
    #   记录都用 PetEvent，status='play'（不是打卡：连续天数、来源占比、日历都只认 granted，这些不算进去）
    _PLAY_GIFTS = ('food', 'feast', 'toy', 'book', 'soap', 'fruit')
    _PLAY_GIFT_DAY = 3                                           # 每天最多送 3 次（防把背包全送光）
    _PLAY_GAME_DAY = 5                                           # 每天前 5 局给宠物加心情（之后照样能玩，只是不加）
    _PLAY_GREETS = ['你好呀！👋', '一起玩吧！🎈', '你的宠物好可爱！💗', '加油加油！💪', '晚安～🌙', '今天打卡了吗？📚', '我想你啦！🤗', '给你比个心 🫶']
    _PLAY_GAMES = [{'code': 'race', 'name': '宠物赛跑', 'icon': '🏃', 'tip': '10 秒内狂点按钮，点得越多跑得越远', 'better': 'high', 'unit': '下'},
                   {'code': 'memory', 'name': '记忆翻牌', 'icon': '🃏', 'tip': '翻开两张一样的就消掉，越快越好', 'better': 'low', 'unit': '秒'},
                   {'code': 'catch', 'name': '接星星', 'icon': '⭐', 'tip': '左右移动宠物接住掉下来的星星，30 秒', 'better': 'high', 'unit': '颗'},
                   {'code': 'rps', 'name': '石头剪刀布', 'icon': '✊', 'tip': '和对方的宠物三局两胜', 'better': 'high', 'unit': '胜'}]
    _PLAY_GAME_MAP = {g['code']: g for g in _PLAY_GAMES}


    def _pet_play_count(kid, kind):
        day = _pet_today().isoformat()
        return PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'pl_' + kind, PetEvent.day == day).count()


    def _pet_play_board(kid):
        """今天游乐场排行：每个游戏，家里每个孩子的最好成绩。"""
        day = _pet_today().isoformat()
        kids = {k.id: k.name for k in _pet_kids(kid.owner_id)}
        best = {}
        for e in PetEvent.query.filter(PetEvent.owner_id == kid.owner_id, PetEvent.source == 'pl_game', PetEvent.day == day).all():
            try:
                g, sc = (e.note or '').split(':', 1)
                sc = float(sc)
            except ValueError:
                continue
            gm = _PLAY_GAME_MAP.get(g)
            if not gm or e.kid_id not in kids:
                continue
            cur = best.setdefault(g, {}).get(e.kid_id)
            if cur is None or (sc > cur if gm['better'] == 'high' else sc < cur):
                best[g][e.kid_id] = sc
        out = {}
        for g, row in best.items():
            rows = sorted(row.items(), key=lambda x: -x[1] if _PLAY_GAME_MAP[g]['better'] == 'high' else x[1])
            out[g] = [{'name': kids[k], 'me': k == kid.id, 'score': (int(v) if float(v).is_integer() else round(v, 1))} for k, v in rows]
        return out


    def _pet_play_together(kid, act, d):
        day = _pet_today().isoformat()
        if act == 'game_board':
            return {'board': _pet_play_board(kid), 'games': _PLAY_GAMES}
        if act == 'greet_seen':
            for e in PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'pl_in', PetEvent.day == day).all():
                e.source = 'pl_read'
            db.session.commit()
            return {}
        if act == 'game_score':
            g = _PLAY_GAME_MAP.get(str(d.get('game') or ''))
            if g is None:
                raise PetErr('没有这个游戏')
            try:
                sc = float(d.get('score'))
            except (TypeError, ValueError):
                raise PetErr('成绩不对')
            sc = max(0.0, min({'race': 200, 'memory': 600, 'catch': 120, 'rps': 3}[g['code']], sc))
            n = _pet_play_count(kid, 'game')
            prev = _pet_play_board(kid).get(g['code']) or []
            my_old = next((r['score'] for r in prev if r['me']), None)
            db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=kid.id, source='pl_game', source_id='game:%d:%s:%s' % (kid.id, g['code'], time.time()),
                                    day=day, items_json='{}', note='%s:%s' % (g['code'], sc)))
            msg = ''
            if n < _PLAY_GAME_DAY:                                 # 玩一局：自己宠物心情 +4；兄弟姐妹的宠物也跟着开心 +2（一起玩）
                mp = _pet_main(kid.id)
                if mp is not None:
                    mp.mood = min(100, int(mp.mood or 0) + 4)
                for k in _pet_kids(kid.owner_id):
                    if k.id != kid.id:
                        op = _pet_main(k.id)
                        if op is not None:
                            op.mood = min(100, int(op.mood or 0) + 2)
                            _pet_bump(k.id)
                msg = '宠物心情 +4，一起玩的宠物也开心 +2'
            new_best = my_old is None or (sc > my_old if g['better'] == 'high' else sc < my_old)
            _pet_bump(kid.id)
            db.session.commit()
            board = _pet_play_board(kid).get(g['code']) or []
            top = board[0] if board else None
            return {'msg': msg, 'best': new_best, 'board': board, 'first': bool(top and top['me'])}
        other = LqKid.query.filter_by(id=int(d.get('kid_id') or 0), owner_id=kid.owner_id).first()
        if other is None or other.id == kid.id:
            raise PetErr('要选一个兄弟姐妹')
        op = _pet_main(other.id)
        if act == 'gift':
            item = str(d.get('item') or '')
            if item not in _PLAY_GIFTS:
                raise PetErr('这个不能送')
            if _pet_play_count(kid, 'gift') >= _PLAY_GIFT_DAY:
                raise PetErr('今天已经送了 %d 次啦，明天再送' % _PLAY_GIFT_DAY)
            if _pet_inv(kid.id).get(item, 0) < 1:
                raise PetErr('背包里没有%s了' % LQP2.ITEMS[item]['name'])
            if op is None:
                raise PetErr('TA 还没有宠物')
            _pet_inv_add(kid, item, -1)
            _pet_inv_add(other, item, 1)
            it = LQP2.ITEMS[item]
            db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=kid.id, source='pl_gift', source_id='gift:%d:%s' % (kid.id, time.time()), day=day,
                                    items_json=json.dumps({item: -1}), note='送给 %s 一份%s' % (other.name, it['name'])))
            db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=other.id, source='pl_in', source_id='giftin:%d:%s' % (other.id, time.time()), day=day,
                                    items_json=json.dumps({item: 1}), note='%s 送你一份%s %s' % (kid.name, it['name'], it['icon'])))
            mp = _pet_main(kid.id)
            if mp is not None:                                     # 送东西的人也开心
                mp.mood = min(100, int(mp.mood or 0) + 3)
            _pet_bump(other.id)
            _pet_bump(kid.id)
            db.session.commit()
            return {'msg': '送给 %s 一份%s %s，放进 TA 的背包了；你的宠物心情 +3' % (other.name, it['name'], it['icon'])}
        if act == 'greet':
            txt = str(d.get('text') or '')
            if txt not in _PLAY_GREETS:
                raise PetErr('选一句话')
            if _pet_play_count(kid, 'greet') >= 10:
                raise PetErr('今天打招呼够多啦')
            db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=kid.id, source='pl_greet', source_id='greet:%d:%s' % (kid.id, time.time()), day=day,
                                    items_json='{}', note='对 %s 说：%s' % (other.name, txt)))
            db.session.add(PetEvent(owner_id=kid.owner_id, status='play', kid_id=other.id, source='pl_in', source_id='greetin:%d:%s' % (other.id, time.time()), day=day,
                                    items_json='{}', note='%s 对你说：%s' % (kid.name, txt)))
            _pet_bump(other.id)
            db.session.commit()
            return {'msg': '已经告诉 %s 啦，TA 打开宠物就能看到' % other.name}
        raise PetErr('不认识的操作')


    @app.route('/family-quiz/pet/act', methods=['POST'])
    def lqf_pet_act():
        """孩子的全部动作（一个入口，按 act 分）：use / toy / equip / switch / adopt / makeup / room / visit / praise_request /
        shop_buy / decor_buy / want / received / wish_add / wish_remove / wish_lock / wish_redeem / save / withdraw。"""
        kid, dev = _pet_kid_ctx()
        if kid is None:
            return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
        d = request.get_json(silent=True) or {}
        act = d.get('act') or ''
        _feat = _PET_ACT_FEATURE.get(act)                         # ★ 2026-11-10 权限 / 奖罚：家长关掉的、罚停的功能，这里挡住
        if _feat:
            _rs = _pet_rule_state(kid)
            if _feat in _rs['closed']:
                return _pet_api_err(_rs['why_of'].get(_feat) or '这个功能现在关着')
        try:
            if act == 'use':
                return jsonify(ok=True, r=_pet_use(kid, str(d.get('item') or '')), state=_pet_state(kid, False))
            if act == 'toy':
                return jsonify(ok=True, r=_pet_play_toy(kid, str(d.get('code') or '')), state=_pet_state(kid, False))
            if act == 'equip':
                return jsonify(ok=True, equip=_pet_equip_set(kid, str(d.get('slot') or ''), str(d.get('code') or '')))
            if act == 'switch':
                _pet_switch(kid, int(d.get('pet_id') or 0))
                return jsonify(ok=True)
            if act == 'adopt':
                p = _pet_adopt(kid, str(d.get('species') or ''), str(d.get('name') or ''), str(d.get('via') or ''))
                return jsonify(ok=True, pet_id=p.id)
            if act == 'rename':
                p = Pet.query.filter_by(id=int(d.get('pet_id') or 0), kid_id=kid.id).first()
                if p is None:
                    raise PetErr('没有这只宠物')
                p.name = (str(d.get('name') or '').strip() or p.name)[:12]
                _pet_bump(kid.id)
                db.session.commit()
                return jsonify(ok=True)
            if act == 'makeup':
                return jsonify(ok=True, streak=_pet_makeup(kid))
            if act == 'room':
                code = str(d.get('code') or '')
                r = LQP2.ROOM.get(code)
                if r is None or (r['price'] and PetWardrobe.query.filter_by(kid_id=kid.id, code=code).first() is None):
                    raise PetErr('还没有这个房间')
                _pet_cfg_save(kid.owner_id, {'room': {str(kid.id): code}})
                return jsonify(ok=True)
            if act == 'visit':                                       # 串门点赞：每天 1 次，对方宠物心情 +5
                other = LqKid.query.filter_by(id=int(d.get('kid_id') or 0), owner_id=kid.owner_id).first()
                if other is None or other.id == kid.id:
                    raise PetErr('串门要去别人家')
                sid = 'visit:%d:%d:%s' % (kid.id, other.id, _pet_today().isoformat())
                if PetEvent.query.filter_by(source_id=sid).first() is not None:
                    raise PetErr('今天已经去点过赞啦')
                op = _pet_main(other.id)
                if op is not None:
                    op.mood = min(100, int(op.mood or 0) + 5)
                db.session.add(PetEvent(owner_id=kid.owner_id, kid_id=other.id, source='visit', source_id=sid, day=_pet_today().isoformat(),
                                        items_json='{}', note='%s 来串门点了赞' % kid.name))
                _pet_bump(other.id)
                db.session.commit()
                return jsonify(ok=True, msg='送了一颗爱心给 %s 的宠物' % other.name)
            if act == 'praise_request':
                return jsonify(ok=True, r=_praise_give(kid, int(d.get('praise_id') or 0), note=str(d.get('note') or ''), by_kid=True))
            if act == 'shop_buy':
                return jsonify(ok=True, r=_shop_buy(kid, int(d.get('item_id') or 0)))
            if act == 'decor_buy':
                return jsonify(ok=True, r=_shop_buy_decor(kid, str(d.get('code') or ''), bool(d.get('early'))))
            if act == 'want':
                it = ShopItem.query.filter_by(id=int(d.get('item_id') or 0), owner_id=kid.owner_id).first()
                if it is None:
                    raise PetErr('没有这个商品')
                it.want_count = int(it.want_count or 0) + 1
                db.session.commit()
                return jsonify(ok=True, msg='好的，爸爸妈妈会看到你还想要「%s」' % it.name)
            if act == 'received':                                    # 心愿订单：孩子点「已收到」完成
                o = ShopOrder.query.filter_by(id=int(d.get('order_id') or 0), kid_id=kid.id).first()
                if o is None or o.status not in ('bought', 'to_buy'):
                    raise PetErr('这个订单不能点收到')
                o.status, o.handled_at = 'received', get_local_now()
                _pet_bump(kid.id)
                db.session.commit()
                return jsonify(ok=True)
            if act == 'wish_add':
                w = _wish_add(kid, str(d.get('name') or ''), int(d.get('item_id') or 0) or None)
                return jsonify(ok=True, wish_id=w.id, price=w.price)
            if act == 'wish_remove':
                w = WishItem.query.filter_by(id=int(d.get('wish_id') or 0), kid_id=kid.id, status='active').first()
                if w is None:
                    raise PetErr('没有这个心愿')
                w.status, w.locked_points = 'removed', 0
                _pet_bump(kid.id)
                db.session.commit()
                return jsonify(ok=True)
            if act == 'wish_lock':
                w = _wish_lock(kid, int(d.get('wish_id') or 0), int(d.get('amount') or 0))
                return jsonify(ok=True, locked=w.locked_points)
            if act == 'wish_redeem':
                o = _wish_redeem(kid, int(d.get('wish_id') or 0))
                return jsonify(ok=True, order_id=o.id)
            if act == 'save':
                return jsonify(ok=True, balance=_saving_deposit(kid, d.get('amount')))
            if act == 'withdraw':
                return jsonify(ok=True, got=_saving_withdraw(kid))
            if act == 'evolve':                                      # 二期：进化
                d9 = _pet_evolve(kid)
                return jsonify(ok=True, evo=d9, label=LQP2.EVO_DIR.get(d9, d9))
            if act == 'furnish':                                     # 二期：宠物屋摆家具
                return jsonify(ok=True, items=_pet_furnish(kid, str(d.get('slot') or ''), str(d.get('code') or '')))
            # ★ 2026-11-10「两个小孩需要支持互动，串门，一起玩耍，等游戏，增加孩子的玩乐，其余什么好玩的可以一起增加」
            if act in ('gift', 'greet', 'game_score', 'game_board', 'greet_seen'):
                return jsonify(ok=True, **_pet_play_together(kid, act, d))
            if act == 'peek':                                        # 二期：串门 —— 看看兄弟姐妹的宠物（只看，不比较）
                other = LqKid.query.filter_by(id=int(d.get('kid_id') or 0), owner_id=kid.owner_id).first()
                op = _pet_main(other.id) if other else None
                if op is None:
                    raise PetErr('TA 还没有宠物')
                _cfg_pk = _pet_cfg(kid.owner_id)
                _pv_pk = _pet_view(op, size=200)
                _fv_pk = _fig_view(_pv_pk['look3d'], kid.owner_id, _cfg_pk, kick=False) if op.hatched and _cfg_pk.get('ai_look', True) else {}
                _fig_pk = (_fv_pk or {}).get('img') or ''
                _me_pk = _pet_main(kid.id)
                _mfig, _mfv = '', {}
                if _me_pk is not None and _me_pk.hatched and _cfg_pk.get('ai_look', True):
                    _mfv = _fig_view(_pet_view(_me_pk)['look3d'], kid.owner_id, _cfg_pk, kick=False) or {}
                    _mfig = _mfv.get('img') or ''
                return jsonify(ok=True, name=other.name, pet=_pv_pk, fig=_fig_pk or '', figv=_turn_imgs(_fv_pk), room=(_cfg_pk.get('room') or {}).get(str(other.id)) or 'room_home',
                               me={'name': _me_pk.name if _me_pk else '', 'fig': _mfig, 'figv': _turn_imgs(_mfv), 'svg': _pet_view(_me_pk, size=160)['svg'] if _me_pk else ''},
                               inv={k_: n_ for k_, n_ in _pet_inv(kid.id).items() if n_ > 0 and k_ in _PLAY_GIFTS},
                               gifts_left=max(0, _PLAY_GIFT_DAY - _pet_play_count(kid, 'gift')), greets=_PLAY_GREETS, games=_PLAY_GAMES,
                               board=_pet_play_board(kid))
            if act == 'wall_tpl':                                    # 壁纸模板（随等级解锁，孩子自己选；电脑壁纸 3 秒内跟着换）
                tpl = str(d.get('tpl') or 'room')
                p9 = _pet_main(kid.id)
                lv9 = {c: l for c, _n, l in LQP2.WALL_TPLS}
                if tpl not in lv9:
                    raise PetErr('没有这个壁纸样式')
                if (p9.level if p9 else 1) < lv9[tpl]:
                    raise PetErr('宠物 Lv%d 才能用这个壁纸样式' % lv9[tpl])
                _pet_cfg_save(kid.owner_id, {'wall_tpl': {str(kid.id): tpl}})
                return jsonify(ok=True, tpl=tpl)
            if act == 'sound':                                       # 三期：孩子选声音（叫声风格 / 音色 / 音效包 / 升级音 / 音量）
                return jsonify(ok=True, sounds=_pet_sound_set(kid, d.get('set') or {}))
            if act == 'voice':                                       # 幼儿模式：宠物每天最多说 5 句（超了只显示文字）
                st = _pet_streak(kid)
                today = _pet_today().isoformat()
                dd, _s, nn = (st.voice_n or '').partition(':')
                n = int(nn) if dd == today and nn.isdigit() else 0
                if n >= 5:
                    return jsonify(ok=True, speak=False)
                st.voice_n = '%s:%d' % (today, n + 1)
                db.session.commit()
                return jsonify(ok=True, speak=True)
        except PetErr as e:
            db.session.rollback()
            return _pet_api_err(str(e))
        return _pet_api_err('不认识的操作')


    @app.route('/family-quiz/shop/items')
    def lqf_shop_items():
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            return _pet_api_err('认不出是谁', 403)
        _shop_seed(kid.owner_id)
        cat = request.args.get('category') or ''
        q = ShopItem.query.filter_by(owner_id=kid.owner_id, on_sale=True)
        if cat:
            q = q.filter_by(category=cat)
        now = get_local_now()
        items = [_shop_item_view(it, kid, now) for it in q.order_by(ShopItem.sort, ShopItem.id).all()]
        items.sort(key=lambda v: (v['stock'] is not None and v['stock'] <= 0, 0))   # 已兑完排到末尾
        cats = [(k, LQP2.CATEGORY_LABEL[k]) for k in ('stationery', 'snack', 'privilege', 'book', 'toy', 'gift', 'pc_time')
                if ShopItem.query.filter_by(owner_id=kid.owner_id, on_sale=True, category=k).first() is not None]
        return jsonify(ok=True, items=items, cats=cats + [('pet_decor', '宠物装扮')], avail=_kid_avail(kid), points=int(kid.points or 0))


    @app.route('/family-quiz/shop/orders')
    def lqf_shop_orders():
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            return _pet_api_err('认不出是谁', 403)
        st_lab = {'pending': '待发放', 'delivered': '已兑换', 'rejected': '已撤销', 'to_buy': '待购买', 'bought': '已购买', 'received': '已收到',
                  'cancelled': '已撤销', 'done': '已到账', 'revoked': '已撤销'}
        rows = ShopOrder.query.filter_by(kid_id=kid.id).order_by(ShopOrder.id.desc()).limit(80).all()
        return jsonify(ok=True, orders=[{'id': o.id, 'name': o.name, 'cat': LQP2.CATEGORY_LABEL.get(o.category, '心愿' if o.category == 'wish' else '宠物' if o.category == 'pet' else o.category),
                                         'points': o.points, 'status': o.status, 'status_label': st_lab.get(o.status, o.status),
                                         'at': o.created_at.strftime('%m-%d %H:%M') if o.created_at else '', 'can_receive': o.status == 'bought'} for o in rows])


    @app.route('/family-quiz/shop/img/<int:iid>')
    def lqf_shop_img(iid):
        """商品图：家长上传的实物照片；没有就用内置统一风格插图（SVG）。孩子端免登录可看（只是商品图）。"""
        it = db.session.get(ShopItem, iid) or abort(404)
        if it.image:
            p = os.path.join(LQF_MEDIA, os.path.basename(it.image))
            if os.path.isfile(p):
                return send_file(p, max_age=86400)
        from flask import Response as _R
        return _R(LQP2.item_svg(it.name, it.icon, it.category), mimetype='image/svg+xml', headers={'Cache-Control': 'public, max-age=86400'})


    @app.route('/family-quiz/shop/draftimg/<int:did>')
    @login_required
    def lqf_draft_img(did):
        _lqf_guard('view')
        dr = db.session.get(ShopItemDraft, did) or abort(404)
        if dr.owner_id != current_user.id and not _lq_all():
            abort(404)
        if dr.image:
            p = os.path.join(LQF_MEDIA, os.path.basename(dr.image))
            if os.path.isfile(p):
                return send_file(p, max_age=600)
        from flask import Response as _R
        return _R(LQP2.item_svg(dr.name, dr.icon, dr.category), mimetype='image/svg+xml')


    # —— 电脑时长券：LockQuiz 客户端（设备密钥）——
    @app.route('/family-quiz/voucher/<act>', methods=['POST'])
    def lqf_voucher(act):
        kid, dev = _pet_kid_ctx()
        if kid is None:
            return _pet_api_err('认不出是谁', 403)
        d = request.get_json(silent=True) or {}
        try:
            if act == 'start':
                return jsonify(ok=True, **_vc_start(kid, int(d.get('voucher_id') or 0), dev.id if dev else None))
            if act in ('heartbeat', 'finish'):
                return jsonify(ok=True, **_vc_heartbeat(kid, int(d.get('voucher_id') or 0), d.get('used'), dev.id if dev else None,
                                                         final=act == 'finish', why=str(d.get('why') or '')))
            if act == 'list':
                return jsonify(ok=True, vouchers=[_vc_view(v) for v in PcTimeVoucher.query.filter(
                    PcTimeVoucher.kid_id == kid.id, PcTimeVoucher.status.in_(('unused', 'paused', 'in_use'))).order_by(PcTimeVoucher.id).all()],
                    banned=_pet_banned(kid))
        except PetErr as e:
            db.session.rollback()
            return _pet_api_err(str(e))
        return _pet_api_err('不认识的操作')


    @app.route('/family-quiz/pet/wallpaper')
    def lqf_wallpaper():
        """电脑壁纸 / 锁屏背景：按宠物图层合成 PNG（宠物在右、左边留给桌面图标）。LockQuiz 下载后设成壁纸；iPad 网页「保存为壁纸」。"""
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            abort(403)
        p = _pet_main(kid.id)
        if p is None:
            abort(404)
        st = _pet_streak(kid)
        cfg = _pet_cfg(kid.owner_id)
        today = _pet_today().isoformat()
        srcs = _pet_day_sources(kid.id, today)
        tasks = _pet_tasks_today(kid, srcs)
        w = WishItem.query.filter_by(kid_id=kid.id, status='active').order_by(WishItem.id).first()
        stage = LQP2.stage_of(p.level or 1, p.hatched, p.evolved)
        rest = _pet_rest_now(kid.owner_id, kid.name)
        pet = {'species': p.species, 'stage': stage, 'expr': LQP2.expression({k: getattr(p, k) for k, _n in LQP2.STATS} | {'state': p.state}, rest),
               'equip': _pet_equip(p), 'state': p.state, 'lvskin': LQP2.level_skin(p.level or 1), 'evo': p.evo_dir, 'name': p.name, 'level': p.level}
        info = {'streak': int(st.current or 0), 'tasks_done': sum(1 for t in tasks if t['done']), 'tasks_total': len(tasks),
                'wish': {'name': w.name, 'have': int(kid.points or 0), 'target': w.price} if w else None,
                'line': _pet_line(kid, p, srcs, cfg, False), 'room': (cfg.get('room') or {}).get(str(kid.id)) or 'room_home',
                'state_label': '' if (p.state or 'normal') == 'normal' else LQP2.STATE_LABEL.get(p.state), 'kid_mode': _pet_kid_mode(kid.owner_id, kid, cfg),
                'tasks': [(t['label'], bool(t['done'])) for t in tasks]}
        tpl = LQP2.wall_tpl_ok(request.args.get('tpl') or (cfg.get('wall_tpl') or {}).get(str(kid.id)) or 'room', p.level or 1)
        if tpl == 'badge':
            _hb = {b.code for b in PetBadge.query.filter_by(kid_id=kid.id).all()}
            info['badges'] = [(b[1], b[0] in _hb) for b in LQP2.BADGES]
        _fa, _fu = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
        if _fa and request.args.get('fest') != '0':
            info['fest'] = dict(_fa[0]['room'])                   # 节日期间壁纸自动换成节日版，过完节自动换回
            _st9 = _pet_fest_art_state().get(_pet_fest_art_key(_fa[0]['code'], _fa[0]['year'], _fa[0].get('seed') or 0)) or {}
            if _st9.get('status') == 'ok' and _st9.get('file') and os.path.exists(os.path.join(PET_FEST_DIR, _st9['file'])):
                info['fest']['img_path'] = os.path.join(PET_FEST_DIR, _st9['file'])
        img = LQP2.wallpaper_png(request.args.get('w', type=int) or 1920, request.args.get('h', type=int) or 1080, pet, info, tpl)
        buf = io.BytesIO()
        img.save(buf, 'PNG', optimize=True)
        buf.seek(0)
        return send_file(buf, mimetype='image/png', download_name='pet-wallpaper.png', max_age=0)


    @app.route('/family-quiz/pet/preview')
    def lqf_pet_preview():
        """衣柜 / 商城里每件装扮都穿在自己的主宠身上预览（SVG，不带动画）。"""
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            abort(403)
        p = _pet_main(kid.id)
        code = request.args.get('code') or ''
        d = LQP2.deco_info(code)
        sp, lv, eq, evo, hatched = (p.species, p.level or 1, _pet_equip(p), p.evo_dir, p.hatched) if p else ('orange', 1, {}, '', True)
        if d:
            eq = dict(eq, **{d['slot']: code})
        stage = LQP2.stage_of(max(lv, d.get('level') or 0) if d else lv, True, False)
        from flask import Response as _R
        return _R(LQP2.pet_svg(sp, stage, 'happy', eq, 'normal', LQP2.level_skin(lv), evo or '', size=160, anim=False),
                  mimetype='image/svg+xml', headers={'Cache-Control': 'private, max-age=300'})


    _PET_ANIM_CACHE = {}


    def _pet_cutout(im):
        """★ 2026-11-09 现场「背景是黑的，需要跟宠物实际背景一致」：AI 公仔图 / 3D 照片是整张图带底色（黑底），
        从四周往里按底色灌水（每个边缘点各按自己的颜色比，渐变底也行），灌到的就是背景 → 透明，边缘羽化一下不留黑边。
        返回 (RGBA, 是否抠成功)；本来就透明的直接用；四周不是一片底色（整张场景画）就不抠。"""
        from PIL import Image as _Ia, ImageDraw as _Da, ImageChops as _Ch, ImageFilter as _Fi
        im = im.convert('RGBA')
        w, h = im.size
        a = im.getchannel('A')
        corners = [a.getpixel((0, 0)), a.getpixel((w - 1, 0)), a.getpixel((0, h - 1)), a.getpixel((w - 1, h - 1))]
        if max(corners) < 40:
            return _pet_square(im), True
        rgb = im.convert('RGB')
        fl = rgb.copy()
        mark = (255, 0, 254)
        step = max(4, min(w, h) // 40)
        pts = [(x, 0) for x in range(0, w, step)] + [(x, h - 1) for x in range(0, w, step)] + \
              [(0, y) for y in range(0, h, step)] + [(w - 1, y) for y in range(0, h, step)]
        for pt in pts:
            if fl.getpixel(pt) != mark:
                _Da.floodfill(fl, pt, mark, thresh=54)
        bgm = _Ch.difference(rgb, fl).convert('L').point(lambda v: 255 if v else 0)
        border = sum(1 for pt in pts if bgm.getpixel(pt)) / max(1, len(pts))
        fg_frac = 1 - sum(bgm.histogram()[255:]) / float(w * h)
        if border < 0.85 or not 0.06 < fg_frac < 0.92:
            return im, False
        fg = _Ch.invert(bgm).filter(_Fi.MinFilter(5 if w >= 300 else 3)).filter(_Fi.GaussianBlur(max(0.8, w / 260.0)))
        im.putalpha(_Ch.multiply(a, fg))
        return _pet_square(im), True


    def _pet_square(im):
        """裁到宠物本身再放回正方形（底边对齐）：四周不留大片空白，几只宠物大小统一。"""
        from PIL import Image as _Ia
        bb = im.getchannel('A').point(lambda v: 255 if v > 24 else 0).getbbox()
        if not bb:
            return im
        im = im.crop(bb)
        side = max(im.size)
        sq = _Ia.new('RGBA', (side, side), (0, 0, 0, 0))
        sq.paste(im, ((side - im.size[0]) // 2, side - im.size[1]))
        return sq


    def _pet_anim_strip(im, sz, bg, n, egg, shadow=True, cycle=0):
        """★ 2026-11-09 现场「宠物移动很卡顿」：电脑上逐像素挪图只能整像素跳，3 像素浮动看着一顿一顿。
        改成服务器一次画好 n 帧（3 倍大画再缩小 = 亚像素平滑）：上下浮动 + 呼吸（身体微微伸缩）+ 影子跟着变；蛋左右晃。
        横排一条 PNG（每帧正方形，底色就是卡片颜色，电脑不用处理透明），电脑按时间切帧播放。"""
        from PIL import Image as _Ia, ImageDraw as _Da, ImageFilter as _Fi
        F = int(sz * 1.15)
        K = 3
        ps = int(sz * 0.9)                                  # 宠物占 9 成，上面留出浮起来的空间，耳朵不会被切
        # ★ 2026-11-10「宠物在任何页面都要自己转动，跟电脑端一样」：im 也可以是每一帧一张（转身那一圈：侧身 / 背面 / 另一侧 / 正面）
        _ims = im if isinstance(im, list) else [im] * n
        _bigs = {}
        for _x in _ims:
            if id(_x) not in _bigs:
                _bigs[id(_x)] = _x.resize((ps * K, ps * K), _Ia.LANCZOS)
        rgb = tuple(int(bg[i:i + 2], 16) for i in (0, 2, 4))
        shc = tuple(max(0, c - 22) for c in rgb)
        strip = _Ia.new('RGB', (F * n, F), rgb)
        for i in range(n):
            t = 2 * _math.pi * ((i % cycle) / cycle if cycle else i / n)     # cycle：每多少帧一个来回（转身版一条里有三个来回）
            lift = (1 - _math.cos(t)) / 2                       # 0（落地）→ 1（最高）→ 0，循环首尾接得上
            amp = sz * 0.07
            dy = -lift * amp
            sy = 1 + 0.028 * _math.cos(t)                       # 落地时微微压扁、起来时拉长 —— 像在呼吸
            sx = 1 - 0.018 * _math.cos(t)
            ang = 0.0
            if egg:
                ang = 7 * _math.sin(4 * t) * (_math.sin(t) if t < _math.pi else 0)
                dy *= 0.35
            fr = _Ia.new('RGB', (F * K, F * K), rgb)
            d = _Da.Draw(fr)
            sw = (sz * 0.34) * (1 - 0.25 * lift) * K
            gy = (F - sz * 0.07) * K
            if shadow:                                      # 自带影子的画（蛋 / 矢量宠物）不再加一层
                d.ellipse((F * K / 2 - sw, gy - sz * 0.05 * K, F * K / 2 + sw, gy + sz * 0.03 * K), fill=shc)
                fr = fr.filter(_Fi.GaussianBlur(K * 1.5))
            pw, ph = int(ps * K * sx), int(ps * K * sy)
            p = _bigs[id(_ims[i])].resize((pw, ph), _Ia.BILINEAR)
            if ang:
                p = p.rotate(ang, resample=_Ia.BICUBIC, expand=True, center=(pw / 2, ph * 0.9))
            x = int((F * K - p.size[0]) / 2)
            y = int(gy - sz * 0.02 * K - p.size[1] + dy * K)
            fr.paste(p, (x, y), p)
            strip.paste(fr.resize((F, F), _Ia.LANCZOS), (i * F, 0))
        return strip


    @app.route('/family-quiz/pet/png')
    def lqf_pet_png():
        """单张宠物图（锁屏右下角小窗、弹层用）。"""
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            abort(403)
        p = _pet_main(kid.id)
        if p is None:
            abort(404)
        rest = _pet_rest_now(kid.owner_id, kid.name)
        _sz = max(64, min(512, request.args.get('s', type=int) or 200))
        _bg = (request.args.get('bg') or '').strip().lstrip('#')                 # ★ 2026-11-09 电脑选名字页：要动图（anim=帧数）+ 卡片底色
        _bg = _bg.upper() if re.fullmatch(r'[0-9A-Fa-f]{6}', _bg) else 'FFFFFF'
        _anim_n = max(0, min(60, request.args.get('anim', type=int) or 0))
        _af = os.path.join(PET_ART_DIR, p.species, 'lv%d.webp' % LQP2.art_tier(p.level or 1, p.evolved))
        _lk3 = _pet_view(p, rest)['look3d'] if p.hatched else None
        _p3 = _pet3d_path(_pet3d_key(_lk3)) if _lk3 else ''
        if _p3 and os.path.exists(_p3):
            _af = _p3                                            # v3.110 孩子端传上来的 3D 照片（和孩子在网页上看到的一模一样）
        if _lk3:
            _fv = LQFIG.variant_for(_lk3)
            _fp = _fig_file(LQFIG.look_key(_lk3), _fv) if _fv and os.path.exists(_fig_file(LQFIG.look_key(_lk3), _fv)) else _fig_file(LQFIG.look_key(_lk3))
            if os.path.exists(_fp):
                _af = _p3 = _fp                                  # v3.110 AI 公仔图优先
        if p.hatched and (_af == _p3 or p.species in LQP2.ART_SPECIES) and os.path.exists(_af):
            # v3.96 电脑锁屏右下角 / 选名字页 / 悬浮球也用当前形态插画（圆角卡片，Tk 只认 PNG）
            from PIL import Image as _Ia, ImageDraw as _Da
            if _anim_n:
                try:
                    _turn_on = request.args.get('turn') == '1'
                    _tf = [_fig_file(LQFIG.look_key(_lk3), v_) for v_ in ('turn', 'back')] if (_turn_on and _lk3 and _af == _p3) else []
                    _tf = _tf if _tf and os.path.exists(_tf[0]) else []
                    _ck = (_af, os.path.getmtime(_af), _sz, _bg, _anim_n, tuple((f_, os.path.getmtime(f_)) for f_ in _tf if os.path.exists(f_)))
                    if _ck not in _PET_ANIM_CACHE and _tf:
                        # ★ 2026-11-10 电脑锁屏也会自己转：两圈原地呼吸 + 一圈蹦着转身（侧身 → 背面 → 另一侧 → 正面），和网页上同一套动作
                        def _cut_of(path_):
                            _s = _Ia.open(path_)
                            _s.thumbnail((max(256, _sz * 3), max(256, _sz * 3)), _Ia.LANCZOS)
                            _c, _o = _pet_cutout(_s)
                            return _c.convert('RGBA')
                        _front = _cut_of(_af)
                        _side = _cut_of(_tf[0])
                        _back = _cut_of(_tf[1]) if os.path.exists(_tf[1]) else _side
                        _side2 = _side.transpose(_Ia.FLIP_LEFT_RIGHT)
                        _seq = [_front] * (2 * _anim_n) + [(_side, _back, _side2, _front)[min(3, int(4 * i_ / _anim_n))] for i_ in range(_anim_n)]
                        if len(_PET_ANIM_CACHE) > 64:
                            _PET_ANIM_CACHE.clear()
                        _PET_ANIM_CACHE[_ck] = _pet_anim_strip(_seq, _sz, _bg, 3 * _anim_n, False, cycle=_anim_n)
                    if _ck not in _PET_ANIM_CACHE:
                        _src = _Ia.open(_af)
                        _src.thumbnail((max(256, _sz * 3), max(256, _sz * 3)), _Ia.LANCZOS)
                        _cut, _ok = _pet_cutout(_src)
                        if not _ok:                              # 整张场景画抠不出来：还是圆角卡片，但也照样动
                            _cut = _cut.convert('RGBA')
                            _m0 = _Ia.new('L', _cut.size, 0)
                            _Da.Draw(_m0).rounded_rectangle((0, 0, _cut.size[0] - 1, _cut.size[1] - 1), radius=max(8, _cut.size[0] // 6), fill=255)
                            _cut.putalpha(_m0)
                        if len(_PET_ANIM_CACHE) > 64:
                            _PET_ANIM_CACHE.clear()
                        _PET_ANIM_CACHE[_ck] = _pet_anim_strip(_cut, _sz, _bg, _anim_n, False)
                    buf = io.BytesIO()
                    _PET_ANIM_CACHE[_ck].save(buf, 'PNG', optimize=True)
                    buf.seek(0)
                    return send_file(buf, mimetype='image/png', max_age=0)
                except Exception:                                # noqa: BLE001  动图做不出来就退回单张图
                    app.logger.exception('pet anim strip')
            im = _Ia.open(_af).convert('RGBA').resize((_sz, _sz), _Ia.LANCZOS)
            mk = _Ia.new('L', (_sz, _sz), 0)
            _Da.Draw(mk).rounded_rectangle((0, 0, _sz - 1, _sz - 1), radius=max(8, _sz // 6), fill=255)
            im.putalpha(mk)
            buf = io.BytesIO()
            im.save(buf, 'PNG')
            buf.seek(0)
            return send_file(buf, mimetype='image/png', max_age=0)
        img = LQP2.pet_png(p.species, LQP2.stage_of(p.level or 1, p.hatched, p.evolved),
                           LQP2.expression({k: getattr(p, k) for k, _n in LQP2.STATS} | {'state': p.state}, rest), _pet_equip(p), p.state,
                           LQP2.level_skin(p.level or 1), p.evo_dir, size=_sz)
        if _anim_n:
            try:
                _cut, _ok = _pet_cutout(img)
                img = _pet_anim_strip(_cut, _sz, _bg, _anim_n, not p.hatched, shadow=False)
                buf = io.BytesIO()
                img.save(buf, 'PNG', optimize=True)
                buf.seek(0)
                return send_file(buf, mimetype='image/png', max_age=0)
            except Exception:                                    # noqa: BLE001
                app.logger.exception('pet anim strip')
        buf = io.BytesIO()
        img.save(buf, 'PNG')
        buf.seek(0)
        return send_file(buf, mimetype='image/png', max_age=0)


    def _pet_grow_card(kid, p, srcs):
        """电脑锁屏右下角宠物卡片（2026-10-24 现场「右下角需要显示宠物的形状，然后告知还需要做什么，怎么样才能养大」）。"""
        if p is None:
            return {}
        stage = LQP2.stage_of(p.level or 1, p.hatched, p.evolved)
        lv = int(p.level or 1)
        todo = [t['label'] for t in _pet_tasks_today(kid, srcs) if not t['done'] and t['key'] != 'praise']
        if not p.hatched:
            tip = '打一次卡（答题、运动、英语、看课都行）蛋就孵化出来'
        elif (p.state or 'normal') in ('hungry', 'sick'):
            tip = '它%s了：先打卡拿粮食喂它，恢复了才会继续长大' % LQP2.STATE_LABEL.get(p.state, '')
        elif p.species in LQP2.ART_SPECIES and LQP2.art_next(lv, p.evolved):           # v3.96 有 8 级形态：说下一个形态
            _nx = LQP2.art_next(lv, p.evolved)
            tip = '再升 %d 级变成「%s」形态（第 %d / 8 个样子）：每次打卡都得经验，喂食、洗澡、玩耍让它健康' % (_nx[1] - lv, LQP2.ART_TIER_NAMES[_nx[0] - 1], _nx[0])
        else:
            nxt = next(((s, lvl) for s, lvl in (('teen', LQP2.STAGE_START['teen']), ('adult', LQP2.STAGE_START['adult']), ('evolved', LQP2.EVO_LEVEL)) if lvl > lv), None)
            if nxt:
                tip = '再升 %d 级变成%s：每次打卡都得经验，喂食、洗澡、玩耍让它健康' % (nxt[1] - lv, LQP2.STAGE_LABEL[nxt[0]]) + ('（进化要进化石，单元测 90 分以上送）' if nxt[0] == 'evolved' else '')
            else:
                tip = '已经长到最大啦，继续打卡解锁更多装扮和徽章'
        return {'pet_name': p.name or LQP2.species(p.species)['name'], 'stage_label': LQP2.STAGE_LABEL[stage], 'hatched': bool(p.hatched),
                'exp': int(p.exp or 0), 'exp_need': LQP2.exp_need(lv), 'todo': todo, 'grow_tip': tip}


    def _pet_device_view(dev):
        """电脑同步 / 心跳带回去的宠物信息：每个孩子的状态一句话、能不能用时长券、电脑是不是停用、壁纸版本。"""
        from urllib.parse import quote as _qp
        out = {}
        if not _license_ok('lockquiz.view'):
            return out
        cfg = _pet_cfg(dev.owner_id)
        for m in (_lq_cfg(dev).get('members') or []):
            name = m.get('name')
            kid = _lq_kid(dev.owner_id, name, create=False) if name else None
            if kid is None:
                continue
            try:
                _pet_settle_kid(kid, cfg)
            except Exception:                                    # noqa: BLE001
                db.session.rollback()
            st = db.session.get(PetStreak, kid.id)
            p = _pet_main(kid.id)
            srcs = _pet_day_sources(kid.id, _pet_today().isoformat())
            vcs = PcTimeVoucher.query.filter(PcTimeVoucher.kid_id == kid.id, PcTimeVoucher.status.in_(('unused', 'paused', 'in_use'))).count()
            out[name] = {'ver': int(st.ver or 0) if st else 0, 'line': _pet_line(kid, p, srcs, cfg, False), 'has_pet': p is not None,
                         'level': p.level if p else 0, 'state': p.state if p else '', 'expr': LQP2.expression(
                             {k: getattr(p, k) for k, _n in LQP2.STATS} | {'state': p.state}) if p else '',
                         'streak': int(st.current or 0) if st else 0, 'banned': bool(st and int(st.ban_left or 0) > 0),
                         'ban_left': int(st.ban_left or 0) if st else 0, 'vouchers': vcs, 'enabled': _pet_enabled(dev.owner_id, kid.id, cfg),
                         'url': '%s%s?m=%s&pc=1' % (_lq_public_base(), url_for('lqf_kid', token=dev.web_token), _qp(name)) if dev.web_token else ''}
            out[name].update(_pet_grow_card(kid, p, srcs))             # 2.68 锁屏右下角：还需要做什么、怎么养大
        out['_cfg'] = {'wallpaper': bool(cfg.get('wallpaper', True)), 'sound': bool(cfg.get('sound', True)), 'ver': int(cfg.get('_ver') or 0),
                       'pet_ball': bool(cfg.get('pet_ball', True)),
                       'supply': (cfg.get('supply') or LQP2.SUPPLY_DEFAULT).get('quiz')}
        return out


    # —— 宠物墙（客厅电视 / 闲置 iPad，绑定码登录，只看不操作）——
    @app.route('/family-quiz/wall')
    def lqf_wall_page():
        return render_template('lqfam/wall.html')


    @app.route('/family-quiz/pet/wall', methods=['GET', 'POST'])
    def lqf_wall():
        """GET ?k=口令 → 两只主宠、状态、今日打卡、连续天数、好表现滚动、合作目标（无排名、无积分对比）；POST {code} 用绑定码换口令。"""
        if request.method == 'POST':
            code = re.sub(r'\D', '', str((request.get_json(silent=True) or {}).get('code') or ''))[:8]
            w = WallDevice.query.filter_by(bind_code=code).first() if len(code) >= 6 else None
            if w is None:
                return _pet_api_err('绑定码不对：家长在「家庭打卡 → 宠物 → 宠物墙」里生成')
            import secrets as _sw
            w.token = _sw.token_urlsafe(24)
            w.bind_code = None                                    # 绑定码用一次就作废
            db.session.commit()
            return jsonify(ok=True, k=w.token)
        w = WallDevice.query.filter_by(token=request.args.get('k') or '-').first() if request.args.get('k') else None
        if w is None or not _license_ok('lockquiz.view'):
            return _pet_api_err('这台屏幕还没绑定（或已被家长解绑）', 403)
        w.last_seen = get_local_now()
        db.session.commit()
        kids = []
        for kid in _pet_kids(w.owner_id):
            p = _pet_main(kid.id)
            if p is None:
                continue
            st = _pet_streak(kid)
            srcs = _pet_day_sources(kid.id, _pet_today().isoformat())
            tasks = _pet_tasks_today(kid, srcs)
            rest = _pet_rest_now(w.owner_id, kid.name)
            _pvw = _pet_view(p, rest, size=260)
            _fvw = {}
            if p.hatched and _pet_cfg(w.owner_id).get('ai_look', True):          # ★ 2026-11-10 宠物墙也用 AI 公仔图，并且会自己转
                try:
                    _fvw = _fig_view(_pvw['look3d'], w.owner_id, _pet_cfg(w.owner_id), kick=False) or {}
                except Exception:                                # noqa: BLE001
                    _fvw = {}
            kids.append({'name': kid.name, 'pet': _pvw, 'fig': _fvw.get('img') or '', 'figv': _turn_imgs(_fvw), 'streak': int(st.current or 0),
                         'tasks_done': sum(1 for t in tasks if t['done']), 'tasks_total': len(tasks), 'line': _pet_line(kid, p, srcs, _pet_cfg(w.owner_id), False)})
        db.session.commit()
        praise = PraiseLog.query.filter(PraiseLog.owner_id == w.owner_id, PraiseLog.status == 'approved').order_by(PraiseLog.id.desc()).limit(12).all()
        names = {k.id: k.name for k in _pet_kids(w.owner_id)}
        mon = _pet_today() - timedelta(days=_pet_today().weekday())
        g = PetCoopGoal.query.filter_by(owner_id=w.owner_id, week=mon.isoformat()).first()
        st_v = sum(int((db.session.get(PetStreak, k.id) or PetStreak(ver=0)).ver or 0) for k in _pet_kids(w.owner_id))
        return jsonify(ok=True, kids=kids, ver=st_v, dark=get_local_now().strftime('%H:%M') >= '22:00' or get_local_now().strftime('%H:%M') < '06:30',
                       praise=['%s：%s%s' % (names.get(x.kid_id, ''), x.name, ('（%s）' % x.note) if x.note else '') for x in praise],
                       coop={'title': g.title, 'target': g.target, 'progress': g.progress, 'done': g.done} if g else None)


    # ═══════════════ 好表现 ═══════════════
    def _praise_give(kid, pid, note='', by_kid=False, by_id=None):
        """家长一键点评 / 孩子申请（默认自动发放，24 小时内家长可撤销；同一项被撤销 2 次后改为要家长确认）。每项每天 1 次，经验每天合计 ≤60。"""
        d = PraiseDef.query.filter_by(id=pid, owner_id=kid.owner_id).first()
        if d is None or not d.on:
            raise PetErr('没有这个好表现项')
        today = _pet_today().isoformat()
        if PraiseLog.query.filter(PraiseLog.kid_id == kid.id, PraiseLog.praise_id == d.id, PraiseLog.day == today,
                                  PraiseLog.status.in_(('approved', 'requested'))).first() is not None:
            raise PetErr('「%s」今天已经记过了（每项每天 1 次）' % d.name)
        lg = PraiseLog(owner_id=kid.owner_id, kid_id=kid.id, praise_id=d.id, name=d.name, note=(note or '')[:100], by_kid=by_kid, by_id=by_id, day=today,
                       status='requested' if (by_kid and d.need_confirm) else 'approved')
        db.session.add(lg)
        db.session.flush()
        if lg.status == 'requested':
            db.session.commit()
            _pet_remind(kid.owner_id, '⭐ %s 说「%s」，等你确认' % (kid.name, d.name), '在「家庭打卡 → 宠物 → 好表现」里确认或不同意。')
            db.session.commit()
            return {'status': 'requested', 'msg': '已经告诉爸爸妈妈啦，等他们确认'}
        try:
            items = json.loads(d.items_json or '{}') or {}
        except ValueError:
            items = {}
        db.session.commit()
        r = pet_award(kid.owner_id, kid.name, 'praise', 'praise:%d' % lg.id, meta={'items': items, 'exp': d.exp, 'name': d.name}, kid=kid)
        ev = PetEvent.query.filter_by(source_id='praise:%d' % lg.id).first()
        lg = db.session.get(PraiseLog, lg.id)
        lg.event_id = ev.id if ev else None
        if by_kid:
            _pet_remind(kid.owner_id, '⭐ %s：%s（孩子自己申请，已自动发放）' % (kid.name, d.name), '24 小时内可在「家庭打卡 → 宠物 → 好表现」撤销。')
        db.session.commit()
        return {'status': 'approved', 'thanks': LQP2.PRAISE_THANKS.get(d.code, '谢谢你！'), 'award': r}


    def _praise_revoke(lg, by_id):
        """撤销点评：积分和物资自动收回（背包里不够就收到 0）；同一项被撤销 2 次 → 改为要家长确认。"""
        if lg.status not in ('approved', 'requested'):
            return False
        kid = db.session.get(LqKid, lg.kid_id)
        if lg.status == 'approved' and lg.event_id:
            ev = db.session.get(PetEvent, lg.event_id)
            if ev is not None and ev.status == 'granted':
                ev.status = 'revoked'
                try:
                    for k, n in (json.loads(ev.items_json or '{}') or {}).items():
                        _pet_inv_add(kid, k, -int(n))
                except ValueError:
                    pass
                p = _pet_main(kid.id)
                if p is not None and ev.exp:
                    if p.exp >= ev.exp:
                        p.exp -= ev.exp
                    else:
                        p.exp = 0
            d = db.session.get(PraiseDef, lg.praise_id)
            if d is not None and lg.by_kid:
                d.revoked_n = int(d.revoked_n or 0) + 1
                if d.revoked_n >= 2:
                    d.need_confirm = True
        lg.status = 'revoked' if lg.status == 'approved' else 'rejected'
        lg.by_id = by_id
        _pet_bump(lg.kid_id)
        return True


    # ═══════════════ 日汇总（报表 / 日报 / 周报共用）═══════════════
    _PET_OUT_KIND = {'pet_decor': '宠物装扮', 'stationery': '学习用品', 'book': '学习用品', 'snack': '零食', 'privilege': '家庭特权',
                     'wish': '心愿', 'pc_time': '时长券', 'pet': '宠物', 'toy': '玩具', 'gift': '礼物'}


    def _pet_daily_stat(kid, ds):
        """生成 / 刷新某个孩子某一天的日汇总（幂等）。打卡、兑换、喂食后顺手刷新当天的；00:05 结算时补齐前一天。"""
        row = PetDailyStat.query.filter_by(kid_id=kid.id, day=ds).first()
        if row is None:
            row = PetDailyStat(owner_id=kid.owner_id, kid_id=kid.id, day=ds)
            db.session.add(row)
        d0 = datetime.strptime(ds, '%Y-%m-%d')
        d1 = d0 + timedelta(days=1)
        srcs = _pet_day_sources(kid.id, ds)
        row.checkin_json = json.dumps(srcs, ensure_ascii=False)
        row.valid_day = _pet_is_valid_day(kid.id, ds, _pet_cfg(kid.owner_id))
        row.leave_day = PetCalendar.query.filter(PetCalendar.owner_id == kid.owner_id, PetCalendar.day == ds, PetCalendar.kid_id.in_((0, kid.id))).first() is not None
        logs = LqPointLog.query.filter(LqPointLog.kid_id == kid.id, LqPointLog.created_at >= d0, LqPointLog.created_at < d1).all()
        row.points_in = sum(int(l.delta or 0) for l in logs if (l.delta or 0) > 0 and l.kind not in ('shop_refund', 'refund', 'saving_out'))
        outs = {}
        for o in ShopOrder.query.filter(ShopOrder.kid_id == kid.id, ShopOrder.created_at >= d0, ShopOrder.created_at < d1,
                                        ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).all():
            k = _PET_OUT_KIND.get(o.category, '其他')
            outs[k] = outs.get(k, 0) + int(o.points or 0)
        row.points_out_json = json.dumps(outs, ensure_ascii=False)
        row.orders_n = ShopOrder.query.filter(ShopOrder.kid_id == kid.id, ShopOrder.created_at >= d0, ShopOrder.created_at < d1).count()
        row.balance = int(kid.points or 0) if ds == _pet_today().isoformat() else (logs[-1].balance if logs else row.balance or 0)
        row.savings = _saving_bal(kid.id)
        secs = 0
        for l in PcTimeLog.query.join(PcTimeVoucher, PcTimeVoucher.id == PcTimeLog.voucher_id).filter(
                PcTimeVoucher.kid_id == kid.id, PcTimeLog.at >= d0, PcTimeLog.at < d1, PcTimeLog.event.in_(('heartbeat', 'finish'))).all():
            try:
                secs += int((l.detail or '0').split(':')[0])
            except ValueError:
                pass
        row.pc_minutes = secs // 60
        p = _pet_main(kid.id)
        row.pet_level, row.pet_exp, row.pet_state = (p.level, p.exp, p.state) if p else (0, 0, '')
        st = db.session.get(PetStreak, kid.id)
        row.pc_banned = bool(st and int(st.ban_left or 0) > 0)
        acts = PetActionLog.query.filter(PetActionLog.kid_id == kid.id, PetActionLog.day == ds).all()
        row.feed_n = sum(1 for a in acts if a.action == 'feed')
        row.play_n = sum(1 for a in acts if a.action in ('play', 'toy'))
        used = {}
        for a in acts:
            if a.action in ('feed', 'play', 'read', 'bath'):
                used[a.item] = used.get(a.item, 0) + 1
        row.items_used_json = json.dumps(used, ensure_ascii=False)
        got = {}
        for e in PetEvent.query.filter_by(kid_id=kid.id, day=ds, status='granted').all():
            try:
                for k, n in (json.loads(e.items_json or '{}') or {}).items():
                    got[k] = got.get(k, 0) + int(n)
            except ValueError:
                pass
        row.items_in_json = json.dumps(got, ensure_ascii=False)
        row.updated_at = get_local_now()
        return row


    # ═══════════════ 家长端：宠物 / 商城 / 报表（CRM 标准化）═══════════════
    def _lqf_guard(action='view'):
        if not (current_user.role == 'admin' or current_user.has_perm('lqfam.' + action)):
            abort(403)


    def _lqf_can(action):
        return current_user.role == 'admin' or current_user.has_perm('lqfam.' + action)


    def _lqf_owner():
        """家长端看的是自己家（owner = 当前账号）；有「查看全部家庭」的可以 ?owner= 切换。"""
        oid = request.args.get('owner', type=int) or request.form.get('owner', type=int)
        if oid and oid != current_user.id and _lq_all():
            return oid
        return current_user.id


    def _lqf_kid(oid, kid_id):
        k = db.session.get(LqKid, int(kid_id or 0))
        if k is None or k.owner_id != oid:
            abort(404)
        return k


    @app.route('/family-quiz/admin/pet', methods=['GET', 'POST'])
    @login_required
    def lqf_pet():
        """家长端 · 宠物：看板（两个孩子的宠物、streak、近 30 天打卡日历、来源占比、等级曲线）/ 好表现 / 请假与补签 / 宠物墙 / 设置。"""
        _lqf_guard('view')
        oid = _lqf_owner()
        _shop_seed(oid)
        if request.method == 'POST':
            _lqf_guard('pet')
            d = request.get_json(silent=True) or request.form.to_dict()
            act = d.get('act') or ''
            try:
                msg = _lqf_pet_post(oid, act, d)
            except PetErr as e:
                db.session.rollback()
                return jsonify(ok=False, error=str(e))
            return jsonify(ok=True, msg=msg)
        if request.args.get('fig_status'):                       # ★ 2026-11-10 画图进度（AI 页每 4 秒刷一次）
            st_ = _fig_admin_status()
            imgs = {}
            for k in _pet_kids(oid):
                p_ = _pet_main(k.id)
                if p_ is not None and p_.hatched:
                    f_ = _fig_view(_pet_view(p_)['look3d'], oid, _pet_cfg(oid), kick=False)
                    imgs[k.id] = {'img': f_.get('img') or '', 'closed': f_.get('closed') or '', 'blink': f_.get('blink') or '',
                                  'turn': f_.get('turn') or '', 'back': f_.get('back') or '', 'hold': f_.get('hold')}
            return jsonify(ok=True, st=st_, imgs=imgs)
        cfg = _pet_cfg(oid)
        kids = _pet_kids(oid)
        cards = []
        today = _pet_today()
        for kid in kids:
            try:
                _pet_settle_kid(kid, cfg)
            except Exception:                                    # noqa: BLE001
                db.session.rollback()
            p = _pet_main(kid.id)
            st = _pet_streak(kid)
            cal = []
            stats = {r.day: r for r in PetDailyStat.query.filter(PetDailyStat.kid_id == kid.id,
                                                                 PetDailyStat.day >= (today - timedelta(days=29)).isoformat()).all()}
            mix = {}
            for i in range(29, -1, -1):
                dd = today - timedelta(days=i)
                ds = dd.isoformat()
                srcs = _pet_day_sources(kid.id, ds)
                for k, n in srcs.items():
                    mix[k] = mix.get(k, 0) + n
                open_, why = _pet_day_kind(kid, dd)
                cal.append({'day': ds, 'd': dd.day, 'w': '一二三四五六日'[dd.weekday()], 'done': _pet_is_valid_day(kid.id, ds, cfg),
                            'n': sum(srcs.values()), 'off': not open_, 'why': why})
            curve = [[r.day[5:], r.pet_level] for r in sorted(stats.values(), key=lambda x: x.day) if r.pet_level]
            cards.append({'kid': kid, 'pet': _pet_view(p, size=150) if p else None, 'st': st, 'cal': cal, 'mix': mix, 'curve': curve,
                          'kid_mode': _pet_kid_mode(oid, kid, cfg), 'enabled': _pet_enabled(oid, kid.id, cfg),
                          'inv': _pet_inv(kid.id), 'pets_n': Pet.query.filter_by(kid_id=kid.id).count()})
            # ★ 2026-11-10「已经画好了，但是看板、首页没有同步更新，其次穿着也是需要一起更新」：看板用 AI 公仔图（就是现在这一身）
            if p is not None and p.hatched and cfg.get('ai_look', True):
                try:
                    _fv = _fig_view(cards[-1]['pet']['look3d'], oid, cfg, kick=False) or {}
                    cards[-1]['fig'] = _fv.get('img') or ''
                    # ★ 2026-11-10「首页的宠物为什么不会动了」：换成 AI 公仔图后只放了一张静态图。现在把眨眼 / 侧身 / 背面图一起给，看板上会呼吸、眨眼、蹦跳，点一下转一圈
                    cards[-1]['figv'] = _turn_imgs(_fv)
                except Exception:                                # noqa: BLE001
                    cards[-1]['fig'] = ''
        db.session.commit()
        praise_defs = PraiseDef.query.filter_by(owner_id=oid).order_by(PraiseDef.sort, PraiseDef.id).all()
        praise_logs = PraiseLog.query.filter_by(owner_id=oid).order_by(PraiseLog.id.desc()).limit(100).all()
        leaves = PetCalendar.query.filter(PetCalendar.owner_id == oid, PetCalendar.day >= (today - timedelta(days=60)).isoformat()).order_by(PetCalendar.day.desc()).all()
        walls = WallDevice.query.filter_by(owner_id=oid).order_by(WallDevice.id.desc()).all()
        web_dev = LqDevice.query.filter(LqDevice.owner_id == oid, LqDevice.is_active == True, LqDevice.web_token.isnot(None)).order_by(LqDevice.kind.desc()).first()   # noqa: E712
        weeklies = PetWeekly.query.filter_by(owner_id=oid).order_by(PetWeekly.week.desc(), PetWeekly.kid_id).limit(40).all()
        fest_act, fest_up = LQP2.festival_now(_pet_today(), cfg.get('festivals') or {}, {}, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or [])
        fest_year = LQP2.fest_year_list(_pet_today().year, cfg.get('festivals') or {}, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or []) + \
            [x for x in LQP2.fest_year_list(_pet_today().year + 1, cfg.get('festivals') or {}, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or [])
             if x['date'] <= (_pet_today() + timedelta(days=60)).isoformat()]
        fest_year = [x for x in fest_year if x['date'] >= (_pet_today() - timedelta(days=LQP2.FEST_WINDOW)).isoformat()]
        badge_n = {k.id: PetBadge.query.filter_by(kid_id=k.id).count() for k in kids}
        ai_rows, ai_spent = _pet_ai_admin(oid, kids, cfg) if (request.args.get('tab') == 'ai') else ([], 0.0)
        fig_st = _fig_admin_status() if (request.args.get('tab') == 'ai') else {}
        _rules_view = {'rules': _pet_rules(cfg), 'perm': cfg.get('perm') or {}, 'features': PET_FEATURES, 'pc_apps': PET_PC_APPS,
                       'sleep': {k.id: '%02d:%02d|%02d:%02d' % (_pet_sleep_times(cfg, k)[0] // 60, _pet_sleep_times(cfg, k)[0] % 60,
                                                             _pet_sleep_times(cfg, k)[1] // 60, _pet_sleep_times(cfg, k)[1] % 60) for k in kids},
                       'now': {k.id: _pet_rule_state(k, cfg) for k in kids}}
        return render_template('lqfam/pet.html', rules_view=_rules_view, cfg=cfg, cards=cards, kids=kids, ai_rows=ai_rows, ai_spent=ai_spent, LQAI=LQAI, fig_st=fig_st, praise_defs=praise_defs, praise_logs=praise_logs,
                               weeklies=weeklies, fest_act=fest_act, fest_up=fest_up, badge_n=badge_n, fest_year=fest_year,
                               fest_art={x['code'] + '.' + str(x['year']): dict(_pet_fest_art_state().get(_pet_fest_art_key(x['code'], x['year'], x['seed'])) or {},
                                                                              url=_pet_fest_art_url(x['code'], x['year'], x['seed'])) for x in fest_year},
                               vac_default=LQP2.vacation_default(_pet_today().year), json_loads=json.loads,
                               leaves=leaves, walls=walls, tab=request.args.get('tab') or 'board', can_edit=_lqf_can('pet'), L=LQP2,
                               kid_names={k.id: k.name for k in kids}, web_dev=web_dev, now=get_local_now(), timedelta=timedelta,
                               kid_url=(_lq_public_base() + url_for('lqf_kid', token=web_dev.web_token)) if web_dev and web_dev.web_token else '',
                               wall_url=_lq_public_base() + url_for('lqf_wall_page'))


    def _lqf_pet_post(oid, act, d):
        who = current_user.username
        if act == 'praise':
            kid = _lqf_kid(oid, d.get('kid'))
            r = _praise_give(kid, int(d.get('praise_id') or 0), note=str(d.get('note') or ''), by_id=current_user.id)
            audit('create', 'lqfam', target='praise:%d' % kid.id, detail='好表现：%s %s' % (kid.name, r.get('thanks', '')))
            return '已点评，%s' % r.get('thanks', '')
        if act == 'care':                                         # 需改进提醒：只让宠物说一句关心的话，不扣任何数值
            kid = _lqf_kid(oid, d.get('kid'))
            db.session.add(PraiseLog(owner_id=oid, kid_id=kid.id, name='需改进：%s' % str(d.get('note') or '')[:30], note=str(d.get('note') or '')[:100],
                                     status='care', by_id=current_user.id, day=_pet_today().isoformat()))
            _pet_bump(kid.id)
            db.session.commit()
            return '已提醒（只让宠物说一句关心的话，不扣任何数值）'
        if act in ('praise_revoke', 'praise_approve'):
            lg = PraiseLog.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
            if lg is None:
                raise PetErr('没有这条点评')
            if act == 'praise_approve':
                if lg.status != 'requested':
                    raise PetErr('这条不用确认')
                kid = db.session.get(LqKid, lg.kid_id)
                dd = db.session.get(PraiseDef, lg.praise_id)
                lg.status = 'approved'
                db.session.commit()
                pet_award(oid, kid.name, 'praise', 'praise:%d' % lg.id, meta={'items': json.loads(dd.items_json or '{}') if dd else {}, 'exp': dd.exp if dd else 0, 'name': lg.name}, kid=kid)
                ev = PetEvent.query.filter_by(source_id='praise:%d' % lg.id).first()
                lg = db.session.get(PraiseLog, lg.id)
                lg.event_id = ev.id if ev else None
                db.session.commit()
                return '已确认并发放'
            if lg.created_at and get_local_now() - lg.created_at > timedelta(hours=24) and lg.status == 'approved':
                raise PetErr('超过 24 小时了，不能撤销')
            _praise_revoke(lg, current_user.id)
            db.session.commit()
            audit('update', 'lqfam', target='praise:%d' % lg.id, detail='撤销好表现「%s」' % lg.name)
            return '已撤销，物资和经验已收回'
        if act == 'praise_def':
            pid = int(d.get('id') or 0)
            pd = PraiseDef.query.filter_by(id=pid, owner_id=oid).first() if pid else None
            if d.get('delete'):
                if pd is not None:
                    db.session.delete(pd)
                    db.session.commit()
                return '已删除点评项「%s」' % (pd.name if pd else '')
            if pd is None:
                pd = PraiseDef(owner_id=oid, code='c%d' % int(time.time()), sort=99)
                db.session.add(pd)
            pd.name = str(d.get('name') or pd.name or '好表现')[:40]
            pd.icon = str(d.get('icon') or pd.icon or '⭐')[:8]
            item = str(d.get('item') or 'food')
            pd.items_json = json.dumps({item: max(0, min(5, int(d.get('qty') or 1)))} if item in LQP2.ITEMS else {})
            pd.exp = max(0, min(60, int(d.get('exp') or 5)))
            pd.on = str(d.get('on', '1')) not in ('0', 'false', 'False')
            pd.need_confirm = str(d.get('need_confirm', '0')) in ('1', 'true', 'True')
            db.session.commit()
            return '已保存点评项「%s」' % pd.name
        if act == 'leave':
            kid_id = int(d.get('kid') or 0)
            if kid_id:
                _lqf_kid(oid, kid_id)
            days = [x for x in re.split(r'[,\s，]+', str(d.get('days') or '')) if re.fullmatch(r'\d{4}-\d{2}-\d{2}', x)]
            if not days and d.get('day'):
                days = [str(d['day'])[:10]]
            if not days:
                raise PetErr('选请假的日期')
            today = _pet_today()
            n = 0
            for ds in days[:31]:
                if ds < (today - timedelta(days=3)).isoformat():
                    raise PetErr('请假最多补设前 3 天')
                if PetCalendar.query.filter_by(owner_id=oid, kid_id=kid_id, day=ds).first() is None:
                    db.session.add(PetCalendar(owner_id=oid, kid_id=kid_id, day=ds, kind=str(d.get('kind') or 'leave')[:10],
                                               note=str(d.get('note') or '')[:100], created_by_id=current_user.id))
                    n += 1
            # 补设的过去几天：把那几天当时判的「没打卡」撤回（重算：从最早那天重新结算）
            past = sorted(x for x in days if x < today.isoformat())
            for kid in ([_lqf_kid(oid, kid_id)] if kid_id else _pet_kids(oid)):
                _pet_bump(kid.id)
                if past:
                    st = _pet_streak(kid)
                    for ds in past:
                        if st.missed and int(st.missed) > 0 and not _pet_is_valid_day(kid.id, ds, _pet_cfg(oid)):
                            st.missed = int(st.missed) - 1
                    b = _pet_cfg(oid).get('ban') or {}
                    tot = LQP2.ban_days_for_missed(int(st.missed or 0), int(b.get('first', 3)), int(b.get('step', 2)), int(b.get('days', 2)))
                    if int(st.ban_given or 0) > tot:
                        st.ban_left = max(0, int(st.ban_left or 0) - (int(st.ban_given) - tot))
                        st.ban_given = tot
                    p = _pet_main(kid.id)
                    if p is not None and p.state != 'normal':
                        p.state = LQP2.state_for_missed(int(st.missed or 0))
            db.session.commit()
            audit('create', 'lqfam', target='leave', detail='请假 %s（%s）' % ('、'.join(days[:10]), kid_id or '全家'))
            return '已请假 %d 天：这些天宠物不掉状态、连续打卡不断' % n
        if act == 'leave_del':
            row = PetCalendar.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
            if row is not None:
                db.session.delete(row)
                db.session.commit()
            return '已取消这天的请假'
        if act == 'makeup_add':
            kid = _lqf_kid(oid, d.get('kid'))
            st = _pet_streak(kid)
            n = max(1, min(10, int(d.get('n') or 1)))
            st.makeup_cards = int(st.makeup_cards or 0) + n
            _pet_bump(kid.id)
            db.session.commit()
            audit('update', 'lqfam', target='makeup:%d' % kid.id, detail='给 %s 加发补签卡 %d 张' % (kid.name, n))
            return '已给 %s 加发 %d 张补签卡' % (kid.name, n)
        if act == 'ban_lift':
            kid = _lqf_kid(oid, d.get('kid'))
            st = _pet_streak(kid)
            st.ban_left = 0
            _pet_bump(kid.id)
            db.session.commit()
            audit('update', 'lqfam', target='ban:%d' % kid.id, detail='提前解除 %s 的电脑停用' % kid.name)
            return '已提前解除 %s 的电脑停用' % kid.name
        if act == 'enable':
            kid = _lqf_kid(oid, d.get('kid'))
            on = str(d.get('on', '1')) in ('1', 'true', 'True')
            _pet_cfg_save(oid, {'enabled': {str(kid.id): on}}, who)
            return '%s的宠物已%s' % (kid.name, '启用' if on else '停用（所有状态冻结）')
        if act == 'kid_mode':
            kid = _lqf_kid(oid, d.get('kid'))
            m = d.get('mode') if d.get('mode') in ('auto', 'kid', 'std') else 'auto'
            _pet_cfg_save(oid, {'kid_mode': {str(kid.id): m}}, who)
            return '已切换界面模式'
        if act == 'settings':
            patch = {}
            if 'valid_rule' in d:
                v = str(d['valid_rule'])
                patch['valid_rule'] = v if v == 'quiz' or re.fullmatch(r'any:\d', v) else 'quiz'
            for k in ('satiety', 'mood', 'wisdom', 'clean'):
                if ('decay_' + k) in d:
                    patch.setdefault('decay', {})[k] = max(0, min(100, int(d['decay_' + k] or 0)))
            for k in ('allow_downgrade', 'violation_sad', 'sound', 'wallpaper', 'coop'):
                if k in d:
                    patch[k] = str(d[k]) in ('1', 'true', 'True', 'on')
            if 'makeup_monthly' in d:
                patch['makeup_monthly'] = max(0, min(5, int(d['makeup_monthly'] or 0)))
            if 'ban_on' in d or 'ban_first' in d:
                patch['ban'] = {'on': str(d.get('ban_on', '1')) in ('1', 'true', 'on'), 'first': max(2, min(10, int(d.get('ban_first') or 3))),
                                'step': max(1, min(10, int(d.get('ban_step') or 2))), 'days': max(1, min(10, int(d.get('ban_days') or 2)))}
            if 'supply_json' in d:
                try:
                    sup = json.loads(d['supply_json'])
                    assert isinstance(sup, dict)
                    patch['supply'] = sup
                except (ValueError, AssertionError):
                    raise PetErr('打卡产出格式不对')
            if 'cheers' in d:
                lines = [x.strip()[:60] for x in str(d['cheers']).splitlines() if x.strip()]
                patch['cheers'] = lines[:200] or None
            # —— 二期：节日开关、孩子生日、寒暑假、AI 台词 ——
            if 'festivals' in d and isinstance(d['festivals'], dict):
                patch['festivals'] = {k: bool(v) for k, v in d['festivals'].items() if k in LQP2.FEST}
            if 'birthdays' in d and isinstance(d['birthdays'], dict):
                bd = {}
                for k, v in d['birthdays'].items():
                    v = str(v or '').strip()[-5:]
                    if re.fullmatch(r'\d{2}-\d{2}', v):
                        bd[str(int(k))] = v
                patch['birthdays'] = bd
            if 'vacations' in d:
                rg = []
                for ln in str(d['vacations']).splitlines():
                    m9 = re.findall(r'\d{4}-\d{2}-\d{2}', ln)
                    if len(m9) == 2 and m9[0] <= m9[1] and [m9[0], m9[1]] not in rg:      # 同一段选了两次只留一次
                        rg.append([m9[0], m9[1]])
                patch['vacations'] = rg or None
            if 'ai_line' in d:
                patch['ai_line'] = str(d['ai_line']) in ('1', 'true', 'True', 'on')
            if str(d.get('ai_month_cap') or '').replace('.', '', 1).isdigit():
                patch['ai_month_cap'] = max(0.0, min(500.0, float(d['ai_month_cap'])))
            if 'exam_end' in d:                                           # 期末考试结束日（一行一个日期）
                patch['exam_end'] = sorted(set(re.findall(r'\d{4}-\d{2}-\d{2}', str(d['exam_end']))))[:20] or None
            if str(d.get('ai_chat_daily') or '').isdigit():
                patch['ai_chat_daily'] = max(0, min(200, int(d['ai_chat_daily'])))
            for _k3 in ('auto_difficulty', 'auto_price', 'pet_ball', 'ai_tts', 'mp_push', 'fest_ai', 'ai_chat', 'ai_look', 'moments'):   # 三期开关 + v3.91 AI 宠物
                if _k3 in d:
                    patch[_k3] = str(d[_k3]) in ('1', 'true', 'True', 'on')
            if not patch:
                raise PetErr('没有要保存的设置')
            _pet_cfg_save(oid, patch, who)
            return '已保存，马上生效（电脑端、网页端、宠物墙同步刷新；已发放的奖励不追溯）'
        if act == 'fest_art_now':                                 # 节日 AI 背景：现在就生成（后台跑，一两分钟）
            code, year, seed = str(d.get('code') or ''), int(d.get('year') or 0), int(d.get('seed') or 0)
            if code not in LQP2.FEST or not year:
                raise PetErr('没有这个节日')

            def _job():
                with app.app_context():
                    try:
                        _pet_fest_art_gen(code, year, seed)
                    except Exception:                            # noqa: BLE001
                        app.logger.exception('[家庭打卡] 节日 AI 背景生成出错')
            threading.Thread(target=_job, daemon=True).start()
            return '已开始生成（一两分钟后刷新页面看预览）；没配通义 Key 或超预算会自动用模板配色兜底'
        if act == 'fest_reroll':                                  # 节日主题「换一套」：还没开始发放的才能换（已得到的永远不变）
            code, year = str(d.get('code') or ''), int(d.get('year') or 0)
            if code not in LQP2.FEST or not year:
                raise PetErr('没有这个节日')
            cfg9 = _pet_cfg(oid)
            dates = [x['date'] for x in LQP2.fest_year_list(year, {code: True}, cfg9.get('fest_seeds') or {}, cfg9.get('exam_end') or []) if x['code'] == code]
            if not dates:
                raise PetErr('这一年没有这个节日的日期')
            if min((datetime.strptime(x, '%Y-%m-%d').date() - _pet_today()).days for x in dates) <= LQP2.FEST_WINDOW:
                raise PetErr('这个节日已经开始发放了，不能再换（孩子已经拿到的装扮要保持不变）')
            key = '%s:%d' % (code, year)
            seeds = dict(cfg9.get('fest_seeds') or {})
            seeds[key] = int(seeds.get(key) or 0) + 1
            _pet_cfg_save(oid, {'fest_seeds': seeds}, who)
            nd = LQP2.fest_decos(code, year, seeds[key])
            return '已换一套：%s' % '、'.join(x['name'] for x in nd)
        if act == 'price_cal_now':                                # 三期：现在就校准商城价格
            n, avg = _shop_price_calibrate(oid, force=True)
            if not avg:
                raise PetErr('孩子近 4 周还没有积分记录，没法按日均定价')
            audit('update', 'lqfam', target='shop_price', detail='手动触发价格校准：日均 %d，调整 %d 件' % (avg, n))
            return '按孩子近 4 周平均每天 %d 积分校准完成：调整了 %d 件预置商品（手动改过价的不动）' % (avg, n)
        if act == 'weekly_now':                                   # 二期：现在就生成本周成长报告（预览；周日晚上会自动生成）
            monday = _pet_today() - timedelta(days=_pet_today().weekday())
            n = 0
            for kid in _pet_kids(oid):
                p = _pet_main(kid.id)
                if p is None:
                    continue
                w = _pet_weekly_build(kid, monday)
                row = PetWeekly.query.filter_by(kid_id=kid.id, week=monday.isoformat()).first() or PetWeekly(owner_id=oid, kid_id=kid.id, week=monday.isoformat())
                row.data_json, row.diary = json.dumps(w, ensure_ascii=False), LQP2.weekly_diary(kid.name, p.name or '小宠物', w)
                db.session.add(row)
                _pet_bump(kid.id)
                n += 1
            db.session.commit()
            return '已生成本周成长报告 %d 份（孩子端「宠物日记」同步显示）' % n
        if act == 'wall_new':
            import secrets as _sw
            code = ''.join(_sw.choice('0123456789') for _ in range(6))
            w = WallDevice(owner_id=oid, bind_code=code, name=str(d.get('name') or '客厅电视')[:40])
            db.session.add(w)
            db.session.commit()
            return '绑定码：%s（在电视 / iPad 上打开宠物墙网址输入，用一次就作废）' % code
        if act == 'wall_del':
            w = WallDevice.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
            if w is not None:
                db.session.delete(w)
                db.session.commit()
            return '已解绑'
        if act == 'rules_save':                                    # ★ 2026-11-10 权限与奖罚
            perm = {}
            for k in _pet_kids(oid):
                pk = (d.get('perm') or {}).get(str(k.id)) or {}
                perm[str(k.id)] = {f: bool(pk.get(f, True)) for f, _n in PET_FEATURES}
            r = d.get('rules') or {}
            allowed = dict(PET_FEATURES + PET_PC_APPS)
            rules = {'penalty_on': bool(r.get('penalty_on')), 'penalty_close': [c for c in (r.get('penalty_close') or []) if c in allowed and c != 'pet'],
                     'penalty_until': 'day' if r.get('penalty_until') == 'day' else 'done', 'pc_custom': re.sub(r'[^\w.,，\s-]', '', str(r.get('pc_custom') or ''))[:300],
                     'reward_on': bool(r.get('reward_on')), 'reward_days': max(2, min(30, int(r.get('reward_days') or 3))),
                     'reward_items': {k: max(0, min(10, int(v or 0))) for k, v in (r.get('reward_items') or {}).items() if k in LQP2.ITEMS and k != 'makeup'}}
            sleep = {}
            for k in _pet_kids(oid):
                sk = (d.get('sleep') or {}).get(str(k.id)) or {}
                sleep[str(k.id)] = {x: v for x, v in (('bed', str(sk.get('bed') or '')), ('wake', str(sk.get('wake') or ''))) if re.fullmatch(r'\d{2}:\d{2}', v)}
            _pet_cfg_save(oid, {'perm': perm, 'rules': rules, 'sleep': sleep})
            _PEN_CACHE.pop('pen:%d' % oid, None)
            return '已保存：权限马上生效；奖罚从今天开始按新规则算（电脑上 2 秒内跟着变）'
        if act == 'fig_cancel':                                    # ★ 2026-11-10 取消：排队的全清掉，正在画的这一张画完就停
            with _FIG_LOCK:
                n = len(_FIG['q'])
                _FIG['q'].clear()
                _FIG['stop'] = bool(_FIG.get('cur'))
            return '已取消排队的 %d 件%s' % (n, '；正在画的这一张画完就停（已经发出去的这一张没法撤回）' if _FIG['stop'] else '')
        if act in ('fig_ok', 'fig_ref', 'fig_ref_clear'):
            k = next((x for x in _pet_kids(oid) if x.id == int(d.get('kid') or 0)), None)
            if k is None:
                raise PetErr('没有这个孩子')
            p = _pet_main(k.id)
            if act == 'fig_ok':                                    # 预览满意：接着画表情
                if p is None:
                    raise PetErr('还没有宠物')
                lk = _pet_view(p)['look3d']
                setting_json_update('lqpet_fig_hold', lambda d_: (d_.pop(LQFIG.look_key(lk), None), None)[1])
                db.session.commit()
                _fig_want(lk, oid, ('closed', 'blink') + (('sad',) if LQFIG.variant_for(lk) == 'sad' else ()) + LQFIG.TURN_VARS, 0, who=k.name)
                return '好的，接着画说话、眨眼的表情和侧面、背面（转圈用，每张约 0.3 元），画好孩子端自动换上'
            if act == 'fig_ref_clear':
                set_setting('lqpet_ref:%d' % k.id, '')
                return '已清掉参考 / 要求，%s 的宠物回到通用形象' % k.name
            text = re.sub(r'\s+', ' ', str(d.get('text') or '')).strip()[:300]
            img = None
            f = request.files.get('img') if has_request_context() else None
            if f is not None and f.filename:
                try:
                    from PIL import Image as _Ir
                    im = _Ir.open(f.stream)
                    im.thumbnail((1024, 1024))
                    buf = io.BytesIO()
                    im.convert('RGBA').save(buf, 'PNG')
                    img = buf.getvalue()
                except Exception:                                  # noqa: BLE001
                    raise PetErr('参考图打不开，换一张 jpg / png')
            old = _fig_ref(k.id)
            if img is None and old.get('img') and d.get('keep_img') == '1':
                try:
                    with open(os.path.join(PET_FIG_DIR, 'ref_%s.png' % old['h']), 'rb') as f2:
                        img = f2.read()
                except OSError:
                    img = None
            if not text and img is None:
                raise PetErr('写一句要求，或者传一张参考图')
            h = hashlib.sha1(text.encode('utf-8') + (img or b'')).hexdigest()[:12]
            if img is not None:
                os.makedirs(PET_FIG_DIR, exist_ok=True)
                with open(os.path.join(PET_FIG_DIR, 'ref_%s.png' % h), 'wb') as f3:
                    f3.write(img)
            setting_json_update('lqpet_refs', lambda d_: d_.__setitem__(h, {'text': text, 'img': img is not None}))
            set_setting('lqpet_ref:%d' % k.id, json.dumps({'h': h, 'text': text, 'img': img is not None, 'at': get_local_now().strftime('%m-%d %H:%M')}, ensure_ascii=False))
            if p is None or not p.hatched:
                return '已记下，宠物孵出来后按这个画'
            lk = _pet_view(p)['look3d']
            for v in ('', 'raw', 'closed', 'blink', 'sad', 'turn', 'back'):          # 同样的要求再提交一次 = 重画
                for fp in ([_fig_file(_fig_bk(lk), v)] if v in ('', 'raw') else []) + [_fig_file(LQFIG.look_key(lk), v)]:
                    try:
                        os.remove(fp)
                    except OSError:
                        pass
            setting_json_update('lqpet_fig_hold', lambda d_: d_.__setitem__(LQFIG.look_key(lk), True))
            setting_json_update('lqpet_fig', lambda d_: d_.clear())
            db.session.commit()
            _fig_want(lk, oid, ('closed', 'blink') + LQFIG.TURN_VARS, 0, who=k.name)
            return '已按要求开始画 %s 的宠物：先画一张主图给你看（约半分钟，下面「正在画」能看到进度），满意了再点「满意，接着画表情」' % k.name
        if act in ('fig_now', 'fig_redo'):                         # v3.110 AI 公仔形象：现在就画 / 不满意重画
            cfg = _pet_cfg(oid)
            if _lq_asr_cfg(False) is None:
                raise PetErr('还没有通义（阿里百炼）的 Key：到「家庭答题 → 设置」的看图 AI 选通义并填 Key，或在 AI 智能体里配一档通义')
            if not cfg.get('ai_look', True):
                raise PetErr('「宠物设置」里 AI 形象是关着的，先打开')
            setting_json_update('lqpet_fig', lambda d_: d_.clear())          # 清掉失败记录（不用等 6 小时）
            n = 0
            for k in _pet_kids(oid):
                if act == 'fig_redo' and int(d.get('kid') or 0) != k.id:
                    continue
                p = _pet_main(k.id)
                if p is None or not p.hatched:
                    continue
                lk = _pet_view(p)['look3d']
                if act == 'fig_redo':                              # 连物种基础形象一起重画（这一身、表情跟着重新改）；★ 先画一张主图给家长看
                    setting_json_update('lqpet_fig_hold', lambda d_: d_.__setitem__(LQFIG.look_key(lk), True))
                    for _f in LQP2.forms3d(p.species, bool(p.evolved)):     # ★ 以后的样子也一起清掉（原来换毛色的形态是另画的一只，不像）
                        _fl = _fig_with_ref(_f['look'], p)
                        for fp in [_fig_file(LQFIG.look_key(_fl), v) for v in ('', 'raw', 'closed', 'blink', 'sad', 'turn', 'back')] + \
                                  ([_fig_file(_fig_bk(_fl), v) for v in ('', 'raw')] if _fl.get('skin') else []):
                            try:
                                os.remove(fp)
                            except OSError:
                                pass
                    for fp in [_fig_file(_fig_bk(lk), v) for v in ('', 'raw')] + \
                              [_fig_file(LQFIG.look_key(lk), v) for v in ('', 'raw', 'closed', 'blink', 'sad', 'turn', 'back')]:
                        try:
                            os.remove(fp)
                        except OSError:
                            pass
                _fig_want(lk, oid, ('closed', 'blink') + (('sad',) if LQFIG.variant_for(lk) == 'sad' else ()) + LQFIG.TURN_VARS, 0, who=k.name)
                n += 1
            if act == 'fig_now' and d.get('all'):
                for sp in LQP2.SPECIES:
                    if not _fig_base_url(sp['code']):
                        _fig_want(LQP2.look3d(sp['code'], 1, True, False, '', {}, 'happy'), oid, (), 6, base_only=True)
            return ('已开始重画：先画一张主图给你看（约半分钟），满意了再点「满意，接着画表情」' if act == 'fig_redo' else
                    '已排队：%d 个孩子的宠物%s，画好孩子端自动换上（每张约半分钟，按本月额度画）' % (n, '，并补画全部物种的基础形象' if d.get('all') else ''))
        raise PetErr('不认识的操作')


    @app.route('/family-quiz/admin/shop', methods=['GET', 'POST'])
    @login_required
    def lqf_shop():
        """家长端 · 商城：待兑换（批量勾选已兑换 / 撤销）/ 待购买（心愿）/ 商品（新增、批量改价上下架、补货、导入导出）/ 待上架 / 时长券 / 心愿 / 储蓄罐 / 设置。"""
        _lqf_guard('view')
        oid = _lqf_owner()
        _shop_seed(oid)
        if request.method == 'POST':
            _lqf_guard('shop')
            if 'item_img' in request.files:                       # 商品换图（实物照片，自动裁成正方形）
                it = ShopItem.query.filter_by(id=request.form.get('item_id', type=int) or 0, owner_id=oid).first()
                if it is not None:
                    name = _lqf_save_img(request.files['item_img'].read(), 'x.jpg')
                    if name:
                        it.image = name
                        db.session.commit()
                return jsonify(ok=True, msg='已换图')
            if request.files:
                try:
                    msg = _lqf_shop_upload(oid)
                except PetErr as e:
                    db.session.rollback()
                    return jsonify(ok=False, error=str(e))
                return jsonify(ok=True, msg=msg)
            d = request.get_json(silent=True) or request.form.to_dict()
            try:
                msg = _lqf_shop_post(oid, d.get('act') or '', d)
            except PetErr as e:
                db.session.rollback()
                return jsonify(ok=False, error=str(e))
            return jsonify(ok=True, msg=msg)
        if request.args.get('export') == 'items':
            return _lqf_export('商城商品', ['分类', '名称', '积分', '库存', '原库存', '健康标签', '每周限兑', '几天内不重复', '限量', '上架'],
                               [[LQP2.CATEGORY_LABEL.get(i.category, i.category), i.name, i.price, '' if i.stock is None else i.stock,
                                 '' if i.stock_initial is None else i.stock_initial, i.health or '', i.weekly_limit or '', i.repeat_days or '',
                                 '是' if i.limited else '', '是' if i.on_sale else '否'] for i in ShopItem.query.filter_by(owner_id=oid).order_by(ShopItem.sort, ShopItem.id).all()])
        if request.args.get('tpl') == '1':
            return _lqf_export('商品导入模板', ['名称', '分类', '积分', '库存', '图片文件名'],
                               [['水彩笔（24 色）', '学习用品', 120, 5, 'shuicaibi.jpg'], ['酸奶', '零食', 30, 3, ''], ['周末去公园', '家庭特权', 400, 2, '']])
        kids = _pet_kids(oid)
        tab = request.args.get('tab') or 'pending'
        ctx = dict(kids=kids, kid_names={k.id: k.name for k in kids}, tab=tab, can_edit=_lqf_can('shop'), L=LQP2, now=get_local_now(), cfg=_pet_cfg(oid))
        ctx['pending'] = ShopOrder.query.filter_by(owner_id=oid, status='pending').order_by(ShopOrder.id).all()
        ctx['to_buy'] = ShopOrder.query.filter(ShopOrder.owner_id == oid, ShopOrder.status.in_(('to_buy', 'bought'))).order_by(ShopOrder.id).all()
        ctx['items'] = ShopItem.query.filter_by(owner_id=oid).order_by(ShopItem.on_sale.desc(), ShopItem.sort, ShopItem.id).all()
        ctx['drafts'] = ShopItemDraft.query.filter_by(owner_id=oid).order_by(ShopItemDraft.ai_confidence, ShopItemDraft.id).all()
        ctx['vouchers'] = PcTimeVoucher.query.filter_by(owner_id=oid).order_by(PcTimeVoucher.status.in_(('in_use',)).desc(), PcTimeVoucher.id.desc()).limit(200).all()
        ctx['vc_logs'] = PcTimeLog.query.filter_by(owner_id=oid).order_by(PcTimeLog.id.desc()).limit(60).all()
        ctx['wishes'] = WishItem.query.filter(WishItem.owner_id == oid, WishItem.status != 'removed').order_by(WishItem.status, WishItem.id.desc()).all()
        ctx['savings'] = {k.id: _saving_bal(k.id) for k in kids}
        ctx['recent'] = ShopOrder.query.filter(ShopOrder.owner_id == oid, ShopOrder.created_at >= get_local_now() - timedelta(days=1),
                                               ShopOrder.type == 'virtual').order_by(ShopOrder.id.desc()).all()
        ctx['lib_cats'] = [(k, LQP2.CATEGORY_LABEL[k]) for k in ('stationery', 'snack', 'toy', 'privilege', 'book')]
        ctx['restock'] = [i for i in ctx['items'] if i.stock is not None and i.on_sale and i.stock <= 1]
        return render_template('lqfam/shop.html', **ctx)


    def _lqf_shop_post(oid, act, d):
        ids = [int(x) for x in (d.get('ids') or []) if str(x).isdigit()] if isinstance(d.get('ids'), list) else \
            [int(x) for x in str(d.get('ids') or '').split(',') if x.strip().isdigit()]
        if act in ('deliver', 'reject', 'bought', 'cancel_wish'):
            n = 0
            for o in ShopOrder.query.filter(ShopOrder.owner_id == oid, ShopOrder.id.in_(ids or [0])).all():
                if act == 'deliver':
                    n += _shop_deliver(o, current_user.id)
                elif act == 'bought':
                    if o.status == 'to_buy':
                        o.status, o.bought_at, o.handled_by_id = 'bought', get_local_now(), current_user.id
                        _pet_bump(o.kid_id)
                        n += 1
                else:
                    n += _shop_refund(o, current_user.id)
            db.session.commit()
            audit('update', 'lqfam', target='shop_order', detail='%s %d 单' % ({'deliver': '已兑换', 'reject': '撤销', 'bought': '已购买', 'cancel_wish': '撤销心愿订单'}[act], n))
            return {'deliver': '已勾选「已兑换」%d 单（7 天内同一孩子不能再兑同款）', 'reject': '已撤销 %d 单（积分和库存已退回）',
                    'bought': '已标记「已购买」%d 单（孩子点「已收到」完成，7 天没点自动完成）', 'cancel_wish': '已撤销 %d 单心愿订单（积分全额退回）'}[act] % n
        if act == 'revoke_virtual':
            o = ShopOrder.query.filter_by(id=int(d.get('id') or 0), owner_id=oid, type='virtual').first()
            if o is None:
                raise PetErr('没有这个兑换')
            if o.created_at and get_local_now() - o.created_at > timedelta(hours=24):
                raise PetErr('超过 24 小时，不能撤销虚拟商品了')
            _shop_refund(o, current_user.id)
            db.session.commit()
            return '已撤销：积分退回，商品已收回（已经用掉的时长不退）'
        if act == 'item_save':
            iid = int(d.get('id') or 0)
            it = ShopItem.query.filter_by(id=iid, owner_id=oid).first() if iid else None
            if it is None:
                it = ShopItem(owner_id=oid, preset=False, sort=999)
                db.session.add(it)
            name = str(d.get('name') or '').strip()[:60]
            if not name:
                raise PetErr('商品名称不能空')
            if ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.name == name, ShopItem.id != (it.id or 0)).first() is not None:
                raise PetErr('已经有同名商品「%s」了' % name)
            cat = d.get('category') if d.get('category') in LQP2.CATEGORY_LABEL else 'stationery'
            if cat == 'pc_time' and not (str(d.get('minutes') or '').isdigit() and 0 < int(d['minutes']) <= 600) and not it.minutes:
                raise PetErr('电脑时长券要写分钟数（1~600）')
            it.name, it.category = name, cat
            _old_price = it.price
            it.price = max(0, min(99999, int(d.get('price') or 0)))
            if it.id and it.preset and _old_price != it.price:        # 三期：家长手动改过价格 → 以后每月自动校准跳过它
                _pm = set(int(x) for x in (_pet_cfg(oid).get('price_manual') or []))
                if it.id not in _pm:
                    _pet_cfg_save(oid, {'price_manual': sorted(_pm | {it.id})}, who=current_user.username)
            st_ = str(d.get('stock') if d.get('stock') is not None else '').strip()
            it.stock = None if st_ == '' and cat in ('pc_time',) else (int(st_) if st_.lstrip('-').isdigit() else (it.stock if it.id else LQP2.DEFAULT_STOCK.get(cat)))
            it.stock_initial = it.stock if (not it.stock_initial or (it.stock or 0) > (it.stock_initial or 0)) else it.stock_initial
            it.weekly_limit = int(d['weekly_limit']) if str(d.get('weekly_limit') or '').isdigit() else None
            it.repeat_days = int(d['repeat_days']) if str(d.get('repeat_days') or '').isdigit() else None
            it.health = d.get('health') if d.get('health') in LQP2.HEALTH_TAGS else ''
            it.limited = str(d.get('limited', '')) in ('1', 'true', 'on')
            it.auto_restock = str(d.get('auto_restock', '')) in ('1', 'true', 'on')
            it.level_req = int(d['level_req']) if str(d.get('level_req') or '').isdigit() else 0
            it.minutes = int(d['minutes']) if cat == 'pc_time' and str(d.get('minutes') or '').isdigit() else it.minutes
            it.icon = (str(d.get('icon') or '').strip() or it.icon or '🎁')[:8]
            it.on_sale = str(d.get('on_sale', '1')) in ('1', 'true', 'on')
            db.session.commit()
            audit('update', 'lqfam', target='shop_item:%d' % it.id, detail='商品「%s」%d 分' % (it.name, it.price))
            return '已保存商品「%s」' % it.name
        if act == 'items_batch':                                  # 批量改价 / 上下架 / 补货 / 删除
            what = d.get('what')
            rows = ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.id.in_(ids or [0])).all()
            for it in rows:
                if what == 'on':
                    it.on_sale = True
                elif what == 'off':
                    it.on_sale = False
                elif what == 'restock':
                    if it.stock_initial is not None and not it.limited:
                        it.stock = it.stock_initial
                elif what == 'price':
                    pct = float(d.get('pct') or 0)
                    it.price = max(0, int(round(it.price * (1 + pct / 100.0))))
                elif what == 'delete':
                    db.session.delete(it)
            db.session.commit()
            return {'on': '已上架 %d 个', 'off': '已下架 %d 个', 'restock': '已补货 %d 个（恢复到原库存）', 'price': '已调价 %d 个',
                    'delete': '已删除 %d 个'}.get(what, '已处理 %d 个') % len(rows)
        if act == 'restock_all':
            n = 0
            for it in ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.on_sale == True, ShopItem.limited == False,   # noqa: E712
                                            ShopItem.stock_initial.isnot(None)).all():
                if it.stock is not None and it.stock <= 1:
                    it.stock = it.stock_initial
                    n += 1
            db.session.commit()
            return '一键补货 %d 个商品' % n
        if act == 'drafts_from_library':
            lib = {x['id']: x for x in LQP2.library()}
            n = 0
            for i in ids:
                x = lib.get(i)
                if x is None:
                    continue
                if ShopItem.query.filter_by(owner_id=oid, name=x['name']).first() or ShopItemDraft.query.filter_by(owner_id=oid, name=x['name']).first():
                    continue
                db.session.add(ShopItemDraft(owner_id=oid, source='library', name=x['name'], category=x['category'], icon=x['icon'], price=x['price'],
                                             stock=LQP2.DEFAULT_STOCK.get(x['category']), health=x.get('health', ''), ai_confidence=1.0))
                n += 1
            db.session.commit()
            return '已加入待上架 %d 个（同名的自动跳过）' % n
        if act == 'draft_save':
            dr = ShopItemDraft.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
            if dr is None:
                raise PetErr('没有这条')
            dr.name = (str(d.get('name') or dr.name)).strip()[:60]
            if d.get('category') in LQP2.CATEGORY_LABEL:
                dr.category = d['category']
            if str(d.get('price') or '').isdigit():
                dr.price = int(d['price'])
            if str(d.get('stock') or '').isdigit():
                dr.stock = int(d['stock'])
            dr.ai_confidence = 1.0
            db.session.commit()
            return '已改'
        if act in ('drafts_publish', 'drafts_delete'):
            rows = ShopItemDraft.query.filter(ShopItemDraft.owner_id == oid, ShopItemDraft.id.in_(ids)).all() if ids else \
                ShopItemDraft.query.filter_by(owner_id=oid).all()
            n = 0
            for dr in rows:
                if act == 'drafts_publish':
                    if ShopItem.query.filter_by(owner_id=oid, name=dr.name).first() is not None:
                        db.session.delete(dr)
                        continue
                    db.session.add(ShopItem(owner_id=oid, category=dr.category or 'stationery', name=dr.name, icon=dr.icon or '🎁', image=dr.image or '',
                                            price=dr.price or 0, stock=dr.stock, stock_initial=dr.stock, weekly_limit=dr.weekly_limit, health=dr.health or '',
                                            on_sale=True, sort=500))
                db.session.delete(dr)
                n += 1
            db.session.commit()
            return ('一键上架 %d 个' if act == 'drafts_publish' else '已删除 %d 条草稿') % n
        if act in ('vc_end', 'vc_extend'):
            vc = PcTimeVoucher.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
            if vc is None:
                raise PetErr('没有这张券')
            _vc_parent(vc, 'end' if act == 'vc_end' else 'extend', int(d.get('minutes') or 10), current_user.id)
            audit('update', 'lqfam', target='voucher:%d' % vc.id, detail='时长券%s' % ('远程提前结束' if act == 'vc_end' else '延长 %s 分钟' % d.get('minutes')))
            return '已提前结束（电脑几秒内锁屏）' if act == 'vc_end' else '已延长 %s 分钟（不扣积分）' % (d.get('minutes') or 10)
        if act == 'wish_add':                                     # ★ 2026-10-24「心愿储蓄罐增加商品」：家长替孩子加心愿（可从商城商品选、可直接定价）
            kid = next((k for k in _pet_kids(oid) if str(k.id) == str(d.get('kid_id') or '')), None)
            if kid is None:
                raise PetErr('选一个孩子')
            sid = int(d['shop_item_id']) if str(d.get('shop_item_id') or '').isdigit() else None
            w = _wish_add(kid, str(d.get('name') or ''), shop_item_id=sid, icon=str(d.get('icon') or '').strip()[:8])
            if str(d.get('price') or '').isdigit() and int(d['price']) > 0:
                w.price, w.price_by = min(99999, int(d['price'])), 'parent'
            w.need_confirm = False                                # 家长自己加的，不用再确认
            _pet_bump(kid.id)
            db.session.commit()
            audit('create', 'lqfam', target='wish:%d' % w.id, detail='家长给 %s 加心愿「%s」%d 积分' % (kid.name, w.name, w.price))
            return '已给 %s 加上心愿「%s」（%d 积分）' % (kid.name, w.name, w.price)
        if act in ('wish_confirm', 'wish_price', 'wish_remove', 'wish_to_shop'):
            w = WishItem.query.filter_by(id=int(d.get('id') or 0), owner_id=oid).first()
            if w is None:
                raise PetErr('没有这个心愿')
            if act == 'wish_confirm':
                w.need_confirm = False
            elif act == 'wish_price':
                w.price, w.price_by = max(1, int(d.get('price') or w.price)), 'parent'
                w.locked_points = min(int(w.locked_points or 0), w.price)
            elif act == 'wish_remove':
                w.status, w.locked_points = 'removed', 0
            else:                                                 # 心愿达成后「也放进商城」，下次直接兑换
                if ShopItem.query.filter_by(owner_id=oid, name=w.name).first() is None:
                    db.session.add(ShopItem(owner_id=oid, category='gift', name=w.name, icon=w.icon or '🎁', image=w.image or '', price=w.price, stock=1, stock_initial=1, on_sale=True, sort=600))
            _pet_bump(w.kid_id)
            db.session.commit()
            return '已处理心愿「%s」' % w.name
        if act == 'settings':
            patch = {}
            vr = {}
            for k in ('gap_min', 'daily_uses', 'daily_minutes', 'weekly_buy', 'valid_days'):
                if str(d.get('v_' + k) or '').isdigit():
                    vr[k] = int(d['v_' + k])
            for k in ('start', 'end'):
                if re.fullmatch(r'\d{2}:\d{2}', str(d.get('v_' + k) or '')):
                    vr[k] = d['v_' + k]
            if vr:
                patch['voucher'] = vr
            sn = {}
            for k in ('daily_max', 'weekly_sweet_max'):
                if str(d.get('s_' + k) or '').isdigit():
                    sn[k] = int(d['s_' + k])
            if re.fullmatch(r'\d{2}:\d{2}', str(d.get('s_sweet_after') or '')):
                sn['sweet_after'] = d['s_sweet_after']
            if d.get('s_healthy_discount'):
                try:
                    sn['healthy_discount'] = max(0.5, min(1.0, float(d['s_healthy_discount'])))
                except ValueError:
                    pass
            if sn:
                patch['snack'] = sn
            for k, lo, hi in (('repeat_days', 0, 90), ('interest_cap', 0, 1000), ('saving_lock_days', 0, 60), ('wish_max', 1, 10), ('wish_confirm_over', 100, 100000)):
                if str(d.get(k) or '').isdigit():
                    patch[k] = max(lo, min(hi, int(d[k])))
            if d.get('interest_rate'):
                try:
                    patch['interest_rate'] = max(0.0, min(0.2, float(d['interest_rate'])))
                except ValueError:
                    pass
            if not patch:
                raise PetErr('没有要保存的设置')
            _pet_cfg_save(oid, patch)
            return '已保存，马上生效'
        raise PetErr('不认识的操作')


    def _lqf_shop_upload(oid):
        """批量上传图片（AI 识图自动填名称 / 分类 / 积分，识别不出用文件名）；Excel 导入（+ 图片压缩包，按文件名匹配，缺图用素材库同名图补）。"""
        os.makedirs(LQF_MEDIA, exist_ok=True)
        files = request.files.getlist('files') or request.files.getlist('file')
        imgs, excel, zipf = [], None, None
        for f in files:
            ext = os.path.splitext(f.filename or '')[1].lower()
            if ext in ('.xlsx', '.xlsm'):
                excel = f
            elif ext == '.zip':
                zipf = f
            elif ext in ('.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp', '.heic'):
                imgs.append(f)
        pics = {}
        if zipf is not None:
            import zipfile
            with zipfile.ZipFile(zipf.stream) as z:
                for nm in z.namelist()[:500]:
                    if os.path.splitext(nm)[1].lower() in ('.jpg', '.jpeg', '.png', '.webp'):
                        pics[os.path.basename(nm).lower()] = z.read(nm)
        lib = LQP2.library()
        n = 0
        if excel is not None:
            import openpyxl
            wb = openpyxl.load_workbook(excel, read_only=True, data_only=True)
            ws = wb.active
            head = None
            rev = {v: k for k, v in LQP2.CATEGORY_LABEL.items()}
            for row in ws.iter_rows(values_only=True):
                vals = [str(x).strip() if x is not None else '' for x in row]
                if head is None:
                    if '名称' in vals:
                        head = {h: i for i, h in enumerate(vals)}
                    continue
                name = vals[head['名称']] if head.get('名称') is not None and head['名称'] < len(vals) else ''
                if not name:
                    continue
                cat = rev.get(vals[head['分类']] if '分类' in head and head['分类'] < len(vals) else '', 'stationery')
                g, _c = LQP2.guess_from_name(name, lib)
                try:
                    price = int(float(vals[head['积分']])) if '积分' in head and vals[head['积分']] else (g['price'] if g else 50)
                except ValueError:
                    price = g['price'] if g else 50
                try:
                    stock = int(float(vals[head['库存']])) if '库存' in head and vals[head['库存']] else LQP2.DEFAULT_STOCK.get(cat)
                except ValueError:
                    stock = LQP2.DEFAULT_STOCK.get(cat)
                img = ''
                fn = (vals[head['图片文件名']] if '图片文件名' in head and head['图片文件名'] < len(vals) else '').lower()
                if fn and fn in pics:
                    img = _lqf_save_img(pics[fn], fn)
                db.session.add(ShopItemDraft(owner_id=oid, source='excel', name=name[:60], category=cat, image=img, icon=(g['icon'] if g else '🎁'),
                                             price=price, stock=stock, health=(g.get('health', '') if g and cat == 'snack' else ''), ai_confidence=1.0))
                n += 1
        for f in imgs[:30]:
            data = f.read()
            if len(data) > 12 * 1024 * 1024:
                continue
            base = os.path.splitext(os.path.basename(f.filename or ''))[0]
            img = _lqf_save_img(data, f.filename or 'x.jpg')
            name, cat, price, conf, icon = _lqf_ai_recognize(data, base, lib)
            db.session.add(ShopItemDraft(owner_id=oid, source='upload', name=name[:60], category=cat, image=img, icon=icon, price=price,
                                         stock=LQP2.DEFAULT_STOCK.get(cat), ai_confidence=conf))
            n += 1
        db.session.commit()
        # 把握大的直接上架（家长什么都不用填），只有识别不准的留在「待核对」
        auto = ShopItemDraft.query.filter(ShopItemDraft.owner_id == oid, ShopItemDraft.source == 'upload', ShopItemDraft.ai_confidence >= 0.85).all()
        for dr in auto:
            if ShopItem.query.filter_by(owner_id=oid, name=dr.name).first() is None:
                db.session.add(ShopItem(owner_id=oid, category=dr.category, name=dr.name, icon=dr.icon, image=dr.image, price=dr.price, stock=dr.stock,
                                        stock_initial=dr.stock, on_sale=True, sort=500))
            db.session.delete(dr)
        db.session.commit()
        if not n:
            raise PetErr('没有认出可以导入的文件（图片 / Excel / 图片压缩包）')
        return '收到 %d 个：把握大的 %d 个已直接上架，其余在「待上架」里核对后一键上架' % (n, len(auto))


    def _lqf_save_img(data, fn):
        """图片统一裁成正方形并压缩（512×512 JPG）。"""
        import hashlib as _h
        from PIL import Image
        try:
            im = Image.open(io.BytesIO(data))
            im = im.convert('RGB')
            w, h = im.size
            s = min(w, h)
            im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s)).resize((512, 512))
            buf = io.BytesIO()
            im.save(buf, 'JPEG', quality=85)
            data = buf.getvalue()
        except Exception:                                        # noqa: BLE001
            return ''
        name = _h.sha1(data).hexdigest()[:20] + '.jpg'
        os.makedirs(LQF_MEDIA, exist_ok=True)
        with open(os.path.join(LQF_MEDIA, name), 'wb') as f:
            f.write(data)
        return name


    def _lqf_ai_recognize(data, base, lib):
        """AI 识图（通义视觉，复用已有 Key）→ (名称, 分类, 积分, 把握, 图标)。没配 / 失败：用文件名在素材库里找。"""
        name, conf = base or '新商品', 0.3
        try:
            import base64
            ok, txt = _ai_call_vision(base64.b64encode(data).decode(), '这是一张孩子奖励用的商品照片。只回 JSON：{"name":"商品中文名（简短）","category":"stationery|snack|toy|privilege|book","confidence":0~1}')
            if ok:
                m = re.search(r'\{.*\}', txt or '', re.S)
                js = json.loads(m.group(0)) if m else {}
                if js.get('name'):
                    name, conf = str(js['name'])[:40], float(js.get('confidence') or 0.7)
        except Exception:                                        # noqa: BLE001
            _swallow()
        g, gc = LQP2.guess_from_name(name, lib)
        if g is not None and gc >= 0.5:
            return name if conf >= 0.6 else g['name'], g['category'], int(g['price']), max(conf if conf >= 0.6 else 0, gc), g['icon']
        return name, 'stationery', 80, min(conf, 0.6), '🎁'


    def _ai_call_vision(b64, prompt):
        """通义视觉识图（复用家庭答题「AI 改作业」配的看图 Key，记进 AI 用量与费用）。没配返回 (False, '')。"""
        cfg = _lq_hw_cfg()
        if cfg is None:
            return False, ''
        content = [{'type': 'text', 'text': prompt}, {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + b64}}]
        try:
            ok, text, _r, _a = _lq_ai_call([{'role': 'user', 'content': content}], 300, cfg, 40, '商城识图')
            return ok, text
        except Exception:                                        # noqa: BLE001
            return False, ''


    def _lqf_export(title, head, rows):
        import openpyxl
        from openpyxl.styles import Font, PatternFill
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = title[:30]
        ws.append(head)
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill('solid', fgColor='EEF2F7')
        for r in rows:
            ws.append(r)
        for i, h in enumerate(head, 1):
            ws.column_dimensions[openpyxl.utils.get_column_letter(i)].width = max(10, min(40, len(str(h)) * 2 + 6))
        ws.freeze_panes = 'A2'
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return send_file(buf, as_attachment=True, download_name='%s-%s.xlsx' % (title, get_local_now().strftime('%Y%m%d')),
                         mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


    @app.route('/family-quiz/shop/library')
    @login_required
    def lqf_shop_library():
        _lqf_guard('view')
        cat, q = request.args.get('category') or '', (request.args.get('q') or '').strip()
        rows = [x for x in LQP2.library() if (not cat or x['category'] == cat) and (not q or q in x['name'])]
        have = {i.name for i in ShopItem.query.filter_by(owner_id=_lqf_owner()).all()}
        return jsonify(ok=True, items=[dict(x, have=x['name'] in have, cat_label=LQP2.CATEGORY_LABEL.get(x['category'], '')) for x in rows])


    LQP2_MANUAL = """家庭打卡是「家庭答题」下面的独立模块：孩子每完成一项学习 / 运动打卡，就得到宠物物资（粮食、玩具、书本、肥皂、经验），给自己的电子宠物喂食、陪玩，宠物随打卡长大；不打卡宠物会饿、会生病、停止成长，但永远不会死。积分体系不变，两套并行：积分还能在商城里换学习用品、零食、家庭特权、电脑时长和宠物装扮。

    ## 在哪里
    2026-10-24 起放在侧栏「家庭答题」组里（数据本来就和家庭答题、电脑端互通），三个页面，权限分开（系统设置 → 权限模板 →「家庭教育」分组）；只有家庭打卡权限、没有家庭答题权限的账号，侧栏仍单独显示「家庭打卡」：
    - **打卡宠物**（lqfam.view 查看 / lqfam.pet 管理）：两个孩子的宠物看板、好表现点评、请假与补签、电脑停用提前解除、宠物墙、宠物设置
    - **打卡商城**（lqfam.shop 管理）：待兑换、待购买（心愿）、商品、待上架、电脑时长券、心愿与储蓄罐、商城设置
    - **宠物报表**（lqfam.report）：8 张宠物与兑换报表 + 指标卡

    孩子端不登录 CRM：iPad / 手机打开「宠物 → 宠物墙与孩子端」里的链接（添加到主屏幕像 App 一样用）；孩子电脑的锁屏界面（电脑端 2.61 起）有宠物、时长券按钮，答完题也会弹出这次得到的物资；电脑端 2.62 起「🐾 宠物」「🛍 商城」「📦 我的兑换」分开进，解锁后右边还有宠物悬浮球；2.63 起 Windows 锁屏背景也换成宠物、锁屏界面能看到宠物；2.64 起多块显示器各自一张壁纸。

    ## 家长要做什么
    基本不用做。第一次打开自动开好：打卡产出、商品（20 种学习用品、15 种零食、6 种家庭特权、3 种电脑时长券，都带图和库存）、好表现 7 项都按默认值。家长只在这几种时候动手：
    1. 东西给到孩子后，在「商城 → 待兑换」勾选「已兑换」（可一次勾多单）；不同意点「撤销」（积分和库存自动退回）
    2. 心愿订单买好后点「已购买」
    3. 孩子生病：「宠物 → 请假」（这几天宠物不掉状态、连续打卡不断、不计电脑停用）
    4. 想表扬作业、家务这些系统采集不到的：「宠物 → 看板」点一下好表现按钮
    每天 20:30 会在提醒中心收到一条「家庭打卡日报」：谁还没打卡、待兑换 / 待购买、待补货、异常。

    ## 规则要点
    - 打卡 → 物资：锁屏答题 ≥90 分粮食 ×3、80–89 ×2、70–79 ×1、<70 只给经验；单元测大餐 + ≥90 分进化石；运动玩具；英语跟读玩具 + 书本；看课书本；家长自定义打卡肥皂。同一来源每天只按最高分算一次，更高分补差；重复提交、离线补发不重复发
    - 每天 0 点结算：饱食 -30、心情 -25、智慧 -20、清洁 -20（只在开放日；请假、节假日不算）；连续没打卡 1 天饥饿、2–3 天生病（经验减半，当天打 2 项治好）、4 天以上停止成长（治好后再连续 2 天恢复）
    - 连续不打卡电脑停用：3–4 天停 2 天、5–6 天停 4 天……停用期间答完题不解锁，但学习功能照常，时长券不能用；家长可一键提前解除
    - 电脑时长券：10 / 20 / 30 分钟（100 / 180 / 250 积分）；两次间隔 ≥30 分钟、每天 ≤2 次、累计 ≤30 分钟、每周最多换 5 张、08:00–20:30 可用、7 天有效期过期退分；只算电脑解锁着的时间，改系统时间、断网都不能多用；家长可远程提前结束 / 延长
    - 零食：每天最多 2 件，「甜食」「零食」每周合计 5 件，19:30 以后不能换甜食；健康零食九折
    - 实物：同一孩子同一件 7 天内不能重复兑（待兑换期间也不能再下同款）；库存为 0 显示「已兑完」，孩子可以点「我还想要」
    - 好表现：每项每天 1 次，点评经验每天合计 ≤60；孩子自己申请默认自动发放，24 小时内可撤销，同一项被撤销 2 次后改为要家长确认
    - 宠物墙：客厅电视 / 闲置 iPad 打开宠物墙网址，输入绑定码，只看不操作；不显示排名、不比较积分；22:00 后自动暗屏

    ## 二期新增
    - **进化**：主宠 Lv25、背包里有进化石（单元测 90 分以上得）就能进化；进化方向按近 30 天打卡构成自动决定（答题多 → 学者型、运动多 → 活力型、英语多 → 歌唱型）
    - **成就徽章墙**：预置 30 枚（第一次满分、连续 7 / 30 / 100 天、运动 50 次、第一次进化……），达到就自动颁发
    - **错题复习喂宠**：错题本里的题隔天重做答对，宠物得「智慧果」+ 经验（每天最多 5 次）
    - **每周成长报告**：每周日 21:00 自动生成，进提醒中心；孩子端是宠物写的「宠物日记」；「宠物 → 成长报告」可随时预览
    - **节日与生日**：元旦、春节、元宵、劳动节、儿童节、端午、开学、教师节、中秋、国庆、冬至（圣诞、万圣默认关）；节前 7 天预告，节日当天及前后 3 天打卡送当年限定装扮、经验翻倍；在「宠物设置」填孩子生日，生日当天也有限定装扮
    - **假期模式**：寒暑假每天都算开放日，孩子端换成「假期冒险」主题（默认暑假 7/5–8/31、寒假春节前后各 16 天，可改）
    - **宠物屋家具**：30 款家具用积分换，摆在小窝 / 地毯 / 左右 / 墙上
    - **串门**：去兄弟姐妹家看看 TA 的宠物，每天送一颗爱心（对方宠物心情 +5），不比较、不排名
    - **AI 台词**：宠物每天按当天的打卡用 AI 说一句话（只夸具体行为，过儿童安全过滤），每月上限默认 20 元，超了或没配 AI 自动用鼓励语库

    ## 三期新增
    - **宠物图鉴**：孩子端「📖 图鉴」—— 32 个物种（没解锁的显示剪影）、装扮 / 玩具 / 家具 / 房间 / 音效包收集度、节日收藏（过了年的进「往年收藏」）、纪念相框
    - **纪念相框**：第一次孵化、连续打卡 30 / 100 天、宠物满级、进化、每年生日，自动得到一张方形相框图，孩子点「保存」下载
    - **更多物种**：新增小刺猬、小松鼠、小鹿、小猴（普通）、小海獭、小狮子（稀有）、鲲、九尾狐（神兽），共 32 个
    - **节日更丰富**：每个节日 3–5 款限定装扮 + 一套当年的节日音效（节日期间自动启用，过完节换回孩子自己选的）；节日期间每天第一次打卡送节日物资（春节红包粮、元宵汤圆、端午粽子、中秋月饼、冬至饺子、生日蛋糕……）
    - **孩子自己选声音**：孩子端「🔊 声音」—— 叫声风格（原声 / 卡通 / 萌化，Lv5 解锁）、说话音色 4 种、升级音 4 种、12 个音效主题包（森林免费，其余积分换；连续 14 天送「节日」、30 天送「魔法」），先试听、选好立即生效；音量、静音
    - **难度自动调节**：每天看近 7 个开放日按你设的有效打卡规则完成了几天，低于 50% 自动放宽为「完成任意 1 项就算有效」，回到 80% 以上恢复，都会发提醒；「宠物设置 → 自动调节」可关
    - **商城价格自动校准**：每月 1 日按孩子近 4 周平均每天积分重新给预置商品定价（文具约 1–3 天、课外书约 1 周能换到）；你手动改过价的商品、电脑时长券不动；也可点「现在校准」
    - **节日更完整**：每个节日还有节日宠物屋 / 电脑壁纸（节日期间自动换上）和一个节日任务（如春节「每天背一首新年古诗」，做够次数再送任务限定装扮）；「期末考试结束」在宠物设置里填日期；「近期节日主题预览」里可以提前「换一套」
    - **壁纸样式**：宠物屋、今日任务卡（Lv3）、宠物大图（Lv5）、成就徽章墙（Lv10），孩子在「🖼 壁纸」里自己选，电脑壁纸几秒内跟着换
    - **场景声音**：宠物饿了 / 生病会委屈地叫（每小时最多一次），病好了开心地叫并说「我好啦，谢谢你！」；每次叫法略有不同
    - **实时**：打卡、点评、兑换、换装后孩子端网页和电脑壁纸 1 秒左右就变（服务器有变化马上通知）
    - **宠物说话**：用通义语音合成（孩子选的音色：软萌 / 活泼 / 憨厚 / 沉稳），同一句只合成一次，计入「AI 台词每月上限」；没配或超额自动用浏览器语音；幼儿模式第一次会语音引导「点一下苹果，喂给 TA 吃」
    - **运动打卡**：计数结束后宠物在右下角跟着跳一次绳 / 拍一次球；难度放宽期间运动目标自动降到 7 成
    - **英语跟读录音时**宠物不出声，录完再补播
    - **节日宠物屋背景**：节前 30 天用通义万相自动画一张（和往年同节日比对，太像重画；每个节日 ≤ 20 元、全年 ≤ 200 元，超了用模板配色），「近期节日主题预览」里能看图、点「现在生成」
    - **小程序推送**：日报、心愿、兑换、连续打卡、每周成长报告等提醒同时推到家长的 CRM 小程序（「🐾 家庭打卡」通知会话）；报表多了同比（去年同期）
    - **电脑端（LockQuiz 2.62）**：锁屏名字下面「🐾 宠物」「🛍 商城」「📦 我的兑换」分开进；答完题的宠物弹层按孩子选的声音出声（休息时间不出声）；解锁后右边有宠物悬浮球，点开就是宠物 / 商城 / 我的兑换（宠物设置里可关）

    [[shot:lqf_pet]]
    [[shot:lqf_shop]]
    [[shot:lqf_report]]
    """


    # ═══════════════ 报表（家庭打卡 › 报表：8 张宠物与兑换报表 + 指标卡）═══════════════
    LQF_REPORTS = [(1, '宠物总览', 'bi-emoji-smile'), (2, '宠物成长与状态', 'bi-graph-up'), (3, '宠物解锁与装扮', 'bi-stars'),
                   (4, '商品兑换汇总', 'bi-bag-check'), (5, '兑换订单明细', 'bi-receipt'), (6, '库存与补货', 'bi-box-seam'),
                   (7, '电脑时长券', 'bi-clock-history'), (8, '积分消耗去向', 'bi-pie-chart')]
    _ORDER_ST = {'pending': '待发放', 'delivered': '已兑换', 'rejected': '已撤销', 'to_buy': '待购买', 'bought': '已购买', 'received': '已收到',
                 'cancelled': '已撤销', 'done': '已到账', 'revoked': '已撤销'}


    def _lqf_period():
        """时间口径：默认近 30 天；按日 / 周 / 月 / 自定义；同时给出上一期（环比）。"""
        today = _pet_today()
        p = request.args.get('p') or '30'
        try:
            d0 = datetime.strptime(request.args.get('d0') or '', '%Y-%m-%d').date()
            d1 = datetime.strptime(request.args.get('d1') or '', '%Y-%m-%d').date()
            p = 'custom'
        except ValueError:
            if p == '7':
                d0, d1 = today - timedelta(days=6), today
            elif p == 'month':
                d0, d1 = today.replace(day=1), today
            elif p == 'lastmonth':
                d1 = today.replace(day=1) - timedelta(days=1)
                d0 = d1.replace(day=1)
            else:
                p, d0, d1 = '30', today - timedelta(days=29), today
        span = (d1 - d0).days + 1
        return p, d0, d1, d0 - timedelta(days=span), d0 - timedelta(days=1)


    def _lqf_report_rows(oid, r, kid_id, d0, d1):
        """→ (表头, 行, 合计行 or None, 图表数据 or None)。行里第一个元素可以是 dict（带下钻链接）。"""
        kids = [k for k in _pet_kids(oid) if not kid_id or k.id == kid_id]
        kn = {k.id: k.name for k in kids}
        kids_ids = list(kn) or [0]
        t0, t1 = datetime.combine(d0, datetime.min.time()), datetime.combine(d1 + timedelta(days=1), datetime.min.time())
        ds0, ds1 = d0.isoformat(), d1.isoformat()
        if r == 1:
            head = ['孩子', '宠物', '物种', '档位', '主宠', '等级', '经验', '成长阶段', '进化方向', '当前状态', '饱食', '心情', '智慧', '清洁', '获得方式', '领养时间']
            rows = []
            for p in Pet.query.filter(Pet.kid_id.in_(kids_ids)).order_by(Pet.kid_id, Pet.is_main.desc(), Pet.id).all():
                sp = LQP2.species(p.species)
                rows.append([kn.get(p.kid_id, ''), p.name, sp['name'], LQP2.TIER_LABEL[sp['tier']], '是' if p.is_main else '', p.level, p.exp,
                             LQP2.STAGE_LABEL[LQP2.stage_of(p.level or 1, p.hatched, p.evolved)], LQP2.EVO_DIR.get(p.evo_dir or '', '—'),
                             LQP2.STATE_LABEL.get(p.state or 'normal'), p.satiety, p.mood, p.wisdom, p.clean,
                             {'choose': '首次选择', 'streak': '连续打卡', 'level': '等级', 'points': '积分兑换', 'myth': '神兽解锁'}.get(p.unlocked_by, p.unlocked_by),
                             p.created_at.strftime('%Y-%m-%d') if p.created_at else ''])
            return head, rows, None, None
        if r == 2:
            head = ['孩子', '日期', '等级', '当日经验', '状态', '有效打卡', '请假', '喂食', '陪玩', '获得物资', '使用物资', '电脑停用']
            rows, chart = [], {}
            stats = PetDailyStat.query.filter(PetDailyStat.kid_id.in_(kids_ids), PetDailyStat.day >= ds0, PetDailyStat.day <= ds1).order_by(PetDailyStat.kid_id, PetDailyStat.day).all()
            expd = {(k, d): int(n or 0) for k, d, n in db.session.query(PetEvent.kid_id, PetEvent.day, db.func.sum(PetEvent.exp)).filter(
                PetEvent.kid_id.in_(kids_ids), PetEvent.day >= ds0, PetEvent.day <= ds1, PetEvent.status == 'granted').group_by(PetEvent.kid_id, PetEvent.day).all()}
            cnt = {'hungry': 0, 'sick': 0, 'stunted': 0}

            def fmt(js):
                try:
                    return '、'.join('%s×%s' % (LQP2.ITEMS.get(k, {}).get('name', k), v) for k, v in (json.loads(js or '{}') or {}).items())
                except ValueError:
                    return ''
            for s in stats:
                if s.pet_state in cnt:
                    cnt[s.pet_state] += 1
                rows.append([kn.get(s.kid_id, ''), s.day, s.pet_level, expd.get((s.kid_id, s.day), 0), LQP2.STATE_LABEL.get(s.pet_state or 'normal', ''),
                             '✓' if s.valid_day else '', '请假' if s.leave_day else '', s.feed_n, s.play_n, fmt(s.items_in_json), fmt(s.items_used_json),
                             '停用' if s.pc_banned else ''])
                chart.setdefault(kn.get(s.kid_id, ''), []).append([s.day[5:], s.pet_level or 0])
            tot = ['合计', '%d 天' % len(rows), '', sum(x[3] for x in rows), '饥饿 %d / 生病 %d / 停止成长 %d 天' % (cnt['hungry'], cnt['sick'], cnt['stunted']),
                   sum(1 for x in rows if x[5]), sum(1 for x in rows if x[6]), sum(x[7] for x in rows), sum(x[8] for x in rows), '', '', sum(1 for x in rows if x[11])]
            return head, rows, tot, {'type': 'line', 'series': chart, 'title': '等级曲线'}
        if r == 3:
            head = ['孩子', '拥有宠物（普通 / 稀有 / 神兽）', '图鉴完成度', '装扮', '收藏玩具', '房间', '家具', '声音包 / 音色', '纪念相框', '节日限定收集', '徽章', '装扮兑换次数', '装扮花费积分', '里程碑限定', '解锁记录']
            rows = []
            for k in kids:
                ps = Pet.query.filter_by(kid_id=k.id).all()
                tiers = {'normal': 0, 'rare': 0, 'myth': 0}
                for p in ps:
                    tiers[LQP2.species(p.species)['tier']] += 1
                ws = PetWardrobe.query.filter_by(kid_id=k.id).all()
                od = ShopOrder.query.filter(ShopOrder.kid_id == k.id, ShopOrder.category == 'pet_decor', ShopOrder.status == 'done',
                                            ShopOrder.created_at >= t0, ShopOrder.created_at < t1).all()
                unl = '；'.join('%s %s（%s）' % (p.created_at.strftime('%m-%d') if p.created_at else '', LQP2.species(p.species)['name'],
                                                 {'choose': '选择', 'streak': '连续打卡', 'level': '等级', 'points': '积分', 'myth': '神兽'}.get(p.unlocked_by, p.unlocked_by)) for p in ps)
                rows.append([k.name, '%d / %d / %d' % (tiers['normal'], tiers['rare'], tiers['myth']), '%d%%' % (100 * len(ps) // len(LQP2.SPECIES)),
                             '%d / %d' % (sum(1 for w in ws if w.kind == 'deco'), len(LQP2.DECOS)), '%d / %d' % (sum(1 for w in ws if w.kind == 'toy'), len(LQP2.COLLECT_TOYS)),
                             '%d / %d' % (sum(1 for w in ws if w.kind == 'room') + 1, len(LQP2.ROOMS)),
                             '%d / %d' % (sum(1 for w in ws if w.kind == 'furn'), len(LQP2.FURNITURE)),
                             '%d / %d' % (sum(1 for w in ws if w.kind == 'sound' and not (w.code or '').startswith('sf_')) + 2, len(LQP2.SOUND_PACKS) + len(LQP2.TIMBRES)),   # 森林包、软萌音色默认就有
                             len(_pet_frames(k, ps)),
                             '、'.join(LQP2.deco_info(w.code)['name'] for w in ws if (w.code or '').startswith('fs_') and LQP2.deco_info(w.code)) or '—',
                             '%d / %d' % (PetBadge.query.filter_by(kid_id=k.id).count(), len(LQP2.BADGES)), len(od), sum(int(o.points or 0) for o in od),
                             '、'.join(LQP2.DECO[w.code]['name'] for w in ws if w.code in LQP2.DECO and LQP2.DECO[w.code].get('milestone')) or '—', unl])
            return head, rows, None, None
        if r == 4:
            head = ['月份', '分类', '商品', '孩子', '兑换次数', '消耗积分', '撤销次数']
            agg = {}
            for o in ShopOrder.query.filter(ShopOrder.kid_id.in_(kids_ids), ShopOrder.created_at >= t0, ShopOrder.created_at < t1).all():
                key = (o.created_at.strftime('%Y-%m'), LQP2.CATEGORY_LABEL.get(o.category, '心愿' if o.category == 'wish' else '宠物' if o.category == 'pet' else o.category), o.name, kn.get(o.kid_id, ''))
                a = agg.setdefault(key, [0, 0, 0])
                if o.status in ('rejected', 'cancelled', 'revoked'):
                    a[2] += 1
                else:
                    a[0] += 1
                    a[1] += int(o.points or 0)
            rows = [list(k) + v for k, v in sorted(agg.items(), key=lambda kv: (-kv[1][0], kv[0]))]
            bycat = {}
            for row in rows:
                bycat[row[1]] = bycat.get(row[1], 0) + row[5]
            tot = ['合计', '', '%d 种' % len(rows), '', sum(x[4] for x in rows), sum(x[5] for x in rows), sum(x[6] for x in rows)]
            return head, rows, tot, {'type': 'bar', 'data': sorted(bycat.items(), key=lambda x: -x[1]), 'title': '分类消耗积分占比'}
        if r == 5:
            head = ['单号', '孩子', '类型', '商品', '积分', '状态', '下单时间', '完成时间', '经手']
            st = request.args.get('st') or ''
            q = ShopOrder.query.filter(ShopOrder.kid_id.in_(kids_ids))
            if st == 'todo':
                q = q.filter(ShopOrder.status.in_(('pending', 'to_buy')))
            else:
                q = q.filter(ShopOrder.created_at >= t0, ShopOrder.created_at < t1)
                if st:
                    q = q.filter(ShopOrder.status == st)
            if request.args.get('item'):
                q = q.filter(ShopOrder.name == request.args.get('item'))
            users = {u.id: u.username for u in User.query.all()}
            rows = [[o.id, kn.get(o.kid_id, ''), {'normal': '实物', 'wish': '心愿', 'virtual': '虚拟'}.get(o.type, o.type), o.name, o.points,
                     _ORDER_ST.get(o.status, o.status), o.created_at.strftime('%Y-%m-%d %H:%M') if o.created_at else '',
                     o.handled_at.strftime('%Y-%m-%d %H:%M') if o.handled_at else '', users.get(o.handled_by_id, '')] for o in q.order_by(ShopOrder.id.desc()).limit(2000).all()]
            return head, rows, ['合计', '%d 单' % len(rows), '', '', sum(int(x[4] or 0) for x in rows), '', '', '', ''], None
        if r == 6:
            head = ['商品', '分类', '剩余库存', '原库存', '状态', '缺货次数', '「我还想要」', '限量款', '自动补货', '本期兑换']
            sold = dict(db.session.query(ShopOrder.item_id, db.func.count(ShopOrder.id)).filter(
                ShopOrder.owner_id == oid, ShopOrder.created_at >= t0, ShopOrder.created_at < t1,
                ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).group_by(ShopOrder.item_id).all())
            rows = []
            for it in ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.stock.isnot(None)).order_by(ShopItem.stock, ShopItem.id).all():
                stt = '已兑完' if it.stock <= 0 else ('待补货' if it.stock <= 1 else '正常')
                rows.append([it.name, LQP2.CATEGORY_LABEL.get(it.category, it.category), it.stock, it.stock_initial if it.stock_initial is not None else '', stt,
                             it.out_count or 0, it.want_count or 0, '是' if it.limited else '', '是' if it.auto_restock else '', sold.get(it.id, 0)])
            return head, rows, None, None
        if r == 7:
            head = ['孩子', '日期', '兑换张数', '实际使用分钟', '使用次数', '远程结束', '延长分钟', '过期退回', '异常']
            rows, chart = [], {}
            for k in kids:
                d = d0
                while d <= d1:
                    a, b = datetime.combine(d, datetime.min.time()), datetime.combine(d + timedelta(days=1), datetime.min.time())
                    bought = ShopOrder.query.filter(ShopOrder.kid_id == k.id, ShopOrder.category == 'pc_time', ShopOrder.created_at >= a, ShopOrder.created_at < b).count()
                    logs = PcTimeLog.query.join(PcTimeVoucher, PcTimeVoucher.id == PcTimeLog.voucher_id).filter(PcTimeVoucher.kid_id == k.id, PcTimeLog.at >= a, PcTimeLog.at < b).all()
                    secs = 0
                    for l in logs:
                        if l.event in ('heartbeat', 'finish'):
                            try:
                                secs += int((l.detail or '0').split(':')[0])
                            except ValueError:
                                pass
                    ext = 0
                    for l in logs:
                        if l.event == 'extend':
                            m = re.search(r'延长 (\d+)', l.detail or '')
                            ext += int(m.group(1)) if m else 0
                    exp = PcTimeVoucher.query.filter(PcTimeVoucher.kid_id == k.id, PcTimeVoucher.status == 'expired_refunded',
                                                     PcTimeVoucher.expires_at >= a, PcTimeVoucher.expires_at < b).count()
                    row = [k.name, d.isoformat(), bought, secs // 60, sum(1 for l in logs if l.event == 'start'), sum(1 for l in logs if l.event == 'remote_end'),
                           ext, exp, sum(1 for l in logs if l.event == 'anomaly')]
                    if any(row[2:]):
                        rows.append(row)
                    if d > d1 - timedelta(days=7):
                        chart.setdefault(k.name, []).append([d.isoformat()[5:], secs // 60])
                    d += timedelta(days=1)
            unused = sum(max(0, v.minutes + int(v.extended_minutes or 0) - int(v.used_seconds or 0) // 60)
                         for v in PcTimeVoucher.query.filter(PcTimeVoucher.kid_id.in_(kids_ids), PcTimeVoucher.status.in_(('unused', 'paused'))).all())
            tot = ['合计', '剩余未用 %d 分钟' % unused, sum(x[2] for x in rows), sum(x[3] for x in rows), sum(x[4] for x in rows), sum(x[5] for x in rows),
                   sum(x[6] for x in rows), sum(x[7] for x in rows), sum(x[8] for x in rows)]
            return head, rows, tot, {'type': 'bars', 'series': chart, 'title': '近 7 天使用分钟'}
        if r == 8:
            cats = ['宠物装扮', '学习用品', '零食', '家庭特权', '心愿', '时长券', '宠物', '玩具', '礼物', '其他']
            head = ['孩子', '月份'] + cats + ['合计']
            agg = {}
            for o in ShopOrder.query.filter(ShopOrder.kid_id.in_(kids_ids), ShopOrder.created_at >= t0, ShopOrder.created_at < t1,
                                            ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).all():
                key = (kn.get(o.kid_id, ''), o.created_at.strftime('%Y-%m'))
                a = agg.setdefault(key, {c: 0 for c in cats})
                a[_PET_OUT_KIND.get(o.category, '其他')] = a.get(_PET_OUT_KIND.get(o.category, '其他'), 0) + int(o.points or 0)
            rows = [[k[0], k[1]] + [v[c] for c in cats] + [sum(v.values())] for k, v in sorted(agg.items())]
            tots = [sum(row[2 + i] for row in rows) for i in range(len(cats))]
            return head, rows, ['合计', ''] + tots + [sum(tots)], {'type': 'bar', 'data': [(c, t) for c, t in zip(cats, tots) if t], 'title': '消耗占比'}
        return [], [], None, None


    @app.route('/family-quiz/admin/report')
    @login_required
    def lqf_report():
        _lqf_guard('view')
        if not _lqf_can('report'):
            abort(403)
        oid = _lqf_owner()
        r = request.args.get('r', type=int) or 0
        kid_id = request.args.get('kid', type=int) or 0
        p, d0, d1, pd0, pd1 = _lqf_period()
        kids = _pet_kids(oid)
        for k in kids:                                            # 先把今天的汇总刷一下（报表读汇总表）
            try:
                _pet_daily_stat(k, _pet_today().isoformat())
            except Exception:                                    # noqa: BLE001
                db.session.rollback()
        db.session.commit()
        # 指标卡：每个孩子的主宠等级、本月兑换次数、待购买订单数、缺货商品数（点卡片跳到对应报表）
        m0 = datetime.combine(_pet_today().replace(day=1), datetime.min.time())
        kpi = []
        for k in kids:
            pm = _pet_main(k.id)
            kpi.append({'kid': k, 'level': pm.level if pm else 0, 'pet': pm.name if pm else '—',
                        'month_orders': ShopOrder.query.filter(ShopOrder.kid_id == k.id, ShopOrder.created_at >= m0,
                                                               ShopOrder.status.notin_(('rejected', 'cancelled', 'revoked'))).count()})
        todo = ShopOrder.query.filter(ShopOrder.owner_id == oid, ShopOrder.status.in_(('pending', 'to_buy'))).count()
        out = ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.on_sale == True, ShopItem.stock.isnot(None), ShopItem.stock <= 0).count()   # noqa: E712
        head, rows, tot, chart, cmp_ = [], [], None, None, None
        if r:
            head, rows, tot, chart = _lqf_report_rows(oid, r, kid_id, d0, d1)
            if r in (4, 7, 8) and tot:                             # 环比：上一期同口径合计
                _h2, _r2, tot2, _c2 = _lqf_report_rows(oid, r, kid_id, pd0, pd1)
                idx = {4: 5, 7: 3, 8: len(head) - 1}[r]
                try:
                    a, b = float(tot[idx] or 0), float((tot2 or [0] * len(head))[idx] or 0)
                    cmp_ = {'label': head[idx], 'now': int(a), 'prev': int(b), 'pct': (round((a - b) * 100.0 / b) if b else None)}
                    _h3, _r3, tot3, _c3 = _lqf_report_rows(oid, r, kid_id, _lqf_year_ago(d0), _lqf_year_ago(d1))   # 同比：去年同期
                    y = float((tot3 or [0] * len(head))[idx] or 0)
                    cmp_.update(ly=int(y), yoy=(round((a - y) * 100.0 / y) if y else None))
                except (TypeError, ValueError, IndexError):
                    cmp_ = None
            if request.args.get('export'):
                return _lqf_export(dict((x[0], x[1]) for x in LQF_REPORTS)[r], head, rows + ([tot] if tot else []))
        return render_template('lqfam/report.html', reports=LQF_REPORTS, r=r, head=head, rows=rows, tot=tot, chart=chart, cmp=cmp_,
                               kids=kids, kid_id=kid_id, p=p, d0=d0, d1=d1, kpi=kpi, todo=todo, out=out,
                               title=dict((x[0], x[1]) for x in LQF_REPORTS).get(r, '报表'), st=request.args.get('st') or '')


    # ═══════════════ 家长日报（20:30 合并成一条）═══════════════
    def _lqf_daily_report(oid):
        """未打卡提醒、兑换与心愿订单、待补货、异常汇总；请假日不提醒打卡。返回文字（同时写进提醒中心）。"""
        today = _pet_today()
        lines = []
        for kid in _pet_kids(oid):
            open_, why = _pet_day_kind(kid, today)
            st = _pet_streak(kid)
            if open_ and not _pet_is_valid_day(kid.id, today.isoformat(), _pet_cfg(oid)):
                lines.append('· %s 今天还没打卡%s' % (kid.name, '（明天再不打卡，电脑要停用 2 天）' if int(st.missed or 0) == 1 else ''))
            elif not open_ and why == '请假':
                pass
            else:
                lines.append('· %s 今天已打卡，连续 %d 天' % (kid.name, int(st.current or 0)))
        pend = ShopOrder.query.filter_by(owner_id=oid, status='pending').all()
        if pend:
            old = [o for o in pend if o.created_at and (get_local_now() - o.created_at).days >= 3]
            lines.append('· 待兑换 %d 单%s' % (len(pend), '（其中 %d 单超过 3 天没勾选）' % len(old) if old else ''))
        tb = ShopOrder.query.filter_by(owner_id=oid, status='to_buy').count()
        if tb:
            lines.append('· 心愿订单待购买 %d 单' % tb)
        low = ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.on_sale == True, ShopItem.stock.isnot(None), ShopItem.stock <= 1).all()   # noqa: E712
        if low:
            lines.append('· 待补货：%s' % '、'.join('%s（%s）' % (i.name, '已兑完' if i.stock <= 0 else '剩 1 件') for i in low[:8]))
        want = ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.want_count > 0, ShopItem.stock <= 0).all()
        if want:
            lines.append('· 孩子还想要：%s' % '、'.join('%s ×%d' % (i.name, i.want_count) for i in want[:6]))
        an = PcTimeLog.query.filter(PcTimeLog.owner_id == oid, PcTimeLog.event == 'anomaly', PcTimeLog.at >= datetime.combine(today, datetime.min.time())).count()
        if an:
            lines.append('· 电脑时长券异常 %d 次（断网补报 / 改系统时间），看「家庭打卡 → 商城 → 时长券」' % an)
        pr = PraiseLog.query.filter(PraiseLog.owner_id == oid, PraiseLog.by_kid == True, PraiseLog.day == today.isoformat()).all()   # noqa: E712
        if pr:
            lines.append('· 孩子自己申请的好表现 %d 条（已自动发放，24 小时内可撤销）' % len(pr))
        return '\n'.join(lines)


    def _lqf_daily_report_tick():
        now = get_local_now()
        for oid in [x[0] for x in db.session.query(Pet.owner_id).distinct().all()]:
            cfg = _pet_cfg(oid)
            if now.strftime('%H:%M') < str(cfg.get('daily_report') or '20:30'):
                continue
            got = {}
            setting_json_update('lqpet_daily:%d' % oid, lambda d_, _k=now.strftime('%Y-%m-%d'): got.update(first=d_.get('day') != _k) or d_.update(day=_k))
            if got.get('first'):
                txt = _lqf_daily_report(oid)
                if txt:
                    _pet_remind(oid, '🐾 家庭打卡日报 %s' % now.strftime('%m-%d'), txt)
                    db.session.commit()


    # ═══════════════ 打卡来源接入（各模块只加一行；放到请求结束后发，不影响原来的提交）═══════════════
    def _pet_defer(owner_id, member, source, source_id, **kw):
        if has_request_context():
            q = getattr(g, '_pet_q', None)
            if q is None:
                q = g._pet_q = []
            q.append((owner_id, member, source, source_id, kw))
            return
        pet_award(owner_id, member, source, source_id, **kw)


    @app.after_request
    def _pet_flush_deferred(resp):
        q = getattr(g, '_pet_q', None) if has_request_context() else None
        if q:
            g._pet_q = []
            for owner_id, member, source, source_id, kw in q:
                pet_award(owner_id, member, source, source_id, **kw)
        return resp


    def _pet_from_quiz(rec):
        """锁屏答题入库（_lq_award）→ 宠物物资。按 设备+时间+成员 当幂等键（重复上传不重复发）。"""
        if rec.result != '通过' or not rec.member or rec.score is None:
            return
        prev = LqRecord.query.filter(LqRecord.owner_id == rec.owner_id, LqRecord.member == rec.member, LqRecord.score.isnot(None),
                                     LqRecord.rec_time < rec.rec_time, LqRecord.result == '通过').order_by(LqRecord.rec_time.desc()).first()
        _pet_defer(rec.owner_id, rec.member, 'quiz', 'quiz:%s:%s:%s' % (rec.device_id, rec.rec_time, rec.member)[:64], score=rec.score,
                   day=(rec.rec_time or '')[:10] or None, meta={'prev_score': prev.score if prev else None})


    def _pet_from_checkin(ck):
        kind = {'sport': 'sport', 'read_en': 'english', 'dictation': 'english', 'dict_cn': 'reading', 'read_cn': 'reading'}.get(ck.kind or '', 'custom')
        score = ck.parent_score if ck.parent_score is not None else ck.score
        _pet_defer(ck.owner_id, ck.member, kind, 'ck:%d' % ck.id, score=score, day=ck.day)


    # ═══════════════ 家庭打卡 二期（2026-10-23）：进化 / 徽章墙 / 错题喂宠 / 每周成长报告 / 节日与生日 / 假期 / 宠物屋家具 / AI 台词 ═══════════════
    def _pet_fest_cfg(owner_id, cfg=None):
        cfg = cfg or _pet_cfg(owner_id)
        return cfg.get('festivals') or {}, {str(k): v for k, v in (cfg.get('birthdays') or {}).items() if v}


    def _pet_festivals(owner_id, kid_id=None, d=None, cfg=None):
        en, bd = _pet_fest_cfg(owner_id, cfg)
        if kid_id is not None:
            bd = {k: v for k, v in bd.items() if str(k) == str(kid_id)}
        cfg = cfg or _pet_cfg(owner_id)
        return LQP2.festival_now(d or _pet_today(), en, bd, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or [])


    def _pet_fest_task_progress(kid, f, extra_source=None):
        """节日专属任务进度：节日窗口内（前后 3 天）指定来源的打卡次数。extra_source = 正在发放、还没入库的这一次。"""
        t = f.get('task')
        if not t:
            return 0
        fd = datetime.strptime(f['date'], '%Y-%m-%d').date()
        d0, d1 = (fd - timedelta(days=LQP2.FEST_WINDOW)).isoformat(), (fd + timedelta(days=LQP2.FEST_WINDOW)).isoformat()
        n = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.status == 'granted', PetEvent.source.in_(t['sources']),
                                  PetEvent.day >= d0, PetEvent.day <= d1).count()
        return n + (1 if extra_source in t['sources'] else 0)


    def _pet_fest_gift(kid, cfg=None, source=None):
        """节日 / 生日期间打卡：送当年的限定装扮（每件只送一次，之后进图鉴「往年收藏」），并返回要不要双倍经验。"""
        active, _up = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
        got = []
        today = _pet_today().isoformat()
        for f in active:
            for d in f['decos']:
                if _pet_own(kid, d['code'], 'deco', 'festival'):
                    got.append(d['name'])
            snd = f.get('sound') or LQP2.fest_sound(f['code'], f['year'])   # 三期：节日限定音效（每年一套，进图鉴往年收藏）
            if _pet_own(kid, snd['code'], 'sound', 'festival'):
                got.append(snd['name'])
            t = f.get('task')                                       # 节日专属任务：做够次数再送 1 件任务限定装扮
            if t and PetWardrobe.query.filter_by(kid_id=kid.id, code=t['deco']['code']).first() is None \
                    and _pet_fest_task_progress(kid, f, source) >= t['n'] and _pet_own(kid, t['deco']['code'], 'deco', 'festival'):
                got.append('%s（完成节日任务）' % t['deco']['name'])
            it = LQP2.FEST_ITEM_OF.get(f['code'])                  # 三期：节日物资（红包粮 / 粽子 / 月饼…），每天第一次打卡送 1 份
            if it:
                sid = 'festitem:%d:%s:%s' % (kid.id, f['code'], today)
                if PetEvent.query.filter_by(source_id=sid).first() is None:
                    db.session.add(PetEvent(owner_id=kid.owner_id, kid_id=kid.id, source='gift', source_id=sid, day=today,
                                            items_json=json.dumps({it: 1}), exp=0, exp_base=0, note='%s节日物资' % f['name']))
                    db.session.flush()
                    _pet_inv_add(kid, it, 1)
                    got.append(LQP2.ITEMS[it]['name'])
        return got, bool(active), active


    def _pet_counts(kid):
        """徽章用的累计数据。"""
        c = {}
        for src, n in db.session.query(PetEvent.source, db.func.count(PetEvent.id)).filter(
                PetEvent.kid_id == kid.id, PetEvent.status == 'granted').group_by(PetEvent.source).all():
            c[src] = int(n)
        c['quiz_full'] = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'quiz', PetEvent.score >= 100).count()
        c['quiz90'] = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'quiz', PetEvent.score >= 90).count()
        c['exam90'] = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.source == 'exam', PetEvent.score >= 90).count()
        c['feed'] = PetActionLog.query.filter_by(kid_id=kid.id, action='feed').count()
        pets = Pet.query.filter_by(kid_id=kid.id).all()
        c['level'] = max([p.level or 1 for p in pets] or [0])
        c['evolved'] = sum(1 for p in pets if p.evolved)
        c['rare'] = sum(1 for p in pets if LQP2.species(p.species)['tier'] == 'rare')
        c['myth'] = sum(1 for p in pets if LQP2.species(p.species)['tier'] == 'myth')
        c['wish'] = WishItem.query.filter_by(kid_id=kid.id, status='achieved').count()
        c['saving'] = _saving_bal(kid.id)
        st = db.session.get(PetStreak, kid.id)
        c['streak_best'] = int(st.best or 0) if st else 0
        return c


    def _pet_check_badges(kid):
        """自动颁发徽章（已有的不重复）。返回新拿到的徽章名。"""
        have = {b.code for b in PetBadge.query.filter_by(kid_id=kid.id).all()}
        new = LQP2.badges_due(_pet_counts(kid), have)
        for b in new:
            db.session.add(PetBadge(owner_id=kid.owner_id, kid_id=kid.id, code=b[0]))
        if new:
            _pet_bump(kid.id)
            db.session.commit()
        return [b[1] for b in new]


    def _pet_evolve(kid):
        """进化：主宠 Lv25 且背包有进化石 → 用掉 1 颗；方向按近 30 天打卡构成自动决定（学者 / 活力 / 歌唱），不用选。"""
        p = _pet_main(kid.id)
        if p is None or not p.hatched:
            raise PetErr('还没有宠物')
        if p.evolved:
            raise PetErr('它已经进化过了')
        if (p.level or 1) < LQP2.EVO_LEVEL:
            raise PetErr('Lv%d 才能进化（现在 Lv%d）' % (LQP2.EVO_LEVEL, p.level or 1))
        inv = PetInventory.query.filter_by(kid_id=kid.id, item='stone').first()
        if inv is None or int(inv.qty or 0) < 1:
            raise PetErr('还需要 1 颗进化石：单元测考 90 分以上就能得到')
        since = (_pet_today() - timedelta(days=30)).isoformat()
        mix = dict(db.session.query(PetEvent.source, db.func.count(PetEvent.id)).filter(
            PetEvent.kid_id == kid.id, PetEvent.day >= since, PetEvent.status == 'granted').group_by(PetEvent.source).all())
        inv.qty = int(inv.qty) - 1
        p.evolved, p.evo_dir = True, LQP2.evolution_dir(mix)
        _pet_log(kid, p, 'evolve', p.evo_dir, {'mix': mix})
        _pet_bump(kid.id)
        db.session.commit()
        _pet_check_badges(kid)
        return p.evo_dir


    def _pet_furnish(kid, slot, code):
        """宠物屋摆家具：每个位置放一件（小窝 / 地毯 / 左边 / 右边 / 墙上）。"""
        if slot not in dict(LQP2.ROOM_SLOTS):
            raise PetErr('没有这个位置')
        if code:
            f = LQP2.FURN.get(code)
            if f is None or PetWardrobe.query.filter_by(kid_id=kid.id, code=code).first() is None:
                raise PetErr('还没有这件家具：去「商城 → 宠物装扮 → 家具」换')
            if f['place'] != slot and not (f['place'] in ('left', 'right') and slot in ('left', 'right')):
                raise PetErr('「%s」不能放在%s' % (f['name'], dict(LQP2.ROOM_SLOTS)[slot]))
        cfg = _pet_cfg(kid.owner_id)
        cur = dict((cfg.get('room_items') or {}).get(str(kid.id)) or {})
        if code:
            cur[slot] = code
        else:
            cur.pop(slot, None)
        _pet_cfg_save(kid.owner_id, {'room_items': {str(kid.id): cur}})
        return cur


    # —— AI 台词：按当天打卡生成（只夸具体行为、儿童安全过滤），每月有上限，超额 / 没配 / 出错都用鼓励语库 ——
    _PET_LINE_BUSY = set()


    def _pet_ai_line(kid, srcs, fallback, force=False):
        cfg = _pet_cfg(kid.owner_id)
        if (os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG')) and not force:
            return fallback                                      # 回归 / 本地自测不去调外部 AI
        if not cfg.get('ai_line', True):
            return fallback
        sig = '%s|%s' % (_pet_today().isoformat(), ','.join('%s%d' % kv for kv in sorted(srcs.items())))
        key = 'lqpet_line:%d' % kid.id
        try:
            c = json.loads(get_setting(key, '') or '{}')
        except ValueError:
            c = {}
        if c.get('sig') == sig:
            return c.get('line') or fallback                     # 这一组打卡已经生成过（或生成失败过）：不重复调
        if c.get('fail_at') and time.time() - float(c['fail_at']) < 1800:
            return fallback                                      # 刚失败过（没配 AI / 出错）：半小时内不再试
        if not srcs or kid.id in _PET_LINE_BUSY:
            return fallback
        month = get_local_now().strftime('%Y-%m')
        try:
            spent = float((json.loads(get_setting('lqpet_ai_spend', '') or '{}') or {}).get(month) or 0)
        except (ValueError, TypeError):
            spent = 0.0
        if spent >= float(cfg.get('ai_month_cap', 20) or 0):
            return fallback                                      # 超过本月上限：自动用鼓励语库
        _PET_LINE_BUSY.add(kid.id)
        pet = _pet_main(kid.id)
        names = '、'.join(LQP2.SOURCE_LABEL.get(k, k) for k in srcs)
        oid, kname, pname = kid.owner_id, kid.name, (pet.name if pet else '小宠物')

        def work():
            try:
                with app.app_context():
                    ok, txt = _ai_call([{'role': 'user', 'content': '孩子「%s」今天完成了：%s。你是 TA 的电子宠物「%s」，用一句话（20 个字以内）夸 TA 做的具体事情。'
                                         '不要说聪明、天才之类的评价，不和别人比较，语气可爱。只回这一句话。' % (kname, names, pname)}],
                                       system='你是儿童学习软件里的电子宠物，说话温暖、具体、简短，只夸具体行为。', max_tokens=80, source='lqpet_line')
                    line = LQP2.safe_line(txt) if ok else ''
                    if ok:
                        setting_json_update('lqpet_ai_spend', lambda d_: d_.__setitem__(month, round(float(d_.get(month) or 0) + 0.002, 4)))
                    set_setting(key, json.dumps({'sig': sig, 'line': line} if ok else {'fail_at': time.time()}, ensure_ascii=False))
                    if line:
                        st = db.session.get(PetStreak, kid.id)
                        if st is not None:
                            st.ver = int(st.ver or 0) + 1
                            db.session.commit()
            except Exception:                                    # noqa: BLE001
                app.logger.info('[家庭打卡] AI 台词没生成，用鼓励语库')
            finally:
                _PET_LINE_BUSY.discard(kid.id)
        threading.Thread(target=work, daemon=True).start()
        return fallback


    # —— 每周成长报告（周日 21:00 后生成；孩子端宠物日记、家长提醒）——
    def _pet_weekly_build(kid, monday):
        days = [(monday + timedelta(days=i)).isoformat() for i in range(7)]
        ev = PetEvent.query.filter(PetEvent.kid_id == kid.id, PetEvent.day.in_(days), PetEvent.status == 'granted').all()
        w = {'days': len({e.day for e in ev if e.source in LQP2.CHECKIN_SOURCES})}
        for s in ('quiz', 'sport', 'english', 'lesson', 'reading', 'exam', 'homework', 'praise', 'review'):
            w[s] = sum(1 for e in ev if e.source == s)
        qs = [e.score for e in ev if e.source == 'quiz' and e.score is not None]
        w['quiz_avg'] = int(round(sum(qs) / float(len(qs)))) if qs else None
        d0, d1 = datetime.combine(monday, datetime.min.time()), datetime.combine(monday + timedelta(days=7), datetime.min.time())
        logs = LqPointLog.query.filter(LqPointLog.kid_id == kid.id, LqPointLog.created_at >= d0, LqPointLog.created_at < d1).all()
        w['points_in'] = sum(int(l.delta) for l in logs if (l.delta or 0) > 0)
        w['points_out'] = -sum(int(l.delta) for l in logs if (l.delta or 0) < 0)
        p = _pet_main(kid.id)
        ups = PetActionLog.query.filter(PetActionLog.kid_id == kid.id, PetActionLog.action == 'levelup', PetActionLog.created_at >= d0, PetActionLog.created_at < d1).count()
        w['level_up'], w['level'] = ups, (p.level if p else 0)
        w['badges'] = [LQP2.BADGE[b.code][1] for b in PetBadge.query.filter(PetBadge.kid_id == kid.id, PetBadge.created_at >= d0, PetBadge.created_at < d1).all() if b.code in LQP2.BADGE]
        return w


    def _pet_weekly_tick(now=None):
        now = now or get_local_now()
        if now.weekday() != 6 or now.strftime('%H:%M') < '21:00':
            return 0
        monday = now.date() - timedelta(days=6)
        n = 0
        for oid in [x[0] for x in db.session.query(Pet.owner_id).distinct().all()]:
            lines = []
            for kid in _pet_kids(oid):
                if PetWeekly.query.filter_by(kid_id=kid.id, week=monday.isoformat()).first() is not None:
                    continue
                p = _pet_main(kid.id)
                if p is None:
                    continue
                w = _pet_weekly_build(kid, monday)
                diary = LQP2.weekly_diary(kid.name, p.name or '小宠物', w)
                db.session.add(PetWeekly(owner_id=oid, kid_id=kid.id, week=monday.isoformat(), data_json=json.dumps(w, ensure_ascii=False), diary=diary))
                _pet_bump(kid.id)
                lines.append('· %s：打卡 %d 天%s，运动 %d 次，英语 %d 次，好表现 %d 次，积分 +%d / -%d，宠物 Lv%d%s' % (
                    kid.name, w['days'], ('，答题平均 %d 分' % w['quiz_avg']) if w['quiz_avg'] is not None else '', w['sport'], w['english'], w['praise'],
                    w['points_in'], w['points_out'], w['level'], ('（新徽章：%s）' % '、'.join(w['badges'])) if w['badges'] else ''))
                n += 1
            if lines:
                _pet_remind(oid, '📈 本周成长报告 %s ~ %s' % (monday.strftime('%m-%d'), now.strftime('%m-%d')), '\n'.join(lines) + '\n（孩子端「宠物日记」里有宠物写给孩子的话）')
            db.session.commit()
        return n


    # ═══════════════ 家庭打卡 三期（2026-10-23）：宠物图鉴 / 纪念相框 / 声音设置 / 节日物资与音效 / 难度自动调节 / 商城价格自动校准 ═══════════════
    def _pet_sound_view(kid, cfg=None, main=None, own=None):
        """孩子端声音设置：叫声风格（原声免费，卡通 / 萌化 Lv5）、说话音色、12 个音效主题包、升级音；节日期间自动换节日音效。"""
        cfg = cfg or _pet_cfg(kid.owner_id)
        main = main if main is not None else _pet_main(kid.id)
        own = own if own is not None else {w.code for w in PetWardrobe.query.filter_by(kid_id=kid.id).all()}
        fest = None
        try:
            _fa, _fu = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
            if _fa:
                fest = _fa[0].get('sound') or LQP2.fest_sound(_fa[0]['code'], _fa[0]['year'])
        except Exception:                                        # noqa: BLE001
            fest = None
        return LQP2.sound_view((cfg.get('sounds') or {}).get(str(kid.id)) or {}, own, int(main.level or 1) if main else 1, fest)


    def _pet_sound_set(kid, d):
        """孩子选声音：选好立即生效（版本号 +1，电脑端 / 网页同步）。没解锁 / 没兑换的不让选。"""
        cfg = _pet_cfg(kid.owner_id)
        main = _pet_main(kid.id)
        lv = int(main.level or 1) if main else 1
        own = {w.code for w in PetWardrobe.query.filter_by(kid_id=kid.id).all()}
        cur = dict(LQP2.SOUND_DEFAULT, **((cfg.get('sounds') or {}).get(str(kid.id)) or {}))
        if 'voice' in d:
            v = str(d['voice'])
            lvl = {c: l for c, _n, l in LQP2.VOICE_STYLES}
            if v not in lvl:
                raise PetErr('没有这种叫声')
            if lv < lvl[v]:
                raise PetErr('宠物 Lv%d 才能用「%s」叫声' % (lvl[v], dict((c, n) for c, n, _l in LQP2.VOICE_STYLES)[v]))
            cur['voice'] = v
        if 'timbre' in d:
            t = str(d['timbre'])
            if t not in LQP2.TIMBRE_VOICE:
                raise PetErr('没有这种音色')
            if t != 'soft' and 'tb_' + t not in own:
                raise PetErr('这个音色还没兑换：在「商城 → 宠物装扮 → 声音」里换')
            cur['timbre'] = t
        if 'pack' in d:
            pk = LQP2.SOUND_PACK.get(str(d['pack']))
            if pk is None:
                raise PetErr('没有这个音效包')
            if (pk['price'] or pk.get('ms')) and pk['code'] not in own:
                raise PetErr('还没有「%s」音效包%s' % (pk['name'], ('：连续打卡 %d 天送' % pk['ms']) if pk.get('ms') else '：在商城里用积分换'))
            cur['pack'] = pk['code']
        if 'up' in d:
            if str(d['up']) not in dict(LQP2.UP_STYLES):
                raise PetErr('没有这种升级音')
            cur['up'] = str(d['up'])
        if 'volume' in d:
            cur['volume'] = max(0, min(100, int(d.get('volume') or 0)))
        if 'mute' in d:
            cur['mute'] = bool(d.get('mute'))
        _pet_cfg_save(kid.owner_id, {'sounds': {str(kid.id): cur}})
        return _pet_sound_view(kid, _pet_cfg(kid.owner_id), main, own)


    def _pet_frames(kid, pets=None):
        """孩子已经得到的纪念相框：连续 30 / 100 天、宠物满级、进化、生日（每年一张）、第一次见面（孵化）。"""
        pets = pets if pets is not None else Pet.query.filter_by(kid_id=kid.id).all()
        bd = {b.code: b.created_at for b in PetBadge.query.filter_by(kid_id=kid.id).all()}
        out = []
        for kind, badge in (('streak30', 'streak30'), ('streak100', 'streak100'), ('lv30', 'lv30'), ('evolve', 'evolve')):
            if badge in bd:
                out.append({'kind': kind, 'year': 0, 'at': bd[badge]})
        hatched = sorted([p.hatched_at for p in pets if p.hatched and p.hatched_at])
        if hatched:
            out.append({'kind': 'hatch', 'year': 0, 'at': hatched[0]})
        for w in PetWardrobe.query.filter(PetWardrobe.kid_id == kid.id, PetWardrobe.code.like('fs_bday_%_0')).all():
            try:
                out.append({'kind': 'birthday', 'year': int(w.code.split('_')[2]), 'at': w.created_at})
            except (ValueError, IndexError):
                continue
        res = []
        for f in sorted(out, key=lambda x: x['at'] or datetime.min):
            k = LQP2.FRAME[f['kind']]
            res.append({'kind': f['kind'], 'year': f['year'], 'title': k[1] + ((' · %d' % f['year']) if f['year'] else ''), 'icon': k[2],
                        'at': f['at'].strftime('%Y-%m-%d') if f['at'] else ''})
        return res


    def _pet_book(kid, own, pets):
        """宠物图鉴：物种（拥有 / 未解锁）、装扮与玩具收集度、往年节日收藏（按「年 · 节日」分组）、徽章、纪念相框。"""
        have_sp = {p.species for p in pets}
        tiers = {}
        for sp in LQP2.SPECIES:
            t = tiers.setdefault(sp['tier'], [0, 0])
            t[1] += 1
            t[0] += 1 if sp['code'] in have_sp else 0
        cats = []
        for slot, nm in (('skin', '配色皮肤'), ('hat', '帽子'), ('clothes', '衣服'), ('acc', '配饰'), ('fx', '特效')):
            lst = [d for d in LQP2.DECOS if d['slot'] == slot]
            cats.append({'name': nm, 'have': sum(1 for d in lst if d['code'] in own), 'total': len(lst)})
        cats.append({'name': '收藏玩具', 'have': sum(1 for t in LQP2.COLLECT_TOYS if t['code'] in own), 'total': len(LQP2.COLLECT_TOYS)})
        cats.append({'name': '家具', 'have': sum(1 for f in LQP2.FURNITURE if f['code'] in own), 'total': len(LQP2.FURNITURE)})
        cats.append({'name': '房间', 'have': sum(1 for r in LQP2.ROOMS if r['code'] in own or not r['price']), 'total': len(LQP2.ROOMS)})
        cats.append({'name': '音效包', 'have': sum(1 for p in LQP2.SOUND_PACKS if p['code'] in own or (not p['price'] and not p.get('ms'))), 'total': len(LQP2.SOUND_PACKS)})
        groups = {}
        for c in sorted(own):
            if c.startswith('fs_'):
                info = LQP2.deco_info(c)
                if not info:
                    continue
                fc = info.get('festival') or ''
                key = (int(info.get('year') or 0), fc)
                groups.setdefault(key, []).append(info['name'])
            elif c.startswith('sf_'):
                parts = c.split('_')
                try:
                    _fc, _sd = ('_'.join(parts[1:-1]).split('.') + ['0'])[:2]
                    key = (int(parts[-1]), _fc)
                except ValueError:
                    continue
                groups.setdefault(key, []).append('🎵 ' + LQP2.fest_sound(_fc, key[0], int(_sd) if _sd.isdigit() else 0)['name'])
        this_year = _pet_today().year
        fest = [{'year': y, 'name': ('生日' if fc == 'birthday' else (LQP2.FEST.get(fc) or (0, fc))[1]), 'items': names, 'past': y < this_year}
                for (y, fc), names in sorted(groups.items(), key=lambda kv: (-kv[0][0], kv[0][1]))]
        return {'tiers': [{'tier': t, 'label': LQP2.TIER_LABEL[t], 'have': v[0], 'total': v[1]} for t, v in tiers.items()],
                'cats': cats, 'fest': fest, 'frames': _pet_frames(kid, pets)}


    def _pet_difficulty_tick(now=None):
        """每天一次（00:05 结算后）：按家长原来的有效打卡规则算近 7 个开放日完成率，< 50% 自动放宽为任意 1 项，≥ 80% 恢复；告诉家长，不用家长调。"""
        now = now or get_local_now()
        today = now.date()
        n = 0
        for oid in [x[0] for x in db.session.query(Pet.owner_id).distinct().all()]:
            got = {}
            setting_json_update('lqpet_diff_day:%d' % oid, lambda d_, _k=today.isoformat(): got.update(first=d_.get('day') != _k) or d_.update(day=_k))
            if not got.get('first'):
                continue
            cfg = _pet_cfg(oid)
            if not cfg.get('auto_difficulty', True):
                continue
            relaxed = dict(cfg.get('diff_relaxed') or {})
            changed, lines = False, []
            for kid in _pet_kids(oid):
                if _pet_main(kid.id) is None or not _pet_enabled(oid, kid.id, cfg):
                    continue
                wk = _pet_open_weekdays(oid, kid.name)
                days, ok = 0, 0
                d = today - timedelta(days=1)
                for _i in range(21):                                 # 往回找 7 个开放日（最多看 3 周）
                    if days >= LQP2.DIFF_DAYS:
                        break
                    open_, _why = _pet_day_kind(kid, d, wk)
                    if open_:
                        days += 1
                        ok += 1 if _pet_is_valid_day(kid.id, d.isoformat(), cfg, base=True) else 0
                    d -= timedelta(days=1)
                if days < 3:
                    continue
                rate = ok / float(days)
                nxt = LQP2.difficulty_next(bool(relaxed.get(str(kid.id))), rate)
                if nxt is True:
                    relaxed[str(kid.id)] = today.isoformat()
                    lines.append('· %s：近 %d 个开放日完成 %d 天（%d%%），已自动放宽为「完成任意 1 项打卡就算有效」' % (kid.name, days, ok, int(rate * 100)))
                    changed = True
                elif nxt is False:
                    relaxed.pop(str(kid.id), None)
                    lines.append('· %s：近 %d 个开放日完成 %d 天（%d%%），已恢复原来的有效打卡规则' % (kid.name, days, ok, int(rate * 100)))
                    changed = True
            if changed:
                _pet_cfg_save(oid, {'diff_relaxed': None})          # 字典是合并保存的：先清掉再整个写回（恢复的孩子才会真的去掉）
                _pet_cfg_save(oid, {'diff_relaxed': relaxed})
                db.session.commit()
                _pet_remind(oid, '🎚 难度自动调节', '\n'.join(lines) + '\n（宠物设置里可以关掉「难度自动调节」）')
                n += len(lines)
        return n


    def _shop_price_calibrate(oid, now=None, force=False):
        """按孩子近 4 周平均每天积分重新给预置商品定价（文具约 1–3 天、课外书约 1 周能换到）；家长手动改过价的、电脑时长券不动。返回 (改了几件, 日均)。"""
        cfg = _pet_cfg(oid)
        if not force and not cfg.get('auto_price', True):
            return 0, 0
        avgs = [a for a in (_kid_daily_avg(k) for k in _pet_kids(oid)) if a > 0]
        if not avgs:
            return 0, 0
        avg = int(round(sum(avgs) / float(len(avgs))))
        base = {it['name']: it['price'] for it in LQP2.shop_presets()}
        manual = set(int(x) for x in (cfg.get('price_manual') or []))
        n = 0
        for it in ShopItem.query.filter(ShopItem.owner_id == oid, ShopItem.preset == True, ShopItem.category != 'pc_time').all():   # noqa: E712
            if it.id in manual or it.name not in base:
                continue
            np_ = LQP2.calibrated_price(base[it.name], avg)
            if np_ != it.price:
                it.price = np_
                n += 1
        _pet_cfg_save(oid, {'price_cal_last': {'at': (now or get_local_now()).strftime('%Y-%m-%d'), 'avg': avg, 'n': n}})
        db.session.commit()
        return n, avg


    def _shop_price_tick(now=None):
        """每月 1 日（00:05 后）自动校准一次。"""
        now = now or get_local_now()
        if now.day != 1:
            return 0
        month = now.strftime('%Y-%m')
        tot = 0
        for oid in [x[0] for x in db.session.query(ShopItem.owner_id).filter(ShopItem.preset == True).distinct().all()]:   # noqa: E712
            got = {}
            setting_json_update('lqpet_price_cal:%d' % oid, lambda d_, _k=month: got.update(first=d_.get('month') != _k) or d_.update(month=_k))
            if not got.get('first'):
                continue
            n, avg = _shop_price_calibrate(oid, now)
            if n:
                _pet_remind(oid, '🏷 商城价格已自动校准', '按孩子近 4 周平均每天 %d 积分，调整了 %d 件预置商品的价格（你手动改过价的商品不动）。' % (avg, n))
            tot += n
        return tot


    @app.route('/family-quiz/pet/frame.png')
    def lqf_pet_frame():
        """纪念相框（孩子端「图鉴 → 纪念相框」保存 / 家长代看）：只给已经得到的。"""
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            abort(403)
        kind, year = request.args.get('k') or '', request.args.get('y', type=int) or 0
        fr = next((f for f in _pet_frames(kid) if f['kind'] == kind and int(f['year'] or 0) == year), None)
        if fr is None:
            abort(404)
        p = _pet_main(kid.id)
        if p is None:
            abort(404)
        extra = ''
        if kind == 'lv30':
            extra = 'Lv30'
        elif kind == 'evolve' and p.evo_dir:
            extra = LQP2.EVO_DIR.get(p.evo_dir, '')
        img = LQP2.frame_png(kind, {'species': p.species, 'stage': LQP2.stage_of(p.level or 1, p.hatched, p.evolved), 'equip': _pet_equip(p),
                                    'lvskin': LQP2.level_skin(p.level or 1), 'evo': p.evo_dir, 'name': p.name},
                             kid.name, fr['at'], extra, size=max(480, min(2400, request.args.get('s', type=int) or 1080)))
        buf = io.BytesIO()
        img.save(buf, 'PNG')
        buf.seek(0)
        return send_file(buf, mimetype='image/png', max_age=0, as_attachment=bool(request.args.get('dl')),
                         download_name='纪念相框-%s-%s.png' % (kid.name, fr['title'].replace(' · ', '-')))


    def _pet_wp_sig(kid, ver):
        """电脑壁纸签名：宠物数据版本 + 设置版本 + 正在过的节日 + 壁纸模板（节日开始 / 结束、换模板电脑都会马上重下壁纸）。"""
        cfg = _pet_cfg(kid.owner_id)
        try:
            fa, _fu = _pet_festivals(kid.owner_id, kid.id, cfg=cfg)
        except Exception:                                        # noqa: BLE001
            fa = []
        art = ''
        if fa:
            try:
                art = 'a' if _pet_fest_art_url(fa[0]['code'], fa[0]['year'], fa[0].get('seed') or 0) else ''
            except Exception:                                    # noqa: BLE001
                art = ''
        return '%s.%s.%s%s.%s' % (ver, cfg.get('_ver') or 0, fa[0]['code'] if fa else '-', art, (cfg.get('wall_tpl') or {}).get(str(kid.id)) or 'room')


    @app.route('/family-quiz/pet/sound.wav')
    def lqf_pet_sound():
        """电脑端（LockQuiz 锁屏弹层 / 悬浮球）播放的宠物声音：按孩子自己选的叫声风格、音效包、升级音、音量合成，节日期间用节日音效；
        休息时间、家长关了声音、孩子静音 → 204（不出声）。"""
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            abort(403)
        cfg = _pet_cfg(kid.owner_id)
        p = _pet_main(kid.id)
        sv = _pet_sound_view(kid, cfg, p)
        if not cfg.get('sound', True) or sv['cur'].get('mute') or _pet_rest_now(kid.owner_id, kid.name) or p is None:
            return ('', 204)
        kind = request.args.get('k') or 'get'
        if kind not in ('get', 'up', 'eat', 'pop', 'cry', 'happy', 'pet'):
            kind = 'get'
        data = LQP2.sound_wav(kind, sv['cur'], sv['active'], LQP2.species(p.species).get('sound') or 'meow')
        return send_file(io.BytesIO(data), mimetype='audio/wav', max_age=0)


    # ═══════════════ 家庭打卡收尾（2026-10-23）：运动目标降低 / 实时（长轮询）/ 报表同比 / 小程序通知 / 通义语音 / 节日 AI 生图 ═══════════════
    def _pet_sport_target(owner_id, member, num):
        """难度自动调节放宽中：运动目标降到 7 成（家长原目标不改，恢复后自动回去）。"""
        try:
            num = int(num or 0)
            if not num:
                return num
            cfg = _pet_cfg(owner_id)
            if not cfg.get('auto_difficulty', True):
                return num
            kid = _lq_kid(owner_id, member, create=False)
            if kid is not None and (cfg.get('diff_relaxed') or {}).get(str(kid.id)):
                return max(1, int(round(num * 0.7)))
        except Exception:                                        # noqa: BLE001
            db.session.rollback()
        return num


    _PET_WAITING = {'n': 0}
    _PET_WAIT_MAX = 12                                           # 每个进程最多同时挂 12 个长轮询，多了直接回（退回普通轮询）


    def _pet_wait_change(kid_id, since, secs):
        """长轮询：宠物数据版本变了马上返回（打卡、点评、兑换、换装 1 秒内到电脑 / 网页 / 宠物墙）；最多等 secs 秒。"""
        if _PET_WAITING['n'] >= _PET_WAIT_MAX:
            return None
        _PET_WAITING['n'] += 1
        try:
            end = time.time() + secs
            while time.time() < end:
                db.session.rollback()                             # 结束当前事务，下一次读到别的进程刚提交的
                ver = db.session.query(PetStreak.ver).filter_by(kid_id=kid_id).scalar()
                if ver is not None and int(ver or 0) != int(since):
                    return db.session.get(PetStreak, kid_id)
                time.sleep(0.5)
            return None
        finally:
            _PET_WAITING['n'] -= 1


    def _lqf_year_ago(d):
        try:
            return d.replace(year=d.year - 1)
        except ValueError:                                       # 2 月 29 日
            return d.replace(year=d.year - 1, day=28)


    def _pet_remind(owner_id, title, detail='', page='lqf_pet'):
        """家庭打卡的提醒：进 CRM 提醒中心，同时推到家长的 CRM 小程序（「🐾 家庭打卡」通知会话，实时推送开了马上到）。"""
        _lq_remind(owner_id, title, detail)
        try:
            _pet_mp_notice(owner_id, title, detail, page)
        except Exception:                                        # noqa: BLE001  小程序推送出错不影响提醒中心
            _swallow()


    def _pet_mp_notice(owner_id, title, detail='', page='lqf_pet'):
        cfg = _pet_cfg(owner_id)
        if not cfg.get('mp_push', True):
            return False
        # ★ 2026-10-26 独立系统：小程序在 CRM 那边 —— 经签名接口让 CRM 发到家长的「🐾 家庭打卡」通知会话（没绑小程序 CRM 自己跳过）
        link = ''
        try:
            link = '%s%s' % (_lq_public_base(), url_for(page))
        except Exception:                                        # noqa: BLE001
            link = ''
        return _pet_mp_notice_crm(owner_id, title, detail, link)


    # —— 宠物说话：通义语音合成（复用家庭答题那把 Key），按孩子选的音色；同一句缓存不重复花钱；超上限 / 没配 / 出错 → 浏览器语音 ——
    PET_TTS_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_tts')
    PET_TTS_DAILY = 40                                           # 每个孩子每天最多新合成 40 句（缓存命中不算）


    def _pet_tts_call(text, voice):
        text = no_emoji(text)
        try:
            r = _lq_ds('POST', '/api/v1/services/aigc/multimodal-generation/generation', {'model': 'qwen-tts', 'input': {'text': text, 'voice': voice}})
            url = ((r.get('output') or {}).get('audio') or {}).get('url')
            if url:
                return url
        except Exception:                                        # noqa: BLE001
            _swallow()
        return _ds_tts(lambda *a_, **k_: _lq_ds(*a_, **k_), text, 'Cherry')


    @app.route('/family-quiz/pet/say')
    def lqf_pet_say():
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            abort(403)
        text = re.sub(r'\s+', ' ', request.args.get('text') or '').strip()[:40]
        cfg = _pet_cfg(kid.owner_id)
        if not text or not cfg.get('sound', True) or not cfg.get('ai_tts', True) or _pet_rest_now(kid.owner_id, kid.name):
            return ('', 204)
        sv = _pet_sound_view(kid, cfg)
        if sv['cur'].get('mute'):
            return ('', 204)
        voice = LQP2.TIMBRE_TTS.get(sv['cur'].get('timbre') or 'soft', 'Cherry')
        import hashlib as _hts
        h = _hts.sha1(('%s|%s' % (voice, text)).encode('utf-8')).hexdigest()[:20]
        fp = os.path.join(PET_TTS_DIR, h + '.wav')
        if not os.path.exists(fp):
            month = get_local_now().strftime('%Y-%m')
            try:
                spent = float((json.loads(get_setting('lqpet_ai_spend', '') or '{}') or {}).get(month) or 0)
            except (ValueError, TypeError):
                spent = 0.0
            if spent >= float(cfg.get('ai_month_cap', 20) or 0):
                return ('', 204)
            got = {}
            setting_json_update('lqpet_tts_n:%d' % kid.id, lambda d_, _k=_pet_today().isoformat(): got.update(
                n=(int(d_.get('n') or 0) if d_.get('day') == _k else 0)) or d_.update(day=_k, n=got['n'] + 1))
            if got.get('n', 0) >= PET_TTS_DAILY:
                return ('', 204)
            try:
                url = _pet_tts_call(text, voice)
                import urllib.request as _uts
                with _uts.urlopen(url, timeout=30) as r:
                    data = r.read()
                os.makedirs(PET_TTS_DIR, exist_ok=True)
                with open(fp + '.tmp', 'wb') as f:
                    f.write(data)
                os.replace(fp + '.tmp', fp)
                setting_json_update('lqpet_ai_spend', lambda d_: d_.__setitem__(month, round(float(d_.get(month) or 0) + 0.002, 4)))
            except Exception:                                    # noqa: BLE001
                return ('', 204)
        return send_file(fp, mimetype='audio/wav', max_age=86400)


    # ═══════════════ v3.91.0 AI 宠物：会聊天、AI 画的 3D 形象 / 装扮、精彩瞬间小视频（2026-10-24 现场） ═══════════════
    #   「宠物需要做到 AI 宠物，可以自由动起来，会说话，跳舞，其余都用 AI 做」「孩子给宠物洗澡会记录一段视频，需要可爱」「还有喂食，或者其余的都可以」
    #   纯函数在 lqpet_ai.py；这里是路由 + 缓存 + 花费上限（和 AI 台词 / 语音共用「宠物 AI 每月上限」，超了自动退回兜底，孩子端照常能玩）。
    import lqpet_ai as LQAI

    PET_LOOK_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_look')
    PET_MOMENT_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_moment')
    _PET_LOOK_BUSY = set()


    def _pet_ai_spent():
        month = get_local_now().strftime('%Y-%m')
        try:
            return month, float((json.loads(get_setting('lqpet_ai_spend', '') or '{}') or {}).get(month) or 0)
        except (ValueError, TypeError):
            return month, 0.0


    def _pet_ai_charge(cost):
        month = get_local_now().strftime('%Y-%m')
        setting_json_update('lqpet_ai_spend', lambda d_: d_.__setitem__(month, round(float(d_.get(month) or 0) + float(cost), 4)))


    def _pet_ai_room(cfg, cost):
        """本月宠物 AI 花费 + 这一笔会不会超家长设的上限。"""
        _m, spent = _pet_ai_spent()
        return spent + float(cost) <= float(cfg.get('ai_month_cap', 20) or 0)


    def _pet_chat_log(kid_id):
        try:
            return json.loads(get_setting('lqpet_chat:%d' % kid_id, '') or '[]') or []
        except ValueError:
            return []


    def _pet_chat_push(kid_id, who, text, action=''):
        def upd(lst):
            lst.append({'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'who': who, 'text': text, 'act': action})
            del lst[:-200]                                       # 留最近 200 句给家长看
        raw = _pet_chat_log(kid_id)
        upd(raw)
        set_setting('lqpet_chat:%d' % kid_id, json.dumps(raw, ensure_ascii=False))


    def _pet_chat_count(kid_id, bump=False):
        got = {}
        day = _pet_today().isoformat()

        def f(d_):
            n = int(d_.get('n') or 0) if d_.get('day') == day else 0
            got['n'] = n
            if bump:
                d_.update(day=day, n=n + 1)
        setting_json_update('lqpet_chat_n:%d' % kid_id, f)
        return got.get('n', 0)


    def _pet_chat_reply(kid, text):
        """孩子说一句 → (回复, 动作, 来源 ai/local, 今天还能聊几句)。"""
        cfg = _pet_cfg(kid.owner_id)
        p = _pet_main(kid.id)
        stats = {k: int(getattr(p, k) or 0) for k, _n in LQP2.STATS} if p else {}
        hungry, dirty = stats.get('satiety', 60) < 30, stats.get('clean', 60) < 30
        pname = (p.name if p else '') or '小宠物'
        cap = int(cfg.get('ai_chat_daily', LQAI.CHAT_DAILY) or 0)
        used = _pet_chat_count(kid.id)
        if used >= cap:
            r, a = '今天我们聊了好多啦，我的小嘴巴要休息咯，明天再聊吧～🌙', 'sleep'
            return r, a, 'local', 0
        _pet_chat_count(kid.id, bump=True)
        left = max(0, cap - used - 1)
        use_ai = cfg.get('ai_chat', True) and not (os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG')) \
            and _pet_ai_room(cfg, LQAI.CHAT_PRICE)
        if use_ai and p is not None:
            sp = LQP2.species(p.species)
            srcs = _pet_day_sources(kid.id, _pet_today().isoformat())
            sys_p = LQAI.chat_system(pname, sp['name'], p.species, kid.name, LQAI.mood_desc(stats, p.state or 'normal'),
                                     _pet_kid_mode(kid.owner_id, kid, cfg), '、'.join(LQP2.SOURCE_LABEL.get(k, k) for k in srcs))
            hist = []
            for x in _pet_chat_log(kid.id)[-8:]:
                if x.get('at', '')[:10] == _pet_today().isoformat():
                    hist.append({'role': 'user' if x.get('who') == 'kid' else 'assistant',
                                 'content': x.get('text') if x.get('who') == 'kid' else json.dumps({'reply': x.get('text'), 'action': x.get('act') or 'happy'}, ensure_ascii=False)})
            # ★ 2026-10-24 现场截图：宠物只会回「嗯嗯，我在听呢」—— 用的是全局主力模型（推理型），120 个字的额度全花在「思考」上、正文空了，
            #   于是退回固定回答。现在先用通义（阿里百炼）的 qwen-turbo 直接聊（不思考、一两秒回），没配再走 AI 智能体的轻量模型档，额度给够。
            ok, txt, why = False, '', ''
            _q = _lq_asr_cfg()
            if _q is not None:
                try:
                    ok, txt, _r9, _a9 = _lq_ai_call([{'role': 'system', 'content': sys_p}] + hist + [{'role': 'user', 'content': LQAI.kid_input_ok(text)}],
                                                    300, dict(_q, model=(get_setting('lqpet_chat_model', '') or '').strip() or 'qwen-turbo-latest'), 20, '宠物聊天')
                except Exception as e:                           # noqa: BLE001
                    ok, txt, why = False, '', '通义：%s' % str(e)[:80]
                if not ok and not why:
                    why = '通义：%s' % str(txt)[:80]
            if not ok:
                try:
                    ok, txt = _ai_call(hist + [{'role': 'user', 'content': LQAI.kid_input_ok(text)}], system=sys_p, max_tokens=600, source='lqpet_chat')
                except Exception as e:                           # noqa: BLE001
                    ok, txt = False, str(e)
                if not ok:
                    why = (why + '；' if why else '') + 'AI 智能体：%s' % str(txt)[:80]
            if not ok:
                set_setting('lqpet_chat_err', json.dumps({'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'why': why[:200]}, ensure_ascii=False))
            if ok:
                _pet_ai_charge(LQAI.CHAT_PRICE)
                r, a = LQAI.parse_reply(txt)
                if r:
                    return r, a, 'ai', left
        r, a = LQAI.canned_reply(text, pname, hungry, dirty)
        return r, a, 'local', left


    @app.route('/family-quiz/pet/chat', methods=['POST'])
    def lqf_pet_chat():
        """孩子端 / 电脑悬浮球：和宠物聊天。{t, m, text} 或 {t, m, audio: WAV/WebM 的 base64}（先语音识别）→ {ok, heard, reply, action, left}。"""
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
        d = request.get_json(silent=True) or {}
        text = re.sub(r'\s+', ' ', str(d.get('text') or '')).strip()[:120]
        if not text and d.get('audio'):
            audio = str(d.get('audio') or '')
            mime = re.sub(r'[^a-z0-9/;=.-]', '', str(d.get('mime') or 'audio/wav'))[:40] or 'audio/wav'
            if len(audio) > 3 * 1024 * 1024:
                return _pet_api_err('说得太长啦，短一点再说一次')
            acfg = _lq_asr_cfg()
            if acfg is None or os.environ.get('OT_REGRESS'):
                return _pet_api_err('还没配语音识别，打字和我说吧')
            ok, heard, _r, _a = _lq_ai_call([{'role': 'user', 'content': [
                {'type': 'input_audio', 'input_audio': {'data': 'data:%s;base64,%s' % (mime.split(';')[0], audio)}}]}], 200, acfg, 30, 'asr')
            text = re.sub(r'\s+', ' ', str(heard or '')).strip()[:120] if ok else ''
            if not text:
                return _pet_api_err('没听清，再说一次吧')
        if not text:
            return _pet_api_err('想和我说什么呀？')
        _rs = _pet_rule_state(kid)
        if 'chat' in _rs['closed']:
            return _pet_api_err(_rs['why_of'].get('chat') or '聊天现在关着')
        reply, action, src, left = _pet_chat_reply(kid, text)
        _pet_chat_push(kid.id, 'kid', text)
        _pet_chat_push(kid.id, 'pet', reply, action)
        return jsonify(ok=True, heard=text, reply=reply, action=action, src=src, left=left)


    # —— AI 形象：物种 + 阶段 + 进化 + 皮肤 + 装扮 → 一张 3D 萌系透明底 PNG（全站缓存，同一组合只画一次）——
    def _pet_look_parts(p):
        eq = _pet_equip(p) or {}
        stage = LQP2.stage_of(p.level or 1, p.hatched, p.evolved)
        parts = {'species': p.species, 'stage': stage, 'evo': (p.evo_dir or '') if stage == 'evolved' else '',
                 'skin': eq.get('skin') or '', 'hat': eq.get('hat') or '', 'clothes': eq.get('clothes') or '', 'acc': eq.get('acc') or ''}
        return parts, LQAI.look_key(**parts)


    def _pet_look_state():
        try:
            return json.loads(get_setting('lqpet_look', '') or '{}') or {}
        except ValueError:
            return {}


    def _pet_look_url(p, cfg=None, kick=True):
        """这只宠物现在这身打扮的 AI 形象地址；还没画好返回 ''（kick=True 时顺手在后台开画，画好页面下次刷新就换上）。"""
        if p is None or not p.hatched:
            return ''
        cfg = cfg or _pet_cfg(p.owner_id)
        if not cfg.get('ai_look', True):
            return ''
        parts, key = _pet_look_parts(p)
        fp = os.path.join(PET_LOOK_DIR, key + '.png')
        if os.path.exists(fp):
            return url_for('lqf_pet_look', name=key + '.png')
        if p.species in LQP2.ART_SPECIES and not any(parts.get(k) for k in ('skin', 'hat', 'clothes', 'acc')):
            return ''                                          # v3.96 有形态插画、又没穿装扮：用插画，不花钱画 AI
        if kick and not (os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG')):
            _pet_look_kick(parts, key, cfg)
        return ''


    def _pet_look_kick(parts, key, cfg):
        st = (_pet_look_state().get(key) or {})
        if key in _PET_LOOK_BUSY or (st.get('fail_at') and time.time() - float(st['fail_at']) < 3600 * 6):
            return
        if not _pet_ai_room(cfg, LQAI.LOOK_PRICE) or _lq_asr_cfg(False) is None:
            return                                              # 没配通义 Key / 超上限：继续用程序画的形象
        _PET_LOOK_BUSY.add(key)

        def work():
            try:
                with app.app_context():
                    ok, why = _pet_look_gen(parts, key)
                    if not ok:
                        setting_json_update('lqpet_look', lambda d_: d_.__setitem__(key, {'fail_at': time.time(), 'err': why[:160]}))
            except Exception as e:                               # noqa: BLE001
                app.logger.info('[家庭打卡] AI 形象没画成：%s', str(e)[:160])
            finally:
                _PET_LOOK_BUSY.discard(key)
        threading.Thread(target=work, daemon=True).start()


    def _pet_look_gen(parts, key):
        sp = LQP2.species(parts['species'])
        outfit = [(LQP2.deco_info(parts[s]) or {}).get('name') for s in ('hat', 'clothes', 'acc') if parts.get(s)]
        skin = (LQP2.deco_info(parts['skin']) or {}).get('name') if parts.get('skin') else ''
        prompt = LQAI.look_prompt(sp, parts['stage'], parts.get('evo') or '', skin or '', [x for x in outfit if x])
        try:
            t = _lq_ds('POST', '/api/v1/services/aigc/text2image/image-synthesis', {
                'model': 'wanx2.1-t2i-turbo', 'input': {'prompt': prompt, 'negative_prompt': LQAI.LOOK_NEG},
                'parameters': {'size': '1024*1024', 'n': 1}}, is_async=True)
            o = _lq_ds_task(t['output']['task_id'], 300)
            img = ((o.get('results') or [{}])[0]).get('url')
            if not img:
                return False, '没返回图片'
            import urllib.request as _ulk
            with _ulk.urlopen(img, timeout=60) as r:
                data = r.read()
            _pet_ai_charge(LQAI.LOOK_PRICE)
            png = LQAI.cutout(data)
            os.makedirs(PET_LOOK_DIR, exist_ok=True)
            fp = os.path.join(PET_LOOK_DIR, key + '.png')
            with open(fp + '.tmp', 'wb') as f:
                f.write(png)
            os.replace(fp + '.tmp', fp)
            setting_json_update('lqpet_look', lambda d_: d_.__setitem__(key, dict(parts, ok=1, at=get_local_now().strftime('%Y-%m-%d %H:%M'), prompt=prompt[:200])))
            for _k in [x.kid_id for x in Pet.query.filter_by(species=parts['species'], is_main=True).all()]:
                _pet_bump(_k)                                    # 孩子端马上换上新形象
            db.session.commit()
            return True, '已画好'
        except Exception as e:                                   # noqa: BLE001
            return False, str(e)[:160]


    def _pet_species_looks(cfg):
        """领养页每个物种的 AI 形象（幼崽、不穿装扮）。已画好的给地址；没画好的每次最多开画 2 张（后台，全站共用，画一次永久用）。"""
        out, kicked = {}, 0
        for s in LQP2.SPECIES:
            if s['code'] in LQP2.ART_SPECIES:                  # v3.96 有形态插画的直接用第 1 形态
                out[s['code']] = _pet_art_url(s['code'], 1)
                continue
            parts = {'species': s['code'], 'stage': 'baby', 'evo': '', 'skin': '', 'hat': '', 'clothes': '', 'acc': ''}
            key = LQAI.look_key(**parts)
            if os.path.exists(os.path.join(PET_LOOK_DIR, key + '.png')):
                out[s['code']] = url_for('lqf_pet_look', name=key + '.png')
            elif kicked < 2 and cfg.get('ai_look', True) and not (os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG')):
                _pet_look_kick(parts, key, cfg)
                kicked += 1
        return out


    # —— v3.110 AI 公仔形象（lqpet_fig：截图同画风；先画物种基础形象，再「改图」加装扮 / 表情 → 始终是同一只）——
    import lqpet_fig as LQFIG  # noqa: E402
    PET_FIG_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_fig')
    _FIG = {'q': {}, 'busy': False, 'cur': None, 'stop': False}
    _FIG_LOCK = threading.Lock()
    _FIG_VARS = ('closed', 'blink', 'sad')


    def _fig_file(key, var=''):
        return os.path.join(PET_FIG_DIR, '%s%s.png' % (key, ('_' + var) if var else ''))


    # ★ 2026-11-10 现场「画图需要增加参考图案：说明、要求，根据要求画图，或者上传的图片画图」
    #   「画图需要展示出来，画的怎么样，如果不合适可以取消，目前这样无法查看，画到最后不喜欢还浪费钱了」——
    #   ① 每个孩子的宠物可以填「画图要求」+ 传一张参考图；有了就这只单独画一套（按要求 / 照着参考图画），没有就用物种的通用形象；
    #   ② 先只画一张主图给家长看（预览），家长点「满意，接着画表情」才画闭嘴 / 眨眼等（每张约 0.3 元）；不满意改要求再画，不白花钱；
    #   ③ 后台画图实时显示：正在画哪个孩子的哪一张、第几步、已经画了多久；排队的可以「取消」（正在画的这一张画完就停）。
    def _fig_ref(kid_id):
        try:
            return json.loads(get_setting('lqpet_ref:%d' % int(kid_id or 0), '') or '{}') or {}
        except ValueError:
            return {}


    def _fig_with_ref(look, p):
        r = _fig_ref(getattr(p, 'kid_id', 0))
        if r.get('h'):
            look = dict(look, ref=r['h'])
        return look


    def _fig_ref_by_hash(h):
        try:
            return (json.loads(get_setting('lqpet_refs', '') or '{}') or {}).get(h) or {}
        except ValueError:
            return {}


    def _fig_bk(look):
        """基础形象的编号：物种 + 皮肤；家长给了参考 / 要求的再带上它（这只单独一张，不和别家同物种共用）。"""
        sp = (look.get('sp') or {})
        return LQFIG.base_key(sp.get('code'), (look.get('skin') or '') + ('|ref:' + look['ref'] if look.get('ref') else ''))


    def _fig_hold():
        try:
            return json.loads(get_setting('lqpet_fig_hold', '') or '{}') or {}
        except ValueError:
            return {}


    def _turn_imgs(fv):
        """★ 2026-11-10「宠物在任何页面展示都要自己转动」：页面上让宠物转身 / 眨眼用的几张图（侧身、背面、眨眼、闭眼）。"""
        fv = fv or {}
        return {k_: fv.get(k_) or '' for k_ in ('turn', 'back', 'blink', 'closed') if fv.get(k_)}


    def _fig_url(key, var=''):
        fp = _fig_file(key, var)
        if not os.path.exists(fp):
            return ''
        return '/family-quiz/pet/fig/%s?v=%d' % (os.path.basename(fp), int(os.path.getmtime(fp)))      # 不用 url_for：后台画图线程里没有请求上下文


    @app.route('/family-quiz/pet/fig/<name>')
    def lqf_pet_fig(name):
        if not re.fullmatch(r'[0-9a-f]{20}(_(closed|blink|sad|raw|turn|back))?\.png|ref_[0-9a-f]{12}\.png|cpg_ai_[0-9a-f]{8,16}(_card|_raw|_lv[1-8])?\.png', name or ''):
            abort(404)
        fp = os.path.join(PET_FIG_DIR, name)
        if not os.path.exists(fp):
            abort(404)
        # ★ 2026-11-10「图标底色是黑色，正常应该是透明」：以前只抠白底，黑底 / 彩色底的图带着一块方块 —— 第一次被看到时按新办法重抠一遍存回去
        _ck = (name, os.path.getmtime(fp))
        if '_raw' not in name and '_card' not in name and not name.startswith('ref_') and _ck not in _FIG_RECUT:
            _FIG_RECUT.add(_ck)
            try:
                if LQAI.needs_cut(fp):
                    with open(fp, 'rb') as _f:
                        _png = LQAI.cutout(_f.read())
                    if not LQAI.needs_cut_bytes(_png):
                        with open(fp + '.tmp', 'wb') as _f:
                            _f.write(_png)
                        os.replace(fp + '.tmp', fp)
                        _FIG_RECUT.add((name, os.path.getmtime(fp)))
            except Exception:                                    # noqa: BLE001
                app.logger.exception('fig recut')
        return send_file(fp, mimetype='image/png', max_age=0 if request.args.get('v') is None else 86400 * 30)


    _FIG_RECUT = set()


    def _fig_state():
        try:
            return json.loads(get_setting('lqpet_fig', '') or '{}') or {}
        except ValueError:
            return {}


    def _fig_failed_recently(key):
        st = _fig_state().get(key) or {}
        return bool(st.get('fail_at') and time.time() - float(st['fail_at']) < 3600 * 6)


    def _fig_fetch(url):
        import urllib.request as _ulf
        with _ulf.urlopen(url, timeout=90) as r:
            return r.read()


    def _fig_t2i(prompt):
        t = _lq_ds('POST', '/api/v1/services/aigc/text2image/image-synthesis', {
            'model': LQFIG.T2I_MODEL, 'input': {'prompt': prompt, 'negative_prompt': LQFIG.NEG},
            'parameters': {'size': '1024*1024', 'n': 1, 'prompt_extend': False, 'watermark': False}}, is_async=True)
        o = _lq_ds_task(t['output']['task_id'], 300)
        img = ((o.get('results') or [{}])[0]).get('url')
        if not img:
            raise RuntimeError('没返回图片')
        _pet_ai_charge(LQFIG.T2I_PRICE)
        return _fig_fetch(img)


    def _fig_edit(raw, prompt, raw_name=''):
        """在原图上改（保持同一只）：先用通义千问改图（直接传图片）；不行再用万相改图（给公网地址）。"""
        err = ''
        try:
            d = _lq_ds('POST', '/api/v1/services/aigc/multimodal-generation/generation', {
                'model': LQFIG.EDIT_MODEL, 'input': {'messages': [{'role': 'user', 'content': [
                    {'image': 'data:image/png;base64,' + base64.b64encode(raw).decode()}, {'text': prompt}]}]},
                'parameters': {'negative_prompt': LQFIG.NEG, 'watermark': False}}, timeout=240)
            img = (((((d.get('output') or {}).get('choices') or [{}])[0].get('message') or {}).get('content') or [{}])[0]).get('image')
            if img:
                _pet_ai_charge(LQFIG.EDIT_PRICE)
                return _fig_fetch(img)
            err = str(d)[:160]
        except Exception as e:                                   # noqa: BLE001
            err = str(e)[:160]
        if raw_name or raw:
            err1 = err
            try:
                # ★ 2026-11-10：原图先传到百炼临时存储（oss://），不再让阿里回头拉本站地址（经 Cloudflare 常常 10 秒拉不下来）
                src = _lq_ds_file(raw, 'pet_%s.png' % hashlib.sha1(raw).hexdigest()[:12], _lq_model('image_edit'))
                t = _lq_ds('POST', '/api/v1/services/aigc/image2image/image-synthesis', {
                    'model': 'wanx2.1-imageedit', 'input': {'function': 'description_edit', 'prompt': prompt, 'base_image_url': src},
                    'parameters': {'n': 1, 'watermark': False}}, is_async=True)
                o = _lq_ds_task(t['output']['task_id'], 300)
                img = ((o.get('results') or [{}])[0]).get('url')
                if img:
                    _pet_ai_charge(LQFIG.EDIT_PRICE)
                    return _fig_fetch(img)
                err = '%s；万相改图没返回图片' % err1
            except Exception as e:                               # noqa: BLE001
                err = '%s；万相改图：%s' % (err1, str(e)[:160])
        raise RuntimeError('改图没成功：%s' % err)


    def _fig_save(key, var, data):
        os.makedirs(PET_FIG_DIR, exist_ok=True)
        if not var:
            with open(_fig_file(key, 'raw') + '.tmp', 'wb') as f:
                f.write(data)
            os.replace(_fig_file(key, 'raw') + '.tmp', _fig_file(key, 'raw'))
        png = LQAI.cutout(data)
        fp = _fig_file(key, var)
        with open(fp + '.tmp', 'wb') as f:
            f.write(png)
        os.replace(fp + '.tmp', fp)


    def _fig_room(cfg, n=1):
        return bool(cfg.get('ai_look', True)) and _pet_ai_room(cfg, LQFIG.EDIT_PRICE * n) and _lq_asr_cfg(False) is not None


    def _fig_run(job, cfg):
        """一件活：保证物种基础形象 →（有装扮）改出这一身 → 要的表情变体。每一步都先看本月额度。"""
        look = job['look']
        sp = (look.get('sp') or {})
        code, skin = sp.get('code'), look.get('skin') or ''
        bk = _fig_bk(look)

        def step(t):
            with _FIG_LOCK:
                if _FIG.get('cur') is not None:
                    _FIG['cur']['step'] = t
            if _FIG.get('stop'):
                raise RuntimeError('家长取消了')
        if not os.path.exists(_fig_file(bk, 'raw')):
            if not _fig_room(cfg):
                return False, '本月 AI 额度不够'
            prompt = LQFIG.base_prompt(code, LQP2.species(code)['name'], skin, LQP2.species(code)['tier'] == 'myth')
            ref = _fig_ref_by_hash(look.get('ref')) if look.get('ref') else {}
            if ref.get('text'):
                prompt += '家长的要求（一定照做）：%s。' % ref['text']
            rimg = os.path.join(PET_FIG_DIR, 'ref_%s.png' % look['ref']) if ref.get('img') else ''
            plain = _fig_bk(dict(look, skin=''))
            if skin and plain != bk:
                # ★ 2026-11-10「升级之后怎么跟原先的不一样，越来越丑」：换皮肤的形态原来重新文生图 —— 画出来是另一只猫（花色、脸型都变了）。
                #   改成在这只原来的样子上只换毛色（没有原来的就先画原来的），保证一直是同一只
                if not os.path.exists(_fig_file(plain, 'raw')):
                    _r0, _w0 = _fig_run(dict(job, look=dict(look, skin=''), base_only=True, vars=()), cfg)
                    if not _r0:
                        return _r0, _w0
                step('在原来的样子上换毛色')
                with open(_fig_file(plain, 'raw'), 'rb') as f:
                    _fig_save(bk, '', _fig_edit(f.read(), '把这个角色的毛色换成%s，其它（脸、眼睛、身形、姿势、画风）都不变，还是同一只。' % LQFIG.color_word(skin) + LQFIG.KEEP))
            elif rimg and os.path.exists(rimg):
                step('照着家长传的参考图画基础形象')
                with open(rimg, 'rb') as f:
                    _fig_save(bk, '', _fig_edit(f.read(), '参考这张图里的角色（样子、颜色、特征），画成下面这样的公仔：' + prompt))
            else:
                step('画基础形象' + ('（按家长的要求）' if ref.get('text') else ''))
                _fig_save(bk, '', _fig_t2i(prompt))
        if job.get('base_only'):
            return True, ''
        lk = LQFIG.look_key(look)
        ep = LQFIG.edit_prompt(look.get('wear') or {})
        if not os.path.exists(_fig_file(lk, 'raw')):
            if not ep:
                import shutil as _shf
                os.makedirs(PET_FIG_DIR, exist_ok=True)
                _shf.copyfile(_fig_file(bk, 'raw'), _fig_file(lk, 'raw'))
                _shf.copyfile(_fig_file(bk), _fig_file(lk))
            else:
                if not _fig_room(cfg):
                    return False, '本月 AI 额度不够'
                step('在基础形象上穿上现在的装扮')
                with open(_fig_file(bk, 'raw'), 'rb') as f:
                    raw = f.read()
                _fig_save(lk, '', _fig_edit(raw, ep, os.path.basename(_fig_file(bk, 'raw'))))
        for v in job.get('vars') or ():
            if os.path.exists(_fig_file(lk, v)):
                continue
            if _fig_hold().get(lk):                              # 预览还没被家长认可：先不画表情（省钱）
                break
            step({'closed': '画说话（闭嘴）的表情', 'blink': '画眨眼 / 睡觉的表情', 'sad': '画难过的表情',
                  'turn': '画侧面（转圈用）', 'back': '画背面（转圈用）'}.get(v, '画表情'))
            if not _fig_room(cfg):
                return False, '本月 AI 额度不够'
            with open(_fig_file(lk, 'raw'), 'rb') as f:
                raw = f.read()
            data = _fig_edit(raw, LQFIG.VARIANTS[v] + ('' if v in LQFIG.TURN_VARS else LQFIG.KEEP), os.path.basename(_fig_file(lk, 'raw')))
            os.makedirs(PET_FIG_DIR, exist_ok=True)
            fp = _fig_file(lk, v)
            png = LQAI.cutout(data)
            with open(fp + '.tmp', 'wb') as f:
                f.write(png)
            os.replace(fp + '.tmp', fp)
        return True, ''


    def _fig_want(look, owner_id, vars_=(), prio=5, base_only=False, who=''):
        """排进画图队列（同一套只排一次；一次只画一张，后台慢慢画，画好孩子端下次刷新就换上）。"""
        if os.environ.get('OT_REGRESS') or os.environ.get('ORDER_TRACKER_NO_BG') or os.environ.get('LQ_NO_JOBS') == '1':
            return
        jk = (LQFIG.base_key((look.get('sp') or {}).get('code'), look.get('skin') or '') if base_only else LQFIG.look_key(look)) + '|' + ','.join(vars_)
        if _fig_failed_recently(jk):
            return
        with _FIG_LOCK:
            old = _FIG['q'].get(jk)
            if old is None or old['prio'] > prio:
                _FIG['q'][jk] = {'look': look, 'vars': tuple(vars_), 'prio': prio, 'base_only': base_only, 'owner': owner_id,
                                 'who': who or ((old or {}).get('who') or '')}
            if _FIG['busy']:
                return
            _FIG['busy'] = True

        def work():
            try:
                while True:
                    with _FIG_LOCK:
                        if not _FIG['q']:
                            _FIG['busy'] = False
                            return
                        k = min(_FIG['q'], key=lambda x: _FIG['q'][x]['prio'])
                        job = _FIG['q'].pop(k)
                        _FIG['stop'] = False
                        _FIG['cur'] = {'k': k, 'who': job.get('who') or '', 'step': '准备', 't0': time.time(), 'lk': LQFIG.look_key(job['look']),
                                       'what': '基础形象' if job.get('base_only') else ('主图 + 表情' if job.get('vars') else '主图')}
                    try:
                        with app.app_context():
                            ok, why = _fig_run(job, _pet_cfg(job['owner']))
                            if not ok:
                                setting_json_update('lqpet_fig', lambda d_: d_.__setitem__(k, {'fail_at': time.time(), 'err': why[:160]}))
                            else:
                                for _kid in _pet_kids(job['owner']):
                                    _pet_bump(_kid.id)                  # 孩子端马上换上新形象
                            db.session.commit()
                    except Exception as e:                       # noqa: BLE001
                        app.logger.info('[家庭打卡] AI 公仔形象没画成：%s', str(e)[:200])
                        try:
                            with app.app_context():
                                setting_json_update('lqpet_fig', lambda d_: d_.__setitem__(k, {'fail_at': time.time(), 'err': str(e)[:160]}))
                                db.session.commit()
                        except Exception:                        # noqa: BLE001
                            pass
            finally:
                with _FIG_LOCK:
                    _FIG['busy'] = False
                    _FIG['cur'] = None
        threading.Thread(target=work, daemon=True).start()


    def _fig_view(look, owner_id, cfg, kick=True, main=True):
        """这一身的 AI 公仔图（img = 现在该显示的表情；closed / blink 用来做说话、眨眼）。没画好的排队去画。"""
        lk = LQFIG.look_key(look)
        v = LQFIG.variant_for(look)
        r = {'img': _fig_url(lk), 'closed': _fig_url(lk, 'closed'), 'blink': _fig_url(lk, 'blink'), 'sad': _fig_url(lk, 'sad'),
             'turn': _fig_url(lk, 'turn'), 'back': _fig_url(lk, 'back'), 'key': lk}
        want = ('closed', 'blink') + (('sad',) if v == 'sad' else ()) + LQFIG.TURN_VARS if main else ()
        r['hold'] = bool(_fig_hold().get(lk))
        if r['hold']:                                            # 家长还没看预览：只要主图，表情先不画
            want = ()
        if r['img'] and v and r.get(v):
            r['img'] = r[v]
        miss = (not r['img']) or any(not r.get(x) for x in want)
        r['busy'] = bool(miss and cfg.get('ai_look', True))
        if kick and miss and cfg.get('ai_look', True):
            _fig_want(look, owner_id, want, 0 if main else 3)
        return r


    def _fig_base_url(code, skin=''):
        return _fig_url(LQFIG.base_key(code, skin))


    # —— v3.110 3D 形象拍照缓存（孩子端网页画好 3D 后传一张 PNG 上来；电脑锁屏右下角、家长端用同一张，不用服务器画 3D）——
    PET3D_DIR = os.path.join(INSTANCE, 'pet3d')


    def _pet3d_key(look):
        return hashlib.sha1(json.dumps(look, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()[:20]


    def _pet3d_path(key):
        return os.path.join(PET3D_DIR, key + '.png') if re.fullmatch(r'[0-9a-f]{20}', key or '') else ''


    @app.route('/family-quiz/pet/snap', methods=['POST'])
    def lqf_pet_snap():
        """孩子端把当前主宠的 3D 照片传上来（只认当前主宠这身打扮的编号；重新编码成 PNG、限 512 像素）。"""
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            abort(403)
        p = _pet_main(kid.id)
        d = request.get_json(silent=True) or {}
        if p is None or not p.hatched:
            return jsonify(ok=False, error='还没有孵化的宠物')
        key = _pet3d_key(_pet_view(p, _pet_rest_now(kid.owner_id, kid.name))['look3d'])
        if d.get('key') != key:
            return jsonify(ok=False, error='打扮已经变了，刷新后再传')
        raw = str(d.get('png') or '')
        if not raw.startswith('data:image/png;base64,') or len(raw) > 1500000:
            return jsonify(ok=False, error='图片不对')
        try:
            from PIL import Image as _Ip
            im = _Ip.open(io.BytesIO(base64.b64decode(raw.split(',', 1)[1]))).convert('RGBA')
            im.thumbnail((512, 512))
            os.makedirs(PET3D_DIR, exist_ok=True)
            fp = _pet3d_path(key)
            im.save(fp + '.tmp', 'PNG')
            os.replace(fp + '.tmp', fp)
        except Exception as e:                                   # noqa: BLE001
            return jsonify(ok=False, error='图片读不出来：%s' % str(e)[:80])
        return jsonify(ok=True)


    # —— v3.96 8 级形态插画（2026-10-24「打卡宠物根据 class-pet-garden 优化」「图标很好看，会展示每个等级的样子，首先要让孩子有趣、会来打卡」）——
    PET_ART_DIR = os.path.join(BASE_DIR, 'static', 'pets')


    def _pet_art_url(code, tier):
        if code not in LQP2.ART_SPECIES or not os.path.exists(os.path.join(PET_ART_DIR, code, 'lv%d.webp' % int(tier))):
            return ''
        return url_for('static', filename='pets/%s/lv%d.webp' % (code, int(tier)))


    def _pet_art_view(p):
        """宠物现在的形态插画 + 8 个形态 + 下一个形态在几级。没有插画的物种返回 {}。"""
        if p is None or p.species not in LQP2.ART_SPECIES:
            return {}
        t = LQP2.art_tier(p.level or 1, p.evolved)
        nx = LQP2.art_next(p.level or 1, p.evolved)
        forms = [{'tier': i, 'name': LQP2.ART_TIER_NAMES[i - 1], 'level': LQP2.ART_TIER_LEVELS[i - 1], 'url': _pet_art_url(p.species, i)} for i in range(1, 9)]
        return {'art': _pet_art_url(p.species, t) if p.hatched else '', 'art_tier': t, 'art_tier_name': LQP2.ART_TIER_NAMES[t - 1], 'forms': forms,
                'art_next': ({'tier': nx[0], 'level': nx[1], 'name': LQP2.ART_TIER_NAMES[nx[0] - 1], 'url': _pet_art_url(p.species, nx[0])} if nx else None)}


    @app.route('/family-quiz/pet/look/<name>')
    def lqf_pet_look(name):
        if not re.fullmatch(r'[0-9a-f]{16}\.png', name or ''):
            abort(404)
        fp = os.path.join(PET_LOOK_DIR, name)
        if not os.path.exists(fp):
            abort(404)
        return send_file(fp, mimetype='image/png', max_age=86400 * 30)


    # —— 精彩瞬间：孩子端用画布把洗澡 / 喂食 / 玩耍 / 跳舞 / 读书 录成几秒小视频，传上来存着（孩子相册 + 家长端「AI 宠物」页看）——
    def _pet_moments(kid_id):
        try:
            return json.loads(get_setting('lqpet_moments:%d' % kid_id, '') or '[]') or []
        except ValueError:
            return []


    def _pet_moment_view(kid, m):
        return dict(m, url=url_for('lqf_pet_moment_file', kid_id=kid.id, name=m['file']), label=LQAI.MOMENT_KINDS.get(m.get('kind'), ('✨', '精彩瞬间'))[1])


    @app.route('/family-quiz/pet/moment', methods=['POST'])
    def lqf_pet_moment_up():
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            kid_t = request.form.get('t')
            if kid_t:
                dev = _lq_web_dev(kid_t)
                mem = (request.form.get('m') or '').strip()
                kid = _lq_kid(dev.owner_id, mem, create=False) if dev is not None and mem else None
            if kid is None:
                return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
        cfg = _pet_cfg(kid.owner_id)
        if not cfg.get('moments', True):
            return _pet_api_err('爸爸妈妈关掉了精彩瞬间')
        f = request.files.get('file')
        kind = (request.form.get('kind') or 'play').strip()
        if f is None or kind not in LQAI.MOMENT_KINDS:
            return _pet_api_err('没收到视频')
        data = f.read(LQAI.MOMENT_MAX_BYTES + 1)
        if not data or len(data) > LQAI.MOMENT_MAX_BYTES:
            return _pet_api_err('视频太大了')
        head = data[:16]
        ext = 'mp4' if b'ftyp' in head else ('webm' if head[:4] == b'\x1a\x45\xdf\xa3' else '')
        if not ext:
            return _pet_api_err('不是视频文件')
        d = os.path.join(PET_MOMENT_DIR, str(kid.id))
        os.makedirs(d, exist_ok=True)
        name = '%s_%s_%s.%s' % (get_local_now().strftime('%Y%m%d%H%M%S'), kind, secrets.token_hex(3), ext)
        with open(os.path.join(d, name), 'wb') as fo:
            fo.write(data)
        p = _pet_main(kid.id)
        try:
            secs = max(1, min(60, int(float(request.form.get('secs') or 0))))
        except ValueError:
            secs = 0
        item = {'file': name, 'kind': kind, 'at': get_local_now().strftime('%Y-%m-%d %H:%M'), 'secs': secs,
                'title': LQAI.moment_title(kind, (p.name if p else '') or ''), 'size': len(data)}
        lst = _pet_moments(kid.id)
        lst.append(item)
        for old in lst[:-LQAI.MOMENT_KEEP]:
            try:
                os.remove(os.path.join(d, old['file']))
            except OSError:
                pass
        lst = lst[-LQAI.MOMENT_KEEP:]
        set_setting('lqpet_moments:%d' % kid.id, json.dumps(lst, ensure_ascii=False))
        return jsonify(ok=True, moment=_pet_moment_view(kid, item), n=len(lst))


    @app.route('/family-quiz/pet/moments')
    def lqf_pet_moments():
        kid, _dev = _pet_kid_ctx()
        if kid is None:
            return _pet_api_err('认不出是谁（链接失效或没选孩子）', 403)
        return jsonify(ok=True, items=[_pet_moment_view(kid, m) for m in reversed(_pet_moments(kid.id))])


    @app.route('/family-quiz/pet/moment/<int:kid_id>/<name>')
    def lqf_pet_moment_file(kid_id, name):
        kid, _dev = _pet_kid_ctx()
        if kid is None or kid.id != kid_id:
            if not (current_user.is_authenticated and (current_user.has_perm('lqfam.view') or current_user.role == 'admin')):
                return ('', 403)
            k2 = db.session.get(LqKid, kid_id)
            if k2 is None or not (k2.owner_id == current_user.id or _lq_all()):
                return ('', 403)
        if not re.fullmatch(r'[0-9]{14}_[a-z]+_[0-9a-f]{6}\.(webm|mp4)', name or ''):
            abort(404)
        fp = os.path.join(PET_MOMENT_DIR, str(kid_id), name)
        if not os.path.exists(fp):
            abort(404)
        return send_file(fp, mimetype='video/mp4' if name.endswith('.mp4') else 'video/webm', conditional=True, max_age=86400)


    def _pet_ai_admin(oid, kids, cfg):
        """家长端「AI 宠物」页：每个孩子的精彩瞬间、最近聊天、今天聊了几句；本月花费。"""
        out = []
        for k in kids:
            p = _pet_main(k.id)
            out.append({'kid': k, 'moments': [_pet_moment_view(k, m) for m in reversed(_pet_moments(k.id))][:24],
                        'chat': list(reversed(_pet_chat_log(k.id)))[:60], 'chat_today': _pet_chat_count(k.id),
                        'look': '', 'pet': p})
            if p is not None and p.hatched:                        # v3.110 AI 公仔形象：三张图 + 现在穿着（和 3D、发给 AI 的同一份清单）
                _lk = _pet_view(p)['look3d']
                out[-1]['fig'] = _fig_view(_lk, oid, cfg, kick=False)
                out[-1]['ref'] = _fig_ref(k.id)
                out[-1]['look'] = out[-1]['fig'].get('img') or ''
                out[-1]['wear'] = LQFIG.wear_words(_lk.get('wear') or {}, _lk.get('wear', {}).get('evo', {}).get('s', '') if isinstance(_lk.get('wear', {}).get('evo'), dict) else '')
                out[-1]['form'] = '第 %d 个样子 · %s' % (_lk['form'], LQP2.ART_TIER_NAMES[_lk['form'] - 1])
        _m, spent = _pet_ai_spent()
        try:
            _ce = json.loads(get_setting('lqpet_chat_err', '') or '{}')
        except ValueError:
            _ce = {}
        for r in out:
            r['chat_err'] = _ce
        return out, spent


    def _fig_admin_status():
        """后台「AI 公仔形象」：Key 能不能用、画好几张、还在排几件、最近失败原因。"""
        n = 0
        if os.path.isdir(PET_FIG_DIR):
            n = len([f for f in os.listdir(PET_FIG_DIR) if f.endswith('.png') and not f.endswith('_raw.png')])
        st = _fig_state()
        fails = sorted([dict(v, k=k) for k, v in st.items() if isinstance(v, dict) and v.get('fail_at')], key=lambda x: -float(x['fail_at']))
        with _FIG_LOCK:
            q = len(_FIG['q'])
            cur = dict(_FIG['cur']) if _FIG.get('cur') else None
            waiting = [{'who': j.get('who') or '', 'what': '基础形象' if j.get('base_only') else ('主图 + 表情' if j.get('vars') else '主图')}
                       for _k, j in sorted(_FIG['q'].items(), key=lambda x: x[1]['prio'])][:8]
        if cur:
            cur['secs'] = int(time.time() - cur.get('t0', time.time()))
        return {'key_ok': _lq_asr_cfg(False) is not None, 'done': n, 'queue': q, 'busy': _FIG['busy'], 'cur': cur, 'waiting': waiting,
                'fail': (fails[0].get('err') or '') if fails else '', 'fail_at': (datetime.fromtimestamp(float(fails[0]['fail_at'])).strftime('%m-%d %H:%M') if fails else '')}


    # ═══════════════ v3.91.0 电脑端朗读用通义真人音（2026-10-24 现场「英语读题不清楚，朗读题目的时候也是一样」）═══════════════
    #   原因：电脑端用 Windows 自带语音（System.Speech）—— 中文版 Windows 常常只装了中文语音「慧慧」，英语单词也拿中文语音念，含糊不清。
    #   现在：电脑端把要读的话发过来，这里用 qwen3-tts-flash（Cherry，中英文都清楚）合成 WAV；全站按「文字 + 语种」缓存，同一句只合成一次，
    #   电脑端也缓存在本机，第二次点立刻读。没配通义 Key / 超上限 / 出错 → 回 204，电脑端退回 Windows 语音。
    LQ_TTS_DIR = os.path.join(LQ_MEDIA_DIR, 'tts')
    LQ_TTS_DAILY = 3000                                          # 每台电脑每天最多新合成 3000 句（缓存命中不算）


    @app.route('/api/lockquiz/tts', methods=['POST'])
    def api_lockquiz_tts():
        dev = _lq_device_auth()
        if dev is None:
            return jsonify(ok=False, error='设备未配对或密钥不对'), 401
        d = request.get_json(silent=True) or {}
        fp = _lq_tts_file(d.get('text'), d.get('lang'), 'lq_tts_n:%d' % dev.id)
        if not fp:
            return ('', 204)
        return send_file(fp, mimetype='audio/wav', max_age=86400 * 30)


    def _lq_tts_file(text, lang_code, limit_key):
        """通义真人音合成 + 全站缓存（同一句只合成一次）。没 Key / 超当天上限 / 出错 → None。电脑端朗读、网页听写共用。"""
        text = no_emoji(re.sub(r'\s+', ' ', str(text or '')).strip())[:300]
        lang = {'en': 'English', 'zh': 'Chinese'}.get(str(lang_code or ''), 'Auto')
        if not text:
            return None
        import hashlib as _hlt
        h = _hlt.sha1(('v1|%s|%s' % (lang, text)).encode('utf-8')).hexdigest()[:24]
        fp = os.path.join(LQ_TTS_DIR, h[:2], h + '.wav')
        if not os.path.exists(fp):
            if os.environ.get('OT_REGRESS') or _lq_asr_cfg(False) is None:
                return None
            got = {}
            _day = get_local_now().strftime('%Y-%m-%d')
            setting_json_update(limit_key, lambda d_: got.update(n=(int(d_.get('n') or 0) if d_.get('day') == _day else 0))
                                or d_.update(day=_day, n=got['n'] + 1))
            if got.get('n', 0) >= LQ_TTS_DAILY:
                return None
            try:
                r = _lq_ds('POST', '/api/v1/services/aigc/multimodal-generation/generation',
                           {'model': 'qwen3-tts-flash', 'input': {'text': text, 'voice': 'Cherry', 'language_type': lang}})
                url = ((r.get('output') or {}).get('audio') or {}).get('url')
                if not url:
                    return None
                import urllib.request as _ult
                with _ult.urlopen(url, timeout=20) as rr_:
                    data = rr_.read()
                if data[:4] != b'RIFF':
                    return None
                os.makedirs(os.path.dirname(fp), exist_ok=True)
                with open(fp + '.tmp', 'wb') as f:
                    f.write(data)
                os.replace(fp + '.tmp', fp)
            except Exception:                                    # noqa: BLE001
                return None
        return fp


    # —— 节日 AI 生图（PRD 3.9）：节前 30 天用通义万相生成当年节日宠物屋背景；与往年同节日比对，太像重画；
    #    每个节日 ≤ 20 元、全年 ≤ 200 元；没配 Key / 超预算 / 失败 → 用模板配色兜底（一定有新东西）——
    PET_FEST_DIR = os.path.join(os.path.dirname(LQF_MEDIA), 'pet_fest')
    PET_FEST_PRICE = 0.14                                        # 万相文生图 元 / 张
    PET_FEST_CAP_ONE, PET_FEST_CAP_YEAR = 20.0, 200.0


    def _pet_fest_art_state():
        try:
            return json.loads(get_setting('lqpet_fest_art', '') or '{}') or {}
        except ValueError:
            return {}


    def _pet_fest_art_key(code, year, seed=0):
        return '%s.%d.%d' % (code, int(year), int(seed or 0))


    def _pet_fest_art_url(code, year, seed=0):
        st = _pet_fest_art_state().get(_pet_fest_art_key(code, year, seed)) or {}
        if st.get('status') == 'ok' and st.get('file') and os.path.exists(os.path.join(PET_FEST_DIR, st['file'])):
            return url_for('lqf_fest_art', name=st['file'])
        return ''


    def _ahash(path):
        from PIL import Image
        im = Image.open(path).convert('L').resize((8, 8))
        px = list(im.getdata())
        avg = sum(px) / 64.0
        return ''.join('1' if p > avg else '0' for p in px)


    def _pet_fest_art_gen(code, year, seed=0):
        """生成一张节日宠物屋背景。返回 (ok, 说明)。"""
        key = _pet_fest_art_key(code, year, seed)
        st_all = _pet_fest_art_state()
        one = st_all.get(key) or {}
        if one.get('status') == 'ok':
            return True, '已有'
        spent_year = sum(float(v.get('cost') or 0) for k, v in st_all.items() if isinstance(v, dict) and k.split('.')[1:2] == [str(year)])
        if float(one.get('cost') or 0) + PET_FEST_PRICE > PET_FEST_CAP_ONE or spent_year + PET_FEST_PRICE > PET_FEST_CAP_YEAR:
            setting_json_update('lqpet_fest_art', lambda d_: d_.setdefault(key, {}).update(status='over_budget'))
            return False, '超预算，用模板兜底'
        name = '生日' if code == 'birthday' else (LQP2.FEST.get(code) or (0, code))[1]
        zod = LQP2.zodiac(year)
        themes = {'spring': '红灯笼、春联、烟花、年夜饭', 'lantern': '花灯、汤圆、月亮', 'dragonboat': '龙舟、粽子、河边', 'midautumn': '圆月、玉兔、月饼、桂花',
                  'winter': '雪花、饺子、暖炉', 'newyear': '烟花、彩带、气球', 'children': '气球、彩旗、游乐园', 'national': '红旗、烟花、城市夜景',
                  'school': '书包、课桌、校门', 'teacher': '鲜花、黑板、爱心', 'labor': '小花园、工具、阳光', 'halloween': '南瓜灯、星空（不吓人）',
                  'christmas': '圣诞树、雪人、礼物', 'examend': '书本、星星、暑假海边', 'birthday': '生日蛋糕、气球、彩带'}.get(code, '彩带、星星')
        tries = int(one.get('tries') or 0)
        prompt = ('儿童绘本风格的可爱房间背景插画，%d年%s主题（%s年），元素：%s。马卡龙柔和配色、圆润线条、温馨明亮，'
                  '画面下方三分之一是地板，中间留空（放宠物），没有文字、没有人物、没有动物。第%d版。') % (year, name, zod, themes, tries + int(seed or 0) + 1)
        try:
            t = _lq_ds('POST', '/api/v1/services/aigc/text2image/image-synthesis', {
                'model': 'wanx2.1-t2i-turbo', 'input': {'prompt': prompt, 'negative_prompt': '文字, 水印, 恐怖, 暴力, 真人'},
                'parameters': {'size': '1280*720', 'n': 1}}, is_async=True)
            o = _lq_ds_task(t['output']['task_id'], 300)
            img = ((o.get('results') or [{}])[0]).get('url')
            if not img:
                raise RuntimeError('没返回图片')
            import urllib.request as _ufa
            os.makedirs(PET_FEST_DIR, exist_ok=True)
            fn = '%s_%d_%d_%d.png' % (code, year, int(seed or 0), tries)
            with _ufa.urlopen(img, timeout=60) as r, open(os.path.join(PET_FEST_DIR, fn), 'wb') as f:
                f.write(r.read())
        except Exception as e:                                   # noqa: BLE001
            _err = str(e)[:200]
            setting_json_update('lqpet_fest_art', lambda d_: d_.setdefault(key, {}).update(status='failed', err=_err))
            return False, '生成失败，用模板兜底'
        # 质检：和往年同节日比，太像就重画（最多 3 次）
        sim = None
        prev = [v for k, v in st_all.items() if isinstance(v, dict) and k.startswith(code + '.') and k != key and v.get('status') == 'ok' and v.get('hash')]
        hsh = _ahash(os.path.join(PET_FEST_DIR, fn))
        if prev:
            sim = max(sum(1 for a, b in zip(hsh, v['hash']) if a == b) / 64.0 for v in prev)
        too_close = sim is not None and sim > 0.9 and tries < 2
        setting_json_update('lqpet_fest_art', lambda d_: d_.setdefault(key, {}).update(
            status='retry' if too_close else 'ok', file=fn, hash=hsh, sim=sim, tries=tries + 1, prompt=prompt[:300],
            cost=round(float((d_.get(key) or {}).get('cost') or 0) + PET_FEST_PRICE, 2), at=get_local_now().strftime('%Y-%m-%d %H:%M')))
        if too_close:
            return _pet_fest_art_gen(code, year, seed)
        return True, '已生成'


    def _pet_fest_art_tick(now=None):
        """每天 03:00 后：节前 30 天内的节日（任一家开着节日 AI 生图）还没有背景的，生成一张。每天最多 3 张。"""
        now = now or get_local_now()
        if now.strftime('%H:%M') < '03:00':
            return 0
        got = {}
        setting_json_update('lqpet_fest_art_day', lambda d_, _k=now.strftime('%Y-%m-%d'): got.update(first=d_.get('day') != _k) or d_.update(day=_k))
        if not got.get('first'):
            return 0
        todo = {}
        for oid in [x[0] for x in db.session.query(Pet.owner_id).distinct().all()]:
            cfg = _pet_cfg(oid)
            if not cfg.get('fest_ai', True):
                continue
            for y in (now.year, now.year + 1):
                for f in LQP2.fest_year_list(y, cfg.get('festivals') or {}, cfg.get('fest_seeds') or {}, cfg.get('exam_end') or []):
                    dd = (datetime.strptime(f['date'], '%Y-%m-%d').date() - now.date()).days
                    if f['on'] and -LQP2.FEST_WINDOW <= dd <= 30:
                        todo[_pet_fest_art_key(f['code'], f['year'], f['seed'])] = (f['code'], f['year'], f['seed'])
        n = 0
        st = _pet_fest_art_state()
        for k, (c, y, sd) in sorted(todo.items()):
            if (st.get(k) or {}).get('status') in ('ok', 'over_budget') or n >= 3:
                continue
            _pet_fest_art_gen(c, y, sd)
            n += 1
        return n


    @app.route('/family-quiz/pet/fest-art/<name>')
    def lqf_fest_art(name):
        if not re.fullmatch(r'[a-z]+_\d{4}_\d+_\d+\.png', name or ''):
            abort(404)
        fp = os.path.join(PET_FEST_DIR, name)
        if not os.path.exists(fp):
            abort(404)
        return send_file(fp, mimetype='image/png', max_age=86400 * 30)




    # ═══════ 独立运行需要的部分（登录 / 账号 / 设置 / CRM 对接 / 换服务器地址 / 后台任务）在 lq_sys.py ═══════
    import lq_sys  # noqa: E402,F401
    lq_sys.boot()

    # ═══════════════ 知序 AI 班级宠物积分中心（V0.2）═══════════════

    # 回写到 lq_app 命名空间保持向后兼容
    ctx['lqf_kid'] = lqf_kid
    ctx['lqf_kid_bye'] = lqf_kid_bye
    ctx['lqf_pet_state'] = lqf_pet_state
    ctx['_pet_rules'] = _pet_rules
    ctx['_pet_rule_state'] = _pet_rule_state
    ctx['_pet_rule_reward'] = _pet_rule_reward
    ctx['_pet_penalty_map'] = _pet_penalty_map
    ctx['_pet_sleep_times'] = _pet_sleep_times
    ctx['_pet_emotion'] = _pet_emotion
    ctx['_pet_play_count'] = _pet_play_count
    ctx['_pet_play_board'] = _pet_play_board
    ctx['_pet_play_together'] = _pet_play_together
    ctx['lqf_pet_act'] = lqf_pet_act
    ctx['lqf_shop_items'] = lqf_shop_items
    ctx['lqf_shop_orders'] = lqf_shop_orders
    ctx['lqf_shop_img'] = lqf_shop_img
    ctx['lqf_draft_img'] = lqf_draft_img
    ctx['lqf_voucher'] = lqf_voucher
    ctx['lqf_wallpaper'] = lqf_wallpaper
    ctx['lqf_pet_preview'] = lqf_pet_preview
    ctx['_pet_cutout'] = _pet_cutout
    ctx['_pet_square'] = _pet_square
    ctx['_pet_anim_strip'] = _pet_anim_strip
    ctx['lqf_pet_png'] = lqf_pet_png
    ctx['_pet_grow_card'] = _pet_grow_card
    ctx['_pet_device_view'] = _pet_device_view
    ctx['lqf_wall_page'] = lqf_wall_page
    ctx['lqf_wall'] = lqf_wall
    ctx['_praise_give'] = _praise_give
    ctx['_praise_revoke'] = _praise_revoke
    ctx['_pet_daily_stat'] = _pet_daily_stat
    ctx['_lqf_guard'] = _lqf_guard
    ctx['_lqf_can'] = _lqf_can
    ctx['_lqf_owner'] = _lqf_owner
    ctx['_lqf_kid'] = _lqf_kid
    ctx['lqf_pet'] = lqf_pet
    ctx['_lqf_pet_post'] = _lqf_pet_post
    ctx['lqf_shop'] = lqf_shop
    ctx['_lqf_shop_post'] = _lqf_shop_post
    ctx['_lqf_shop_upload'] = _lqf_shop_upload
    ctx['_lqf_save_img'] = _lqf_save_img
    ctx['_lqf_ai_recognize'] = _lqf_ai_recognize
    ctx['_ai_call_vision'] = _ai_call_vision
    ctx['_lqf_export'] = _lqf_export
    ctx['lqf_shop_library'] = lqf_shop_library
    ctx['_lqf_period'] = _lqf_period
    ctx['_lqf_report_rows'] = _lqf_report_rows
    ctx['lqf_report'] = lqf_report
    ctx['_lqf_daily_report'] = _lqf_daily_report
    ctx['_lqf_daily_report_tick'] = _lqf_daily_report_tick
    ctx['_pet_defer'] = _pet_defer
    ctx['_pet_flush_deferred'] = _pet_flush_deferred
    ctx['_pet_from_quiz'] = _pet_from_quiz
    ctx['_pet_from_checkin'] = _pet_from_checkin
    ctx['_pet_fest_cfg'] = _pet_fest_cfg
    ctx['_pet_festivals'] = _pet_festivals
    ctx['_pet_fest_task_progress'] = _pet_fest_task_progress
    ctx['_pet_fest_gift'] = _pet_fest_gift
    ctx['_pet_counts'] = _pet_counts
    ctx['_pet_check_badges'] = _pet_check_badges
    ctx['_pet_evolve'] = _pet_evolve
    ctx['_pet_furnish'] = _pet_furnish
    ctx['_pet_ai_line'] = _pet_ai_line
    ctx['_pet_weekly_build'] = _pet_weekly_build
    ctx['_pet_weekly_tick'] = _pet_weekly_tick
    ctx['_pet_sound_view'] = _pet_sound_view
    ctx['_pet_sound_set'] = _pet_sound_set
    ctx['_pet_frames'] = _pet_frames
    ctx['_pet_book'] = _pet_book
    ctx['_pet_difficulty_tick'] = _pet_difficulty_tick
    ctx['_shop_price_calibrate'] = _shop_price_calibrate
    ctx['_shop_price_tick'] = _shop_price_tick
    ctx['lqf_pet_frame'] = lqf_pet_frame
    ctx['_pet_wp_sig'] = _pet_wp_sig
    ctx['lqf_pet_sound'] = lqf_pet_sound
    ctx['_pet_sport_target'] = _pet_sport_target
    ctx['_pet_wait_change'] = _pet_wait_change
    ctx['_lqf_year_ago'] = _lqf_year_ago
    ctx['_pet_remind'] = _pet_remind
    ctx['_pet_mp_notice'] = _pet_mp_notice
    ctx['_pet_tts_call'] = _pet_tts_call
    ctx['lqf_pet_say'] = lqf_pet_say
    ctx['_pet_ai_spent'] = _pet_ai_spent
    ctx['_pet_ai_charge'] = _pet_ai_charge
    ctx['_pet_ai_room'] = _pet_ai_room
    ctx['_pet_chat_log'] = _pet_chat_log
    ctx['_pet_chat_push'] = _pet_chat_push
    ctx['_pet_chat_count'] = _pet_chat_count
    ctx['_pet_chat_reply'] = _pet_chat_reply
    ctx['lqf_pet_chat'] = lqf_pet_chat
    ctx['_pet_look_parts'] = _pet_look_parts
    ctx['_pet_look_state'] = _pet_look_state
    ctx['_pet_look_url'] = _pet_look_url
    ctx['_pet_look_kick'] = _pet_look_kick
    ctx['_pet_look_gen'] = _pet_look_gen
    ctx['_pet_species_looks'] = _pet_species_looks
    ctx['_fig_file'] = _fig_file
    ctx['_fig_ref'] = _fig_ref
    ctx['_fig_with_ref'] = _fig_with_ref
    ctx['_fig_ref_by_hash'] = _fig_ref_by_hash
    ctx['_fig_bk'] = _fig_bk
    ctx['_fig_hold'] = _fig_hold
    ctx['_turn_imgs'] = _turn_imgs
    ctx['_fig_url'] = _fig_url
    ctx['lqf_pet_fig'] = lqf_pet_fig
    ctx['_fig_state'] = _fig_state
    ctx['_fig_failed_recently'] = _fig_failed_recently
    ctx['_fig_fetch'] = _fig_fetch
    ctx['_fig_t2i'] = _fig_t2i
    ctx['_fig_edit'] = _fig_edit
    ctx['_fig_save'] = _fig_save
    ctx['_fig_room'] = _fig_room
    ctx['_fig_run'] = _fig_run
    ctx['_fig_want'] = _fig_want
    ctx['_fig_view'] = _fig_view
    ctx['_fig_base_url'] = _fig_base_url
    ctx['_pet3d_key'] = _pet3d_key
    ctx['_pet3d_path'] = _pet3d_path
    ctx['lqf_pet_snap'] = lqf_pet_snap
    ctx['_pet_art_url'] = _pet_art_url
    ctx['_pet_art_view'] = _pet_art_view
    ctx['lqf_pet_look'] = lqf_pet_look
    ctx['_pet_moments'] = _pet_moments
    ctx['_pet_moment_view'] = _pet_moment_view
    ctx['lqf_pet_moment_up'] = lqf_pet_moment_up
    ctx['lqf_pet_moments'] = lqf_pet_moments
    ctx['lqf_pet_moment_file'] = lqf_pet_moment_file
    ctx['_pet_ai_admin'] = _pet_ai_admin
    ctx['_fig_admin_status'] = _fig_admin_status
    ctx['api_lockquiz_tts'] = api_lockquiz_tts
    ctx['_lq_tts_file'] = _lq_tts_file
    ctx['_pet_fest_art_state'] = _pet_fest_art_state
    ctx['_pet_fest_art_key'] = _pet_fest_art_key
    ctx['_pet_fest_art_url'] = _pet_fest_art_url
    ctx['_ahash'] = _ahash
    ctx['_pet_fest_art_gen'] = _pet_fest_art_gen
    ctx['_pet_fest_art_tick'] = _pet_fest_art_tick
    ctx['lqf_fest_art'] = lqf_fest_art
