"""电脑学习助手远程管控、设备配对、锁屏名单、人脸建档与核验、每日作业、番茄钟与扫码解锁路由模块。"""
# 由 lq_app.py 通过 _load_route_module() 在应用初始化末尾加载，共享 lq_app 命名空间且零循环依赖。

@app.route('/api/lockquiz/remote-control', methods=['GET'])
def lq_api_remote_control():
    raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对或令牌无效'}), 401
    dev.last_seen = get_local_now()
    cver = (request.args.get('client_ver') or '').strip()[:30]
    if cver and hasattr(dev, 'client_version'):
        dev.client_version = cver
    active_app = (request.args.get('active_app') or '').strip()[:40]
    if active_app:
        try:
            _dcfg_tmp = _lq_load_cfg(dev)
            if _dcfg_tmp.get('active_app_label') != active_app:
                _dcfg_tmp['active_app_label'] = active_app
                _dcfg_tmp['active_app_at'] = time.time()
                dev.config_json = json.dumps(_dcfg_tmp, ensure_ascii=False)
        except Exception:
            pass
    db.session.commit()
    rc = _get_device_remote_control(dev)
    dev_cfg = _lq_load_cfg(dev)
    hard_lock_at = float(dev_cfg.get('hard_lock_at') or 0)
    force_lock_at = float(dev_cfg.get('force_lock_at') or 0)
    open_now_at = float(dev_cfg.get('open_now_at') or 0)
    remote_override_until = float(dev_cfg.get('remote_override_until') or 0)
    face_skip_until = float(dev_cfg.get('face_skip_until') or 0)
    pause_active = str(dev_cfg.get('pause_date') or '').strip() == get_local_now().strftime('%Y-%m-%d')
    hard_lock_active = hard_lock_at > 0 and hard_lock_at >= open_now_at
    return jsonify({
        'ok': True,
        'device_id': dev.id,
        'device_name': dev.name or f'设备#{dev.id}',
        'computer_enabled': bool(rc['computer_enabled']) and not hard_lock_active,
        'hard_lock_active': hard_lock_active,
        'hard_lock_at': hard_lock_at,
        'force_lock_at': force_lock_at,
        'open_now_at': open_now_at,
        'remote_override_until': remote_override_until,
        'pause_active': pause_active,
        'face_skip_active': bool(time.time() < face_skip_until) or bool(dev_cfg.get('admin_face_bypass')),
        'xiaodou_enabled': rc['xiaodou_enabled'],
        'xiaodou_homework_only': rc['xiaodou_homework_only'],
        'allow_learning': rc['allow_learning'],
        'allow_pets': rc['allow_pets'],
        'allow_duolingo': rc['allow_duolingo'],
        'allow_science_lab': rc['allow_science_lab'],
        'allow_quiet_book': rc['allow_quiet_book'],
        'allow_perler_beads': rc['allow_perler_beads'],
        'allow_beatbox': rc['allow_beatbox'],
        'allow_guka_squishy': rc['allow_guka_squishy'],
        'allow_story_book': rc['allow_story_book'],
        'allow_dream_town': rc['allow_dream_town'],
        'allow_ai_apps': rc['allow_ai_apps'],
        'allow_wechat_checkin': rc['allow_wechat_checkin'],
        'allow_online_class': rc['allow_online_class'],
        'allow_screen_tools': rc['allow_screen_tools'],
        'video_guard_enabled': rc['video_guard_enabled'],
        'game_guard_enabled': rc.get('game_guard_enabled', True),
        'quiz_unlock_minutes': int(rc.get('quiz_unlock_minutes') or 30),
        'video_guard_keywords': rc['video_guard_keywords'],
        'eye_care_enabled': rc['eye_care_enabled'],
        'eye_rest_202020_enabled': rc['eye_rest_202020_enabled'],
        'bedtime_lock_enabled': rc['bedtime_lock_enabled'],
        'bedtime_start': rc['bedtime_start'],
        'bedtime_end': rc['bedtime_end'],
        'pet_time_limit_min': rc['pet_time_limit_min'],
        'ai_apps_time_limit_min': rc['ai_apps_time_limit_min'],
        'xiaodou_time_limit_min': rc['xiaodou_time_limit_min'],
        'wechat_time_limit_min': rc['wechat_time_limit_min'],
        'online_class_time_limit_min': rc['online_class_time_limit_min'],
        'lock_message': rc['lock_message'] if rc.get('lock_message') else ('家长已锁住这台电脑（答题也解不开），点「立即开放」或「恢复正常」解除。' if hard_lock_active else ''),
        'study_lock_seq': int(rc.get('study_lock_seq') or 0),
        'unlock_now_seq': int(rc.get('unlock_now_seq') or 0),
        'cast_media': dev_cfg.get('cast_media') if isinstance(dev_cfg.get('cast_media'), dict) else None,
    })


@app.route('/api/lockquiz/lock-state-sync', methods=['POST'])
def lq_api_lock_state_sync():
    """客户端本地解锁（家长密码 / 扫码 / 答题通关）后立即同步服务端状态，清除「家长已锁定」残留标签。"""
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False}), 401
    dev.last_seen = get_local_now()
    cver = str(d.get('client_ver') or '').strip()[:30]
    if cver and hasattr(dev, 'client_version'):
        dev.client_version = cver
    locked = bool(d.get('locked', False))
    if not locked:
        dev_cfg = _lq_load_cfg(dev)
        dev_cfg['hard_lock_at'] = 0
        dev_cfg['open_now_at'] = int(time.time())
        dev.config_json = json.dumps(dev_cfg, ensure_ascii=False)
        rc = _get_device_remote_control(dev)
        rc['computer_enabled'] = True
        _save_device_remote_control(dev, rc)
    db.session.commit()
    return jsonify({'ok': True, 'locked': locked})


@app.route('/api/lockquiz/checkin-today-status', methods=['GET'])
def lq_api_checkin_today_status():
    """桌面端锁屏强校验：必须确认孩子今天已在服务端完成答题或每日打卡，才允许开放电脑。"""
    raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    owner_id = dev.owner_id or 0
    today = get_local_now().strftime('%Y-%m-%d')
    today_start = get_local_now().replace(hour=0, minute=0, second=0, microsecond=0)
    passed = False
    answered = 0
    try:
        answered = LqRecord.query.filter(
            LqRecord.owner_id == owner_id,
            LqRecord.created_at >= today_start,
        ).count()
        if answered >= 1:
            passed = True
    except Exception:
        pass
    if not passed:
        try:
            pts_today = LqPointLog.query.filter(
                LqPointLog.owner_id == owner_id,
                LqPointLog.created_at >= today_start,
                LqPointLog.delta > 0,
            ).count()
            if pts_today >= 1:
                passed = True
        except Exception:
            pass
    if not passed and get_setting(f'daily_bonus:{dev.id}:{today}', '') == '1':
        passed = True
    return jsonify({'ok': True, 'passed_today': passed, 'answered_today': answered})


@app.route('/api/lockquiz/lock-members', methods=['GET'])
def lq_api_lock_members():
    """锁屏端免登录拉取本设备配置的学生名单（供孩子先选名字再做人脸匹配与系统出题）。"""
    raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    cfg = _lq_load_cfg(dev)
    default_count = max(3, min(30, int(cfg.get('count') or 5)))
    default_pass = max(60, min(100, int(cfg.get('pass_score') or 80)))
    default_books = cfg.get('books') if isinstance(cfg.get('books'), dict) else {}
    # 自动同步：合并「当前设备配置成员 + 同家庭其他设备成员 + 智学中心 LqKid 全部孩子档案与实时积分」
    kid_points_map = {}
    kid_names_order = []
    try:
        for s in LqKid.query.filter_by(owner_id=dev.owner_id).order_by(LqKid.id.asc()).limit(30).all():
            nm = (s.name or '').strip()
            if nm:
                kid_points_map[nm] = max(0, int(s.points or 0))
                kid_names_order.append(nm)
    except Exception:
        pass
    member_by_name = {}
    ordered_names = []
    def _parse_grade(raw_g):
        if str(raw_g).strip().lower() in ('0', 'k', 'kindergarten', '幼儿园', '小班', '中班', '大班'):
            return 0
        zh_map = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8, '九': 9}
        s_g = str(raw_g or '').strip()
        for k, v in zh_map.items():
            if k in s_g:
                return v
        try:
            return max(0, min(9, int(s_g if s_g != '' else 3)))
        except Exception:
            return 3
    def _ingest_member(m):
        if not isinstance(m, dict):
            return
        nm = str(m.get('name') or '').strip()
        if not nm:
            return
        g_val = _parse_grade(m.get('grade'))
        rec = {
            'name': nm,
            'grade': g_val,
            'grade_label': '幼儿园' if g_val == 0 else f'{g_val}年级',
            'count': max(3, min(30, int(m.get('count') or default_count))),
            'pass_score': max(60, min(100, int(m.get('pass_score') or default_pass))),
            'subjects': list(m.get('subjects') or cfg.get('subjects') or ['math', 'chinese', 'english', 'geography', 'science']),
            'books': m.get('books') if isinstance(m.get('books'), dict) else default_books,
            'points': int(kid_points_map.get(nm, 0)),
        }
        if nm not in member_by_name:
            ordered_names.append(nm)
            member_by_name[nm] = rec
        else:
            # 补充已有条目缺失的课本/题数配置
            if not member_by_name[nm].get('books') and rec.get('books'):
                member_by_name[nm]['books'] = rec['books']
    for m in (cfg.get('members') or []):
        _ingest_member(m)
    try:
        for other_dev in LqDevice.query.filter_by(owner_id=dev.owner_id).limit(10).all():
            if other_dev.id == dev.id:
                continue
            ocfg = _lq_load_cfg(other_dev)
            for m in (ocfg.get('members') or []):
                _ingest_member(m)
    except Exception:
        pass
    for nm in kid_names_order:
        if nm not in member_by_name:
            _ingest_member({'name': nm, 'grade': cfg.get('grade', 3), 'count': default_count, 'pass_score': default_pass, 'books': default_books})
    members = [member_by_name[nm] for nm in ordered_names]
    if not members:
        members.append({'name': '小同学', 'grade': 3, 'grade_label': '3年级', 'count': default_count, 'pass_score': default_pass, 'subjects': ['math', 'chinese', 'english'], 'books': default_books, 'points': 0})
    prof_key = f'lock_face_profiles:{dev.owner_id}'
    try:
        profiles = json.loads(get_setting(prof_key, '{}') or '{}')
        if not isinstance(profiles, dict):
            profiles = {}
    except Exception:
        profiles = {}
    for m in members:
        pinfo = profiles.get(m['name'])
        m['has_face'] = bool(isinstance(pinfo, dict) and pinfo.get('algo') in ('deep_128d', 'frontal_v2') and isinstance(pinfo.get('vec'), list) and len(pinfo.get('vec')) >= 32)
        m['face_algo'] = str(pinfo.get('algo') or '') if isinstance(pinfo, dict) else ''
        m['enrolled_at'] = str(pinfo.get('enrolled_at') or '') if isinstance(pinfo, dict) else ''
    admin_bypass = bool(cfg.get('admin_face_bypass'))
    face_skip = bool(time.time() < float(cfg.get('face_skip_until') or 0)) or admin_bypass
    return jsonify({
        'ok': True,
        'device_name': dev.name or f'设备#{dev.id}',
        'members': members,
        'face_skip': face_skip,
        'admin_face_bypass': admin_bypass,
    })


@app.route('/api/lockquiz/device-members', methods=['POST'])
def lq_api_device_members_manage():
    """家长/管理员在电脑端直接添加、修改或删除孩子姓名与年级，立即同步锁屏左上角名单。"""
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    cfg = _lq_load_cfg(dev)
    act = str(d.get('act') or 'upsert').strip()
    members = [m for m in (cfg.get('members') or []) if isinstance(m, dict) and (m.get('name') or '').strip()]
    if act == 'delete':
        target_name = str(d.get('name') or '').strip()[:40]
        members = [m for m in members if str(m.get('name') or '').strip() != target_name]
    elif act == 'upsert':
        name = str(d.get('name') or '').strip()[:40]
        if not name:
            return jsonify({'ok': False, 'error': '请输入孩子姓名'}), 400
        try:
            grade = max(0, min(9, int(d.get('grade', 3))))
        except Exception:
            grade = 3
        old_name = str(d.get('old_name') or '').strip()[:40]
        found = False
        for m in members:
            if str(m.get('name') or '').strip() in (name, old_name) and (old_name or str(m.get('name') or '').strip() == name):
                m['name'] = name
                m['grade'] = grade
                found = True
                break
        if not found:
            members.append({
                'name': name,
                'grade': grade,
                'count': max(3, min(30, int(cfg.get('count') or 5))),
                'pass_score': max(60, min(100, int(cfg.get('pass_score') or 80))),
                'subjects': ['math', 'chinese', 'english', 'geography', 'science'],
            })
        # 双向同步至智学中心 LqKid 孩子档案，确保网页端与电脑助手名单与积分完全互通
        try:
            exist_kid = LqKid.query.filter_by(owner_id=dev.owner_id, name=name).first()
            if not exist_kid:
                db.session.add(LqKid(owner_id=dev.owner_id, name=name, points=0, debt=0))
        except Exception:
            pass
    elif act == 'set_admin_bypass':
        cfg['admin_face_bypass'] = bool(d.get('enabled'))
        dev.config_json = json.dumps(cfg, ensure_ascii=False)
        db.session.commit()
        return jsonify({'ok': True, 'admin_face_bypass': bool(cfg['admin_face_bypass'])})
    cfg['members'] = members
    dev.config_json = json.dumps(cfg, ensure_ascii=False)
    db.session.commit()
    return jsonify({'ok': True, 'members': members})


@app.route('/api/lockquiz/verify-parent-pin', methods=['POST'])
def lq_api_verify_parent_pin():
    """锁屏端实时校验家长管理密码（自动读取后台「家长密码」配置，后台改完立即生效）。"""
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    pin = str(d.get('pin') or '').strip()
    if not pin:
        return jsonify({'ok': False, 'error': '请输入家长管理密码'}), 400
    cfg = _lq_load_cfg(dev)
    # 1. 校验网页端「家长密码」tab 保存的哈希密码（salt + admin_hash）
    if cfg.get('salt') and cfg.get('admin_hash'):
        try:
            if LQR.check_parent_password(pin, cfg.get('salt'), cfg.get('admin_hash')):
                return jsonify({'ok': True})
        except Exception:
            try:
                if LQR.hash_parent_password(pin, cfg.get('salt'))[1] == cfg.get('admin_hash'):
                    return jsonify({'ok': True})
            except Exception:
                pass
    # 2. 兼容电脑端或新版后台保存的 parent_pin / pin
    valid_pins = set()
    for k in ('parent_pin', 'pin', 'admin_pin', 'unlock_pin'):
        v = str(cfg.get(k) or '').strip()
        if v:
            valid_pins.add(v)
    if not valid_pins and not cfg.get('admin_hash'):
        valid_pins.update({'8888', '123456'})
    if pin in valid_pins:
        return jsonify({'ok': True})
    return jsonify({'ok': False, 'error': '家长管理密码不正确，请联系家长输入或用手机扫码进入'}), 403


@app.route('/api/lockquiz/set-parent-pin', methods=['POST'])
def lq_api_set_parent_pin():
    """在已校验的家长管理面板中修改家长管理密码并同步到后台配置。"""
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    new_pin = str(d.get('new_pin') or '').strip()
    if len(new_pin) < 4 or len(new_pin) > 20:
        return jsonify({'ok': False, 'error': '新密码需为 4~20 位数字或字母'}), 400
    cfg = _lq_load_cfg(dev)
    cfg['parent_pin'] = new_pin
    cfg['pin'] = new_pin
    dev.config_json = json.dumps(cfg, ensure_ascii=False)
    db.session.commit()
    return jsonify({'ok': True, 'msg': '家长管理密码已更新并同步至云端'})


@app.route('/api/lockquiz/lock-quiz-start', methods=['POST'])
def lq_api_lock_quiz_start():
    """锁屏端免登录：按所选学生的年级与规则，由系统自动生成一轮智学中心打卡题目。"""
    import random as _rnd_q
    raw_key = (request.headers.get('X-Device-Key') or (request.get_json(silent=True) or {}).get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    data = request.get_json(silent=True) or {}
    member_name = str(data.get('member') or '').strip()
    cfg = _lq_load_cfg(dev)
    matched = None
    for m in (cfg.get('members') or []):
        if isinstance(m, dict) and str(m.get('name') or '').strip() == member_name:
            matched = m
            break
    raw_g = (matched or {}).get('grade') if matched is not None else data.get('grade')
    if str(raw_g).strip().lower() in ('0', 'k', 'kindergarten', '幼儿园', '小班', '中班', '大班'):
        grade = 0
    else:
        try:
            grade = max(0, min(9, int(raw_g if raw_g is not None and str(raw_g).strip() != '' else 3)))
        except Exception:
            grade = 3
    grade_label = '幼儿园' if grade == 0 else f'{grade}年级'
    count = max(3, min(30, int((matched or {}).get('count') or cfg.get('count') or 5)))
    pass_score = max(60, min(100, int((matched or {}).get('pass_score') or cfg.get('pass_score') or 80)))
    member_books = (matched or {}).get('books') if isinstance((matched or {}).get('books'), dict) else (cfg.get('books') if isinstance(cfg.get('books'), dict) else {})
    member_subjects = list((matched or {}).get('subjects') or cfg.get('subjects') or ['数学', '语文', '英语'])

    # 读取该孩子近 7 天已出过的题目，保证每天内容新鲜不重复！
    recent_key = f'lock_recent_qs:{dev.owner_id}:{member_name or "小同学"}'
    try:
        recent_list = json.loads(get_setting(recent_key, '[]') or '[]')
        if not isinstance(recent_list, list):
            recent_list = []
    except Exception:
        recent_list = []
    recent_set = set(str(x) for x in recent_list[-120:])

    qs = []
    # 0. 先从该学生的「错题汇总本」自动抽取最多 2 道未掌握错题，实现「答错下次必重出」！
    wb_key = f'lock_wrong_book:{dev.owner_id}:{member_name or "小同学"}'
    try:
        wb_list = json.loads(get_setting(wb_key, '[]') or '[]')
        if not isinstance(wb_list, list):
            wb_list = []
    except Exception:
        wb_list = []
    review_only = bool(data.get('review_only'))
    unmastered = [w for w in wb_list if isinstance(w, dict) and not w.get('mastered') and w.get('q') and w.get('ans')]
    _rnd_q.shuffle(unmastered)
    take_review = unmastered[:count] if review_only else unmastered[:min(2, max(1, count - 2))]
    seen_qs = set()
    for w in take_review:
        o = list(w.get('opts') or [w['ans']])
        _rnd_q.shuffle(o)
        item_r = {
            'subject': w.get('subject') or '错题重练',
            'q': w['q'], 'opts': o, 'ans': str(w['ans']),
            'hint': w.get('hint') or '💡 思路引导：这道题上次答错过，先认真读一遍关键词，排除明显不对的选项再思考哦！',
            'kind': w.get('kind') or 'choice',
            'audio_text': w.get('audio_text') or '',
            'audio_lang': w.get('audio_lang') or 'zh-CN',
            'is_review': True,
        }
        qs.append(item_r)
        seen_qs.add(w['q'])

    # 0.5 优先调用智学中心课本题库引擎（lq_questions）：严格覆盖所选课本 + 按年级/科目出题 + 结合 recent_set 每天不重复！
    if not review_only and len(qs) < count:
        try:
            import lq_questions as _lqq
            zh_grades = ['一年级', '一年级', '二年级', '三年级', '四年级', '五年级', '六年级', '七年级', '八年级', '九年级']
            g_cn = zh_grades[max(0, min(9, grade))]
            subj_norm_map = {'math': '数学', 'chinese': '语文', 'english': '英语', 'science': '科学', 'geography': '地理',
                             '数学': '数学', '语文': '语文', '英语': '英语', '科学': '科学', '地理': '地理'}
            cn_subjs = []
            for sb in member_subjects:
                mapped = subj_norm_map.get(str(sb).strip().lower(), subj_norm_map.get(str(sb).strip(), ''))
                if mapped in ('数学', '语文', '英语') and mapped not in cn_subjs:
                    cn_subjs.append(mapped)
            if not cn_subjs:
                cn_subjs = ['数学', '语文', '英语']

            def _convert_lqq(q_obj, fallback_subj):
                if not q_obj or not getattr(q_obj, 'text', None):
                    return None
                qtxt = str(q_obj.text).strip()
                ans = str(getattr(q_obj, 'answer', '') or '').strip()
                if not qtxt or not ans or qtxt in seen_qs:
                    return None
                raw_opts = list(getattr(q_obj, 'options', None) or [])
                if len(raw_opts) < 2:
                    # 填空/计算题自动补齐 4 个干扰项，适配锁屏极速点选
                    opt_set = {ans}
                    try:
                        num_a = int(ans)
                        for delta in (-10, -3, -2, -1, 1, 2, 3, 10):
                            if len(opt_set) >= 4:
                                break
                            if num_a + delta >= 0:
                                opt_set.add(str(num_a + delta))
                    except Exception:
                        return None
                    raw_opts = list(opt_set)
                if ans not in raw_opts:
                    raw_opts.append(ans)
                _rnd_q.shuffle(raw_opts)
                explain_raw = str(getattr(q_obj, 'explain', '') or '')
                try:
                    hint_txt = _lqq.mask_answer(explain_raw, ans) if explain_raw else ''
                except Exception:
                    hint_txt = ''
                unit_tag = f' · {q_obj.unit}' if getattr(q_obj, 'unit', '') else ''
                return {
                    'subject': f'{getattr(q_obj, "subject", fallback_subj) or fallback_subj}{unit_tag}',
                    'q': qtxt,
                    'opts': raw_opts[:4],
                    'ans': ans,
                    'hint': ('💡 课本思路提示：' + hint_txt) if hint_txt else '💡 思路引导：结合课本单元知识点，先排除明显不符的选项再作答哦！',
                    'kind': 'choice',
                    'audio_text': '',
                    'audio_lang': 'zh-CN',
                    'is_review': False,
                }

            # 先按家长所选课本（member_books）轮流抽题，确保覆盖每一本已选课本
            active_books = [(sb, bcfg) for sb, bcfg in (member_books or {}).items() if isinstance(bcfg, dict) and bcfg.get('book')]
            _rnd_q.shuffle(active_books)
            book_tries = 0
            while active_books and len(qs) < count and book_tries < count * 3:
                sb_k, bcfg = active_books[book_tries % len(active_books)]
                book_tries += 1
                try:
                    q_obj = _lqq.make_book_q(bcfg)
                    if q_obj and q_obj.text not in recent_set and q_obj.text not in seen_qs:
                        conv = _convert_lqq(q_obj, sb_k)
                        if conv:
                            qs.append(conv)
                            seen_qs.add(conv['q'])
                except Exception:
                    continue

            # 不足题数时按智学中心对应年级+科目继续出每日新题（跳过近 7 天已出过的 recent_set）
            subj_idx = 0
            guard = 0
            while len(qs) < count and guard < count * 4:
                sb_cn = cn_subjs[subj_idx % len(cn_subjs)]
                subj_idx += 1
                guard += 1
                try:
                    q_obj = _lqq.make_one(g_cn, sb_cn, seen=seen_qs, history=recent_set)
                    conv = _convert_lqq(q_obj, sb_cn)
                    if conv:
                        qs.append(conv)
                        seen_qs.add(conv['q'])
                except Exception:
                    continue
        except Exception:
            pass

    # 1. 严格按对应年级生成数学/启蒙计算题（带启发式思路提示，绝不直接告知答案）
    math_cnt = 0 if (review_only and len(qs) >= count) else max(1, (2 if count >= 4 else 1) - (1 if len(qs) >= 2 else 0))
    for _ in range(math_cnt):
        if grade == 0:
            a, b = _rnd_q.randint(1, 5), _rnd_q.randint(1, 4)
            ans = a + b
            qtxt = f'🍎 {a} 个苹果再加 {b} 个苹果，一共是几个？'
            hint = f'💡 思路引导：伸出小手指，先数出 {a} 个，再接着往后数 {b} 个，看看一共数到几哦！'
        elif grade == 1:
            a, b = _rnd_q.randint(5, 15), _rnd_q.randint(2, 9)
            op = _rnd_q.choice(['+', '-'])
            if op == '-' and a < b: a, b = b, a
            ans = a + b if op == '+' else a - b
            qtxt = f'{a} {op} {b} = ?'
            hint = f'💡 思路引导：可以用「凑十法」或把 {b} 拆成小份，从 {a} 开始{"往后加" if op == "+" else "往前减"}，慢慢算就不会错！'
        elif grade == 2:
            if _rnd_q.random() < 0.5:
                a, b = _rnd_q.randint(2, 9), _rnd_q.randint(2, 9)
                ans, qtxt = a * b, f'{a} × {b} = ?'
                hint = f'💡 思路引导：默背一下关于 {min(a, b)} 的乘法口诀，想想 {a} 个 {b} 相加是多少？'
            else:
                a, b = _rnd_q.randint(21, 68), _rnd_q.randint(12, 31)
                ans, qtxt = a + b, f'{a} + {b} = ?'
                hint = f'💡 思路引导：先把十位和十位相加（{a // 10 * 10}+{b // 10 * 10}），再把个位和个位相加（{a % 10}+{b % 10}），最后合起来！'
        elif grade == 3:
            if _rnd_q.random() < 0.5:
                a, b = _rnd_q.randint(12, 39), _rnd_q.randint(3, 8)
                ans, qtxt = a * b, f'{a} × {b} = ?'
                hint = f'💡 思路引导：把 {a} 拆成整十数 {a // 10 * 10} 和个位数 {a % 10}，分别乘以 {b} 后再把两个积相加！'
            else:
                b = _rnd_q.randint(3, 9)
                ans = _rnd_q.randint(4, 12)
                a = b * ans
                qtxt = f'{a} ÷ {b} = ?'
                hint = f'💡 思路引导：想一想「几乘以 {b} 刚好等于 {a}」？用乘法口诀倒推就很快能找到思路！'
        elif grade == 4:
            a, b = _rnd_q.randint(12, 28), _rnd_q.randint(11, 19)
            ans, qtxt = a * b, f'{a} × {b} = ?'
            hint = f'💡 思路引导：利用乘法分配律，把 {b} 拆成 10 + {b - 10}，先算 {a}×10，再算 {a}×{b - 10}，最后把两部分相加！'
        elif grade in (5, 6):
            a, b = _rnd_q.randint(3, 9), _rnd_q.randint(4, 15)
            ans = b
            qtxt = f'解方程：{a}x + {a} = {a * b + a}，则 x = ?'
            hint = f'💡 思路引导：第一步等式两边同时减去 {a}，得到 {a}x = {a * b}；第二步两边再同时除以 {a} 就能算出 x！'
        else:
            a, b, c = _rnd_q.randint(2, 7), _rnd_q.randint(3, 12), _rnd_q.randint(2, 9)
            ans = b
            qtxt = f'已知 {a}x - {c} = {a * b - c}，求 x 的值？'
            hint = f'💡 思路引导：先把常数项 -{c} 移到等号右边变成 +{c}，合并后再把等号两边同时除以系数 {a}！'
        opts = {str(ans)}
        while len(opts) < 4:
            step = _rnd_q.choice([-2, -1, 1, 2, 3]) if grade <= 1 else _rnd_q.choice([-10, -3, -2, -1, 1, 2, 3, 10])
            cand = ans + step
            if cand >= 0:
                opts.add(str(cand))
        opt_list = list(opts)
        _rnd_q.shuffle(opt_list)
        # 1年级及以上首道数学计算题采用直接口算填空（防四选一瞎蒙），其余为选择题
        q_kind = 'fill' if (grade >= 1 and len(qs) == 0) else 'choice'
        qs.append({'subject': '数学启蒙' if grade == 0 else ('数学口算填空' if q_kind == 'fill' else '数学'), 'q': qtxt, 'opts': opt_list, 'ans': str(ans), 'hint': hint, 'kind': q_kind, 'audio_text': '', 'audio_lang': 'zh-CN', 'is_review': False})

    # 2. 严格分年级（0=幼儿园, 1..9=一至九年级）专属多学科题库（含语文听写 + 英语听写 + 启发式提示）
    STRICT_GRADE_BANKS = {
        0: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '大苹果', 'audio_lang': 'zh-CN', 'q': '🎧 请听读音，选出听到的中文词语：', 'opts': ['大苹果', '小香蕉', '红番茄', '黄橘子'], 'ans': '大苹果', 'hint': '💡 思路引导：仔细听第一个字是「大」，后面是一种圆圆红红的水果名字哦，可以点「放慢听」再听一遍！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'cat', 'audio_lang': 'en-US', 'q': '🎧 请听英语发音，选出对应的小动物单词：', 'opts': ['cat', 'dog', 'fish', 'bird'], 'ans': 'cat', 'hint': '💡 思路引导：注意听开头是 /k/ 的声音，代表爱吃鱼、会喵喵叫的小动物！'},
            {'subject': '语言启蒙', 'kind': 'choice', 'q': '过马路时，红灯停，绿灯应该怎么走？', 'opts': ['绿灯行', '快跑过去', '原地转圈', '闭眼睛走'], 'ans': '绿灯行', 'hint': '💡 思路引导：背一背交通安全儿歌：「红灯停，绿灯___，黄灯亮了等一等」！'},
            {'subject': '自然常识', 'kind': 'choice', 'q': '白天挂在天上、带给我们阳光和温暖的是？', 'opts': ['太阳', '月亮', '路灯', '气球'], 'ans': '太阳', 'hint': '💡 思路引导：想一想白天亮晶晶照亮大地、晚上才下山的是天上的哪颗星？'},
        ],
        1: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '春天', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请仔细听读音，选出正确的词语：', 'opts': ['春天', '夏天', '秋天', '冬天'], 'ans': '春天', 'hint': '💡 思路引导：听一听声母是 ch-，描写百花盛开、燕子飞回来的季节！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'apple', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听发音，选出对应的英文单词：', 'opts': ['apple', 'book', 'pen', 'desk'], 'ans': 'apple', 'hint': '💡 思路引导：注意开头字母发 /æ/ 音，双写 p，是一种常见水果！'},
            {'subject': '地理常识', 'kind': 'choice', 'q': '我们的祖国叫什么名字？', 'opts': ['中国', '英国', '法国', '巴西'], 'ans': '中国', 'hint': '💡 思路引导：五星红旗代表的是我们伟大祖国的简称哦！'},
            {'subject': '科学', 'kind': 'choice', 'q': '鱼儿在水里呼吸主要靠什么器官？', 'opts': ['鳃', '耳朵', '鼻子', '翅膀'], 'ans': '鳃', 'hint': '💡 思路引导：观察鱼头两侧一张一合的部位，专门用来过滤水里的氧气！'},
        ],
        2: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '温暖', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请听读音，选出字形完全正确的词语：', 'opts': ['温暖', '温暧', '湿暖', '温缓'], 'ans': '温暖', 'hint': '💡 思路引导：第二个字跟太阳有关所以是「日」字旁，不要和「爱」字混在一起哦！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'Good morning', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听句子，选出听到的英文问候语：', 'opts': ['Good morning', 'Good night', 'Goodbye', 'Thank you'], 'ans': 'Good morning', 'hint': '💡 思路引导：听一听第二个词以 m- 开头，代表早上起床见面的问候！'},
            {'subject': '地理常识', 'kind': 'choice', 'q': '太阳每天从哪个方向升起？', 'opts': ['东方', '西方', '南方', '北方'], 'ans': '东方', 'hint': '💡 思路引导：记住口诀「早起面向太阳，前面是东，后面是西」！'},
            {'subject': '科学', 'kind': 'choice', 'q': '水结成冰需要降到多少摄氏度以下？', 'opts': ['0℃', '50℃', '100℃', '37℃'], 'ans': '0℃', 'hint': '💡 思路引导：水的冰点是最基础的温度分界点，比人体体温 37℃ 低得多！'},
        ],
        3: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '专心致志', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请听成语读音，选出书写完全正确的一项：', 'opts': ['专心致志', '专心至志', '砖心致志', '专新致志'], 'ans': '专心致志', 'hint': '💡 思路引导：第三个字是「到达、集中」的意思（左边至、右边反文旁），形容一心一意学习！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'library', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听发音（可点放慢听），选出正确拼写：', 'opts': ['library', 'libary', 'school', 'hospital'], 'ans': 'library', 'hint': '💡 思路引导：按音节拆成 li-bra-ry，中间有个 r 音不要漏掉，意思是借书看书的地方！'},
            {'subject': '地理', 'kind': 'choice', 'q': '中国的首都是哪座城市？', 'opts': ['北京', '上海', '广州', '成都'], 'ans': '北京', 'hint': '💡 思路引导：天安门广场和故宫就坐落在这座北方历史名城！'},
            {'subject': '科学', 'kind': 'choice', 'q': '水在标准大气压下沸腾的温度是？', 'opts': ['100℃', '0℃', '60℃', '80℃'], 'ans': '100℃', 'hint': '💡 思路引导：0℃ 是结冰点，水烧开冒泡的沸点刚好是一个整百数！'},
        ],
        4: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '横看成岭侧成峰', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请听诗句，选出字形完全正确的一句：', 'opts': ['横看成岭侧成峰', '横看成领侧成峰', '横看成岭测成峰', '横看成岭侧成锋'], 'ans': '横看成岭侧成峰', 'hint': '💡 思路引导：「岭」和「峰」都是描写山的，所以两个字都带「山」字旁哦！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'breakfast', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听单词发音，选出正确拼写：', 'opts': ['breakfast', 'breakfest', 'lunch', 'dinner'], 'ans': 'breakfast', 'hint': '💡 思路引导：这是一个合成词，由 break（打破）+ fast（禁食）组成，意思是每天的第一顿饭！'},
            {'subject': '地理', 'kind': 'choice', 'q': '中国最长的河流是哪一条？', 'opts': ['长江', '黄河', '珠江', '松花江'], 'ans': '长江', 'hint': '💡 思路引导：它全长约 6300 千米，横贯我国中部，名字里就带一个「长」字！'},
            {'subject': '科学', 'kind': 'choice', 'q': '电路中能让小灯泡亮起来的必须条件是形成？', 'opts': ['闭合回路', '断路', '单根导线', '塑料连接'], 'ans': '闭合回路', 'hint': '💡 思路引导：电流必须从电池正极出发，经过灯泡再回到负极，不能中间断开！'},
        ],
        5: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '栩栩如生', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请听成语，选出书写完全正确的一项：', 'opts': ['栩栩如生', '诩诩如生', '栩栩入生', '羽羽如生'], 'ans': '栩栩如生', 'hint': '💡 思路引导：前两个字左边是「木」字旁，右边是「羽」，形容艺术形象非常逼真像活的一样！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'favorite', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听发音，选出拼写正确的单词：', 'opts': ['favorite', 'faverite', 'family', 'festival'], 'ans': 'favorite', 'hint': '💡 思路引导：按音节拆成 fa-vo-rite，意思是「最喜欢的」，注意中间是 o 不是 e！'},
            {'subject': '地理', 'kind': 'choice', 'q': '世界上面积最大的大洋是？', 'opts': ['太平洋', '大西洋', '印度洋', '北冰洋'], 'ans': '太平洋', 'hint': '💡 思路引导：它位于亚洲、大洋洲和美洲之间，占了地球海洋总面积的近一半！'},
            {'subject': '科学', 'kind': 'choice', 'q': '植物进行光合作用主要需要？', 'opts': ['阳光、水和二氧化碳', '只要泥土', '只需要氧气', '不需要阳光'], 'ans': '阳光、水和二氧化碳', 'hint': '💡 思路引导：植物在太阳照射下吸收空气中的二氧化碳和根部水分，制造养分并释放氧气！'},
        ],
        6: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '精益求精', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请听成语，选出字形完全正确的一项：', 'opts': ['精益求精', '精意求精', '精易求精', '经益求精'], 'ans': '精益求精', 'hint': '💡 思路引导：第二个字表示「更加」，意思是已经很好了还要追求更好！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'science', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听发音，选出正确拼写：', 'opts': ['science', 'scence', 'sience', 'silence'], 'ans': 'science', 'hint': '💡 思路引导：开头是 sc- 组合，后面接 -ience，注意不要漏掉字母 c 哦！'},
            {'subject': '地理', 'kind': 'choice', 'q': '地球自转一周大约需要多长时间？', 'opts': ['24 小时', '365 天', '30 天', '12 小时'], 'ans': '24 小时', 'hint': '💡 思路引导：地球自转产生昼夜交替，白天加黑夜合起来正好是一天！'},
            {'subject': '科学', 'kind': 'choice', 'q': '太阳系中离太阳最近的行星是？', 'opts': ['水星', '金星', '地球', '火星'], 'ans': '水星', 'hint': '💡 思路引导：按由近到远背诵八大行星顺序：「___、金、地、火、木、土、天、海」！'},
        ],
        7: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '锲而不舍', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请听成语，选出书写完全正确的一项：', 'opts': ['锲而不舍', '契而不舍', '锲尔不舍', '窃而不舍'], 'ans': '锲而不舍', 'hint': '💡 思路引导：「锲」是用刀雕刻的意思，所以是「金」字旁，比喻有恒心不放弃！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'environment', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听发音（可放慢听），选出正确拼写：', 'opts': ['environment', 'enviroment', 'experiment', 'government'], 'ans': 'environment', 'hint': '💡 思路引导：按音节拆成 en-vi-ron-ment，注意中间有一个常被漏掉的字母 n！'},
            {'subject': '地理', 'kind': 'choice', 'q': '划分地球南北半球的分界线是？', 'opts': ['赤道', '本初子午线', '北回归线', '南极圈'], 'ans': '赤道', 'hint': '💡 思路引导：它是 0° 纬线，也是地球上最长的一条纬线圈！'},
            {'subject': '科学', 'kind': 'choice', 'q': '细胞中控制生物遗传信息的结构是？', 'opts': ['细胞核', '细胞壁', '液泡', '细胞膜'], 'ans': '细胞核', 'hint': '💡 思路引导：它就像细胞的「司令部」，里面藏着决定性状的 DNA！'},
        ],
        8: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '相得益彰', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请听成语，选出书写完全正确的一项：', 'opts': ['相得益彰', '相得义彰', '相得益章', '相得溢彰'], 'ans': '相得益彰', 'hint': '💡 思路引导：「彰」是显著、明显的意思（带三撇），指两者互相配合更能显出长处！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'responsibility', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听单词发音，选出正确拼写：', 'opts': ['responsibility', 'responsability', 'possibility', 'university'], 'ans': 'responsibility', 'hint': '💡 思路引导：词根是 responsible（负责的），变名词时把 -le 改为 -ility，中间是 i 不是 a！'},
            {'subject': '地理', 'kind': 'choice', 'q': '我国地势的总体特征是？', 'opts': ['西高东低，呈三级阶梯', '东高西低', '南高北低', '四周高中间低'], 'ans': '西高东低，呈三级阶梯', 'hint': '💡 思路引导：想想「一江春水向东流」，大河大多从西部青藏高原流向东部海洋！'},
            {'subject': '科学', 'kind': 'choice', 'q': '声音在下列哪种介质中传播速度最快？', 'opts': ['钢铁（固体）', '水（液体）', '空气（气体）', '真空'], 'ans': '钢铁（固体）', 'hint': '💡 思路引导：分子排列越紧密，振动传递越快；记住「固 > 液 > 气」，真空不能传声！'},
        ],
        9: [
            {'subject': '语文听写', 'kind': 'dictation', 'audio_text': '恪尽职守', 'audio_lang': 'zh-CN', 'q': '🎧 语文听写：请听成语，选出字形完全正确的一项：', 'opts': ['恪尽职守', '格尽职守', '恪进职守', '客尽职守'], 'ans': '恪尽职守', 'hint': '💡 思路引导：第一个字读 kè，表示恭敬谨慎地对待职责，所以是「竖心旁」而不是「木」字旁！'},
            {'subject': '英语听写', 'kind': 'dictation', 'audio_text': 'achievement', 'audio_lang': 'en-US', 'q': '🎧 英语听写：请听发音，选出拼写正确的单词：', 'opts': ['achievement', 'acheivement', 'agreement', 'advertisement'], 'ans': 'achievement', 'hint': '💡 思路引导：牢记拼写规则 "i before e except after c"，动词 achieve 直接加 -ment！'},
            {'subject': '地理', 'kind': 'choice', 'q': '秦岭—淮河一线大致与我国哪条等温线重合？', 'opts': ['1月 0℃ 等温线', '1月 10℃ 等温线', '7月 20℃ 等温线', '年均 25℃ 线'], 'ans': '1月 0℃ 等温线', 'hint': '💡 思路引导：它是我国南北方分界线，冬季以北河流会结冰、以南一般不结冰，对应结冰点温度！'},
            {'subject': '科学', 'kind': 'choice', 'q': '欧姆定律的数学表达式是？', 'opts': ['I = U / R', 'P = U / I', 'F = m / a', 'W = F / s'], 'ans': 'I = U / R', 'hint': '💡 思路引导：导体中的电流与电压成正比、与电阻成反比，把电压放在分子、电阻放在分母！'},
        ],
    }
    bank = list(STRICT_GRADE_BANKS.get(grade, STRICT_GRADE_BANKS[3]))
    _rnd_q.shuffle(bank)
    for item in bank:
        if len(qs) >= count:
            break
        if item['q'] in seen_qs:
            continue
        o = list(item['opts'])
        _rnd_q.shuffle(o)
        qs.append({
            'subject': item['subject'], 'q': item['q'], 'opts': o, 'ans': item['ans'],
            'hint': item.get('hint') or '💡 思路引导：先读懂题干关键词，再用排除法仔细思考哦！',
            'kind': item.get('kind') or 'choice',
            'audio_text': item.get('audio_text') or '',
            'audio_lang': item.get('audio_lang') or 'zh-CN',
            'is_review': False,
        })

    final_qs = qs[:count]
    # 记录今日已出题目，保证明天及下一轮自动避开重复内容
    try:
        new_recent = (recent_list + [x['q'] for x in final_qs if not x.get('is_review')])[-120:]
        set_setting(recent_key, json.dumps(new_recent, ensure_ascii=False))
    except Exception:
        pass
    return jsonify({
        'ok': True, 'member': member_name or '小同学', 'grade': grade, 'grade_label': grade_label,
        'pass_score': pass_score, 'count': count, 'wrong_count': len(unmastered), 'questions': final_qs,
    })


@app.route('/api/lockquiz/lock-wrong-book', methods=['GET'])
def lq_api_lock_wrong_book():
    """锁屏端免登录：拉取当前学生的错题汇总列表。"""
    raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    member = str(request.args.get('member') or '小同学').strip()[:40]
    wb_key = f'lock_wrong_book:{dev.owner_id}:{member}'
    try:
        wb_list = json.loads(get_setting(wb_key, '[]') or '[]')
        if not isinstance(wb_list, list):
            wb_list = []
    except Exception:
        wb_list = []
    return jsonify({'ok': True, 'member': member, 'items': wb_list})


def _face_cosine_sim(v1, v2):
    if not isinstance(v1, list) or not isinstance(v2, list) or len(v1) != len(v2) or not v1:
        return 0.0
    dot = sum(float(a) * float(b) for a, b in zip(v1, v2))
    n1 = sum(float(a) * float(a) for a in v1) ** 0.5
    n2 = sum(float(b) * float(b) for b in v2) ** 0.5
    if n1 <= 1e-9 or n2 <= 1e-9:
        return 0.0
    return dot / (n1 * n2)


@app.route('/api/lockquiz/lock-face-verify', methods=['POST'])
def lq_api_lock_face_verify():
    """锁屏端实名防冒名人脸核验：严格比对所选孩子 A 与当前镜头人脸；若检测到更像已建档的 B 孩子或与 A 差异过大，直接拦截拒绝通过。"""
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or str(d.get('device_token') or '')).strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对，请先配对本机'}), 401
    member = str(d.get('member') or '').strip()[:40]
    if not member:
        return jsonify({'ok': False, 'error': '请先选择学生姓名'}), 400
    vec = d.get('face_vec')
    if not isinstance(vec, list) or len(vec) < 32:
        return jsonify({'ok': False, 'error': '未采集到有效人脸画面，请正视摄像头并保持光线充足'}), 400
    try:
        vec_f = [round(float(x), 5) for x in vec[:256]]
    except Exception:
        return jsonify({'ok': False, 'error': '人脸特征数据异常，请重试'}), 400
    # 拒绝纯黑/遮挡/非正面人脸画面（禁止把空房间或背影误判为人脸）
    if d.get('face_detected') is False or float(d.get('frontal_score') or 0) < 0.45:
        return jsonify({
            'ok': False,
            'matched': False,
            'error': '🚫 未检测到清晰正面人脸（空房间、背影或侧脸无法通过），请本人正视摄像头！',
        })
    energy = sum(x * x for x in vec_f)
    if energy < 0.05:
        return jsonify({'ok': False, 'error': '摄像头画面过暗或被遮挡，请正视镜头重试'}), 400

    prof_key = f'lock_face_profiles:{dev.owner_id}'
    try:
        profiles = json.loads(get_setting(prof_key, '{}') or '{}')
        if not isinstance(profiles, dict):
            profiles = {}
    except Exception:
        profiles = {}

    req_algo = str(d.get('algo') or '').strip()
    if req_algo not in ('deep_128d', 'frontal_v2'):
        req_algo = 'deep_128d' if len(vec_f) == 128 else 'frontal_v2'
    legacy_raw = d.get('legacy_vec')
    legacy_vec = None
    if isinstance(legacy_raw, list) and len(legacy_raw) >= 32:
        try:
            legacy_vec = [round(float(x), 5) for x in legacy_raw[:256]]
        except Exception:
            legacy_vec = None

    def _face_euclid(v1, v2):
        return sum((a - b) * (a - b) for a, b in zip(v1, v2)) ** 0.5

    now_iso = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    cur_info = profiles.get(member)
    if not isinstance(cur_info, dict) or (not isinstance(cur_info.get('vec'), list) and not isinstance(cur_info.get('vec_deep'), list)):
        return jsonify({
            'ok': False,
            'matched': False,
            'need_enroll': True,
            'error': f'⚠ 「{member}」尚未录入本人正面人脸！请家长点击顶部「⚙ 家长管理 / 录入人脸」先完成建档，或使用「管理员免人脸测试」进入。',
        })

    # 1. 若孩子已有 128 维深度特征且本次上传了 128 维深度特征，直接用深度学习欧氏距离比对
    stored_deep = cur_info.get('vec_deep') if isinstance(cur_info.get('vec_deep'), list) and len(cur_info.get('vec_deep')) == 128 else (cur_info.get('vec') if cur_info.get('algo') == 'deep_128d' and isinstance(cur_info.get('vec'), list) and len(cur_info.get('vec')) == 128 else None)
    if req_algo == 'deep_128d' and stored_deep and len(vec_f) == 128:
        dist_self = _face_euclid(vec_f, stored_deep)
        best_other_name, best_other_dist = '', 9.9
        for other_name, info in profiles.items():
            if other_name == member or not isinstance(info, dict):
                continue
            o_deep = info.get('vec_deep') if isinstance(info.get('vec_deep'), list) and len(info.get('vec_deep')) == 128 else (info.get('vec') if info.get('algo') == 'deep_128d' and isinstance(info.get('vec'), list) and len(info.get('vec')) == 128 else None)
            if o_deep:
                dd = _face_euclid(vec_f, o_deep)
                if dd < best_other_dist:
                    best_other_dist, best_other_name = dd, other_name
        conf_pct = int(max(30, min(99, round((1.0 - dist_self * 0.72) * 100))))
        if best_other_name and best_other_dist <= 0.50 and (best_other_dist + 0.04) < dist_self:
            return jsonify({
                'ok': False, 'matched': False,
                'error': f'🚫 深度人脸核验拦截：检测到镜头前更像「{best_other_name}」同学，与所选「{member}」不符！不能代替他人打卡。',
                'sim_self': round(1.0 - dist_self, 3), 'suspected_other': best_other_name,
            })
        if dist_self > 0.56:
            return jsonify({
                'ok': False, 'matched': False,
                'error': f'🚫 深度人脸核验未通过：与「{member}」本人特征不匹配（置信度 {conf_pct}%），请本人正视镜头重试！',
                'sim_self': round(1.0 - dist_self, 3),
            })
        blended = [round(0.90 * a + 0.10 * b, 5) for a, b in zip(stored_deep, vec_f)]
        cur_info['vec_deep'] = blended
        cur_info['vec'] = blended
        cur_info['algo'] = 'deep_128d'
        if legacy_vec:
            cur_info['vec_legacy'] = legacy_vec
        cur_info['last_verified_at'] = now_iso
        profiles[member] = cur_info
        set_setting(prof_key, json.dumps(profiles, ensure_ascii=False))
        return jsonify({
            'ok': True, 'matched': True, 'member': member, 'algo': 'deep_128d',
            'sim_self': round(1.0 - dist_self, 3),
            'msg': f'✅ 「{member}」深度学习人脸核验通过（置信度 {conf_pct}%）！',
        })

    # 2. 无损兼容旧版 frontal_v2 档案：用旧特征比对，通过后自动静默升级补存 128 维深度特征，绝不丢失原先录入的人脸！
    stored_legacy = cur_info.get('vec_legacy') if isinstance(cur_info.get('vec_legacy'), list) and len(cur_info.get('vec_legacy')) >= 64 else (cur_info.get('vec') if isinstance(cur_info.get('vec'), list) and len(cur_info.get('vec')) >= 64 else None)
    probe_legacy = legacy_vec if (legacy_vec and stored_legacy and len(legacy_vec) == len(stored_legacy)) else (vec_f if (stored_legacy and len(vec_f) == len(stored_legacy)) else None)
    if not (stored_legacy and probe_legacy):
        return jsonify({
            'ok': False, 'matched': False, 'need_enroll': True,
            'error': f'⚠ 「{member}」的人脸档案格式需更新，请家长在「家长管理」点击「重录人脸」（3秒完成）。',
        })

    best_other_name, best_other_sim = '', 0.0
    for other_name, info in profiles.items():
        if other_name == member or not isinstance(info, dict):
            continue
        o_vec = info.get('vec_legacy') if isinstance(info.get('vec_legacy'), list) else info.get('vec')
        if isinstance(o_vec, list) and len(o_vec) == len(probe_legacy):
            s = _face_cosine_sim(probe_legacy, o_vec)
            if s > best_other_sim:
                best_other_sim, best_other_name = s, other_name

    sim_self = _face_cosine_sim(probe_legacy, stored_legacy)
    if best_other_name and best_other_sim >= 0.86 and best_other_sim > (sim_self + 0.02):
        return jsonify({
            'ok': False,
            'matched': False,
            'error': f'🚫 人脸核验未通过：检测到镜头前更像「{best_other_name}」同学，与所选「{member}」不符！不能代替他人打卡或使用应用。',
            'sim_self': round(sim_self, 3),
            'suspected_other': best_other_name,
        })
    if sim_self < 0.82:
        return jsonify({
            'ok': False,
            'matched': False,
            'error': f'🚫 人脸核验未通过：当前人脸与「{member}」已录入人脸不匹配（匹配度 {int(sim_self * 100)}%），请本人正视镜头重试！',
            'sim_self': round(sim_self, 3),
        })
    blended_leg = [round(0.92 * a + 0.08 * b, 5) for a, b in zip(stored_legacy, probe_legacy)]
    cur_info['vec_legacy'] = blended_leg
    if req_algo == 'deep_128d' and len(vec_f) == 128:
        # 自动无感升级至 128 维深度模型！
        cur_info['vec_deep'] = vec_f
        cur_info['vec'] = vec_f
        cur_info['algo'] = 'deep_128d'
    else:
        cur_info['vec'] = blended_leg
    cur_info['last_verified_at'] = now_iso
    profiles[member] = cur_info
    set_setting(prof_key, json.dumps(profiles, ensure_ascii=False))
    return jsonify({
        'ok': True,
        'matched': True,
        'member': member,
        'algo': cur_info.get('algo', 'frontal_v2'),
        'sim_self': round(sim_self, 3),
        'msg': f'✅ 「{member}」人脸核验通过（已自动无感升级为深度识别模型）！',
    })


@app.route('/api/lockquiz/lock-face-enroll', methods=['POST'])
def lq_api_lock_face_enroll():
    """家长在电脑端明确为指定孩子录入正面人脸档案（含严格正面检测校验，绝不把空房间当人脸）。"""
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对，请先配对本机'}), 401
    member = str(d.get('member') or '').strip()[:40]
    if not member:
        return jsonify({'ok': False, 'error': '请先选择要录入人脸的孩子'}), 400
    if d.get('face_detected') is False or float(d.get('frontal_score') or 0) < 0.50:
        return jsonify({'ok': False, 'error': '未检测到清晰正面人脸，请让孩子正视摄像头、光线充足后再录入'}), 400
    vec = d.get('face_vec')
    if not isinstance(vec, list) or len(vec) < 32:
        return jsonify({'ok': False, 'error': '人脸特征数据不完整，请重试'}), 400
    try:
        vec_f = [round(float(x), 5) for x in vec[:256]]
    except Exception:
        return jsonify({'ok': False, 'error': '人脸特征格式异常'}), 400
    prof_key = f'lock_face_profiles:{dev.owner_id}'
    try:
        profiles = json.loads(get_setting(prof_key, '{}') or '{}')
        if not isinstance(profiles, dict):
            profiles = {}
    except Exception:
        profiles = {}
    now_iso = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    enroll_algo = str(d.get('algo') or '').strip()
    if enroll_algo not in ('deep_128d', 'frontal_v2'):
        enroll_algo = 'deep_128d' if len(vec_f) == 128 else 'frontal_v2'
    leg_raw = d.get('legacy_vec')
    leg_vec = [round(float(x), 5) for x in leg_raw[:256]] if (isinstance(leg_raw, list) and len(leg_raw) >= 32) else None
    prof_entry = {
        'algo': enroll_algo,
        'vec': vec_f,
        'enrolled_at': now_iso,
        'last_verified_at': now_iso,
    }
    if enroll_algo == 'deep_128d':
        prof_entry['vec_deep'] = vec_f
        if leg_vec:
            prof_entry['vec_legacy'] = leg_vec
    else:
        prof_entry['vec_legacy'] = vec_f
    profiles[member] = prof_entry
    set_setting(prof_key, json.dumps(profiles, ensure_ascii=False))
    return jsonify({'ok': True, 'member': member, 'enrolled_at': now_iso, 'msg': f'✅ 已成功为「{member}」录入正面人脸档案！'})


@app.route('/api/lockquiz/lock-face-delete', methods=['POST'])
def lq_api_lock_face_delete():
    """在电脑端家长管理面板中一键清除指定孩子的人脸档案，方便重新录入。"""
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    member = str(d.get('member') or '').strip()[:40]
    if not member:
        return jsonify({'ok': False, 'error': '缺少孩子姓名'}), 400
    prof_key = f'lock_face_profiles:{dev.owner_id}'
    try:
        profiles = json.loads(get_setting(prof_key, '{}') or '{}')
        if not isinstance(profiles, dict):
            profiles = {}
    except Exception:
        profiles = {}
    profiles.pop(member, None)
    set_setting(prof_key, json.dumps(profiles, ensure_ascii=False))
    return jsonify({'ok': True, 'msg': f'已清除「{member}」的人脸档案，请重新录入'})


@app.route('/api/lockquiz/lock-face-reset', methods=['POST'])
@login_required
def lq_api_lock_face_reset():
    """家长一键重置指定孩子的人脸档案（换发型/戴眼镜/光线变化后可重新首次建档）。"""
    d = request.get_json(silent=True) or {}
    member = str(d.get('member') or '').strip()[:40]
    if not member:
        return jsonify({'ok': False, 'error': '缺少学生姓名'}), 400
    prof_key = f'lock_face_profiles:{current_user.id}'
    try:
        profiles = json.loads(get_setting(prof_key, '{}') or '{}')
        if not isinstance(profiles, dict):
            profiles = {}
    except Exception:
        profiles = {}
    profiles.pop(member, None)
    set_setting(prof_key, json.dumps(profiles, ensure_ascii=False))
    return jsonify({'ok': True, 'msg': f'已重置「{member}」的人脸档案，下次刷脸将自动重新建档！'})


@app.route('/api/lockquiz/app-usage-log', methods=['GET', 'POST'])
def lq_api_app_usage_log():
    """记录与查询每个孩子进入授权应用（AI 萌宠 / AI 教师应用广场 / 知序小豆）的实名使用时长日志。"""
    d = request.get_json(silent=True) or {}
    owner_id = None
    if current_user.is_authenticated:
        owner_id = current_user.id
    else:
        raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or str(d.get('device_token') or '')).strip()
        dev = _auth_device_key(raw_key)
        if dev:
            owner_id = dev.owner_id
    if not owner_id:
        return jsonify({'ok': False, 'error': '未登录或设备未配对'}), 401

    log_key = f'lock_app_usage:{owner_id}'
    try:
        logs = json.loads(get_setting(log_key, '[]') or '[]')
        if not isinstance(logs, list):
            logs = []
    except Exception:
        logs = []

    if request.method == 'GET':
        today_str = datetime.now().strftime('%Y-%m-%d')
        summary = {}
        for item in logs:
            if not isinstance(item, dict):
                continue
            m = str(item.get('member') or '未识别')
            a = str(item.get('app_name') or item.get('app') or '学习应用')
            dur = int(item.get('duration_sec') or 0)
            if str(item.get('started_at') or '').startswith(today_str):
                summary.setdefault(m, {})[a] = summary.get(m, {}).get(a, 0) + dur
        return jsonify({'ok': True, 'items': logs[-50:][::-1], 'today_summary_sec': summary})

    member = str(d.get('member') or '未知学生').strip()[:40]
    app_code = str(d.get('app') or 'app').strip()[:30]
    app_name = str(d.get('app_name') or app_code).strip()[:40]
    duration_sec = max(1, min(86400, int(d.get('duration_sec') or 1)))
    limit_min = max(1, min(240, int(d.get('limit_min') or 15)))
    now_iso = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    started_at = str(d.get('started_at') or now_iso)[:24]
    entry = {
        'member': member,
        'app': app_code,
        'app_name': app_name,
        'started_at': started_at,
        'ended_at': now_iso,
        'duration_sec': duration_sec,
        'duration_min': round(duration_sec / 60.0, 1),
        'limit_min': limit_min,
        'verified_by_face': bool(d.get('verified_by_face', True)),
    }
    logs.append(entry)
    set_setting(log_key, json.dumps(logs[-200:], ensure_ascii=False))
    return jsonify({'ok': True, 'entry': entry})


def _record_streak_day(owner_id, member):
    """记录学生当日打卡，返回最新连续打卡天数与解锁勋章。"""
    skey = f'lock_streak:{owner_id}:{member}'
    today = get_local_now().strftime('%Y-%m-%d')
    yest = (get_local_now() - timedelta(days=1)).strftime('%Y-%m-%d')
    try:
        st = json.loads(get_setting(skey, '{}') or '{}')
        if not isinstance(st, dict):
            st = {}
    except Exception:
        st = {}
    last_d = str(st.get('last_day') or '')
    days = int(st.get('days') or 0)
    if last_d == today:
        pass
    elif last_d == yest:
        days += 1
        st['last_day'] = today
        st['days'] = days
        set_setting(skey, json.dumps(st, ensure_ascii=False))
    else:
        days = max(1, days if last_d == today else 1)
        st['last_day'] = today
        st['days'] = days
        set_setting(skey, json.dumps(st, ensure_ascii=False))
    badges = []
    for th, label in [(3, '🥉 3天坚持小星星'), (7, '🥈 7天自律达人'), (14, '🥇 14天学习标兵'), (30, '👑 30天学霸传奇')]:
        badges.append({'days': th, 'label': label, 'unlocked': days >= th})
    return days, badges


@app.route('/api/lockquiz/daily-tasks', methods=['GET', 'POST'])
def lq_api_daily_tasks():
    """每日作业清单（家长布置 + 孩子在电脑锁屏逐项拍照/勾选完成，全部完成解锁并奖积分）。"""
    d = request.get_json(silent=True) or {}
    owner_id = None
    if current_user.is_authenticated:
        owner_id = current_user.id
    else:
        raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or str(d.get('device_token') or '')).strip()
        dev = _auth_device_key(raw_key)
        if dev:
            owner_id = dev.owner_id
    if not owner_id:
        return jsonify({'ok': False, 'error': '未登录或设备未配对'}), 401

    today = get_local_now().strftime('%Y-%m-%d')
    tkey = f'lock_daily_tasks:{owner_id}:{today}'
    try:
        tasks = json.loads(get_setting(tkey, '[]') or '[]')
        if not isinstance(tasks, list):
            tasks = []
    except Exception:
        tasks = []

    if request.method == 'GET':
        member = str(request.args.get('member') or '').strip()
        if not tasks:
            # 默认提供 3 项温和示范作业（家长可随时增删）
            tasks = [
                {'id': 't1', 'title': '数学口算 / 书面练习（拍照留证）', 'kind': 'photo', 'member': '', 'done': False, 'photo': '', 'done_at': ''},
                {'id': 't2', 'title': '语文/英语朗读 5 分钟', 'kind': 'audio', 'member': '', 'done': False, 'photo': '', 'done_at': ''},
                {'id': 't3', 'title': '老师微信接龙 / 小程序打卡', 'kind': 'wechat', 'member': '', 'done': False, 'photo': '', 'done_at': ''},
            ]
        filtered = [t for t in tasks if (not member or not t.get('member') or t.get('member') == member)]
        streak_days, badges = _record_streak_day(owner_id, member or '小同学') if any(t.get('done') for t in filtered) else (0, [])
        if not badges:
            skey = f'lock_streak:{owner_id}:{member or "小同学"}'
            try:
                st = json.loads(get_setting(skey, '{}') or '{}')
                streak_days = int(st.get('days') or 0)
            except Exception:
                streak_days = 0
            badges = [{'days': th, 'label': lb, 'unlocked': streak_days >= th} for th, lb in [(3, '🥉 3天坚持小星星'), (7, '🥈 7天自律达人'), (14, '🥇 14天学习标兵'), (30, '👑 30天学霸传奇')]]
        return jsonify({'ok': True, 'date': today, 'tasks': filtered, 'all_done': bool(filtered) and all(t.get('done') for t in filtered), 'streak_days': streak_days, 'badges': badges})

    act = str(d.get('act') or 'add').strip()
    if act == 'add':
        title = str(d.get('title') or '').strip()[:120]
        if not title:
            return jsonify({'ok': False, 'error': '请输入作业内容'}), 400
        tid = 't_' + str(int(time.time() * 1000))[-8:]
        tasks.append({
            'id': tid,
            'title': title,
            'kind': str(d.get('kind') or 'photo')[:16],
            'member': str(d.get('member') or '').strip()[:40],
            'done': False,
            'photo': '',
            'done_at': '',
        })
        set_setting(tkey, json.dumps(tasks[-30:], ensure_ascii=False))
        return jsonify({'ok': True, 'tasks': tasks})
    if act == 'delete':
        tid = str(d.get('id') or '').strip()
        tasks = [t for t in tasks if str(t.get('id')) != tid]
        set_setting(tkey, json.dumps(tasks, ensure_ascii=False))
        return jsonify({'ok': True, 'tasks': tasks})
    if act == 'complete':
        tid = str(d.get('id') or '').strip()
        member = str(d.get('member') or '小同学').strip()[:40]
        photo_b64 = str(d.get('photo_b64') or '')[:90000]
        if not tasks:
            tasks = [
                {'id': 't1', 'title': '数学口算 / 书面练习（拍照留证）', 'kind': 'photo', 'member': '', 'done': False, 'photo': '', 'done_at': ''},
                {'id': 't2', 'title': '语文/英语朗读 5 分钟', 'kind': 'audio', 'member': '', 'done': False, 'photo': '', 'done_at': ''},
                {'id': 't3', 'title': '老师微信接龙 / 小程序打卡', 'kind': 'wechat', 'member': '', 'done': False, 'photo': '', 'done_at': ''},
            ]
        now_s = get_local_now().strftime('%H:%M:%S')
        for t in tasks:
            if str(t.get('id')) == tid:
                t['done'] = True
                t['done_by'] = member
                t['done_at'] = now_s
                if photo_b64.startswith('data:image/'):
                    t['photo'] = photo_b64
        set_setting(tkey, json.dumps(tasks, ensure_ascii=False))
        all_done = bool(tasks) and all(t.get('done') for t in tasks)
        streak_days, badges = _record_streak_day(owner_id, member)
        reward_pts = 15 if all_done else 5
        _award_kid_points(owner_id, member, reward_pts, '今日作业清单全部完成通关奖励' if all_done else '完成单项作业清单打卡', kind='quiz')
        return jsonify({'ok': True, 'tasks': tasks, 'all_done': all_done, 'reward_points': reward_pts, 'streak_days': streak_days, 'badges': badges})
    return jsonify({'ok': False, 'error': '不支持的操作'}), 400


@app.route('/api/lockquiz/pomodoro-finish', methods=['POST'])
def lq_api_pomodoro_finish():
    """锁屏番茄专注自习钟完赛奖励（坚持 15/25 分钟写作业奖励 +10 积分 + 宠物玩具）。"""
    import random as _rnd_p
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    dev = _auth_device_key(raw_key)
    owner_id = dev.owner_id if dev else (current_user.id if current_user.is_authenticated else None)
    if not owner_id:
        return jsonify({'ok': False, 'error': '未配对'}), 401
    member = str(d.get('member') or '小同学').strip()[:40]
    mins = max(1, min(90, int(d.get('minutes') or 25)))
    pts = 10 if mins >= 15 else 5
    toy = _rnd_p.choice(['🧶 彩虹毛线球', '🦴 黄金磨牙骨', '🎀 星空蝴蝶结', '🧸 棉花糖抱枕', '🚀 火箭小飞船', '👑 荣耀小皇冠'])
    streak_days, badges = _record_streak_day(owner_id, member)
    _award_kid_points(owner_id, member, pts, f'番茄专注自习钟完成（{mins} 分钟）+ 掉落「{toy}」', kind='quiz')
    return jsonify({'ok': True, 'member': member, 'minutes': mins, 'reward_points': pts, 'reward_toy': toy, 'streak_days': streak_days, 'badges': badges})


@app.route('/api/lockquiz/read-quiz-start', methods=['POST'])
def lq_api_read_quiz_start():
    """按年级生成 5 道中英双语「语音朗读闯关题」（含拼音/音标与精准发音教学指导）。"""
    import random as _rnd_rd
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    if not current_user.is_authenticated and not _auth_device_key(raw_key):
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    raw_g = d.get('grade')
    grade = 0 if str(raw_g or '').strip() in ('0', '幼儿园') else max(0, min(9, int(raw_g or 3)))
    grade_label = '幼儿园' if grade == 0 else f'{grade}年级'

    bank_k = [
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '鹅鹅鹅，曲项向天歌', 'phonetic': 'é é é，qū xiàng xiàng tiān gē', 'read_guide': '三个「鹅」读第二声向上扬，「曲 qū」读第一声不要读成 qǔ，「天歌」读得响亮开心哦！'},
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '小白兔，白又白，两只耳朵竖起来', 'phonetic': 'xiǎo bái tù，bái yòu bái，liǎng zhī ěr duo shù qǐ lái', 'read_guide': '注意「只 zhī」和「竖 shù」是翘舌音，舌尖轻轻向上卷，「耳朵」的「朵」读轻声哦！'},
        {'subject': '英语跟读', 'read_lang': 'en-US', 'read_target': 'Good morning, teacher!', 'phonetic': '/ɡʊd ˈmɔːrnɪŋ ˈtiːtʃər/', 'read_guide': '分三拍读：Good（古德）- mor-ning（莫宁）- tea-cher（提彻），注意 morning 的重音在 mor 上，尾音轻轻带出！'},
        {'subject': '英语跟读', 'read_lang': 'en-US', 'read_target': 'I like red apples.', 'phonetic': '/aɪ laɪk red ˈæpəlz/', 'read_guide': 'apple 后面加了 s 读作 /æpəlz/，张大嘴巴发 /æ/，red 卷舌轻轻带过，整句连起来超可爱！'},
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '床前明月光，疑是地上霜', 'phonetic': 'chuáng qián míng yuè guāng，yí shì dì shàng shuāng', 'read_guide': '注意「床 chuáng」和「霜 shuāng」都是翘舌后鼻音，读「光」和「霜」时嘴巴圆圆的、声音拖饱满一点！'},
    ]
    bank_low = [
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '春眠不觉晓，处处闻啼鸟', 'phonetic': 'chūn mián bù jué xiǎo，chù chù wén tí niǎo', 'read_guide': '「春 chūn」和「处 chù」是翘舌音，「觉 jué」读第二声不要读成 jiào，「鸟 niǎo」鼻音清晰哦！'},
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '小荷才露尖尖角，早有蜻蜓立上头', 'phonetic': 'xiǎo hé cái lù jiān jiān jiǎo，zǎo yǒu qīng tíng lì shàng tóu', 'read_guide': '注意「露」在这里读 lù（露出），「蜻蜓 qīng tíng」都是后鼻音，读出轻快活泼的画面感！'},
        {'subject': '英语跟读', 'read_lang': 'en-US', 'read_target': 'How are you today? I am very happy!', 'phonetic': '/haʊ ɑːr juː təˈdeɪ / aɪ æm ˈveri ˈhæpi/', 'read_guide': 'today 重音在 day 上（读 tə-DAY）；very 的 v 要上齿轻咬下唇震动，happy 读得开心上扬！'},
        {'subject': '英语跟读', 'read_lang': 'en-US', 'read_target': 'This is my favorite storybook.', 'phonetic': '/ðɪs ɪz maɪ ˈfeɪvərɪt ˈstɔːribʊk/', 'read_guide': 'This 的 th 要把舌尖轻轻放在上下牙齿之间咬住发浊音，favorite 读成「费-沃-瑞特」三音节！'},
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '欲穷千里目，更上一层楼', 'phonetic': 'yù qióng qiān lǐ mù，gèng shàng yī céng lóu', 'read_guide': '「层 céng」是平舌音+后鼻音，不要翘舌；「更上」停顿半拍，气势向上昂扬！'},
    ]
    bank_high = [
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '落霞与孤鹜齐飞，秋水共长天一色', 'phonetic': 'luò xiá yǔ gū wù qí fēi，qiū shuǐ gòng cháng tiān yī sè', 'read_guide': '「鹜 wù」读第四声（野鸭），节奏按「落霞 / 与孤鹜 / 齐飞」2-3-2 停顿，语调舒展大气！'},
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '海内存知己，天涯若比邻', 'phonetic': 'hǎi nèi cún zhī jǐ，tiān yá ruò bǐ lín', 'read_guide': '「存 cún」平舌音，「知 zhī」翘舌音对比要分明，「比邻 bǐ lín」前鼻音收尾利落！'},
        {'subject': '英语跟读', 'read_lang': 'en-US', 'read_target': 'Practice makes perfect, never give up!', 'phonetic': '/ˈpræktɪs meɪks ˈpɜːrfɪkt ˈnevər ɡɪv ʌp/', 'read_guide': 'Practice 重音在第一音节，perfect 卷舌音 /ɜːr/ 要饱满，give up 可以自然连读成 gi-vup！'},
        {'subject': '英语跟读', 'read_lang': 'en-US', 'read_target': 'Reading opens a window to the whole world.', 'phonetic': '/ˈriːdɪŋ ˈoʊpənz ə ˈwɪndoʊ tuː ðə hoʊl wɜːrld/', 'read_guide': 'window 读 /ˈwɪndoʊ/ 不要漏掉尾音 oʊ；world 卷舌并轻抬舌尖收 l-d 音！'},
        {'subject': '语文朗读', 'read_lang': 'zh-CN', 'read_target': '长风破浪会有时，直挂云帆济沧海', 'phonetic': 'cháng fēng pò làng huì yǒu shí，zhí guà yún fān jì cāng hǎi', 'read_guide': '「长 cháng」和「直 zhí」都是翘舌音，「沧 cāng」平舌后鼻音，读出自信豪迈的语气！'},
    ]
    pool = bank_k if grade == 0 else (bank_low if grade <= 4 else bank_high)
    picked = _rnd_rd.sample(pool, min(5, len(pool)))
    qs = []
    for it in picked:
        qs.append({
            'kind': 'read_aloud',
            'subject': it['subject'],
            'q': f'请大声朗读：{it["read_target"]}',
            'read_target': it['read_target'],
            'read_lang': it['read_lang'],
            'phonetic': it['phonetic'],
            'read_guide': it['read_guide'],
            'hint': f'🗣 发音小秘诀：{it["read_guide"]}',
            'ans': it['read_target'],
            'opts': [],
        })
    return jsonify({'ok': True, 'grade_label': grade_label, 'questions': qs})


@app.route('/api/lockquiz/read-eval', methods=['POST'])
def lq_api_read_eval():
    """精准判定孩子朗读是否准确；若不准确，逐字/逐词指出漏读误读并给出可爱教学指导。"""
    d = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or str(d.get('device_token') or '')).strip()
    if not current_user.is_authenticated and not _auth_device_key(raw_key):
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    target = str(d.get('target') or '').strip()
    spoken = str(d.get('spoken') or '').strip()
    lang = str(d.get('lang') or 'zh-CN').strip()
    guide = str(d.get('read_guide') or '').strip()
    if not target:
        return jsonify({'ok': False, 'error': '缺少目标文本'}), 400

    if lang.startswith('en'):
        t_words = re.findall(r"[a-z0-9']+", target.lower())
        s_words = re.findall(r"[a-z0-9']+", spoken.lower())
        missed = [w for w in t_words if w not in s_words]
        hit = len(t_words) - len(missed)
        score = int(round((hit / max(1, len(t_words))) * 100))
        passed = score >= 75
        if passed:
            coach = f'哇塞！读得超标准（得分 {score} 分）！发音真好听，给你点个大大的赞！'
        else:
            miss_str = '、'.join(missed[:4]) if missed else '部分单词'
            coach = f'加油哦！刚才「{miss_str}」还差一点点准确（得分 {score} 分）。听老师慢速示范一遍：{guide or "跟着节奏一词一词清楚读出来哦！"}'
        return jsonify({'ok': True, 'passed': passed, 'score': score, 'missed': missed[:6], 'coaching_text': coach})

    # 中文逐字比对（剔除标点与空白）
    t_chars = re.findall(r'[\u4e00-\u9fff0-9a-zA-Z]', target)
    s_chars = re.findall(r'[\u4e00-\u9fff0-9a-zA-Z]', spoken)
    s_pool = list(s_chars)
    missed = []
    for ch in t_chars:
        if ch in s_pool:
            s_pool.remove(ch)
        else:
            missed.append(ch)
    hit = len(t_chars) - len(missed)
    score = int(round((hit / max(1, len(t_chars))) * 100))
    passed = score >= 75
    if passed:
        coach = f'哇！声音洪亮又标准（得分 {score} 分）！你简直是小小朗诵家！'
    else:
        miss_str = '、'.join(dict.fromkeys(missed))[:12] or '个别字音'
        coach = f'差一点点就满分啦（得分 {score} 分）！注意「{miss_str}」要读清楚哦。{guide or "跟着老师慢速再读一遍试试看！"}'
    return jsonify({'ok': True, 'passed': passed, 'score': score, 'missed': missed[:8], 'coaching_text': coach})


@app.route('/api/lockquiz/analytics-board', methods=['GET'])
@login_required
def lq_api_analytics_board():
    """家长端可视化看板：按孩子对比实名应用使用时长、错题攻克率、掉落宠物玩具与连续打卡勋章。"""
    owner_id = current_user.id
    # 汇总所有已知学生名
    names = set()
    try:
        for row in db.session.query(LqPointLog.member).filter_by(owner_id=owner_id).distinct().all():
            if row and row[0]:
                names.add(str(row[0]))
    except Exception:
        pass
    try:
        logs = json.loads(get_setting(f'lock_app_usage:{owner_id}', '[]') or '[]')
        if not isinstance(logs, list):
            logs = []
    except Exception:
        logs = []
    for lg in logs:
        if isinstance(lg, dict) and lg.get('member'):
            names.add(str(lg['member']))
    if not names:
        names.add('小同学')

    today = get_local_now().strftime('%Y-%m-%d')
    students = []
    for m in sorted(names):
        app_sec = {}
        total_sec = 0
        for lg in logs:
            if isinstance(lg, dict) and str(lg.get('member')) == m and str(lg.get('started_at') or '').startswith(today):
                an = str(lg.get('app_name') or lg.get('app') or '应用')
                sec = int(lg.get('duration_sec') or 0)
                app_sec[an] = app_sec.get(an, 0) + sec
                total_sec += sec
        try:
            wb = json.loads(get_setting(f'lock_wrong_book:{owner_id}:{m}', '[]') or '[]')
            wb_total = len(wb) if isinstance(wb, list) else 0
            wb_mastered = sum(1 for x in wb if isinstance(x, dict) and x.get('mastered')) if isinstance(wb, list) else 0
        except Exception:
            wb_total, wb_mastered = 0, 0
        try:
            rews = json.loads(get_setting(f'lock_student_rewards:{owner_id}:{m}', '[]') or '[]')
            toys = [x.get('toy') for x in rews[-6:] if isinstance(x, dict) and x.get('toy')] if isinstance(rews, list) else []
        except Exception:
            toys = []
        try:
            st = json.loads(get_setting(f'lock_streak:{owner_id}:{m}', '{}') or '{}')
            s_days = int(st.get('days') or 0)
        except Exception:
            s_days = 0
        students.append({
            'member': m,
            'today_total_min': round(total_sec / 60.0, 1),
            'today_apps_min': {k: round(v / 60.0, 1) for k, v in app_sec.items()},
            'wrong_total': wb_total,
            'wrong_mastered': wb_mastered,
            'mastery_rate': int(round((wb_mastered / wb_total) * 100)) if wb_total else 100,
            'recent_toys': toys,
            'streak_days': s_days,
        })
    return jsonify({'ok': True, 'date': today, 'students': students, 'recent_logs': logs[-20:][::-1]})


@app.route('/api/lockquiz/exam-paper-analyze', methods=['POST'])
@login_required
def lq_api_exam_paper_analyze():
    """家长上传考试错题试卷图片或输入错题，AI 自动分析薄弱知识点并举一反三生成同类变式练习题，支持一键推送到孩子锁屏错题本。"""
    import base64 as _b64, random as _rnd_e
    member = str(request.form.get('member') or (request.get_json(silent=True) or {}).get('member') or '小同学').strip()[:40]
    raw_g = request.form.get('grade') if request.form else (request.get_json(silent=True) or {}).get('grade')
    grade = 0 if str(raw_g or '').strip() in ('0', '幼儿园') else max(0, min(9, int(raw_g or 3)))
    grade_label = '幼儿园' if grade == 0 else f'{grade}年级'
    subject = str(request.form.get('subject') or (request.get_json(silent=True) or {}).get('subject') or '数学').strip()[:20]
    wrong_text = str(request.form.get('wrong_text') or (request.get_json(silent=True) or {}).get('wrong_text') or '').strip()[:2000]
    push_to_lock = str(request.form.get('push_to_lock') or '1') != '0'

    img_file = request.files.get('paper_image') if request.files else None
    has_img = bool(img_file and img_file.filename)
    img_b64 = ''
    img_mime = 'image/jpeg'
    if has_img:
        raw_bytes = img_file.read(4 * 1024 * 1024)
        if raw_bytes:
            img_b64 = _b64.b64encode(raw_bytes).decode('ascii')
            fn = (img_file.filename or '').lower()
            img_mime = 'image/png' if fn.endswith('.png') else ('image/webp' if fn.endswith('.webp') else 'image/jpeg')

    generated = []
    diagnosis = ''
    # 1. 若配置了大模型，优先调用 AI 按试卷错题与年级生成精准举一反三同类题
    prompt_sys = (
        f'你是资深中小学命题专家。学生当前年级为「{grade_label}」，学科「{subject}」。'
        '请根据家长上传的考试错题描述/试卷图片，严格按该年级课标难度（绝不超纲），分析薄弱知识点并出 5 道「举一反三」的同类变式选择题。'
        '每道题必须包含启发式思路提示 hint（绝对不能直接说出答案！要引导孩子自己理解怎么做）。'
        '严格只返回 JSON 对象：{"diagnosis":"一句话薄弱点诊断","questions":[{"subject":"学科","q":"题干","opts":["A","B","C","D"],"ans":"与opts中完全一致的正确答案","hint":"💡 思路引导：..."}]}'
    )
    user_desc = f'学生：{member}（{grade_label}），学科：{subject}。\n错题内容/考点描述：{wrong_text or "请根据该年级常见期中期末高频易错题生成同类巩固题"}'
    try:
        msg_content = user_desc
        if img_b64:
            msg_content = [
                {'type': 'text', 'text': user_desc + '\n请重点识别图片中标红/打叉的错题，针对每道错题出 1~2 道同类型举一反三巩固题。'},
                {'type': 'image_url', 'image_url': {'url': f'data:{img_mime};base64,{img_b64}'}},
            ]
        ok, raw_ai = _ai_call([{'role': 'user', 'content': msg_content}], system=prompt_sys, max_tokens=1400, source='zhixu_exam_paper')
        if ok and raw_ai:
            m_json = re.search(r'\{[\s\S]*\}', str(raw_ai))
            if m_json:
                parsed = json.loads(m_json.group(0))
                diagnosis = str(parsed.get('diagnosis') or '').strip()
                for q in (parsed.get('questions') or []):
                    if isinstance(q, dict) and q.get('q') and q.get('ans') and isinstance(q.get('opts'), list) and len(q['opts']) >= 2:
                        generated.append({
                            'subject': str(q.get('subject') or subject)[:20],
                            'q': str(q['q'])[:240],
                            'opts': [str(x)[:80] for x in q['opts'][:4]],
                            'ans': str(q['ans'])[:80],
                            'hint': str(q.get('hint') or '💡 思路引导：先圈出题目里的关键条件，一步步推导哦！')[:260],
                            'kind': 'choice',
                        })
    except Exception:
        pass

    # 2. 兜底本地智能同类变式生成器（未配视觉 Key 或网络波动时仍 100% 稳定可用）
    if not generated:
        diagnosis = f'已结合「{grade_label} · {subject}」试卷高频易错点' + (f'（{wrong_text[:30]}）' if wrong_text else '') + '智能生成 5 道举一反三巩固题。'
        for idx in range(5):
            if subject == '数学':
                if grade == 0:
                    a, b = _rnd_e.randint(2, 6), _rnd_e.randint(1, 4)
                    ans, qt = a + b, f'【举一反三 {idx + 1}】盘子里有 {a} 个草莓，妈妈又放进 {b} 个，现在有几个？'
                    ht = f'💡 思路引导：先数出 {a} 个，再往后接着数 {b} 个试试看！'
                elif grade <= 3:
                    a, b = _rnd_e.randint(11, 36), _rnd_e.randint(3, 8)
                    ans, qt = a * b, f'【举一反三 {idx + 1}】计算：{a} × {b} = ?'
                    ht = f'💡 思路引导：把 {a} 拆成 {a // 10 * 10} 和 {a % 10}，分别乘以 {b} 再把结果相加！'
                else:
                    a, b = _rnd_e.randint(3, 9), _rnd_e.randint(5, 16)
                    ans, qt = b, f'【举一反三 {idx + 1}】若 {a}x + {a * 2} = {a * (b + 2)}，则 x = ?'
                    ht = f'💡 思路引导：等式两边先同时减去 {a * 2}，再同时除以 {a} 就能求得 x！'
                opts = {str(ans)}
                while len(opts) < 4:
                    c = ans + _rnd_e.choice([-10, -3, -2, -1, 1, 2, 3, 10])
                    if c >= 0:
                        opts.add(str(c))
                ol = list(opts)
                _rnd_e.shuffle(ol)
                generated.append({'subject': '数学', 'q': qt, 'opts': ol, 'ans': str(ans), 'hint': ht, 'kind': 'choice'})
            else:
                sample_qs = [
                    ('语文', f'【{grade_label}易错字巩固】下列词语中书写完全正确的一项是？', ['专心致志', '专心至志', '画蛇天足', '刻舟求健'], '专心致志', '💡 思路引导：想一想每个成语里关键字的偏旁部首和意思，排除明显错别字！'),
                    ('英语', f'【{grade_label}高频词举一反三】选出与「图书馆」对应的正确英文单词：', ['library', 'libary', 'hospital', 'garden'], 'library', '💡 思路引导：按音节 li-bra-ry 拼读，注意中间有一个 r 音不要漏写！'),
                    ('科学', f'【{grade_label}实验易错点】水在标准大气压下沸腾的温度是？', ['100℃', '0℃', '50℃', '80℃'], '100℃', '💡 思路引导：区分结冰点（0℃）与烧开冒泡的沸点温度！'),
                    ('地理', f'【{grade_label}地理易错点】我国地势总体呈现怎样的分布特征？', ['西高东低，呈三级阶梯', '东高西低', '南高北低', '四周高中间低'], '西高东低，呈三级阶梯', '💡 思路引导：联系长江黄河都是「自西向东」流入大海思考！'),
                    ('语文', f'【{grade_label}古诗理解】「停车坐爱枫林晚」中「坐」的意思是？', ['因为', '坐下', '座位', '乘坐'], '因为', '💡 思路引导：把选项分别代入诗句读一遍，看哪一个最符合「喜爱晚秋枫林」的因果关系！'),
                ]
                sub_s, qt, ol, ans, ht = sample_qs[idx % len(sample_qs)]
                generated.append({'subject': subject if subject != '全科综合' else sub_s, 'q': qt, 'opts': ol, 'ans': ans, 'hint': ht, 'kind': 'choice'})

    # 3. 一键同步推入孩子锁屏错题汇总本，下次锁屏打卡自动考这些举一反三题！
    pushed_cnt = 0
    if push_to_lock and generated:
        wb_key = f'lock_wrong_book:{current_user.id}:{member}'
        try:
            wb_list = json.loads(get_setting(wb_key, '[]') or '[]')
            if not isinstance(wb_list, list):
                wb_list = []
        except Exception:
            wb_list = []
        wb_by_q = {str(x.get('q') or ''): x for x in wb_list if isinstance(x, dict) and x.get('q')}
        now_str = get_local_now().strftime('%m-%d %H:%M')
        for gq in generated:
            wb_by_q[gq['q']] = {
                'subject': gq['subject'], 'q': gq['q'], 'opts': gq['opts'], 'ans': gq['ans'],
                'hint': gq['hint'], 'kind': gq.get('kind') or 'choice',
                'wrong_times': 1, 'mastered': False, 'updated_at': now_str,
            }
            pushed_cnt += 1
        set_setting(wb_key, json.dumps(list(wb_by_q.values())[-50:], ensure_ascii=False))

    return jsonify({'ok': True, 'diagnosis': diagnosis, 'member': member, 'grade_label': grade_label, 'pushed_count': pushed_cnt, 'questions': generated})


@app.route('/api/lockquiz/exam-generate', methods=['POST'])
def lq_api_exam_generate():
    """按年级 + 学科 + 单元/期中/期末 一键生成标准化测验卷（支持网页登录态与电脑锁屏端 device_token 免登录）。"""
    import random as _rnd_x
    d = request.get_json(silent=True) or {}
    if not current_user.is_authenticated:
        raw_key = (request.headers.get('X-Device-Key') or request.args.get('device_token') or str(d.get('device_token') or '')).strip()
        if not _auth_device_key(raw_key):
            return jsonify({'ok': False, 'error': '请先登录或完成电脑配对'}), 401
    member = str(d.get('member') or '小同学').strip()[:40]
    raw_g = d.get('grade')
    grade = 0 if str(raw_g or '').strip() in ('0', '幼儿园') else max(0, min(9, int(raw_g or 3)))
    grade_label = '幼儿园' if grade == 0 else f'{grade}年级'
    subject = str(d.get('subject') or '全科综合').strip()[:20]
    exam_type = str(d.get('exam_type') or 'unit1').strip()[:24]
    scope_map = {
        'unit1': '第 1 单元测试卷', 'unit2': '第 2 单元测试卷', 'unit3': '第 3 单元测试卷', 'unit4': '第 4 单元测试卷',
        'unit5': '第 5 单元测试卷', 'unit6': '第 6 单元测试卷', 'unit7': '第 7 单元测试卷', 'unit8': '第 8 单元测试卷',
        'midterm': '📘 期中综合考试卷（第 1–4 单元）',
        'final': '🏆 期末模拟大考卷（全册综合）',
    }
    exam_title = f'{grade_label} · {subject} · {scope_map.get(exam_type, "单元综合测验卷")}'
    q_count = 10 if exam_type in ('midterm', 'final') else 6

    qs = []
    # 数学题按单元/期中/期末动态生成
    if subject in ('数学', '全科综合'):
        m_cnt = q_count if subject == '数学' else max(2, q_count // 2)
        for i in range(m_cnt):
            if grade == 0:
                a, b = _rnd_x.randint(1, 5), _rnd_x.randint(1, 4)
                ans, qt = a + b, f'🍎 {a} 个苹果加上 {b} 个苹果，一共是几个？'
                ht = f'💡 思路引导：先数出 {a} 个，再接着往后数 {b} 个！'
            elif grade <= 2:
                a, b = _rnd_x.randint(8, 45), _rnd_x.randint(5, 35)
                ans, qt = a + b, f'计算：{a} + {b} = ?'
                ht = f'💡 思路引导：十位加十位、个位加个位，注意满十进一哦！'
            elif grade <= 4:
                a, b = _rnd_x.randint(12, 38), _rnd_x.randint(3, 9)
                ans, qt = a * b, f'计算：{a} × {b} = ?'
                ht = f'💡 思路引导：把 {a} 拆成整十数和个位数，分别乘以 {b} 再相加！'
            else:
                a, b = _rnd_x.randint(3, 9), _rnd_x.randint(4, 15)
                ans, qt = b, f'解方程：{a}x - {a} = {a * b - a}，求 x = ?'
                ht = f'💡 思路引导：等式两边先同时加 {a}，再除以 {a}！'
            opts = {str(ans)}
            while len(opts) < 4:
                c = ans + _rnd_x.choice([-10, -3, -2, -1, 1, 2, 3, 10])
                if c >= 0: opts.add(str(c))
            ol = list(opts); _rnd_x.shuffle(ol)
            qs.append({'subject': '数学启蒙' if grade == 0 else '数学', 'q': qt, 'opts': ol, 'ans': str(ans), 'hint': ht})

    # 语文/英语/地理/科学题按年级补足
    if len(qs) < q_count:
        extra = [
            ('语文', '「停车坐爱枫林晚」描写的是哪个季节？', ['秋季', '春季', '夏季', '冬季'], '秋季', '💡 思路引导：看诗句里的「枫林」和「霜叶」哦！'),
            ('语文', '下列词语中没有错别字的是？', ['专心致志', '专心至志', '画蛇天足', '刻舟求健'], '专心致志', '💡 思路引导：回忆成语里每个字的含义和偏旁！'),
            ('英语', '「图书馆」的英文单词是？', ['library', 'school', 'hospital', 'park'], 'library', '💡 思路引导：按音节 li-bra-ry 拼读思考！'),
            ('英语', '「苹果」的英文单词是？', ['apple', 'banana', 'orange', 'grape'], 'apple', '💡 思路引导：以 a 开头、双写 p 的常见水果单词！'),
            ('地理', '中国的首都是哪座城市？', ['北京', '上海', '广州', '成都'], '北京', '💡 思路引导：天安门和故宫所在的城市！'),
            ('地理', '中国最长的河流是哪一条？', ['长江', '黄河', '珠江', '松花江'], '长江', '💡 思路引导：全长 6300 千米，名字里就带一个「长」字！'),
            ('科学', '水在标准大气压下沸腾的温度是？', ['100℃', '0℃', '60℃', '80℃'], '100℃', '💡 思路引导：0℃ 是结冰点，沸点刚好是一个整百数！'),
            ('科学', '太阳系中离太阳最近的行星是？', ['水星', '金星', '地球', '火星'], '水星', '💡 思路引导：背一背八大行星由近到远的顺序！'),
        ]
        pool = [x for x in extra if subject == '全科综合' or x[0] == subject] or extra
        _rnd_x.shuffle(pool)
        idx_p = 0
        while len(qs) < q_count:
            sub_s, qt, ol, ans, ht = pool[idx_p % len(pool)]
            o2 = list(ol); _rnd_x.shuffle(o2)
            qs.append({'subject': sub_s, 'q': qt, 'opts': o2, 'ans': ans, 'hint': ht})
            idx_p += 1

    return jsonify({'ok': True, 'exam_title': exam_title, 'member': member, 'grade': grade, 'grade_label': grade_label, 'exam_type': exam_type, 'questions': qs[:q_count]})


@app.route('/api/lockquiz/lock-quiz-submit', methods=['POST'])
def lq_api_lock_quiz_submit():
    """锁屏端免登录：提交答题打卡结果，自动将答错题记入错题汇总本（下次必重出），已答对的旧错题标记已掌握。"""
    raw_key = (request.headers.get('X-Device-Key') or (request.get_json(silent=True) or {}).get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    data = request.get_json(silent=True) or {}
    member = str(data.get('member') or '小同学').strip()[:40]
    total = max(1, int(data.get('total') or 1))
    correct = max(0, min(total, int(data.get('correct') or 0)))
    pass_score = max(60, min(100, int(data.get('pass_score') or 80)))
    score = int(round((correct / total) * 100))
    passed = score >= pass_score
    owner_id = dev.owner_id or 0

    # 更新错题汇总本：错题入本（下次必出），本次答对的旧错题自动标记已掌握
    wb_key = f'lock_wrong_book:{owner_id}:{member}'
    try:
        wb_list = json.loads(get_setting(wb_key, '[]') or '[]')
        if not isinstance(wb_list, list):
            wb_list = []
    except Exception:
        wb_list = []
    wb_by_q = {str(x.get('q') or ''): x for x in wb_list if isinstance(x, dict) and x.get('q')}
    now_str = get_local_now().strftime('%m-%d %H:%M')
    for cq in (data.get('correct_qs') or []):
        cqs = str(cq or '')
        if cqs in wb_by_q:
            wb_by_q[cqs]['mastered'] = True
            wb_by_q[cqs]['mastered_at'] = now_str
    wrong_added = 0
    for wi in (data.get('wrong_items') or []):
        if not isinstance(wi, dict) or not wi.get('q') or not wi.get('ans'):
            continue
        q_str = str(wi['q'])[:240]
        prev = wb_by_q.get(q_str) or {}
        wb_by_q[q_str] = {
            'subject': str(wi.get('subject') or '综合')[:20],
            'q': q_str,
            'opts': list(wi.get('opts') or [str(wi['ans'])])[:6],
            'ans': str(wi['ans'])[:100],
            'hint': str(wi.get('hint') or '')[:260],
            'kind': str(wi.get('kind') or 'choice')[:20],
            'audio_text': str(wi.get('audio_text') or '')[:120],
            'audio_lang': str(wi.get('audio_lang') or 'zh-CN')[:12],
            'wrong_times': int(prev.get('wrong_times') or 0) + 1,
            'mastered': False,
            'updated_at': now_str,
        }
        wrong_added += 1
    new_wb = list(wb_by_q.values())[-50:]
    set_setting(wb_key, json.dumps(new_wb, ensure_ascii=False))
    unmastered_cnt = sum(1 for x in new_wb if not x.get('mastered'))

    import random as _rnd_rew
    _PET_TOY_REWARDS = [
        '🧶 彩虹毛线球', '🦴 黄金磨牙骨', '🎀 星空蝴蝶结', '🧸 棉花糖抱枕',
        '🐟 三文鱼脆脆', '🎡 迷你摩天轮', '🚀 火箭小飞船', '👑 荣耀小皇冠',
    ]
    reward_points = (20 if score >= 100 else 15) if passed else 3
    reward_toy = _rnd_rew.choice(_PET_TOY_REWARDS) if passed else ''
    if passed:
        today = get_local_now().strftime('%Y-%m-%d')
        set_setting(f'daily_bonus:{dev.id}:{today}', '1')
        # 持久化宠物玩具奖励到学生萌宠背包
        rew_key = f'lock_student_rewards:{owner_id}:{member}'
        try:
            rew_list = json.loads(get_setting(rew_key, '[]') or '[]')
            if not isinstance(rew_list, list):
                rew_list = []
        except Exception:
            rew_list = []
        rew_list.append({'toy': reward_toy, 'points': reward_points, 'score': score, 'at': now_str})
        set_setting(rew_key, json.dumps(rew_list[-60:], ensure_ascii=False))
        _award_kid_points(owner_id, member, reward_points, f'锁屏人脸+智学中心答题通关（{correct}/{total}，{score}分）+ 掉落宠物玩具「{reward_toy}」', kind='quiz')
    else:
        _award_kid_points(owner_id, member, reward_points, f'坚持答题鼓励奖（{correct}/{total}，{score}分）', kind='quiz')
    rc_dev = _get_device_remote_control(dev)
    unlock_mins = max(5, min(180, int(rc_dev.get('quiz_unlock_minutes') or 30)))
    avg_sec = max(0, int(data.get('avg_sec_per_q') or 0))
    first_acc = max(0, min(100, int(data.get('first_try_acc') if data.get('first_try_acc') is not None else score)))
    corrected_cnt = max(0, int(data.get('corrected_count') or 0))
    guess_flags = max(0, int(data.get('guess_flags') or 0))
    mid_chk = str(data.get('mid_check_status') or '开局实名核验通过').strip()[:40]
    quality_tag = '⚠️ 发现疑似蒙题并已加题巩固' if guess_flags > 0 else '🌟 认真思考无蒙题'
    try:
        if owner_id:
            db.session.add(LqNotice(
                owner_id=owner_id,
                category='学习质量',
                title=f'📊 {member} 打卡做题质量报告（首答 {first_acc}% · {quality_tag}）',
                body=f'均题耗时 {avg_sec} 秒｜当场订正错题 {corrected_cnt} 道｜防代打复核：{mid_chk}｜本次得分 {score} 分（{"已通关开放 " + str(unlock_mins) + " 分钟" if passed else "未达标重练"}）。',
                is_read=False,
            ))
            db.session.commit()
    except Exception:
        db.session.rollback()
    return jsonify({
        'ok': True, 'passed': passed, 'score': score, 'correct': correct, 'total': total,
        'wrong_added': wrong_added, 'unmastered_count': unmastered_cnt,
        'unlock_minutes': unlock_mins if passed else 0,
        'reward_points': reward_points,
        'reward_toy': reward_toy,
        'celebrate_title': f'🎉 打卡完成！{member} 答题通关！' if passed else f'💪 答题完成！{member} 再接再厉！',
        'celebrate_sub': f'首答正确率 {first_acc}% · 订正 {corrected_cnt} 题！奖励 +{reward_points} 积分 & 宠物玩具「{reward_toy}」，按家长设定开放 {unlock_mins} 分钟！' if passed else f'本次得分 {score} 分（需 ≥ {pass_score} 分），奖励坚持参与 +{reward_points} 积分！{wrong_added} 道错题已进错题本，再接再厉！',
        'msg': f'🎉 恭喜 {member} 打卡通关（{score}分）！奖励 +{reward_points} 积分 & {reward_toy}，电脑已按家长设定开放 {unlock_mins} 分钟！' if passed else f'本次得分 {score} 分（需 ≥ {pass_score} 分），坚持鼓励 +{reward_points} 积分，{wrong_added} 道错题已记入错题本！',
    })


_QR_UNLOCK_TOKENS = {}


@app.route('/api/lockquiz/qr-unlock/create', methods=['POST'])
def lq_api_qr_unlock_create():
    """锁屏端生成 3 分钟有效的家长扫码解锁二维码（家长用手机/APP 扫一扫即可远程解锁）。"""
    import base64 as _b64, io as _io, secrets as _sec
    raw_key = (request.headers.get('X-Device-Key') or (request.get_json(silent=True) or {}).get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    now_ts = time.time()
    for k in list(_QR_UNLOCK_TOKENS.keys()):
        if _QR_UNLOCK_TOKENS[k].get('exp', 0) < now_ts:
            _QR_UNLOCK_TOKENS.pop(k, None)
    tok = _sec.token_urlsafe(18)
    _QR_UNLOCK_TOKENS[tok] = {'device_id': dev.id, 'owner_id': dev.owner_id, 'approved': False, 'minutes': 30, 'exp': now_ts + 180}
    scan_url = request.host_url.rstrip('/') + f'/lockquiz/qr-unlock/{tok}'
    qr_data_url = ''
    try:
        import qrcode as _qr
        img = _qr.make(scan_url)
        buf = _io.BytesIO()
        img.save(buf, format='PNG')
        qr_data_url = 'data:image/png;base64,' + _b64.b64encode(buf.getvalue()).decode('ascii')
    except Exception:
        qr_data_url = ''
    return jsonify({'ok': True, 'token': tok, 'scan_url': scan_url, 'qr_data_url': qr_data_url, 'expires_in': 180})


@app.route('/api/lockquiz/qr-unlock/status', methods=['GET'])
def lq_api_qr_unlock_status():
    tok = (request.args.get('token') or '').strip()
    rec = _QR_UNLOCK_TOKENS.get(tok)
    if not rec or rec.get('exp', 0) < time.time():
        return jsonify({'ok': False, 'expired': True})
    if rec.get('approved'):
        mins = int(rec.get('minutes') or 30)
        _QR_UNLOCK_TOKENS.pop(tok, None)
        return jsonify({'ok': True, 'approved': True, 'minutes': mins})
    return jsonify({'ok': True, 'approved': False})


@app.route('/lockquiz/qr-unlock/<tok>', methods=['GET', 'POST'])
@login_required
def lq_qr_unlock_approve(tok):
    rec = _QR_UNLOCK_TOKENS.get(tok)
    if not rec or rec.get('exp', 0) < time.time():
        return '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><div style="font-family:sans-serif;text-align:center;padding:60px 20px"><h2>⏳ 二维码已过期</h2><p>请在孩子电脑锁屏页重新点击「家长扫码解锁」。</p></div>', 410
    if not (current_user.is_admin or current_user.id == rec.get('owner_id')):
        return '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><div style="font-family:sans-serif;text-align:center;padding:60px 20px"><h2>🔒 无权操作此设备</h2><p>请使用绑定该电脑的家长账号登录后扫码。</p></div>', 403
    if request.method == 'POST':
        mins = max(10, min(480, int(request.form.get('minutes') or 30)))
        rec['approved'] = True
        rec['minutes'] = mins
        return f'<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><div style="font-family:sans-serif;text-align:center;padding:60px 20px"><div style="font-size:60px">✅</div><h2>已批准开放孩子电脑 {mins} 分钟</h2><p style="color:#64748b">孩子电脑将在 2 秒内自动解除锁屏，时间到自动重新锁定。</p></div>'
    return (
        '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
        '<body style="margin:0;background:#f8fafc;font-family:PingFang SC,Microsoft YaHei,sans-serif;display:flex;align-items:center;justify-content:center;min-height:100vh;padding:18px">'
        '<div style="max-width:400px;width:100%;background:#fff;border-radius:22px;padding:26px;text-align:center;box-shadow:0 16px 40px rgba(15,23,42,.12)">'
        '<div style="font-size:48px">📱</div><h2 style="margin:8px 0">家长扫码远程解锁</h2>'
        '<p style="color:#64748b;font-size:14px">确认允许孩子使用这台电脑？选择开放时长后孩子屏幕 2 秒内自动解锁：</p>'
        '<form method="post" style="display:grid;gap:10px;margin-top:18px">'
        f'<input type="hidden" name="_csrf_token" value="{_csrf_value() if "_csrf_value" in globals() else ""}">'
        '<button type="submit" name="minutes" value="20" style="padding:13px;border:0;border-radius:14px;background:#2563eb;color:#fff;font-size:15px;font-weight:800">🔓 开放 20 分钟</button>'
        '<button type="submit" name="minutes" value="60" style="padding:13px;border:0;border-radius:14px;background:#059669;color:#fff;font-size:15px;font-weight:800">🔓 开放 60 分钟</button>'
        '<button type="submit" name="minutes" value="180" style="padding:13px;border:0;border-radius:14px;background:#f59e0b;color:#0f172a;font-size:15px;font-weight:800">🔓 开放 3 小时</button>'
        '</form></div></body>'
    )


def _award_kid_points(owner_id, member_name, delta, note, kind='quiz'):
    """安全给孩子增加真实积分并写入合法 LqPointLog 流水（同步更新 LqKid.points）。"""
    try:
        delta_i = int(delta or 0)
        if not owner_id or delta_i == 0:
            return 0
        nm = str(member_name or '').strip()
        kid = None
        if nm:
            kid = LqKid.query.filter_by(owner_id=owner_id, name=nm).first()
        if not kid:
            kid = LqKid.query.filter_by(owner_id=owner_id).order_by(LqKid.id.asc()).first()
        if not kid and nm:
            kid = LqKid(owner_id=owner_id, name=nm, points=0, debt=0)
            db.session.add(kid)
            db.session.flush()
        if not kid:
            return 0
        kid.points = max(0, int(kid.points or 0) + delta_i)
        db.session.add(LqPointLog(
            owner_id=owner_id,
            kid_id=kid.id,
            delta=delta_i,
            balance=kid.points,
            kind=str(kind or 'quiz')[:12],
            note=str(note or '')[:200],
        ))
        db.session.commit()
        return kid.points
    except Exception:
        db.session.rollback()
        return 0


def _owner_points_balance(owner_id):
    try:
        kids = LqKid.query.filter_by(owner_id=owner_id).all()
        if kids:
            return sum(max(0, int(getattr(k, 'points', 0) or 0)) for k in kids)
        rows = LqPointLog.query.filter_by(owner_id=owner_id).all()
        return max(0, sum(int(getattr(r, 'delta', 0) or 0) for r in rows))
    except Exception:
        return 0


@app.route('/api/lockquiz/focus-complete', methods=['POST'])
def lq_api_focus_complete():
    """Award points when a child finishes a Pomodoro focus session on a paired PC."""
    data = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or data.get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    mins = max(5, min(60, int(data.get('minutes') or 25)))
    reward = 5 if mins < 20 else (10 if mins < 40 else 18)
    owner_id = dev.owner_id or 0
    _award_kid_points(owner_id, str(data.get('member') or ''), reward, f'番茄专注学习 {mins} 分钟（{dev.name or dev.id}）', kind='quiz')
    try:
        _lq_notice_add(owner_id, f'🍅 孩子完成 {mins} 分钟番茄专注学习！', f'设备：{dev.name or dev.id}，已自动奖励 +{reward} 积分', category='专注激励')
    except Exception:
        pass
    return jsonify({'ok': True, 'reward': reward, 'minutes': mins, 'balance': _owner_points_balance(owner_id)})


@app.route('/api/lockquiz/daily-bonus', methods=['POST'])
def lq_api_daily_bonus():
    """Claim once-per-day 3-quest completion bonus (+15 points & +15 min PC reward)."""
    data = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or data.get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对'}), 401
    owner_id = dev.owner_id or 0
    today_key = f'daily_bonus:{dev.id}:{get_local_now().strftime("%Y-%m-%d")}'
    if get_setting(today_key, '') == '1':
        return jsonify({'ok': False, 'error': '今天的每日闯关大礼包已经领过啦，明天继续加油！', 'balance': _owner_points_balance(owner_id)})
    set_setting(today_key, '1')
    _award_kid_points(owner_id, str(data.get('member') or ''), 15, f'每日学习三连闯关大礼包（{dev.name or dev.id}）', kind='quiz')
    try:
        _lq_notice_add(owner_id, '🎁 孩子完成今日学习三连闯关！', f'设备：{dev.name or dev.id}，获得 +15 积分与 15 分钟自由电脑奖励', category='专注激励')
    except Exception:
        pass
    return jsonify({'ok': True, 'reward': 15, 'bonus_minutes': 15, 'balance': _owner_points_balance(owner_id)})


@app.route('/api/lockquiz/redeem-pc-time', methods=['POST'])
def lq_api_redeem_pc_time():
    """Allow a child on a paired computer to redeem earned points for timed PC usage (auto-relocks on expiry)."""
    data = request.get_json(silent=True) or {}
    raw_key = (request.headers.get('X-Device-Key') or data.get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False, 'error': '设备未配对或令牌无效'}), 401
    rc = _get_device_remote_control(dev)
    if not rc['computer_enabled']:
        return jsonify({'ok': False, 'error': rc['lock_message']}), 403
    minutes = max(5, min(60, int(data.get('minutes') or 20)))
    cost = max(1, min(200, int(data.get('cost') or 10)))
    member_name = str(data.get('member') or '').strip()
    owner_id = dev.owner_id or 0
    # 严格按智学中心 LqKid 真实积分余额校验（优先匹配所选孩子，否则匹配家庭下积分最高的孩子）
    kid = None
    try:
        if member_name:
            kid = LqKid.query.filter_by(owner_id=owner_id, name=member_name).first()
        if not kid:
            kid = LqKid.query.filter_by(owner_id=owner_id).order_by(LqKid.points.desc()).first()
    except Exception:
        kid = None
    bal = max(0, int(kid.points or 0)) if kid else 0
    if bal < cost:
        who = (kid.name if kid else (member_name or '当前同学'))
        return jsonify({
            'ok': False,
            'error': f'「{who}」当前仅有 {bal} 积分，兑换 {minutes} 分钟电脑使用需要 {cost} 积分，请先完成学习打卡赚取积分后再兑换！',
            'balance': bal
        })
    try:
        kid.points = max(0, bal - cost)
        db.session.add(LqPointLog(
            owner_id=owner_id,
            kid_id=kid.id,
            delta=-cost,
            balance=kid.points,
            kind='redeem',
            note=f'兑换 {minutes} 分钟电脑使用（{dev.name or dev.id}）'
        ))
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({'ok': False, 'error': '扣除积分失败，请稍后重试', 'balance': bal}), 500
    try:
        _lq_notice_add(owner_id, f'🪙 「{kid.name}」用 {cost} 积分兑换了 {minutes} 分钟电脑使用', f'设备：{dev.name or dev.id}，剩余积分：{kid.points} 分，到时将自动锁回打卡页', category='积分兑换')
    except Exception:
        pass
    return jsonify({'ok': True, 'minutes': minutes, 'cost': cost, 'member': kid.name, 'remaining_points': kid.points})


@app.route('/api/lockquiz/remote-control/alert', methods=['POST'])
def lq_api_remote_control_alert():
    """Receives real-time video-watch auto-lock alerts from paired child PCs."""
    raw_key = (request.headers.get('X-Device-Key') or (request.get_json(silent=True) or {}).get('device_token') or '').strip()
    dev = _auth_device_key(raw_key)
    if not dev:
        return jsonify({'ok': False}), 401
    data = request.get_json(silent=True) or {}
    reason = str(data.get('reason') or '检测到打开视频/娱乐软件，已自动锁屏').strip()[:200]
    try:
        _lq_notice_add(dev.owner_id or 0, f'🚨 孩子电脑防沉迷自动锁屏（{dev.name or dev.id}）', reason, category='防沉迷监控')
    except Exception:
        pass
    return jsonify({'ok': True})


@app.route('/api/lockquiz/devices/create-pair-code', methods=['POST'])
@login_required
def lq_api_create_pair_code():
    """家长一键创建孩子电脑设备并生成 8 位配对码（30 分钟有效）"""
    if getattr(current_user, 'role', '') == 'student':
        return jsonify({'ok': False, 'error': '无权限'}), 403
    d = request.get_json(silent=True) or {}
    name = (d.get('name') or '孩子学习电脑').strip()[:60] or '孩子学习电脑'
    did = int(d.get('device_id') or 0)
    dev = None
    if did:
        dev = LqDevice.query.filter_by(id=did, is_active=True).first()
        if dev and getattr(current_user, 'role', '') != 'admin' and dev.owner_id != current_user.id:
            return jsonify({'ok': False, 'error': '无权限操作该设备'}), 403
    if not dev:
        dev = LqDevice(owner_id=current_user.id, name=name, is_active=True)
        db.session.add(dev)
    code = LQR.new_pair_code()
    dev.pair_code = code
    dev.pair_expires = get_local_now() + timedelta(minutes=30)
    db.session.commit()
    return jsonify({
        'ok': True,
        'device_id': dev.id,
        'name': dev.name,
        'pair_code': code,
        'expires_at': dev.pair_expires.strftime('%H:%M'),
    })


@app.route('/lockquiz/remote-control', methods=['GET', 'POST'])
@login_required
def lq_remote_control():
    if getattr(current_user, 'role', '') == 'student':
        abort(403)
    is_admin = getattr(current_user, 'role', '') == 'admin'
    all_active = LqDevice.query.filter_by(is_active=True).order_by(LqDevice.id.desc()).all()
    cur_uname = (getattr(current_user, 'username', '') or '').strip().lower()
    if is_admin:
        devices = all_active
    else:
        devices = []
        for d in all_active:
            if d.owner_id == current_user.id:
                devices.append(d)
                continue
            sv = [str(x).strip().lower() for x in (_lq_load_cfg(d).get('shared_viewers') or []) if str(x).strip()]
            if cur_uname and cur_uname in sv:
                devices.append(d)

    if request.method == 'POST':
        quick = (request.form.get('quick_action') or '').strip()
        if quick == 'add_device':
            dname = (request.form.get('device_name') or '孩子学习电脑').strip()[:60] or '孩子学习电脑'
            code = LQR.new_pair_code()
            dev = LqDevice(
                owner_id=current_user.id,
                name=dname,
                pair_code=code,
                pair_expires=get_local_now() + timedelta(minutes=30),
                is_active=True,
            )
            db.session.add(dev)
            db.session.commit()
            flash(f'已创建设备「{dname}」并生成 8 位配对码：{code}（30 分钟有效），请在孩子 Windows 客户端输入绑定！', 'success')
            return redirect(url_for('lq_remote_control'))

        did = int(request.form.get('device_id') or 0)
        dev = next((d for d in devices if d.id == did), None)
        if not dev:
            flash('设备不存在或无权限操作', 'danger')
            return redirect(url_for('lq_remote_control'))
        if quick == 'regen_code':
            code = LQR.new_pair_code()
            dev.pair_code = code
            dev.pair_expires = get_local_now() + timedelta(minutes=30)
            db.session.commit()
            flash(f'已为设备「{dev.name or dev.id}」重新生成 8 位配对码：{code}（30 分钟有效）', 'success')
            return redirect(url_for('lq_remote_control'))
        if quick == 'unbind_device':
            if not (is_admin or dev.owner_id == current_user.id):
                flash('仅设备创建者或管理员可以解绑设备', 'danger')
                return redirect(url_for('lq_remote_control'))
            dev.is_active = False
            dev.pair_code = None
            dev.key_hash = None
            db.session.commit()
            flash(f'已解绑设备「{dev.name or dev.id}」（电脑端将在 5 秒内自动解除管控）', 'info')
            return redirect(url_for('lq_remote_control'))
        if quick == 'update_shared_viewers':
            if not (is_admin or dev.owner_id == current_user.id):
                flash('仅设备创建者或管理员可以设置授权查看人', 'danger')
                return redirect(url_for('lq_remote_control'))
            raw_v = (request.form.get('shared_viewers') or '').replace('，', ',').replace(';', ',').replace(' ', ',')
            cand_names = [x.strip() for x in raw_v.split(',') if x.strip()]
            valid_names = []
            not_found = []
            for uname in cand_names:
                uobj = User.query.filter(db.func.lower(User.username) == uname.lower(), User.is_active == True).first()
                if uobj and getattr(uobj, 'role', '') != 'student':
                    if uobj.username not in valid_names:
                        valid_names.append(uobj.username)
                else:
                    not_found.append(uname)
            dcfg = _lq_load_cfg(dev)
            dcfg['shared_viewers'] = valid_names
            dev.config_json = json.dumps(dcfg, ensure_ascii=False)
            db.session.commit()
            tip = f'已更新设备「{dev.name or dev.id}」授权查看人：' + ('、'.join(valid_names) if valid_names else '无（仅创建者与管理员可见）')
            if not_found:
                tip += '；未找到或不可授权的账号：' + '、'.join(not_found)
            flash(tip, 'success' if not not_found else 'warning')
            return redirect(url_for('lq_remote_control'))

        rc = _get_device_remote_control(dev)
        dcfg_sync = _lq_load_cfg(dev)
        if quick == 'lock_pc':
            rc['computer_enabled'] = False
            dcfg_sync['hard_lock_at'] = time.time()
            dcfg_sync['force_lock_at'] = time.time()
            dcfg_sync['remote_override_until'] = 0
            dcfg_sync['pause_date'] = ''
            dev.config_json = json.dumps(dcfg_sync, ensure_ascii=False)
            status_txt = '已远程停用/锁死整台电脑使用（约 5 秒内生效）'
        elif quick == 'unlock_pc':
            rc['computer_enabled'] = True
            rc['unlock_now_seq'] = int(rc.get('unlock_now_seq') or 0) + 1
            dcfg_sync['hard_lock_at'] = 0
            dcfg_sync['force_lock_at'] = 0
            dcfg_sync['open_now_at'] = time.time()
            dcfg_sync['remote_override_until'] = 0
            dev.config_json = json.dumps(dcfg_sync, ensure_ascii=False)
            status_txt = '已远程解锁并恢复电脑使用（约 5 秒内生效）'
        elif quick == 'study_lock_now':
            rc['computer_enabled'] = True
            rc['study_lock_seq'] = int(rc.get('study_lock_seq') or 0) + 1
            dcfg_sync['hard_lock_at'] = 0
            dcfg_sync['force_lock_at'] = time.time()
            dcfg_sync['remote_override_until'] = 0
            dcfg_sync['pause_date'] = ''
            dev.config_json = json.dumps(dcfg_sync, ensure_ascii=False)
            status_txt = '已下发【立即进入全屏学习打卡锁屏】指令（约 5 秒内生效）'
        else:
            rc['computer_enabled'] = request.form.get('computer_enabled') == '1'
            if rc['computer_enabled']:
                dcfg_sync['hard_lock_at'] = 0
                dcfg_sync['open_now_at'] = time.time()
                rc['unlock_now_seq'] = int(rc.get('unlock_now_seq') or 0) + 1
            else:
                dcfg_sync['hard_lock_at'] = time.time()
                dcfg_sync['force_lock_at'] = time.time()
                dcfg_sync['remote_override_until'] = 0
            dev.config_json = json.dumps(dcfg_sync, ensure_ascii=False)
            rc['xiaodou_enabled'] = request.form.get('xiaodou_enabled') == '1'
            rc['xiaodou_homework_only'] = request.form.get('xiaodou_homework_only') == '1'
            rc['allow_learning'] = request.form.get('allow_learning') == '1'
            rc['allow_pets'] = request.form.get('allow_pets') == '1'
            rc['allow_duolingo'] = request.form.get('allow_duolingo') == '1'
            rc['allow_science_lab'] = request.form.get('allow_science_lab') == '1'
            rc['allow_quiet_book'] = request.form.get('allow_quiet_book') == '1'
            rc['allow_perler_beads'] = request.form.get('allow_perler_beads') == '1'
            rc['allow_beatbox'] = request.form.get('allow_beatbox') == '1'
            rc['allow_guka_squishy'] = request.form.get('allow_guka_squishy') == '1'
            rc['allow_story_book'] = request.form.get('allow_story_book') == '1'
            rc['allow_dream_town'] = request.form.get('allow_dream_town') == '1'
            rc['allow_ai_apps'] = request.form.get('allow_ai_apps') == '1'
            rc['allow_wechat_checkin'] = request.form.get('allow_wechat_checkin') == '1'
            rc['allow_online_class'] = request.form.get('allow_online_class') == '1'
            rc['allow_screen_tools'] = request.form.get('allow_screen_tools') == '1'
            rc['video_guard_enabled'] = request.form.get('video_guard_enabled') == '1'
            rc['game_guard_enabled'] = request.form.get('game_guard_enabled') == '1'
            try:
                rc['quiz_unlock_minutes'] = max(5, min(180, int(request.form.get('quiz_unlock_minutes') or rc.get('quiz_unlock_minutes') or 30)))
            except Exception:
                rc['quiz_unlock_minutes'] = 30
            rc['eye_care_enabled'] = request.form.get('eye_care_enabled') == '1'
            rc['eye_rest_202020_enabled'] = request.form.get('eye_rest_202020_enabled') == '1'
            rc['bedtime_lock_enabled'] = request.form.get('bedtime_lock_enabled') == '1'
            rc['bedtime_start'] = (request.form.get('bedtime_start') or '21:30').strip()[:5]
            rc['bedtime_end'] = (request.form.get('bedtime_end') or '07:00').strip()[:5]
            rc['pet_time_limit_min'] = max(5, min(180, int(request.form.get('pet_time_limit_min') or 15)))
            rc['ai_apps_time_limit_min'] = max(5, min(180, int(request.form.get('ai_apps_time_limit_min') or 20)))
            rc['xiaodou_time_limit_min'] = max(5, min(180, int(request.form.get('xiaodou_time_limit_min') or 30)))
            rc['wechat_time_limit_min'] = max(3, min(60, int(request.form.get('wechat_time_limit_min') or 10)))
            rc['online_class_time_limit_min'] = max(10, min(180, int(request.form.get('online_class_time_limit_min') or 45)))
            vkw = (request.form.get('video_guard_keywords') or '').strip()
            if vkw:
                rc['video_guard_keywords'] = vkw[:500]
            msg = (request.form.get('lock_message') or '').strip()
            if msg:
                rc['lock_message'] = msg[:200]
            status_txt = '已恢复电脑使用' if rc['computer_enabled'] else '已远程关闭/锁定整台电脑使用'
        _save_device_remote_control(dev, rc)
        db.session.commit()
        flash(f'设备「{dev.name or dev.id}」控制已更新：{status_txt}', 'success' if rc['computer_enabled'] else 'warning')
        return redirect(url_for('lq_remote_control'))

    now_dt = get_local_now()
    rows = []
    for d in devices:
        online = bool(d.last_seen and abs((now_dt - d.last_seen).total_seconds()) <= 45)
        code_valid = bool(d.pair_code and d.pair_expires and d.pair_expires > now_dt)
        dcfg = _lq_load_cfg(d)
        sv_list = [str(x).strip() for x in (dcfg.get('shared_viewers') or []) if str(x).strip()]
        can_manage_owner = bool(is_admin or d.owner_id == current_user.id)
        rows.append({
            'device': d,
            'rc': _get_device_remote_control(d),
            'online': online,
            'code_valid': code_valid,
            'shared_viewers': sv_list,
            'shared_viewers_str': ', '.join(sv_list),
            'can_manage_owner': can_manage_owner,
            'is_shared_to_me': bool(not is_admin and d.owner_id != current_user.id),
        })
    return render_template('lockquiz/remote_control.html', rows=rows)


@app.route('/api/mobile/pc-control', methods=['GET', 'POST'])
@login_required
def api_mobile_pc_control():
    """原生移动 App 专用：一键控制孩子电脑（打开/开放时长/打卡锁屏/关闭停用）、布置学习任务、实时开关应用授权。"""
    if session.get('zx_device_child_mode') or getattr(current_user, 'role', '') == 'student':
        return jsonify({'ok': False, 'error': '仅家长或管理员可操作电脑管控'}), 403
    is_admin = getattr(current_user, 'role', '') == 'admin'
    all_active = LqDevice.query.filter_by(is_active=True).order_by(LqDevice.id.desc()).all()
    cur_uname = (getattr(current_user, 'username', '') or '').strip().lower()
    if is_admin:
        devices = all_active
    else:
        devices = []
        for d in all_active:
            if d.owner_id == current_user.id:
                devices.append(d)
                continue
            sv = [str(x).strip().lower() for x in (_lq_load_cfg(d).get('shared_viewers') or []) if str(x).strip()]
            if cur_uname and cur_uname in sv:
                devices.append(d)
    if request.method == 'GET':
        now_dt = get_local_now()
        out = []
        for d in devices:
            rc = _get_device_remote_control(d)
            dcfg = _lq_load_cfg(d)
            online = bool(d.last_seen and abs((now_dt - d.last_seen).total_seconds()) <= 90)
            hard_lock_at = float(dcfg.get('hard_lock_at') or 0)
            open_now_at = float(dcfg.get('open_now_at') or 0)
            is_locked = (not bool(rc.get('computer_enabled', True))) or (hard_lock_at > 0 and hard_lock_at >= open_now_at)
            live_app = str(dcfg.get('active_app_label') or '').strip()
            live_app_at = float(dcfg.get('active_app_at') or 0)
            if not online:
                active_label = '⚪ 离线'
            elif is_locked:
                active_label = '🔒 锁屏打卡中'
            elif live_app and (time.time() - live_app_at) <= 600:
                active_label = f'📚 正在学：{live_app}'
            else:
                active_label = '🟢 在线学习中'
            out.append({
                'id': d.id,
                'name': d.name or f'学习电脑 #{d.id}',
                'online': online,
                'is_locked': is_locked,
                'active_app_label': active_label,
                'last_seen': d.last_seen.strftime('%m-%d %H:%M') if d.last_seen else '从未在线',
                'computer_enabled': bool(rc.get('computer_enabled', True)),
                'lock_message': str(rc.get('lock_message') or ''),
                'daily_task_note': str(dcfg.get('daily_task_note') or ''),
                'daily_quiz_count': int(dcfg.get('daily_quiz_count') or 5),
                'quiz_unlock_minutes': int(rc.get('quiz_unlock_minutes') or 30),
                'apps': {
                    'game_guard_enabled': bool(rc.get('game_guard_enabled', True)),
                    'video_guard_enabled': bool(rc.get('video_guard_enabled', True)),
                    'eye_care_enabled': bool(rc.get('eye_care_enabled', True)),
                    'eye_rest_202020_enabled': bool(rc.get('eye_rest_202020_enabled', True)),
                    'bedtime_lock_enabled': bool(rc.get('bedtime_lock_enabled', False)),
                    'xiaodou_enabled': bool(rc.get('xiaodou_enabled', True)),
                    'xiaodou_homework_only': bool(rc.get('xiaodou_homework_only', False)),
                    'allow_learning': bool(rc.get('allow_learning', True)),
                    'allow_duolingo': bool(rc.get('allow_duolingo', True)),
                    'allow_science_lab': bool(rc.get('allow_science_lab', True)),
                    'allow_quiet_book': bool(rc.get('allow_quiet_book', False)),
                    'allow_perler_beads': bool(rc.get('allow_perler_beads', False)),
                    'allow_beatbox': bool(rc.get('allow_beatbox', False)),
                    'allow_guka_squishy': bool(rc.get('allow_guka_squishy', False)),
                    'allow_story_book': bool(rc.get('allow_story_book', False)),
                    'allow_dream_town': bool(rc.get('allow_dream_town', False)),
                    'allow_pets': bool(rc.get('allow_pets', True)),
                    'allow_ai_apps': bool(rc.get('allow_ai_apps', False)),
                    'allow_wechat_checkin': bool(rc.get('allow_wechat_checkin', True)),
                    'allow_online_class': bool(rc.get('allow_online_class', True)),
                    'allow_screen_tools': bool(rc.get('allow_screen_tools', False)),
                },
                'bedtime_start': str(rc.get('bedtime_start') or '21:30'),
                'bedtime_end': str(rc.get('bedtime_end') or '07:00'),
            })
        return jsonify({'ok': True, 'devices': out})

    data = request.get_json(silent=True) or {}
    dev_id = int(data.get('device_id') or 0)
    dev = next((d for d in devices if d.id == dev_id), None)
    if not dev:
        return jsonify({'ok': False, 'error': '未找到该学习电脑或无管理权限'}), 404
    action = str(data.get('action') or '').strip()
    rc = _get_device_remote_control(dev)
    dcfg = _lq_load_cfg(dev)
    msg = '已更新'
    if action == 'unlock_pc':
        rc['computer_enabled'] = True
        rc['unlock_now_seq'] = int(rc.get('unlock_now_seq') or 0) + 1
        dcfg['hard_lock_at'] = 0
        dcfg['force_lock_at'] = 0
        dcfg['open_now_at'] = time.time()
        dcfg['remote_override_until'] = 0
        msg = '✅ 已打开并恢复电脑使用（约 5 秒内生效）'
    elif action == 'timed_unlock':
        mins = max(5, min(180, int(data.get('minutes') or 20)))
        rc['computer_enabled'] = True
        rc['unlock_now_seq'] = int(rc.get('unlock_now_seq') or 0) + 1
        dcfg['hard_lock_at'] = 0
        dcfg['force_lock_at'] = 0
        dcfg['open_now_at'] = time.time()
        dcfg['remote_override_until'] = time.time() + mins * 60
        msg = f'✅ 已临时开放电脑 {mins} 分钟，到时自动锁回打卡页'
    elif action == 'study_lock_now':
        rc['computer_enabled'] = True
        rc['study_lock_seq'] = int(rc.get('study_lock_seq') or 0) + 1
        dcfg['hard_lock_at'] = 0
        dcfg['force_lock_at'] = time.time()
        dcfg['remote_override_until'] = 0
        dcfg['pause_date'] = ''
        msg = '🔒 已下发【立即进入学习打卡锁屏】（约 5 秒内生效）'
    elif action == 'lock_pc':
        rc['computer_enabled'] = False
        dcfg['hard_lock_at'] = time.time()
        dcfg['force_lock_at'] = time.time()
        dcfg['remote_override_until'] = 0
        dcfg['pause_date'] = ''
        msg = '⛔ 已远程禁止/暂停该电脑使用（约 5 秒内生效）'
    elif action == 'assign_task':
        task_txt = str(data.get('task_text') or '').strip()[:200]
        q_cnt = max(3, min(30, int(data.get('quiz_count') or dcfg.get('daily_quiz_count') or 5)))
        dcfg['daily_task_note'] = task_txt
        dcfg['daily_quiz_count'] = q_cnt
        if task_txt:
            rc['lock_message'] = f'今日学习任务：{task_txt}'
        if data.get('lock_now'):
            rc['computer_enabled'] = True
            rc['study_lock_seq'] = int(rc.get('study_lock_seq') or 0) + 1
            dcfg['force_lock_at'] = time.time()
        msg = f'📝 学习任务已下发到「{dev.name or dev.id}」（每日 {q_cnt} 题）'
    elif action == 'set_unlock_policy':
        mins = max(5, min(180, int(data.get('quiz_unlock_minutes') or 30)))
        rc['quiz_unlock_minutes'] = mins
        msg = f'⏱️ 已设定打卡/通关单次开放电脑时长为 {mins} 分钟（到期自动锁屏）'
    elif action == 'toggle_app':
        key = str(data.get('key') or '').strip()
        allowed_keys = {
            'game_guard_enabled', 'video_guard_enabled',
            'eye_care_enabled', 'eye_rest_202020_enabled', 'bedtime_lock_enabled',
            'xiaodou_enabled', 'xiaodou_homework_only',
            'allow_learning', 'allow_duolingo', 'allow_science_lab',
            'allow_quiet_book', 'allow_perler_beads', 'allow_beatbox', 'allow_guka_squishy',
            'allow_story_book', 'allow_dream_town', 'allow_pets', 'allow_ai_apps',
            'allow_wechat_checkin', 'allow_online_class', 'allow_screen_tools',
        }
        if key not in allowed_keys:
            return jsonify({'ok': False, 'error': '不支持的授权项'}), 400
        enabled = bool(data.get('enabled'))
        rc[key] = enabled
        msg = '✅ 授权与管控已更新，约 5 秒内同步到孩子电脑' if enabled else '🔒 已关闭该项开关，约 5 秒内同步到孩子电脑'
    elif action == 'set_bedtime':
        rc['bedtime_lock_enabled'] = bool(data.get('enabled', rc.get('bedtime_lock_enabled', False)))
        bs = str(data.get('bedtime_start') or rc.get('bedtime_start') or '21:30').strip()[:5]
        be = str(data.get('bedtime_end') or rc.get('bedtime_end') or '07:00').strip()[:5]
        rc['bedtime_start'] = bs
        rc['bedtime_end'] = be
        msg = f'🌙 夜间睡眠守护已更新（{bs}–{be}）'
    else:
        return jsonify({'ok': False, 'error': '未知指令'}), 400

    dev.config_json = json.dumps(dcfg, ensure_ascii=False)
    _save_device_remote_control(dev, rc)
    db.session.commit()
    hard_lock_at_now = float(dcfg.get('hard_lock_at') or 0)
    open_now_at_now = float(dcfg.get('open_now_at') or 0)
    is_locked_now = (not bool(rc.get('computer_enabled', True))) or (hard_lock_at_now > 0 and hard_lock_at_now >= open_now_at_now)
    return jsonify({
        'ok': True,
        'msg': msg,
        'computer_enabled': bool(rc.get('computer_enabled', True)) and not is_locked_now,
        'is_locked': is_locked_now,
        'quiz_unlock_minutes': int(rc.get('quiz_unlock_minutes') or 30),
    })


@app.route('/api/lockquiz/cast-media', methods=['POST'])
@login_required
def lq_api_cast_media_push():
    """网页版 / 手机 App 从相册或本地推送作业图片、PDF 文档、视频到孩子电脑助手限时全屏展示。"""
    import uuid as _uuid
    if session.get('zx_device_child_mode') or getattr(current_user, 'role', '') == 'student':
        return jsonify({'ok': False, 'error': '仅家长或管理员可推送展示资料'}), 403
    is_admin = getattr(current_user, 'role', '') == 'admin'
    dev_id = int(request.form.get('device_id') or 0)
    title = str(request.form.get('title') or '家长推送学习资料').strip()[:80] or '家长推送学习资料'
    try:
        duration_min = max(1, min(180, int(request.form.get('duration_min') or 20)))
    except Exception:
        duration_min = 20
    files = request.files.getlist('files')
    if not files:
        return jsonify({'ok': False, 'error': '请至少选择 1 张作业图片、PDF 文档或视频'}), 400

    all_active = LqDevice.query.filter_by(is_active=True).order_by(LqDevice.id.desc()).all()
    cur_uname = (getattr(current_user, 'username', '') or '').strip().lower()
    allowed_devs = []
    for d in all_active:
        if is_admin or d.owner_id == current_user.id:
            allowed_devs.append(d)
        else:
            sv = [str(x).strip().lower() for x in (_lq_load_cfg(d).get('shared_viewers') or []) if str(x).strip()]
            if cur_uname and cur_uname in sv:
                allowed_devs.append(d)
    targets = [d for d in allowed_devs if d.id == dev_id] if dev_id else allowed_devs
    if not targets:
        return jsonify({'ok': False, 'error': '未找到可推送的孩子电脑设备'}), 404

    img_exts = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp'}
    vid_exts = {'.mp4', '.mov', '.webm', '.m4v'}
    up_dir = os.path.join(BASE_DIR, 'static', 'uploads', 'cast_media', str(current_user.id))
    os.makedirs(up_dir, exist_ok=True)
    items = []
    for f in files[:24]:
        orig_name = str(getattr(f, 'filename', '') or '').strip()
        if not orig_name:
            continue
        ext = os.path.splitext(orig_name)[1].lower()
        if ext in img_exts:
            kind = 'image'
        elif ext == '.pdf':
            kind = 'pdf'
        elif ext in vid_exts:
            kind = 'video'
        else:
            continue
        safe_fn = f'{int(time.time())}_{_uuid.uuid4().hex[:8]}{ext}'
        f.save(os.path.join(up_dir, safe_fn))
        items.append({
            'url': f'/static/uploads/cast_media/{current_user.id}/{safe_fn}',
            'kind': kind,
            'name': orig_name[:60],
        })
    if not items:
        return jsonify({'ok': False, 'error': '仅支持图片(JPG/PNG/WEBP)、PDF 文档或视频(MP4/MOV/WEBM)'}), 400

    now_ts = int(time.time())
    expires_at = now_ts + duration_min * 60
    created_str = get_local_now().strftime('%m-%d %H:%M')
    pushed_obj = None
    for d in targets:
        dcfg = _lq_load_cfg(d)
        prev = dcfg.get('cast_media') if isinstance(dcfg.get('cast_media'), dict) else {}
        next_seq = int(prev.get('cast_seq') or 0) + 1
        cast_obj = {
            'cast_seq': next_seq,
            'active': True,
            'title': title,
            'duration_min': duration_min,
            'started_at': now_ts,
            'expires_at': expires_at,
            'created_at': created_str,
            'items': items,
        }
        dcfg['cast_media'] = cast_obj
        d.config_json = json.dumps(dcfg, ensure_ascii=False)
        pushed_obj = cast_obj
    db.session.commit()
    return jsonify({
        'ok': True,
        'msg': f'✅ 已推送「{title}」（共 {len(items)} 项，限时 {duration_min} 分钟），孩子电脑约 5 秒内自动全屏展示！',
        'cast_media': pushed_obj,
    })


@app.route('/api/lockquiz/cast-media/stop', methods=['POST'])
def lq_api_cast_media_stop():
    """家长端或电脑助手一键结束当前投屏展示。"""
    data = request.get_json(silent=True) or {}
    dev_id = int(data.get('device_id') or 0)
    targets = []
    if current_user.is_authenticated:
        is_admin = getattr(current_user, 'role', '') == 'admin'
        all_active = LqDevice.query.filter_by(is_active=True).all()
        for d in all_active:
            if (is_admin or d.owner_id == current_user.id) and (not dev_id or d.id == dev_id):
                targets.append(d)
    else:
        raw_key = (request.headers.get('X-Device-Key') or str(data.get('device_token') or '')).strip()
        dev = _auth_device_key(raw_key)
        if dev:
            targets.append(dev)
    if not targets:
        return jsonify({'ok': False, 'error': '未找到设备或无权限'}), 401
    for d in targets:
        dcfg = _lq_load_cfg(d)
        prev = dcfg.get('cast_media') if isinstance(dcfg.get('cast_media'), dict) else {}
        prev['active'] = False
        prev['expires_at'] = 0
        prev['cast_seq'] = int(prev.get('cast_seq') or 0) + 1
        dcfg['cast_media'] = prev
        d.config_json = json.dumps(dcfg, ensure_ascii=False)
    db.session.commit()
    return jsonify({'ok': True, 'msg': '⏹ 已结束电脑端作业/资料展示'})


@app.route('/api/mobile/study-summary')
@login_required
def api_mobile_study_summary():
    """原生移动 App 首页「今日学习战报 & 实时提醒」汇总接口。"""
    now_dt = get_local_now()
    today_start = now_dt.replace(hour=0, minute=0, second=0, microsecond=0)
    unread_notices = 0
    recent_alerts = []
    try:
        unread_notices = LqNotice.query.filter_by(owner_id=current_user.id, is_read=False).count()
        rows = LqNotice.query.filter(
            LqNotice.owner_id == current_user.id,
            LqNotice.created_at >= today_start,
        ).order_by(LqNotice.id.desc()).limit(5).all()
        recent_alerts = [
            {
                'title': str(n.title or '')[:80],
                'category': str(n.category or '提醒'),
                'time': n.created_at.strftime('%H:%M') if n.created_at else '',
            }
            for n in rows
        ]
    except Exception:
        pass

    today_earned = 0
    today_records = 0
    kids_total_points = 0
    try:
        kids = LqKid.query.filter_by(owner_id=current_user.id).all()
        kids_total_points = sum(int(getattr(k, 'points', 0) or 0) for k in kids)
        logs = LqPointLog.query.filter(
            LqPointLog.owner_id == current_user.id,
            LqPointLog.created_at >= today_start,
        ).all()
        today_records = len(logs)
        today_earned = sum(int(getattr(x, 'delta', 0) or 0) for x in logs if int(getattr(x, 'delta', 0) or 0) > 0)
    except Exception:
        pass

    return jsonify({
        'ok': True,
        'date': now_dt.strftime('%Y-%m-%d'),
        'unread_notices': int(unread_notices),
        'today_earned': int(today_earned),
        'today_records': int(today_records),
        'kids_total_points': int(kids_total_points),
        'alerts': recent_alerts,
    })


@app.route('/lockquiz/remote-control/send-report', methods=['POST'])
@login_required
def lq_remote_control_send_report():
    """One-click parent weekly learning & anti-addiction HTML report email."""
    if getattr(current_user, 'role', '') == 'student':
        abort(403)
    to_email = (request.form.get('to_email') or getattr(current_user, 'email', '') or '').strip()
    if not to_email or '@' not in to_email:
        flash('请输入有效的家长接收邮箱地址', 'warning')
        return redirect(url_for('lq_remote_control'))
    since = get_local_now() - timedelta(days=7)
    try:
        mats_cnt = LqMaterial.query.filter_by(owner_id=current_user.id, is_active=True).count()
    except Exception:
        mats_cnt = 0
    try:
        dev_cnt = LqDevice.query.filter_by(owner_id=current_user.id, is_active=True).count()
    except Exception:
        dev_cnt = 0
    try:
        alerts = LqNotice.query.filter(
            LqNotice.owner_id == current_user.id,
            LqNotice.category == '防沉迷监控',
            LqNotice.created_at >= since,
        ).order_by(LqNotice.id.desc()).limit(10).all()
    except Exception:
        alerts = []
    alert_html = ''.join(
        f'<li style="margin:4px 0;color:#b91c1c">{a.created_at.strftime("%m-%d %H:%M") if a.created_at else ""} · {a.detail}</li>'
        for a in alerts
    ) or '<li style="color:#047857">本周零违规视频拦截，孩子自律表现很棒！</li>'
    brand = _brand_name()
    html = (
        f'<div style="font-family:Microsoft YaHei,sans-serif;max-width:600px;margin:0 auto;border:1px solid #dbeafe;border-radius:16px;padding:24px;background:#fff">'
        f'<h2 style="color:#1d4ed8;margin-top:0">📊 {brand} · 孩子每周学习与防沉迷成长战报</h2>'
        f'<p style="color:#475569">统计周期：{since.strftime("%Y-%m-%d")} ~ {get_local_now().strftime("%Y-%m-%d")}</p>'
        f'<div style="display:flex;gap:12px;margin:16px 0">'
        f'<div style="flex:1;padding:12px;background:#eff6ff;border-radius:12px"><strong>已绑定学习电脑</strong><div style="font-size:22px;color:#1d4ed8;font-weight:800">{dev_cnt} 台</div></div>'
        f'<div style="flex:1;padding:12px;background:#ecfdf5;border-radius:12px"><strong>电脑电子书/资料</strong><div style="font-size:22px;color:#047857;font-weight:800">{mats_cnt} 份</div></div>'
        f'<div style="flex:1;padding:12px;background:#fef2f2;border-radius:12px"><strong>防沉迷自动锁屏</strong><div style="font-size:22px;color:#dc2626;font-weight:800">{len(alerts)} 次</div></div>'
        f'</div>'
        f'<h4 style="margin:14px 0 6px">🛡 本周防沉迷视频监控记录</h4><ul style="padding-left:18px;font-size:13px">{alert_html}</ul>'
        f'<p style="font-size:12px;color:#94a3b8;margin-top:18px">由 {brand} 智能学习与远程管控台自动生成</p></div>'
    )
    ok, msg = _send_raw_html_email(to_email, f'[{brand}] 孩子每周学习与防沉迷成长战报', html, code='weekly_learning_report', operator_id=current_user.id)
    flash(f'📧 学习战报已发送至 {to_email}！' if ok else f'发送失败：{msg}', 'success' if ok else 'danger')
    return redirect(url_for('lq_remote_control'))


@app.route('/admin/tenants/export.csv')
@login_required
def admin_tenants_export_csv():
    """One-click UTF-8-BOM CSV export of all CRM tenants for Excel billing & delivery."""
    if getattr(current_user, 'role', '') != 'admin':
        abort(403)
    import csv as _csv, io as _io
    schools = ZhixuSchool.query.order_by(ZhixuSchool.id.desc()).all()
    lic_map = {x.school_id: x for x in ZhixuTenantLicense.query.all()}
    buf = _io.StringIO()
    buf.write('\ufeff')
    w = _csv.writer(buf)
    w.writerow(['学校ID', '租户/学校名称', '租户码', '授权套餐', '教师上限', '学生上限', '到期日期', '状态', '联系人', '联系邮箱', '备注'])
    for s in schools:
        lic = lic_map.get(s.id)
        exp_str = lic.expire_at.strftime('%Y-%m-%d') if (lic and lic.expire_at) else '长期'
        w.writerow([s.id, s.name, s.code, (lic.plan_name if lic else '标准校园版'),
                    (lic.max_teachers if lic else 50), (lic.max_students if lic else 1000),
                    exp_str, (lic.status if lic else s.status),
                    (lic.contact_name if lic else ''), (lic.contact_email if lic else ''), (lic.notes if lic else '')])
    return Response(
        buf.getvalue().encode('utf-8'),
        mimetype='text/csv; charset=utf-8',
        headers={'Content-Disposition': f'attachment; filename=zhixu_tenants_{get_local_now().strftime("%Y%m%d")}.csv'},
    )


@app.route('/admin/tenants/<int:school_id>/remind-renewal', methods=['POST'])
@login_required
def admin_tenant_remind_renewal(school_id):
    """Send 1-click renewal reminder email to a tenant's contact email."""
    if getattr(current_user, 'role', '') != 'admin':
        abort(403)
    s = db.session.get(ZhixuSchool, school_id)
    lic = ZhixuTenantLicense.query.filter_by(school_id=school_id).first()
    if not s or not lic or not (lic.contact_email or '').strip():
        flash('该租户尚未填写负责人联系邮箱，无法发送续费提醒', 'warning')
        return redirect(url_for('admin_tenant_center'))
    brand = _brand_name()
    exp_str = lic.expire_at.strftime('%Y-%m-%d') if lic.expire_at else '即将到期'
    html = (
        f'<div style="font-family:Microsoft YaHei,sans-serif;max-width:580px;margin:0 auto;border:1px solid #fde68a;border-radius:16px;padding:22px;background:#fff">'
        f'<h2 style="color:#b45309;margin-top:0">⏰ {brand} · 租户授权到期续费提醒</h2>'
        f'<p>尊敬的 <strong>{lic.contact_name or s.name}</strong>：</p>'
        f'<p>您所在的 <strong>{s.name}</strong>（套餐：{lic.plan_name}）授权有效期至 <strong>{exp_str}</strong>。</p>'
        f'<p>为避免影响师生正常使用教学、AI 语音助手与班级宠物服务，请及时联系管理员办理续费延期。</p>'
        f'<p style="font-size:12px;color:#94a3b8;margin-top:16px">{brand} 平台运维中心</p></div>'
    )
    ok, msg = _send_raw_html_email(lic.contact_email, f'[{brand}] 租户授权续费提醒：{s.name}', html, code='tenant_renewal_remind', operator_id=current_user.id)
    flash(f'📧 已向 {s.name}（{lic.contact_email}）发送续费提醒邮件！' if ok else f'发送失败：{msg}', 'success' if ok else 'danger')
    return redirect(url_for('admin_tenant_center'))
