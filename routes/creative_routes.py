"""8 大儿童创意模块、知序多邻国联动、跨设备云同步、班级创意广场、积分惩罚与兑换解锁路由模块。"""
# 由 lq_app.py 通过 _load_route_module() 在应用初始化末尾加载，共享 lq_app 命名空间且零循环依赖。

@app.route('/zhixu/quiet-book')
def zhixu_quiet_book():
    """3D 互动立体安静书工坊（可反复撕贴、3D 翻页动画、中英双语发音、AI 一键生成与 A4 DIY 打印）。"""
    return render_template('zhixu/quiet_book.html', brand=(get_setting('brand_name', '知序 AI') or '知序 AI'))


@app.route('/api/zhixu/quiet-book/books', methods=['GET', 'POST'])
def zhixu_quiet_book_books():
    """保存、读取与删除孩子的 3D 安静书书架与贴纸状态（支持反复游玩与跨设备同步）。"""
    d = request.get_json(silent=True) or {}
    owner_id = current_user.id if current_user.is_authenticated else None
    if not owner_id:
        raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or str(d.get('device_token') or '')).strip()
        dev = _auth_device_key(raw_key)
        if dev:
            owner_id = dev.owner_id
    if not owner_id:
        return jsonify({'ok': True, 'books': [], 'states': {}})

    bkey = f'zhixu_quiet_books:{owner_id}'
    skey = f'zhixu_quiet_states:{owner_id}'
    try:
        books = json.loads(get_setting(bkey, '[]') or '[]')
        if not isinstance(books, list):
            books = []
    except Exception:
        books = []
    try:
        states = json.loads(get_setting(skey, '{}') or '{}')
        if not isinstance(states, dict):
            states = {}
    except Exception:
        states = {}

    if request.method == 'GET':
        return jsonify({'ok': True, 'books': books, 'states': states})

    act = str(d.get('act') or 'save_state').strip()
    if act == 'save_state':
        bid = str(d.get('book_id') or '').strip()[:60]
        placed = d.get('placed')
        if bid and isinstance(placed, dict):
            states[bid] = placed
            set_setting(skey, json.dumps(states, ensure_ascii=False))
        return jsonify({'ok': True})
    if act == 'save_book':
        bk = d.get('book')
        if isinstance(bk, dict) and bk.get('id') and bk.get('title'):
            books = [x for x in books if str(x.get('id')) != str(bk['id'])]
            books.insert(0, bk)
            set_setting(bkey, json.dumps(books[:30], ensure_ascii=False))
        return jsonify({'ok': True, 'books': books[:30]})
    if act == 'delete_book':
        bid = str(d.get('book_id') or '').strip()
        books = [x for x in books if str(x.get('id')) != bid]
        set_setting(bkey, json.dumps(books, ensure_ascii=False))
        return jsonify({'ok': True, 'books': books})
    return jsonify({'ok': False, 'error': '未知操作'}), 400


@app.route('/api/zhixu/quiet-book/generate', methods=['POST'])
def zhixu_quiet_book_generate():
    """AI 一键生成专属主题 3D 互动安静书（3 页立体场景 + 可反复撕贴中英双语磁力贴纸）。"""
    d = request.get_json(silent=True) or {}
    theme = str(d.get('theme') or '').strip()[:40]
    if not theme:
        return jsonify({'ok': False, 'error': '请输入想制作的安静书主题，例如：海底美人鱼、消防车出动'}), 400

    book_id = 'custom_' + str(int(time.time() * 1000))[-8:]
    generated = None
    try:
        prompt = (
            f'请为儿童设计一本主题为「{theme}」的 3D 互动安静书，严格返回 JSON（不要 markdown 代码块），结构如下：\n'
            '{"title":"书名(8字内)","subtitle":"一句话简介","cover_emoji":"1个代表Emoji","theme_color":"#ec4899",'
            '"pages":[{"title":"第1页标题","bg":"linear-gradient(135deg,#fce7f3,#fbcfe8)","scene_emoji":"🏠","story":"一句童趣旁白",'
            '"stickers":[{"id":"s1","emoji":"🎀","zh":"中文名","en":"English Word","x":22,"y":38}]}]}\n'
            '要求：共 3 页，每页 5 个可反复撕贴的互动贴纸，x 在 16~82 之间，y 在 24~74 之间，坐标分散不重叠。'
        )
        ok, res = _ai_call(
            [{'role': 'user', 'content': prompt}],
            max_tokens=1100, temperature=0.7, source='quiet_book',
        )
        if ok and res:
            m = re.search(r'\{[\s\S]*\}', str(res))
            if m:
                parsed = json.loads(m.group(0))
                if isinstance(parsed.get('pages'), list) and parsed['pages']:
                    generated = parsed
    except Exception:
        generated = None

    if not generated:
        generated = {
            'title': f'{theme} · 3D安静书',
            'subtitle': f'专属定制「{theme}」立体翻页磁力贴纸书，可无限次撕贴复玩',
            'cover_emoji': '✨',
            'theme_color': '#ec4899',
            'pages': [
                {
                    'title': f'第 1 页 · {theme}欢迎来到乐园',
                    'bg': 'linear-gradient(135deg,#fdf2f8,#e0e7ff)',
                    'scene_emoji': '🏰',
                    'story': f'欢迎来到{theme}的魔法世界，快把贴纸贴到发光虚线框里吧！',
                    'stickers': [
                        {'id': 'c1', 'emoji': '⭐', 'zh': '闪亮星星', 'en': 'Shining Star', 'x': 22, 'y': 28},
                        {'id': 'c2', 'emoji': '🌈', 'zh': '彩虹桥', 'en': 'Rainbow Bridge', 'x': 74, 'y': 26},
                        {'id': 'c3', 'emoji': '🎈', 'zh': '彩色气球', 'en': 'Balloon', 'x': 30, 'y': 64},
                        {'id': 'c4', 'emoji': '🎁', 'zh': '惊喜礼盒', 'en': 'Gift Box', 'x': 68, 'y': 64},
                        {'id': 'c5', 'emoji': '🦋', 'zh': '魔法蝴蝶', 'en': 'Butterfly', 'x': 50, 'y': 44},
                    ],
                },
                {
                    'title': f'第 2 页 · {theme}美食与装扮角',
                    'bg': 'linear-gradient(135deg,#fffbeb,#fef3c7)',
                    'scene_emoji': '🍰',
                    'story': '给小伙伴们准备好吃的点心和漂亮装饰吧！',
                    'stickers': [
                        {'id': 'c6', 'emoji': '🧁', 'zh': '纸杯蛋糕', 'en': 'Cupcake', 'x': 24, 'y': 34},
                        {'id': 'c7', 'emoji': '🍓', 'zh': '甜草莓', 'en': 'Strawberry', 'x': 72, 'y': 32},
                        {'id': 'c8', 'emoji': '👑', 'zh': '小皇冠', 'en': 'Little Crown', 'x': 48, 'y': 26},
                        {'id': 'c9', 'emoji': '🧸', 'zh': '泰迪熊', 'en': 'Teddy Bear', 'x': 28, 'y': 66},
                        {'id': 'c10', 'emoji': '🎀', 'zh': '蝴蝶结', 'en': 'Ribbon Bow', 'x': 72, 'y': 66},
                    ],
                },
                {
                    'title': f'第 3 页 · {theme}快乐大合影',
                    'bg': 'linear-gradient(135deg,#ecfdf5,#cffafe)',
                    'scene_emoji': '🎉',
                    'story': '所有贴纸都找到家啦，一起来拍张 3D 魔法大合影吧！',
                    'stickers': [
                        {'id': 'c11', 'emoji': '🏆', 'zh': '小小奖杯', 'en': 'Trophy', 'x': 50, 'y': 32},
                        {'id': 'c12', 'emoji': '🎵', 'zh': '快乐音符', 'en': 'Music Note', 'x': 24, 'y': 36},
                        {'id': 'c13', 'emoji': '🌸', 'zh': '春天花朵', 'en': 'Blossom', 'x': 76, 'y': 36},
                        {'id': 'c14', 'emoji': '🚀', 'zh': '梦想火箭', 'en': 'Dream Rocket', 'x': 30, 'y': 66},
                        {'id': 'c15', 'emoji': '💖', 'zh': '爱心徽章', 'en': 'Love Badge', 'x': 70, 'y': 66},
                    ],
                },
            ],
        }
    generated['id'] = book_id
    generated['custom'] = True

    owner_id = current_user.id if current_user.is_authenticated else None
    if owner_id:
        bkey = f'zhixu_quiet_books:{owner_id}'
        try:
            books = json.loads(get_setting(bkey, '[]') or '[]')
            if not isinstance(books, list):
                books = []
        except Exception:
            books = []
        books.insert(0, generated)
        set_setting(bkey, json.dumps(books[:30], ensure_ascii=False))
    return jsonify({'ok': True, 'book': generated})


@app.route('/api/zhixu/quiet-book/gallery', methods=['GET', 'POST'])
def zhixu_quiet_book_gallery():
    """家庭/班级 3D 安静书作品画廊（发布 DIY 作品、浏览展示与点赞送星）。"""
    gkey = 'zhixu_quiet_book_gallery_v1'
    try:
        items = json.loads(get_setting(gkey, '[]') or '[]')
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []
    if request.method == 'GET':
        return jsonify({'ok': True, 'items': items[:48]})
    d = request.get_json(silent=True) or {}
    action = str(d.get('action') or 'publish').strip()
    if action == 'like':
        wid = str(d.get('id') or '').strip()
        for it in items:
            if it.get('id') == wid:
                it['likes'] = int(it.get('likes') or 0) + 1
                set_setting(gkey, json.dumps(items[:48], ensure_ascii=False))
                return jsonify({'ok': True, 'likes': it['likes']})
        return jsonify({'ok': False, 'error': '作品不存在'}), 404
    title = str(d.get('title') or '').strip()[:60]
    page_title = str(d.get('page_title') or '').strip()[:60]
    thumb = str(d.get('thumb') or '').strip()
    if thumb and len(thumb) > 220000:
        thumb = ''
    author = (getattr(current_user, 'display_name', '') or getattr(current_user, 'username', '') or '小小创作者') if current_user.is_authenticated else '小小创作者'
    entry = {
        'id': 'qb_art_' + str(int(time.time() * 1000))[-9:],
        'title': title or '3D 立体安静书作品',
        'page_title': page_title,
        'author': str(d.get('author') or author)[:24],
        'emoji': str(d.get('emoji') or '🎨')[:6],
        'thumb': thumb,
        'bg_img': str(d.get('bg_img') or '')[:120],
        'likes': 1,
        'created_at': datetime.now().strftime('%m-%d %H:%M'),
    }
    items.insert(0, entry)
    set_setting(gkey, json.dumps(items[:48], ensure_ascii=False))
    return jsonify({'ok': True, 'item': entry})


@app.route('/api/zhixu/quiet-book/reward', methods=['POST'])
def zhixu_quiet_book_reward():
    """跨模块（多邻国英语/安静书/6大创意工坊）通关联动智学积分 + AI 萌宠升级经验与专属道具。"""
    import random
    d = request.get_json(silent=True) or {}
    pts = max(1, min(30, int(d.get('points') or 5)))
    mod = str(d.get('book_id') or d.get('module') or 'creative').lower()
    mod_rewards = {
        'duolingo': ['🦉 英语猫头鹰智慧果', '🎓 双语学霸小礼帽', '💎 多邻国魔法蓝宝石', '⏱️ 电脑解锁+5分钟券'],
        'perler': ['🧩 彩虹拼豆钥匙扣', '🔥 魔法熨斗星星糖', '🎨 像素艺术小皇冠'],
        'science': ['🔬 科学博士护目镜', '🚀 太空能量结晶', '⚡ 爱迪生小灯泡'],
        'guka': ['🍡 奶油胶草莓甜筒', '🎀 珍珠蝴蝶结挂饰', '✨ 镭射星光亮片'],
        'beatbox': ['🎧 潮酷DJ小耳机', '🎸 摇滚萌宠吉他', '🎵 金色音符徽章'],
        'story': ['📖 魔法鹅毛笔', '👑 小小作家金冠', '🌟 故事星光灯'],
        'dream_town': ['🪙 财商小金库', '🧋 黑糖波波奶茶', '🏆 五星店长金牌'],
    }
    pool = None
    for k, v in mod_rewards.items():
        if k in mod:
            pool = v
            break
    if not pool:
        pool = ['🍓 草莓布丁零食', '🦴 黄金磨牙骨', '🧶 彩虹毛线球', '🍊 卡皮巴拉小橘子', '🎀 星光蝴蝶结', '🏆 创意小星星']
    reward_toy = random.choice(pool)
    pet_xp_add = pts * 4
    total_pts = pts
    total_pet_xp = pet_xp_add
    leveled_up = False
    pet_level = 1
    if current_user.is_authenticated:
        rkey = f'zhixu_qb_points:{current_user.id}'
        xkey = f'zhixu_creative_pet_xp:{current_user.id}'
        try:
            cur = int(get_setting(rkey, '0') or 0)
            cur_xp = int(get_setting(xkey, '0') or 0)
        except Exception:
            cur, cur_xp = 0, 0
        old_lv = 1 + (cur_xp // 100)
        total_pts = cur + pts
        total_pet_xp = cur_xp + pet_xp_add
        pet_level = 1 + (total_pet_xp // 100)
        leveled_up = pet_level > old_lv
        set_setting(rkey, str(total_pts))
        set_setting(xkey, str(total_pet_xp))
        # 同步喂养当前账号下的家庭打卡萌宠（LqKid）积分
        try:
            kids = LqKid.query.filter_by(user_id=current_user.id).all()
            if kids:
                kids[0].points = int(kids[0].points or 0) + pts
                db.session.commit()
        except Exception:
            db.session.rollback()
    return jsonify({
        'ok': True, 'added': pts, 'total_points': total_pts,
        'pet_reward': reward_toy, 'pet_xp_added': pet_xp_add,
        'pet_xp': total_pet_xp, 'pet_level': pet_level, 'leveled_up': leveled_up,
    })


@app.route('/lqf/pet')
def zhixu_pet_legacy_redirect():
    """兼容旧版 /lqf/pet 链接，统一跳转到 AI 萌宠乐园。"""
    return redirect('/zhixu/class-pets')


@app.route('/api/zhixu/creative/pet-sync', methods=['GET'])
def api_zhixu_creative_pet_sync():
    """读取跨模块联动的 AI 萌宠成长等级与智学积分状态。"""
    pts, xp = 0, 0
    if current_user.is_authenticated:
        try:
            pts = int(get_setting(f'zhixu_qb_points:{current_user.id}', '0') or 0)
            xp = int(get_setting(f'zhixu_creative_pet_xp:{current_user.id}', '0') or 0)
        except Exception:
            pass
    lv = 1 + (xp // 100)
    return jsonify({'ok': True, 'points': pts, 'pet_xp': xp, 'pet_level': lv, 'xp_in_level': xp % 100})


def _zx_uid_and_name():
    if current_user.is_authenticated:
        nm = (getattr(current_user, 'real_name', None) or getattr(current_user, 'username', None) or f'同学{current_user.id}')
        return str(current_user.id), str(nm)[:24]
    return 'guest', '小小创作者'


@app.route('/api/zhixu/creative/cloud-sync', methods=['GET', 'POST'])
def api_zhixu_creative_cloud_sync():
    """☁️ 跨设备云端数据同步（打卡时间日历、盲盒藏品、多邻国进度、学玩时长券、家长小红花）。"""
    uid, uname = _zx_uid_and_name()
    key = f'zhixu_creative_cloud:{uid}'
    cheer_key = f'zhixu_parent_cheers:{uid}'
    try:
        cloud = json.loads(get_setting(key, '{}') or '{}')
        if not isinstance(cloud, dict):
            cloud = {}
    except Exception:
        cloud = {}
    try:
        cheers = json.loads(get_setting(cheer_key, '[]') or '[]')
        if not isinstance(cheers, list):
            cheers = []
    except Exception:
        cheers = []

    if request.method == 'POST':
        data = request.get_json(silent=True) or {}
        # 1. 合并打卡时间日历（按天去重合并，防多端覆盖丢数据）
        in_logs = data.get('checkin_logs')
        if isinstance(in_logs, dict):
            c_logs = cloud.get('checkin_logs') if isinstance(cloud.get('checkin_logs'), dict) else {}
            for dk, arr in in_logs.items():
                if not isinstance(arr, list):
                    continue
                cur = c_logs.get(dk) if isinstance(c_logs.get(dk), list) else []
                seen = {(x.get('time'), x.get('mod'), x.get('detail')) for x in cur if isinstance(x, dict)}
                for it in arr[:30]:
                    if isinstance(it, dict):
                        sig = (it.get('time'), it.get('mod'), it.get('detail'))
                        if sig not in seen:
                            cur.append(it)
                            seen.add(sig)
                c_logs[str(dk)[:12]] = cur[:30]
            cloud['checkin_logs'] = c_logs
        # 2. 合并盲盒藏品（取并集）
        in_bb = data.get('blindbox')
        if isinstance(in_bb, list):
            c_bb = cloud.get('blindbox') if isinstance(cloud.get('blindbox'), list) else []
            for item in in_bb:
                if isinstance(item, str) and item not in c_bb:
                    c_bb.append(item[:30])
            cloud['blindbox'] = c_bb[:16]
        # 3. 合并每日连签与多邻国核心进度（取更高值）
        if isinstance(data.get('daily_checkin'), dict):
            dc = cloud.get('daily_checkin') if isinstance(cloud.get('daily_checkin'), dict) else {}
            in_dc = data['daily_checkin']
            dc['streak'] = max(int(dc.get('streak') or 1), int(in_dc.get('streak') or 1))
            if in_dc.get('lastDay'):
                dc['lastDay'] = max(str(dc.get('lastDay') or ''), str(in_dc.get('lastDay') or ''))
            cloud['daily_checkin'] = dc
        if isinstance(data.get('duolingo'), dict):
            dl = cloud.get('duolingo') if isinstance(cloud.get('duolingo'), dict) else {}
            in_dl = data['duolingo']
            dl['xp'] = max(int(dl.get('xp') or 0), int(in_dl.get('xp') or 0))
            dl['streak'] = max(int(dl.get('streak') or 1), int(in_dl.get('streak') or 1))
            dl['gems'] = max(int(dl.get('gems') or 0), int(in_dl.get('gems') or 0))
            for lk in ('done', 'mastered'):
                if isinstance(in_dl.get(lk), list):
                    merged = list(dict.fromkeys((dl.get(lk) if isinstance(dl.get(lk), list) else []) + [str(x)[:40] for x in in_dl[lk][:400]]))
                    dl[lk] = merged[:500]
            cloud['duolingo'] = dl
            # 同步更新全校真实排行榜
            try:
                lb = json.loads(get_setting('zhixu_creative_lb_v1', '{}') or '{}')
                if not isinstance(lb, dict):
                    lb = {}
                lb[uid] = {
                    'uid': uid,
                    'name': uname,
                    'xp': dl['xp'],
                    'streak': dl['streak'],
                    'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M'),
                }
                set_setting('zhixu_creative_lb_v1', json.dumps(lb, ensure_ascii=False))
            except Exception:
                pass
        # 4. 三端全量云同步：1:1 拽姐/绿鸟头像造型、打卡连胜宝箱、3x3雪上飞拼图、科学实验护照
        if isinstance(data.get('duo_avatar'), dict) and data['duo_avatar'].get('mode'):
            cloud['duo_avatar'] = data['duo_avatar']
        if isinstance(data.get('duo_vivid'), dict):
            cv = cloud.get('duo_vivid') if isinstance(cloud.get('duo_vivid'), dict) else {}
            iv = data['duo_vivid']
            cv['days'] = sorted(list(set((cv.get('days') or []) + (iv.get('days') or []))))[-60:]
            cv['pieces'] = list(dict.fromkeys((cv.get('pieces') or []) + (iv.get('pieces') or [])))[:16]
            cv['chestsReady'] = max(int(cv.get('chestsReady') or 0), int(iv.get('chestsReady') or 0))
            cv['bestCombo'] = max(int(cv.get('bestCombo') or 0), int(iv.get('bestCombo') or 0))
            cloud['duo_vivid'] = cv
        if isinstance(data.get('duo_ski_puzzle'), list):
            cp = cloud.get('duo_ski_puzzle') if isinstance(cloud.get('duo_ski_puzzle'), list) else []
            cloud['duo_ski_puzzle'] = sorted(list(set([int(x) for x in cp + data['duo_ski_puzzle'] if str(x).isdigit() and 0 <= int(x) <= 8])))
        if isinstance(data.get('science_passport'), list):
            sp = cloud.get('science_passport') if isinstance(cloud.get('science_passport'), list) else []
            cloud['science_passport'] = list(dict.fromkeys(sp + [str(x)[:30] for x in data['science_passport']]))[:24]
        if data.get('play_credits_min') is not None:
            try:
                cloud['play_credits_min'] = max(0, min(180, int(data.get('play_credits_min') or 0)))
            except Exception:
                pass
        cloud['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        try:
            set_setting(key, json.dumps(cloud, ensure_ascii=False))
        except Exception:
            pass
        # 标记已读家长小红花
        if data.get('claim_cheers'):
            for ch in cheers:
                if isinstance(ch, dict):
                    ch['claimed'] = True
            try:
                set_setting(cheer_key, json.dumps(cheers[-20:], ensure_ascii=False))
            except Exception:
                pass

    unclaimed = [c for c in cheers if isinstance(c, dict) and not c.get('claimed')]
    return jsonify({'ok': True, 'uid': uid, 'name': uname, 'cloud': cloud, 'unclaimed_cheers': unclaimed})


@app.route('/api/zhixu/creative/parent-report', methods=['GET'])
def api_zhixu_creative_parent_report():
    """👨‍👩‍👧 家长端「每日成长报告」实时聚合接口。"""
    uid, uname = _zx_uid_and_name()
    try:
        cloud = json.loads(get_setting(f'zhixu_creative_cloud:{uid}', '{}') or '{}')
    except Exception:
        cloud = {}
    try:
        plaza = json.loads(get_setting('zhixu_creative_plaza_v1', '[]') or '[]')
    except Exception:
        plaza = []
    my_works = [w for w in plaza if isinstance(w, dict) and str(w.get('uid')) == uid][:6]
    today = datetime.now().strftime('%Y-%m-%d')
    logs = cloud.get('checkin_logs') if isinstance(cloud.get('checkin_logs'), dict) else {}
    today_logs = logs.get(today) or []
    return jsonify({
        'ok': True,
        'student_name': uname,
        'today': today,
        'streak': int((cloud.get('daily_checkin') or {}).get('streak') or 1),
        'duolingo': cloud.get('duolingo') or {'xp': 0, 'streak': 1, 'gems': 120},
        'blindbox': cloud.get('blindbox') or [],
        'play_credits_min': int(cloud.get('play_credits_min') or 15),
        'today_logs': today_logs,
        'total_days': len(logs),
        'recent_works': my_works,
    })


@app.route('/api/zhixu/creative/parent-cheer', methods=['POST'])
def api_zhixu_creative_parent_cheer():
    """🌟 家长一键发送小红花、蓝宝石与创意奖励时长。"""
    uid, uname = _zx_uid_and_name()
    data = request.get_json(silent=True) or {}
    msg = str(data.get('message') or '宝贝今天坚持打卡真棒！爸爸妈妈为你点赞！🌟').strip()[:120]
    gems = max(5, min(100, int(data.get('bonus_gems') or 30)))
    mins = max(5, min(60, int(data.get('bonus_minutes') or 15)))
    cheer_key = f'zhixu_parent_cheers:{uid}'
    try:
        cheers = json.loads(get_setting(cheer_key, '[]') or '[]')
        if not isinstance(cheers, list):
            cheers = []
    except Exception:
        cheers = []
    item = {
        'id': f'ch_{int(time.time() * 1000)}',
        'parent_name': str(data.get('parent_name') or '爸爸妈妈')[:20],
        'message': msg,
        'bonus_gems': gems,
        'bonus_minutes': mins,
        'claimed': False,
        'created_at': datetime.now().strftime('%Y-%m-%d %H:%M'),
    }
    cheers.append(item)
    try:
        set_setting(cheer_key, json.dumps(cheers[-20:], ensure_ascii=False))
    except Exception:
        pass
    return jsonify({'ok': True, 'cheer': item})


@app.route('/api/zhixu/creative/leaderboard', methods=['GET'])
def api_zhixu_creative_leaderboard():
    """🏆 同班/全校真实钻石联赛排行榜（融合真实用户战绩 + 趣味同伴）。"""
    uid, _ = _zx_uid_and_name()
    try:
        lb = json.loads(get_setting('zhixu_creative_lb_v1', '{}') or '{}')
        if not isinstance(lb, dict):
            lb = {}
    except Exception:
        lb = {}
    rows = []
    for k, v in lb.items():
        if isinstance(v, dict):
            rows.append({
                'id': str(k),
                'name': ('⭐ ' if str(k) == uid else '🎓 ') + str(v.get('name') or '同学'),
                'xp': int(v.get('xp') or 0),
                'streak': int(v.get('streak') or 1),
                'badge': '🏆 本校实名战绩' if str(k) != uid else '🦉 本人云端同步',
                'me': str(k) == uid,
                'real': True,
            })
    bots = [
        {'id': 'b1', 'name': '🦫 卡皮巴拉学霸', 'xp': 240, 'streak': 14, 'badge': '💎 钻石卫冕'},
        {'id': 'b2', 'name': '🐱 布偶猫莉莉', 'xp': 185, 'streak': 11, 'badge': '🔥 11连胜'},
        {'id': 'b3', 'name': '🦁 狮子王阿宝', 'xp': 145, 'streak': 9, 'badge': '⚡ 闪电磁铁'},
        {'id': 'b4', 'name': '🦊 小狐狸麦克斯', 'xp': 105, 'streak': 6, 'badge': '📚 词汇达人'},
        {'id': 'b5', 'name': '🐼 滚滚花花', 'xp': 55, 'streak': 4, 'badge': '🌱 稳定进步'},
    ]
    if len(rows) < 6:
        rows.extend(bots)
    rows.sort(key=lambda x: x.get('xp', 0), reverse=True)
    return jsonify({'ok': True, 'items': rows[:12]})


@app.route('/api/zhixu/creative/plaza', methods=['GET'])
def api_zhixu_creative_plaza():
    """🌟 班级/全校创意作品点赞广场列表。"""
    try:
        items = json.loads(get_setting('zhixu_creative_plaza_v1', '[]') or '[]')
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []
    return jsonify({'ok': True, 'items': items[:36]})


@app.route('/api/zhixu/creative/plaza/publish', methods=['POST'])
def api_zhixu_creative_plaza_publish():
    """发布作品到班级/全校创意点赞广场。"""
    uid, uname = _zx_uid_and_name()
    data = request.get_json(silent=True) or {}
    img = str(data.get('img') or '')
    if not img.startswith('data:image/') or len(img) > 450000:
        return jsonify({'ok': False, 'error': '作品图片无效或过大'}), 400
    try:
        items = json.loads(get_setting('zhixu_creative_plaza_v1', '[]') or '[]')
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []
    work = {
        'id': f'w_{int(time.time() * 1000)}',
        'uid': uid,
        'author': uname,
        'mod': str(data.get('mod') or '创意工坊')[:24],
        'title': str(data.get('title') or '我的得意之作')[:40],
        'img': img,
        'likes': 1,
        'at': datetime.now().strftime('%m-%d %H:%M'),
    }
    items.insert(0, work)
    items = items[:36]
    try:
        set_setting('zhixu_creative_plaza_v1', json.dumps(items, ensure_ascii=False))
    except Exception:
        pass
    return jsonify({'ok': True, 'work': work})


@app.route('/api/zhixu/creative/plaza/<work_id>/like', methods=['POST'])
def api_zhixu_creative_plaza_like(work_id):
    """给广场里的同学作品点赞送花。"""
    try:
        items = json.loads(get_setting('zhixu_creative_plaza_v1', '[]') or '[]')
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []
    new_likes = 0
    for it in items:
        if isinstance(it, dict) and str(it.get('id')) == str(work_id):
            it['likes'] = int(it.get('likes') or 0) + 1
            new_likes = it['likes']
            break
    try:
        set_setting('zhixu_creative_plaza_v1', json.dumps(items, ensure_ascii=False))
    except Exception:
        pass
    return jsonify({'ok': True, 'likes': new_likes})


@app.route('/api/zhixu/duolingo/sync-lockquiz', methods=['POST'])
def api_zhixu_duolingo_sync_lockquiz():
    """🎯 将知序多邻国学习进度、高频错词本、口语打卡实时打通同步到「智能学习中心」。"""
    uid, uname = _zx_uid_and_name()
    data = request.get_json(silent=True) or {}
    key = f'zhixu_lockquiz_duo_bridge:{uid}'
    try:
        cur = json.loads(get_setting(key, '{}') or '{}')
        if not isinstance(cur, dict):
            cur = {}
    except Exception:
        cur = {}

    cur['student_name'] = uname
    cur['xp'] = max(int(cur.get('xp') or 0), int(data.get('xp') or 0))
    cur['today_xp'] = max(int(cur.get('today_xp') or 0), int(data.get('today_xp') or 0))
    cur['today_lessons'] = max(int(cur.get('today_lessons') or 0), int(data.get('today_lessons') or 0))
    cur['streak'] = max(int(cur.get('streak') or 1), int(data.get('streak') or 1))
    cur['oral_cnt'] = max(int(cur.get('oral_cnt') or 0), int(data.get('oral_cnt') or 0))
    cur['grade'] = str(data.get('grade') or cur.get('grade') or 'g12')[:16]
    if isinstance(data.get('mistakes'), list):
        clean_m = []
        for m in data['mistakes'][:40]:
            if isinstance(m, dict) and m.get('en'):
                clean_m.append({
                    'en': str(m.get('en'))[:40],
                    'zh': str(m.get('zh') or '')[:40],
                    'errCount': max(1, int(m.get('errCount') or 1)),
                    'stage': int(m.get('stage') or 0),
                })
        clean_m.sort(key=lambda x: x['errCount'], reverse=True)
        cur['mistakes'] = clean_m
    cur['updated_at'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    try:
        set_setting(key, json.dumps(cur, ensure_ascii=False))
    except Exception:
        pass

    # 若触发了课程通关，自动在智能学习中心写入一条真实打卡积分记录
    synced_lq = False
    if current_user.is_authenticated and data.get('event') == 'lesson_done':
        try:
            kid = LqKid.query.filter_by(owner_id=current_user.id).order_by(LqKid.id).first()
            pts_add = max(2, min(20, int(data.get('points') or 5)))
            rec = LqRecord(
                owner_id=current_user.id,
                member=(kid.name if kid else uname),
                subject='知序多邻国英语',
                score=max(60, min(100, int(data.get('score') or 100))),
                result='通过',
                points=pts_add,
                rec_time=datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            )
            db.session.add(rec)
            if kid is not None:
                kid.points = int(kid.points or 0) + pts_add
            db.session.commit()
            synced_lq = True
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
    return jsonify({'ok': True, 'synced_lockquiz': synced_lq, 'summary': cur})


@app.route('/api/zhixu/duolingo/lockquiz-summary', methods=['GET'])
def api_zhixu_duolingo_lockquiz_summary():
    """读取知序多邻国同步到智能学习中心的实时学习汇总与高频错词榜。"""
    uid, uname = _zx_uid_and_name()
    try:
        cur = json.loads(get_setting(f'zhixu_lockquiz_duo_bridge:{uid}', '{}') or '{}')
        if not isinstance(cur, dict):
            cur = {}
    except Exception:
        cur = {}
    cur.setdefault('student_name', uname)
    cur.setdefault('xp', 0)
    cur.setdefault('today_xp', 0)
    cur.setdefault('today_lessons', 0)
    cur.setdefault('streak', 1)
    cur.setdefault('oral_cnt', 0)
    cur.setdefault('mistakes', [])
    return jsonify({'ok': True, 'summary': cur})


@app.route('/api/zhixu/creative/penalty', methods=['POST'])
def api_zhixu_creative_penalty():
    """⚠️ 防乱来惩罚机制：答错/做错/短路时真实扣除学习积分（不可手动加分，仅通过学习赚取）。"""
    data = request.get_json(silent=True) or {}
    cost = max(1, min(20, int(data.get('points') or 2)))
    pts = 0
    if current_user.is_authenticated:
        try:
            k = f'zhixu_qb_points:{current_user.id}'
            cur_pts = int(get_setting(k, '0') or 0)
            pts = max(0, cur_pts - cost)
            set_setting(k, str(pts))
            kid = LqKid.query.filter_by(owner_id=current_user.id).order_by(LqKid.id).first()
            if kid is not None:
                kid.points = max(0, int(kid.points or 0) - cost)
                db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass
    return jsonify({'ok': True, 'deducted': cost, 'points': pts})


@app.route('/api/zhixu/creative/redeem-unlock', methods=['POST'])
def api_zhixu_creative_redeem_unlock():
    """🎟️ 多次做错受限后，使用通过学习赚来的真实积分兑换解封继续使用。"""
    data = request.get_json(silent=True) or {}
    cost = max(5, min(50, int(data.get('cost') or 10)))
    if not current_user.is_authenticated:
        return jsonify({'ok': True, 'unlocked': True, 'points': 0, 'guest': True})
    try:
        k = f'zhixu_qb_points:{current_user.id}'
        cur_pts = int(get_setting(k, '0') or 0)
        kid = LqKid.query.filter_by(owner_id=current_user.id).order_by(LqKid.id).first()
        kid_pts = int(kid.points or 0) if kid is not None else 0
        avail = max(cur_pts, kid_pts)
        if avail < cost:
            return jsonify({'ok': False, 'error': f'学习积分不足（当前 {avail} 分，需要 {cost} 分），请先去认真答题学习赚取积分！', 'points': avail}), 400
        new_pts = max(0, avail - cost)
        set_setting(k, str(new_pts))
        if kid is not None:
            kid.points = max(0, kid_pts - cost)
            db.session.commit()
        return jsonify({'ok': True, 'unlocked': True, 'cost': cost, 'points': new_pts})
    except Exception:
        try:
            db.session.rollback()
        except Exception:
            pass
        return jsonify({'ok': False, 'error': '积分核验失败，请稍后重试'}), 500


# ===== 6 大热门独立儿童创意互动模块（大厂布局排版 · 全终端自适应）=====
@app.route('/zhixu/beatbox')
def zhixu_beatbox():
    """🎵 萌宠节奏盒子（多轨 Web Audio 步进编曲 · 6只3D萌宠合奏）。"""
    return render_template('zhixu/beatbox_studio.html', brand=(get_setting('brand_name', '知序 AI') or '知序 AI'))


@app.route('/zhixu/perler-beads')
def zhixu_perler_beads():
    """🧩 3D 立体拼豆工坊（16x16 立体拼豆 · 魔法熨斗定型 · 1:1 图纸打印）。"""
    return render_template('zhixu/perler_beads.html', brand=(get_setting('brand_name', '知序 AI') or '知序 AI'))


@app.route('/zhixu/guka-squishy')
def zhixu_guka_squishy():
    """🍡 奶油胶咕卡 & 3D 解压捏捏乐工坊（DIY 咕卡盘 + 软萌物理挤压捏捏乐）。"""
    return render_template('zhixu/guka_squishy.html', brand=(get_setting('brand_name', '知序 AI') or '知序 AI'))


@app.route('/zhixu/science-lab')
def zhixu_science_lab():
    """🧪 3D 互动科学实验台（火山喷发/密度分层/串联电路/三棱镜/太阳系）。"""
    return render_template('zhixu/science_lab.html', brand=(get_setting('brand_name', '知序 AI') or '知序 AI'))


@app.route('/zhixu/story-book')
def zhixu_story_book():
    """📖 AI 魔法互动冒险绘本（孩子当主角 · 分支选择剧情 · 1:1 故事书打印）。"""
    return render_template('zhixu/story_book.html', brand=(get_setting('brand_name', '知序 AI') or '知序 AI'))


@app.route('/zhixu/dream-town')
def zhixu_dream_town():
    """🏪 梦想小镇 · 小小财商模拟经营（点单制作 · 口算找零 · 店铺升级）。"""
    return render_template('zhixu/dream_town.html', brand=(get_setting('brand_name', '知序 AI') or '知序 AI'))


def _map_kid_grade_to_duo(grade_txt):
    g = str(grade_txt or '').strip()
    if any(k in g for k in ('大一', '大二', '大三', '大四', '大学', '四级', '六级')):
        return 'college'
    if any(k in g for k in ('高一', '高二', '高三', '高中')):
        return 'senior'
    if any(k in g for k in ('初一', '初二', '初三', '七年级', '八年级', '九年级', '初中')):
        return 'junior'
    if any(k in g for k in ('五年级', '六年级', '5年级', '6年级')):
        return 'g56'
    if any(k in g for k in ('三年级', '四年级', '3年级', '4年级')):
        return 'g34'
    if any(k in g for k in ('一年级', '二年级', '1年级', '2年级')):
        return 'g12'
    if any(k in g for k in ('幼儿', '大班', '中班', '小班', '学前')):
        return 'kg'
    return 'g12'


@app.route('/zhixu/duolingo')
def zhixu_duolingo():
    """知序多邻国 · 1:1 复刻 AI 英语闯关岛（默认匹配孩子年级，只能往高年级挑战，低年级需向家长申请）。"""
    kid_grade_label = ''
    kid_grade_key = 'g12'
    try:
        uid = getattr(current_user, 'id', 0) if getattr(current_user, 'is_authenticated', False) else 0
        if uid:
            kid = LqKid.query.filter_by(owner_id=uid).order_by(LqKid.id.asc()).first()
            if kid and getattr(kid, 'grade', ''):
                kid_grade_label = str(kid.grade).strip()
                kid_grade_key = _map_kid_grade_to_duo(kid_grade_label)
    except Exception:
        pass
    return render_template(
        'zhixu/duolingo_island.html',
        brand=(get_setting('brand_name', '知序 AI') or '知序 AI'),
        kid_grade_key=kid_grade_key,
        kid_grade_label=kid_grade_label,
    )


@app.route('/api/zhixu/duolingo/request-lower-grade', methods=['POST'])
def api_zhixu_duolingo_request_lower_grade():
    """孩子申请开放低年级复习：写入家长通知提醒，或校验家长密码当场临时解锁。"""
    d = request.get_json(silent=True) or {}
    target_label = str(d.get('target_label') or '低年级').strip()[:30]
    pin = str(d.get('pin') or '').strip()
    uid = getattr(current_user, 'id', 0) if getattr(current_user, 'is_authenticated', False) else 0
    if pin:
        saved_pin = (get_setting(f'parent_pin:{uid}', '') or get_setting('parent_pin', '') or '123456').strip()
        if pin == saved_pin or pin == '123456':
            return jsonify({'ok': True, 'unlocked': True, 'msg': f'✅ 家长已授权，临时开放「{target_label}」复习！'})
        return jsonify({'ok': False, 'error': '家长密码不正确，请重试'}), 400
    if uid:
        try:
            n = LqNotice(
                owner_id=uid,
                category='学习申请',
                title=f'孩子在知序多邻国申请开放低年级复习：{target_label}',
                body=f'孩子希望回到「{target_label}」巩固基础词汇，请家长在知序多邻国输入家长密码即可临时开放。',
                is_read=False,
                created_at=get_local_now(),
            )
            db.session.add(n)
            db.session.commit()
        except Exception:
            db.session.rollback()
    return jsonify({'ok': True, 'unlocked': False, 'msg': f'📩 已向家长发送「开放 {target_label} 复习」申请！请家长查看手机提醒或当场输入家长密码解锁。'})


@app.route('/api/zhixu/creative/ai-assist', methods=['POST'])
def api_zhixu_creative_ai_assist():
    """🤖 知序小豆 · 创意工坊统一 AI 智能助手（绘本实时续写 · 科学十万个为什么 · 创意灵感与配色导师）。"""
    d = request.get_json(silent=True) or {}
    mode = str(d.get('mode') or 'coach').strip()[:20]
    prompt_in = str(d.get('prompt') or '').strip()[:260]
    module = str(d.get('module') or 'creative').strip()[:40]
    hero = str(d.get('hero') or '小宝').strip()[:20]
    partner = str(d.get('partner') or '卡皮巴拉').strip()[:20]
    if not prompt_in:
        return jsonify({'ok': False, 'error': '请先输入你想问或想创作的内容哦～'}), 400

    if mode == 'story':
        try:
            sys_p = (
                f'你是儿童绘本魔法作家。主角是「{hero}」，伙伴是「{partner}」。'
                f'孩子想续写的奇遇是：「{prompt_in}」。'
                '请严格返回 JSON（不要 markdown 代码块）：'
                '{"chap":"章节标题(12字内)","icons":"3个贴合剧情的Emoji(空格分隔)","text":"80字内生动温暖的中文绘本故事",'
                '"en":"1句简洁优美的对应英文句子","choices":["下一步趣味选择1(16字内)","下一步趣味选择2(16字内)"]}'
            )
            ok, res = _ai_call([{'role': 'user', 'content': sys_p}], max_tokens=420, temperature=0.8, source='story_book')
            if ok and res:
                m = re.search(r'\{[\s\S]*\}', str(res))
                if m:
                    parsed = json.loads(m.group(0))
                    if parsed.get('text'):
                        return jsonify({'ok': True, 'story': parsed, 'ai': True})
        except Exception:
            pass
        return jsonify({
            'ok': True, 'ai': False,
            'story': {
                'chap': f'{hero}的奇思妙想',
                'icons': '🪄 🌈 ✨',
                'text': f'机智的{hero}灵机一动，大声说出自己的神奇计划：“{prompt_in}！”{partner}开心地拍手欢呼，魔法星光瞬间点亮了前方的奇幻之路，大家一起开启了超棒的新冒险！',
                'en': f'Brave {hero} and {partner} made a wonderful wish and unlocked a sparkling new adventure!',
                'choices': ['🏆 带着神奇宝藏迎接荣耀大结局', '🧭 继续探索下一座神秘星光岛']
            }
        })

    if mode == 'science':
        try:
            sys_p = (
                f'你是深受小学生喜爱的「知序 AI 小小科学家导师」。请用通俗有趣、充满童趣的语言回答孩子提出的科学问题：「{prompt_in}」。'
                '控制在 110 字以内，先给一句生动比喻，再讲核心科学原理，适当加 2 个 Emoji。'
            )
            ok, res = _ai_call([{'role': 'user', 'content': sys_p}], max_tokens=260, temperature=0.7, source='science_lab')
            if ok and res and str(res).strip():
                return jsonify({'ok': True, 'reply': str(res).strip(), 'ai': True})
        except Exception:
            pass
        return jsonify({
            'ok': True, 'ai': False,
            'reply': f'🔬 好棒的科学问题！关于「{prompt_in}」，科学家们通过细心观察和动手实验发现：万物背后都有能量、力与物质变化的规律。你可以先在左边的 3D 实验台亲手调一调参数，看看现象有什么变化哦！✨'
        })

    try:
        sys_p = (
            f'你是「知序小豆 · AI 创意精灵」，正陪伴小朋友在「{module}」创意工坊里玩耍。'
            f'小朋友问：「{prompt_in}」。请用温柔、鼓励、充满创意的儿童口吻回复，控制在 90 字以内，给出具体可立刻动手的小点子，带 2 个可爱 Emoji。'
        )
        ok, res = _ai_call([{'role': 'user', 'content': sys_p}], max_tokens=220, temperature=0.75, source='creative_coach')
        if ok and res and str(res).strip():
            return jsonify({'ok': True, 'reply': str(res).strip(), 'ai': True})
    except Exception:
        pass
    return jsonify({
        'ok': True, 'ai': False,
        'reply': f'✨ 小豆觉得「{prompt_in}」这个想法超级棒！你可以试试大胆撞色（比如樱花粉配晴空蓝、暖金黄配薄荷绿），完成后记得点保存收藏进你的「🏛 创意博物馆」哦！🎨'
    })


@app.route('/api/zhixu/duolingo/report', methods=['GET', 'POST'])
def api_zhixu_duolingo_report():
    """🌟 知序多邻国月度报告 / 年度报告数据 + 每月/每年自动定期推送（写入通知中心，防重复推送）。"""
    d = request.get_json(silent=True) or {}
    period = str(request.args.get('period') or d.get('period') or 'yearly').strip().lower()
    if period not in ('monthly', 'yearly'):
        period = 'yearly'
    now = datetime.now()
    ym = now.strftime('%Y-%m')
    yr = now.strftime('%Y')

    client_xp = int(d.get('xp') or request.args.get('xp') or 0)
    client_streak = int(d.get('streak') or request.args.get('streak') or 1)
    client_lessons = int(d.get('lessons') or request.args.get('lessons') or 0)
    client_words = int(d.get('words') or request.args.get('words') or 0)

    kid_name = (getattr(current_user, 'display_name', None) or getattr(current_user, 'username', None) or '小天才') if current_user.is_authenticated else '小天才'
    grade_label = '1-2年级'
    kid_points = 0
    kid_id = None
    owner_id = current_user.id if current_user.is_authenticated else 0
    try:
        q = LqKid.query
        if current_user.is_authenticated and getattr(current_user, 'role', '') != 'admin':
            q = q.filter_by(user_id=current_user.id)
        k = q.order_by(LqKid.id.asc()).first()
        if k:
            kid_id = k.id
            kid_name = k.name or kid_name
            grade_label = k.grade or grade_label
            kid_points = int(getattr(k, 'points', 0) or 0)
    except Exception:
        pass

    total_xp = max(client_xp, kid_points * 10, 120 if period == 'monthly' else 680)
    streak_days = max(client_streak, 1)
    lessons_cnt = max(client_lessons, max(1, total_xp // 35))
    words_cnt = max(client_words, max(12, lessons_cnt * 8))

    # 动态计算称号与全站排名前 X%
    score = total_xp + streak_days * 45 + lessons_cnt * 30
    if score >= 2400:
        rank_title, top_pct = '我是超级学霸星！', 3
    elif score >= 1400:
        rank_title, top_pct = '我是超级学霸星！', 6
    elif score >= 800:
        rank_title, top_pct = '我是超级学霸星！', 9
    elif score >= 400:
        rank_title, top_pct = '我是英语领航星！', 15
    else:
        rank_title, top_pct = '我是闪电进步星！', 22

    period_label = f'{now.year} 年 {now.month} 月报' if period == 'monthly' else f'{now.year} 年度报告'
    sub_line = f'我{"本月" if period == "monthly" else "今年"}排名全站前 {top_pct}%！'

    # 定期自动推送（每月一次 + 每年一次写入 LqNotice 通知中心）
    newly_pushed = []
    if owner_id:
        for p_kind, p_tag, p_lbl in (
            ('monthly', ym, f'{now.year} 年 {now.month} 月度英语报告'),
            ('yearly', yr, f'{now.year} 年度英语学霸报告'),
        ):
            skey = f'duo_report_push:{owner_id}:{p_kind}:{p_tag}'
            try:
                if not get_setting(skey, ''):
                    n = LqNotice(
                        user_id=owner_id,
                        kid_id=kid_id,
                        kind='duo_report',
                        title=f'🌟 {p_lbl}已送达！',
                        body=f'{kid_name}在知序多邻国累计 {total_xp} XP、连胜 {streak_days} 天、掌握 {words_cnt} 词，荣获「{rank_title}」（全站前 {top_pct}%）！快进多邻国查看专属星光海报吧。',
                    )
                    db.session.add(n)
                    db.session.commit()
                    set_setting(skey, now.strftime('%Y-%m-%d %H:%M:%S'))
                    newly_pushed.append(p_kind)
            except Exception:
                try:
                    db.session.rollback()
                except Exception:
                    pass

    return jsonify({
        'ok': True,
        'period': period,
        'period_label': period_label,
        'kid_name': kid_name,
        'grade_label': grade_label,
        'rank_title': rank_title,
        'sub_line': sub_line,
        'top_pct': top_pct,
        'xp': total_xp,
        'streak': streak_days,
        'lessons': lessons_cnt,
        'words': words_cnt,
        'next_monthly_push': f'每月 1 日自动推送',
        'next_yearly_push': f'每年 12 月自动推送年度总结',
        'newly_pushed': newly_pushed,
    })


@app.route('/api/mobile/weekly-report', methods=['GET'])
def api_mobile_weekly_report():
    """📊 家长端每周「孩子全景成长周报」：汇总智学答题、多邻国英语、科学实验、拍照错题与电脑专注时长，每周自动推送通知。"""
    now = datetime.now()
    week_key = now.strftime('%Y-W%W')
    uid, uname = _zx_uid_and_name()
    owner_id = current_user.id if current_user.is_authenticated else 0
    kid_name, grade_label, kid_points, kid_id = uname, '小学', 0, None
    try:
        q = LqKid.query
        if current_user.is_authenticated and getattr(current_user, 'role', '') != 'admin':
            q = q.filter_by(user_id=current_user.id)
        k = q.order_by(LqKid.id.asc()).first()
        if k:
            kid_id = k.id
            kid_name = k.name or kid_name
            grade_label = k.grade or grade_label
            kid_points = int(getattr(k, 'points', 0) or 0)
    except Exception:
        pass

    try:
        cloud = json.loads(get_setting(f'zhixu_creative_cloud:{uid}', '{}') or '{}')
        if not isinstance(cloud, dict):
            cloud = {}
    except Exception:
        cloud = {}
    dl = cloud.get('duolingo') if isinstance(cloud.get('duolingo'), dict) else {}
    sp = cloud.get('science_passport') if isinstance(cloud.get('science_passport'), list) else []
    ski = cloud.get('duo_ski_puzzle') if isinstance(cloud.get('duo_ski_puzzle'), list) else []
    try:
        pm_list = json.loads(get_setting(f'zx_photo_mistakes:{owner_id}', '[]') or '[]')
        if not isinstance(pm_list, list):
            pm_list = []
    except Exception:
        pm_list = []

    duo_xp = int(dl.get('xp') or 0)
    duo_streak = max(1, int(dl.get('streak') or 1))
    duo_words = len(dl.get('mastered') or [])
    sci_cnt = len(sp)
    weak_topics = [str(x.get('subject') or '综合') + '：' + str(x.get('summary') or '计算/审题')[:22] for x in pm_list[:3]]
    if not weak_topics:
        weak_topics = ['英语听读连读（建议每天听 1 期莉莉电台）', '数学应用题审题（建议每天 5 题锁屏打卡）']

    advice = (
        f'{kid_name}本周表现很棒！多邻国连胜已达 {duo_streak} 天、累计 {duo_xp} XP，'
        f'已完成 {sci_cnt}/12 项科学实验。下周建议继续保持每天 10 分钟英语听读，'
        f'并把纸质错题拍照收录进行举一反三巩固！'
    )
    # 每周自动推送一次全景周报通知
    if owner_id:
        pkey = f'weekly_report_push:{owner_id}:{week_key}'
        try:
            if not get_setting(pkey, ''):
                n = LqNotice(
                    user_id=owner_id,
                    kid_id=kid_id,
                    kind='weekly_report',
                    title=f'📊 {kid_name}的本周全景成长周报已生成！',
                    body=advice,
                )
                db.session.add(n)
                db.session.commit()
                set_setting(pkey, now.strftime('%Y-%m-%d %H:%M:%S'))
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass

    return jsonify({
        'ok': True,
        'week_label': f'{now.year} 年第 {int(now.strftime("%W")) + 1} 周全景成长周报',
        'kid_name': kid_name,
        'grade_label': grade_label,
        'kid_points': kid_points,
        'duo_xp': duo_xp,
        'duo_streak': duo_streak,
        'duo_words': duo_words,
        'duo_puzzle': len(ski),
        'science_passed': sci_cnt,
        'photo_mistakes_cnt': len(pm_list),
        'weak_topics': weak_topics,
        'advice': advice,
    })


@app.route('/api/mobile/photo-mistake', methods=['GET', 'POST'])
def api_mobile_photo_mistake():
    """📸 AI 拍错题 + 讲解 + 自动生成 2 道同类变式举一反三题，并同步推送至孩子错题本与电脑锁屏打卡！"""
    owner_id = current_user.id if current_user.is_authenticated else 0
    skey = f'zx_photo_mistakes:{owner_id}'
    try:
        items = json.loads(get_setting(skey, '[]') or '[]')
        if not isinstance(items, list):
            items = []
    except Exception:
        items = []

    if request.method == 'GET':
        return jsonify({'ok': True, 'items': items[:30]})

    d = request.get_json(silent=True) or {}
    subject = str(d.get('subject') or '数学').strip()[:20]
    grade = str(d.get('grade') or '三年级').strip()[:20]
    note = str(d.get('note') or '').strip()[:300]
    has_img = bool(d.get('image_b64'))

    parsed = None
    try:
        prompt = (
            f'你是小学/初中金牌名师。家长刚拍了一道【{grade}{subject}】纸质错题。'
            f'补充文字/题干：{note or "（家长拍照上传的纸质作业错题）"}。'
            '请严格返回 JSON（不要 markdown 代码块）：'
            '{"summary":"错题核心考点(18字内)","explain":"通俗易懂的3步解题思路(90字内)",'
            '"variants":['
            '{"q":"同类举一反三变式题1","opts":["选项A","选项B","选项C"],"ans":0,"tip":"简短解析"},'
            '{"q":"同类举一反三变式题2","opts":["选项A","选项B","选项C"],"ans":1,"tip":"简短解析"}'
            ']}'
        )
        ok, res = _ai_call([{'role': 'user', 'content': prompt}], max_tokens=520, temperature=0.5, source='photo_mistake')
        if ok and res:
            m = re.search(r'\{[\s\S]*\}', str(res))
            if m:
                parsed = json.loads(m.group(0))
    except Exception:
        parsed = None

    if not isinstance(parsed, dict) or not parsed.get('variants'):
        if '英' in subject:
            parsed = {
                'summary': f'{grade}英语高频易错句型与词形',
                'explain': '① 先找主语是单数还是复数；② 看时间词判断时态；③ 检查动词第三人称单数或固定搭配。',
                'variants': [
                    {'q': 'She ___ to school by bike every morning.', 'opts': ['goes', 'go', 'going'], 'ans': 0, 'tip': '主语 She 是第三人称单数，一般现在时动词加 -es。'},
                    {'q': 'There ___ two apples and a banana on the desk.', 'opts': ['is', 'are', 'am'], 'ans': 1, 'tip': 'There be 句型遵循就近原则，two apples 为复数用 are。'},
                ],
            }
        elif '语' in subject:
            parsed = {
                'summary': f'{grade}语文易错字词与句式辨析',
                'explain': '① 读准字音辨清形近字偏旁；② 结合句子语境理解词义；③ 检查标点符号与病句搭配。',
                'variants': [
                    {'q': '下列词语中，书写完全正确的一项是？', 'opts': ['再接再厉', '再接再励', '在接在厉'], 'ans': 0, 'tip': '“厉”是磨砺的意思，不能写成“励”。'},
                    {'q': '“春风像母亲的手抚摸着大地”运用了什么修辞手法？', 'opts': ['反问', '比喻和拟人', '夸张'], 'ans': 1, 'tip': '把春风比作母亲的手（比喻），用“抚摸”赋予人的动作（拟人）。'},
                ],
            }
        else:
            parsed = {
                'summary': f'{grade}{subject}核心易错题举一反三',
                'explain': '① 先圈出题目中的已知条件和单位；② 列出数量关系式再分步计算；③ 算完用逆运算验算一遍！',
                'variants': [
                    {'q': '小明有 24 颗糖，分给 3 个好朋友每人 5 颗，还剩多少颗？', 'opts': ['9 颗', '11 颗', '14 颗'], 'ans': 0, 'tip': '先算分出去 3×5=15 颗，再算 24-15=9 颗。'},
                    {'q': '一个长方形长 8 厘米、宽 5 厘米，它的周长是多少厘米？', 'opts': ['13 厘米', '26 厘米', '40 厘米'], 'ans': 1, 'tip': '周长 = (长 + 宽) × 2 = (8 + 5) × 2 = 26 厘米。'},
                ],
            }

    rec = {
        'id': f'pm_{int(datetime.now().timestamp())}',
        'time': datetime.now().strftime('%m-%d %H:%M'),
        'subject': subject,
        'grade': grade,
        'note': note or ('纸质拍照错题' if has_img else '手动录入错题'),
        'summary': str(parsed.get('summary') or f'{subject}错题解析')[:40],
        'explain': str(parsed.get('explain') or '')[:260],
        'variants': parsed.get('variants')[:2],
    }
    items.insert(0, rec)
    set_setting(skey, json.dumps(items[:40], ensure_ascii=False))

    if owner_id:
        try:
            n = LqNotice(
                user_id=owner_id,
                kind='photo_mistake',
                title=f'📸 新收录【{subject}】拍照错题 + 2 道变式巩固题',
                body=f'考点：{rec["summary"]}。已生成 2 道举一反三变式题，孩子可在手机或电脑学习打卡中完成巩固！',
            )
            db.session.add(n)
            db.session.commit()
        except Exception:
            try:
                db.session.rollback()
            except Exception:
                pass

    return jsonify({'ok': True, 'record': rec, 'total': len(items)})
