"""已配对学习电脑空间(/desktop/bound)、知序小豆 AI 语音助手、截屏电子书工坊与桌面客户端下载路由模块。"""
import json
import os
import re
import time
from datetime import datetime
from flask import jsonify, render_template, request
from flask_login import current_user, login_required


def register_desktop_assistant_routes(app, ctx):
    LQ_MEDIA_DIR = ctx['LQ_MEDIA_DIR']
    LqDevice = ctx['LqDevice']
    LqMaterial = ctx['LqMaterial']
    ZhixuVoiceChatMessage = ctx['ZhixuVoiceChatMessage']
    _HERE = ctx['_HERE']
    _ai_call = ctx['_ai_call']
    _ai_light_cfg = ctx['_ai_light_cfg']
    _ai_resolve_cfg = ctx['_ai_resolve_cfg']
    _auth_device_key = ctx['_auth_device_key']
    _brand_name = ctx['_brand_name']
    _ds_emo_detect = ctx['_ds_emo_detect']
    _ds_emo_video = ctx['_ds_emo_video']
    _ds_tts = ctx['_ds_tts']
    _ds_wait = ctx['_ds_wait']
    _get_device_remote_control = ctx['_get_device_remote_control']
    _he = ctx['_he']
    _lq_asr_cfg = ctx['_lq_asr_cfg']
    _lq_cfg = ctx['_lq_cfg']
    _lq_ds = ctx['_lq_ds']
    _lq_ds_file = ctx['_lq_ds_file']
    _lq_mat_dir = ctx['_lq_mat_dir']
    _lq_mat_owner = ctx['_lq_mat_owner']
    _lq_mat_prerender = ctx['_lq_mat_prerender']
    _lq_model = ctx['_lq_model']
    _lq_scope = ctx['_lq_scope']
    _owner_points_balance = ctx['_owner_points_balance']
    _resolve_assistant_actor = ctx['_resolve_assistant_actor']
    _se = ctx['_se']
    abort = ctx['abort']
    audit = ctx['audit']
    db = ctx['db']
    ex = ctx['ex']
    exc = ctx['exc']
    flash = ctx['flash']
    get_local_now = ctx['get_local_now']
    get_setting = ctx['get_setting']
    hashlib = ctx['hashlib']
    he = ctx['he']
    make_response = ctx['make_response']
    me = ctx['me']
    redirect = ctx['redirect']
    send_file = ctx['send_file']
    send_from_directory = ctx['send_from_directory']
    set_setting = ctx['set_setting']
    threading = ctx['threading']
    url_for = ctx['url_for']

    @app.route('/desktop/bound')
    def desktop_bound_space():
        """Passwordless desktop workspace for paired child computers; app visibility is controlled by parent remote_control."""
        raw_token = (request.args.get('device_token') or request.cookies.get('zhixu_dev_token') or '').strip()
        dev = _auth_device_key(raw_token)
        if not dev:
            return redirect(url_for('login'))
        dev.last_seen = get_local_now()
        db.session.commit()
        rc = _get_device_remote_control(dev)
        points_balance = _owner_points_balance(dev.owner_id or 0)
        today_bonus_claimed = get_setting(f'daily_bonus:{dev.id}:{get_local_now().strftime("%Y-%m-%d")}', '') == '1'
        resp = make_response(render_template(
            'zhixu/desktop_bound.html',
            brand=_brand_name(),
            device=dev,
            rc=rc,
            device_token=raw_token,
            points_balance=points_balance,
            today_bonus_claimed=today_bonus_claimed,
        ))
        resp.set_cookie('zhixu_dev_token', raw_token, httponly=False, samesite='Lax', max_age=86400 * 30)
        return resp


    # ═══════ 豆包风格 · 知序 AI 语音与对话学习助手（全角色可用 + 已配对孩子电脑免登录可用）═══════
    @app.route('/zhixu/ai-assistant')
    def zhixu_ai_assistant():
        owner_id, dev, rc, err = _resolve_assistant_actor()
        if err:
            if err[1] == 401:
                return redirect(url_for('login', next=request.full_path))
            return render_template('zhixu/ai_assistant.html', mode='homework', history=[],
                                   blocked_msg=err[0], homework_only=True, device_token='')
        homework_only = bool(dev and rc.get('xiaodou_homework_only'))
        mode = (request.args.get('mode') or ('homework' if dev else ('teacher' if getattr(current_user, 'role', '') in ('admin', 'teacher', 'user', 'school_admin') else 'homework'))).strip()
        if homework_only or mode not in ('homework', 'chat', 'teacher'):
            mode = 'homework'
        msgs = ZhixuVoiceChatMessage.query.filter_by(
            owner_id=owner_id, mode=mode
        ).order_by(ZhixuVoiceChatMessage.id.asc()).limit(80).all()
        history = [{'id': m.id, 'role': m.role, 'content': m.content,
                    'created_at': m.created_at.strftime('%H:%M') if m.created_at else ''} for m in msgs]
        dev_token = (request.args.get('device_token') or request.cookies.get('zhixu_dev_token') or '').strip() if dev else ''
        avatar_videos = _scan_avatar_videos()
        rtc_cfg = {
            'enabled': (get_setting('rtc_avatar_enabled', '0') or '0') == '1',
            'provider': (get_setting('rtc_avatar_provider', 'volcengine') or 'volcengine').strip(),
            'avatar_id': (get_setting('rtc_avatar_id', '') or '').strip(),
            'endpoint': (get_setting('rtc_avatar_endpoint', '') or '').strip(),
        }
        resp = make_response(render_template(
            'zhixu/ai_assistant.html', mode=mode, history=history,
            blocked_msg='', homework_only=homework_only, device_token=dev_token,
            avatar_videos=avatar_videos,
            rtc_cfg=rtc_cfg,
            is_admin=(getattr(current_user, 'is_authenticated', False) and getattr(current_user, 'role', '') == 'admin'),
        ))
        if dev and dev_token:
            resp.set_cookie('zhixu_dev_token', dev_token, httponly=False, samesite='Lax', max_age=86400 * 30)
        return resp


    @app.route('/api/zhixu/ai-assistant/chat', methods=['POST'])
    def zhixu_ai_assistant_chat():
        owner_id, dev, rc, err = _resolve_assistant_actor()
        if err:
            return jsonify({'ok': False, 'error': err[0]}), err[1]
        data = request.get_json(silent=True) or {}
        mode = str(data.get('mode') or 'homework').strip()
        if (dev and rc.get('xiaodou_homework_only')) or mode not in ('homework', 'chat', 'teacher'):
            mode = 'homework'
        text = str(data.get('message') or '').strip()
        if not text:
            return jsonify({'ok': False, 'error': '请输入内容或点击麦克风说话'}), 400

        system_map = {
            'homework': (
                '你是「知序小豆」，一位温柔耐心、擅长启发引导的中小学 AI 作业辅导伙伴（类似豆包语音助手）。'
                '当孩子问作业题时，用通俗易懂、鼓励夸奖的口吻分步讲解思路，引导孩子自己思考并算出答案，'
                '回答简洁清晰、适合语音朗读，不要长篇大论。'
            ),
            'chat': (
                '你是「知序小豆」，孩子的暖心 AI 聊天好朋友（类似豆包语音助手）。'
                '可以陪孩子聊天解闷、讲科普百科、英语口语对话、成语接龙或睡前故事。'
                '语气活泼温暖、积极向上、内容严格符合儿童安全规范，回答自然简短适合直接语音朗读。'
            ),
            'teacher': (
                '你是「知序小豆」AI 语音办公助手，服务教师与家长。回答高效简洁、条理清晰、适合语音播报与快速查阅。'
            ),
        }

        recent = ZhixuVoiceChatMessage.query.filter_by(
            owner_id=owner_id, mode=mode
        ).order_by(ZhixuVoiceChatMessage.id.desc()).limit(6).all()
        recent.reverse()
        messages = [{'role': m.role, 'content': m.content} for m in recent]
        messages.append({'role': 'user', 'content': text[:3000]})

        ok, reply = _ai_call(
            messages,
            system=system_map[mode],
            max_tokens=550,
            source='zhixu_voice_assistant',
            user_input=text[:200],
        )
        if not ok:
            err_s = str(reply or '')
            if any(k in err_s for k in ('未配置', '没有配置', 'API Key', 'api_key', '未设置')):
                reply = (
                    f'我听到啦！你说的是：「{text[:80]}」。\n\n'
                    '现在系统还没有配置在线大模型 API Key，管理员在「系统设置 → AI 设置」填好 API Key 后，'
                    '我就能像豆包一样实时陪你语音聊天、讲作业题啦！'
                )
            else:
                return jsonify({'ok': False, 'error': err_s or '对话暂时不可用'}), 502

        now = get_local_now()
        db.session.add(ZhixuVoiceChatMessage(owner_id=owner_id, mode=mode, role='user', content=text[:3000], created_at=now))
        db.session.add(ZhixuVoiceChatMessage(owner_id=owner_id, mode=mode, role='assistant', content=reply, created_at=now))
        db.session.commit()
        return jsonify({'ok': True, 'reply': reply, 'time': now.strftime('%H:%M')})


    @app.route('/api/zhixu/ai-assistant/chat-stream', methods=['POST'])
    def zhixu_ai_assistant_chat_stream():
        """豆包级低延迟流式对话接口（SSE 逐字输出，首字 <1s，配合前端分句并行语音播报）。"""
        from flask import Response as _FlaskResponse, stream_with_context
        owner_id, dev, rc, err = _resolve_assistant_actor()
        if err:
            return jsonify({'ok': False, 'error': err[0]}), err[1]
        data = request.get_json(silent=True) or {}
        mode = str(data.get('mode') or 'homework').strip()
        if (dev and rc.get('xiaodou_homework_only')) or mode not in ('homework', 'chat', 'teacher'):
            mode = 'homework'
        text = str(data.get('message') or '').strip()
        if not text:
            return jsonify({'ok': False, 'error': '请输入内容或点击麦克风说话'}), 400

        system_map = {
            'homework': (
                '你是「知序小豆」，一位温柔耐心、反应敏捷的中小学 AI 作业辅导伙伴（豆包语音风格）。'
                '当孩子问作业题时，先用一句简短鼓励开场，再分 2~3 个清晰小步讲解思路，引导孩子算出答案。'
                '回答精炼口语化（控制在 180 字以内），适合直接语音朗读，不要使用复杂 Markdown 表格。'
            ),
            'chat': (
                '你是「知序小豆」，孩子的暖心 AI 聊天好朋友（豆包语音风格）。'
                '语气活泼自然、充满正能量，回答简短生动（控制在 120 字以内），适合直接语音对话。'
            ),
            'teacher': (
                '你是「知序小豆」AI 语音办公助手，服务教师与家长。回答高效精炼、条理清晰、适合语音播报。'
            ),
        }
        sys_prompt = system_map[mode]
        recent = ZhixuVoiceChatMessage.query.filter_by(
            owner_id=owner_id, mode=mode
        ).order_by(ZhixuVoiceChatMessage.id.desc()).limit(6).all()
        recent.reverse()
        hist_msgs = [{'role': m.role, 'content': m.content} for m in recent]
        hist_msgs.append({'role': 'user', 'content': text[:3000]})

        # 优先走轻量快模型；若未配主大模型但配了阿里百炼 Key，自动用 qwen-turbo 流式响应
        _lp, _lm = _ai_light_cfg()
        cfg = _ai_resolve_cfg(provider=_lp or None, model=_lm or None, source='zhixu_voice_assistant')
        if not cfg:
            _ds_key = (get_setting('dashscope_api_key', '') or '').strip()
            if _ds_key:
                cfg = {
                    'prov_key': 'dashscope',
                    'prov': {'fmt': 'openai', 'needs_proxy': False},
                    'base': 'https://dashscope.aliyuncs.com/compatible-mode/v1',
                    'model': 'qwen-turbo',
                    'key': _ds_key,
                }

        def _sse(obj):
            return 'data: ' + json.dumps(obj, ensure_ascii=False) + '\n\n'

        def _generate():
            full_reply = ''
            used_stream = False
            if cfg and (cfg.get('prov') or {}).get('fmt', 'openai') == 'openai' and cfg.get('key') and cfg.get('base'):
                try:
                    import requests as _req_s
                    base = str(cfg['base']).rstrip('/')
                    url = base if base.endswith('/chat/completions') else (base + '/chat/completions')
                    payload = {
                        'model': cfg['model'],
                        'messages': [{'role': 'system', 'content': sys_prompt}] + hist_msgs,
                        'max_tokens': 520,
                        'temperature': 0.7,
                        'stream': True,
                    }
                    # 阿里百炼 Qwen3 系列关闭深度思考以实现 0.4s 级首字响应
                    if 'qwen3' in str(cfg['model']).lower():
                        payload['enable_thinking'] = False
                    headers = {
                        'Authorization': 'Bearer ' + cfg['key'],
                        'Content-Type': 'application/json',
                        'Accept': 'text/event-stream',
                    }
                    proxies = None
                    if (cfg.get('prov') or {}).get('needs_proxy'):
                        _px = (get_setting('ai_proxy_url', '') or '').strip()
                        if _px:
                            proxies = {'http': _px, 'https': _px}
                    with _req_s.post(url, json=payload, headers=headers, stream=True, timeout=(8, 45), proxies=proxies) as resp:
                        if resp.status_code == 200:
                            used_stream = True
                            in_think = False
                            buf_out = []
                            for raw_line in resp.iter_lines(decode_unicode=False):
                                if not raw_line:
                                    continue
                                try:
                                    line = raw_line.decode('utf-8', 'ignore').strip()
                                except Exception:
                                    continue
                                if not line.startswith('data:'):
                                    continue
                                chunk_str = line[5:].strip()
                                if chunk_str == '[DONE]':
                                    break
                                try:
                                    obj = json.loads(chunk_str)
                                    delta = ((obj.get('choices') or [{}])[0].get('delta') or {}).get('content') or ''
                                except Exception:
                                    delta = ''
                                if not delta:
                                    continue
                                if '<think' in delta:
                                    in_think = True
                                    delta = delta.split('<think')[0]
                                if in_think:
                                    if '</think>' in delta or '</thinking>' in delta:
                                        in_think = False
                                        delta = re.sub(r'^.*?</think(?:ing)?>', '', delta, flags=re.S | re.I)
                                    else:
                                        continue
                                if delta:
                                    buf_out.append(delta)
                                    yield _sse({'delta': delta})
                            full_reply = ''.join(buf_out).strip()
                except Exception as ex:
                    app.logger.warning('zhixu_ai_assistant_chat_stream direct stream fallback: %s', ex)

            if not used_stream or not full_reply:
                ok, reply = _ai_call(
                    hist_msgs,
                    system=sys_prompt,
                    max_tokens=520,
                    source='zhixu_voice_assistant',
                    user_input=text[:200],
                )
                if not ok:
                    err_s = str(reply or '')
                    if any(k in err_s for k in ('未配置', '没有配置', 'API Key', 'api_key', '未设置')):
                        full_reply = (
                            f'我听到啦！你说的是：「{text[:80]}」。\n\n'
                            '现在系统还没有配置在线大模型 API Key，管理员在「系统设置 → AI 设置」填好 API Key 后，'
                            '我就能像豆包一样毫秒级实时陪你语音聊天、讲作业题啦！'
                        )
                    else:
                        yield _sse({'error': err_s or '对话暂时不可用'})
                        return
                else:
                    full_reply = str(reply or '').strip()
                if full_reply:
                    yield _sse({'delta': full_reply})

            now = get_local_now()
            try:
                db.session.add(ZhixuVoiceChatMessage(owner_id=owner_id, mode=mode, role='user', content=text[:3000], created_at=now))
                db.session.add(ZhixuVoiceChatMessage(owner_id=owner_id, mode=mode, role='assistant', content=full_reply, created_at=now))
                db.session.commit()
            except Exception:
                db.session.rollback()
            yield _sse({'done': True, 'time': now.strftime('%H:%M')})

        resp = _FlaskResponse(stream_with_context(_generate()), mimetype='text/event-stream; charset=utf-8')
        resp.headers['Cache-Control'] = 'no-cache, no-transform'
        resp.headers['X-Accel-Buffering'] = 'no'
        return resp


    @app.route('/api/zhixu/ai-assistant/clear', methods=['POST'])
    def zhixu_ai_assistant_clear():
        owner_id, dev, rc, err = _resolve_assistant_actor()
        if err:
            return jsonify({'ok': False, 'error': err[0]}), err[1]
        data = request.get_json(silent=True) or {}
        mode = str(data.get('mode') or 'homework').strip()
        ZhixuVoiceChatMessage.query.filter_by(owner_id=owner_id, mode=mode).delete()
        db.session.commit()
        return jsonify({'ok': True})


    _TTS_CACHE_DIR = os.path.join(_HERE, 'static', 'avatars', 'tts_cache')
    _TTS_VOICE_MAP = {
        'tangtang': ('zh-CN-XiaoyiNeural', '+6%', '+2Hz', 'female'),
        'suqing':   ('zh-CN-XiaoxiaoNeural', '+0%', '+0Hz', 'female'),
        'linxia':   ('zh-CN-XiaohanNeural', '-3%', '+0Hz', 'female'),
        'xiaodou':  ('zh-CN-XiaoshuangNeural', '+4%', '+2Hz', 'female'),
        'chloe':    ('zh-CN-XiaochenNeural', '+0%', '+0Hz', 'female'),
        'luyan':    ('zh-CN-YunxiNeural', '+2%', '+0Hz', 'male'),
        'chenxi':   ('zh-CN-YunjianNeural', '+4%', '+0Hz', 'male'),
        'mobai':    ('zh-CN-YunyangNeural', '-4%', '-2Hz', 'male'),
        'rabbit':   ('zh-CN-XiaoyiNeural', '+6%', '+4Hz', 'female'),
        'cat':      ('zh-CN-XiaoxiaoNeural', '-2%', '+2Hz', 'female'),
        'panda':    ('zh-CN-YunyangNeural', '-2%', '-2Hz', 'male'),
        'corgi':    ('zh-CN-YunxiNeural', '+6%', '+2Hz', 'male'),
        'pixiu':    ('zh-CN-YunjianNeural', '-4%', '-2Hz', 'male'),
        'duck':     ('zh-CN-XiaoshuangNeural', '+8%', '+4Hz', 'female'),
    }


    @app.route('/api/zhixu/ai-assistant/tts', methods=['POST'])
    def zhixu_ai_assistant_tts():
        owner_id, dev, rc, err = _resolve_assistant_actor()
        if err:
            return jsonify({'ok': False, 'error': err[0]}), err[1]
        data = request.get_json(silent=True) or {}
        raw_text = str(data.get('text') or '').strip()
        clean_text = re.sub(r'[*#`>_~\[\]]+', '', raw_text).strip()[:420]
        if not clean_text:
            return jsonify({'ok': False, 'error': '空文本'}), 400
        avatar_key = str(data.get('avatar_key') or data.get('avatar_id') or 'suqing').strip().lower()
        if avatar_key.startswith('human_'):
            avatar_key = avatar_key[6:]
        voice_name, rate_str, pitch_str, gender = _TTS_VOICE_MAP.get(
            avatar_key, ('zh-CN-XiaoxiaoNeural', '+0%', '+0Hz', 'female')
        )
        voice_override = str(data.get('voice_override') or '').strip()
        _ALLOWED_TTS_VOICES = {
            'zh-CN-XiaoyiNeural': ('+4%', '+1Hz', 'female'),
            'zh-CN-XiaoxiaoNeural': ('+0%', '+0Hz', 'female'),
            'zh-CN-XiaohanNeural': ('-2%', '+0Hz', 'female'),
            'zh-CN-XiaoshuangNeural': ('+4%', '+2Hz', 'female'),
            'zh-CN-YunxiNeural': ('+2%', '+0Hz', 'male'),
            'zh-CN-YunjianNeural': ('+3%', '+0Hz', 'male'),
            'zh-CN-YunyangNeural': ('-2%', '-1Hz', 'male'),
            'en-US-JennyNeural': ('+0%', '+0Hz', 'female'),
            'en-US-GuyNeural': ('+0%', '+0Hz', 'male'),
        }
        if voice_override in _ALLOWED_TTS_VOICES:
            voice_name = voice_override
            rate_str, pitch_str, gender = _ALLOWED_TTS_VOICES[voice_override]
        en_chars = len(re.findall(r'[A-Za-z]', clean_text))
        if en_chars / max(1, len(clean_text)) > 0.45:
            voice_name = 'en-US-GuyNeural' if gender == 'male' else 'en-US-JennyNeural'
            rate_str, pitch_str = '+0%', '+0Hz'

        os.makedirs(_TTS_CACHE_DIR, exist_ok=True)
        cache_key = hashlib.sha1(f'{voice_name}|{rate_str}|{pitch_str}|{clean_text}'.encode('utf-8')).hexdigest()[:20]
        fname = f'{cache_key}.mp3'
        fpath = os.path.join(_TTS_CACHE_DIR, fname)
        if os.path.isfile(fpath) and os.path.getsize(fpath) > 256:
            return jsonify({'ok': True, 'audio_url': f'/static/avatars/tts_cache/{fname}', 'voice': voice_name, 'gender': gender, 'cached': True})

        try:
            import asyncio
            import edge_tts

            async def _synth():
                comm = edge_tts.Communicate(clean_text, voice=voice_name, rate=rate_str, pitch=pitch_str)
                await asyncio.wait_for(comm.save(fpath), timeout=5.5)

            loop = asyncio.new_event_loop()
            try:
                loop.run_until_complete(_synth())
            finally:
                loop.close()
            if os.path.isfile(fpath) and os.path.getsize(fpath) > 256:
                if (int(cache_key[:2], 16) % 24) == 0:
                    try:
                        files = sorted(
                            (os.path.join(_TTS_CACHE_DIR, f) for f in os.listdir(_TTS_CACHE_DIR) if f.endswith('.mp3')),
                            key=os.path.getmtime,
                            reverse=True,
                        )
                        for old_f in files[240:]:
                            try:
                                os.remove(old_f)
                            except OSError:
                                pass
                    except Exception:
                        pass
                return jsonify({'ok': True, 'audio_url': f'/static/avatars/tts_cache/{fname}', 'voice': voice_name, 'gender': gender, 'cached': False})
        except Exception as ex:
            try:
                if os.path.exists(fpath):
                    os.remove(fpath)
            except OSError:
                pass
            app.logger.warning('edge_tts synth failed (%s): %s', voice_name, ex)
        return jsonify({'ok': False, 'fallback': True, 'voice': voice_name, 'gender': gender})


    # ═══════ 真人数字人视频驱动（阿里百炼 EMO 真实口型说话 + Wan2.1 真实跳舞/手势，永久本地缓存秒播）═══════
    _AVATAR_VIDEO_DIR = os.path.join(_HERE, 'static', 'avatars', 'videos')
    _AVATAR_VIDEO_JOBS = {}
    _AVATAR_VIDEO_LOCK = threading.Lock()
    _AVATAR_GEN_SEM = threading.Semaphore(2)
    _VALID_HUMAN_AVATARS = {'suqing', 'luyan', 'tangtang', 'chenxi', 'chloe', 'mobai', 'xiaodou', 'linxia'}
    _HUMAN_AVATAR_META = [
        ('suqing', '苏晴姐姐', '清纯校花学姐'),
        ('luyan', '陆言学长', '高颜值校草男神'),
        ('tangtang', '糖糖同学', '元气甜美美少女'),
        ('chenxi', '晨曦少年', '阳光运动系学长'),
        ('chloe', 'Chloe外教', '甜美金发英语老师'),
        ('mobai', '墨白公子', '新中式国风少年'),
        ('xiaodou', '元气小豆', '软萌校园女学伴'),
        ('linxia', '林夏老师', '温柔全科女教师'),
    ]


    def _scan_avatar_videos():
        """Returns {avatar_key: {'idle': url_or_empty, 'talk': url_or_empty, 'dance': url_or_empty}} for zero-API playback."""
        res = {}
        for key, _name, _role in _HUMAN_AVATAR_META:
            row = {}
            for slot in ('idle', 'talk', 'dance'):
                fp = os.path.join(_AVATAR_VIDEO_DIR, f'{key}_{slot}.mp4')
                if os.path.isfile(fp) and os.path.getsize(fp) > 2048:
                    row[slot] = f'/static/avatars/videos/{key}_{slot}.mp4'
                else:
                    row[slot] = ''
            res[key] = row
        return res


    def _trigger_avatar_auto_gen(keys=None):
        os.makedirs(_AVATAR_VIDEO_DIR, exist_ok=True)
        target_keys = keys if keys else [k for k, _, _ in _HUMAN_AVATAR_META[:4]]
        started = 0
        for a_key in target_keys:
            if a_key not in _VALID_HUMAN_AVATARS:
                continue
            for a_slot in ('idle', 'talk', 'dance'):
                dst_p = os.path.join(_AVATAR_VIDEO_DIR, f'{a_key}_{a_slot}.mp4')
                if os.path.isfile(dst_p) and os.path.getsize(dst_p) > 2048:
                    continue
                jid = f'{a_key}_{a_slot}'
                with _AVATAR_VIDEO_LOCK:
                    if (_AVATAR_VIDEO_JOBS.get(jid) or {}).get('status') == 'running':
                        continue
                    _AVATAR_VIDEO_JOBS[jid] = {'status': 'running'}
                threading.Thread(
                    target=_run_avatar_video_job,
                    args=(jid, a_key, a_slot, '', 'Cherry', dst_p, f'/static/avatars/videos/{a_key}_{a_slot}.mp4'),
                    daemon=True,
                ).start()
                started += 1
        return started


    @app.route('/admin/avatar-videos', methods=['GET', 'POST'])
    @login_required
    def admin_avatar_videos():
        if getattr(current_user, 'role', '') != 'admin':
            abort(403)
        os.makedirs(_AVATAR_VIDEO_DIR, exist_ok=True)
        if request.method == 'POST':
            act = (request.form.get('action') or 'generate_all').strip()
            if act == 'save_ds_and_generate':
                ds_key = (request.form.get('dashscope_api_key') or '').strip()
                if ds_key and ds_key != '********':
                    set_setting('lq_ai_provider', 'qwen')
                    set_setting('lq_ai_key', ds_key[:200])
                    set_setting('avatar_dashscope_key', ds_key[:200])
                    set_setting('dashscope_api_key', ds_key[:200])
                    if not (get_setting('ai_api_key', '') or '').strip():
                        set_setting('ai_provider', 'qwen')
                        set_setting('ai_api_key', ds_key[:200])
                        set_setting('ai_base_url', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
                        set_setting('ai_model', 'qwen-plus')
                if not (_lq_asr_cfg(False) or {}).get('key'):
                    flash('请先填入有效的阿里百炼（DashScope）API Key（sk- 开头），系统将立即全自动生成所有真人视频', 'warning')
                    return redirect(url_for('admin_avatar_videos'))
                started = _trigger_avatar_auto_gen([k for k, _, _ in _HUMAN_AVATAR_META])
                flash(f'🚀 已保存引擎 Key 并自动启动后台生成 {started} 段真实 24fps 真人视频（背景固定、全身动作、有近有远运镜），生成后永久本地秒播，无需任何手动上传！', 'success')
                return redirect(url_for('admin_avatar_videos'))
            if act == 'save_rtc':
                set_setting('rtc_avatar_enabled', '1' if request.form.get('rtc_avatar_enabled') == '1' else '0')
                set_setting('rtc_avatar_provider', (request.form.get('rtc_avatar_provider') or 'volcengine').strip()[:40])
                set_setting('rtc_avatar_id', (request.form.get('rtc_avatar_id') or '').strip()[:120])
                set_setting('rtc_avatar_endpoint', (request.form.get('rtc_avatar_endpoint') or '').strip()[:300])
                api_k = (request.form.get('rtc_avatar_api_key') or '').strip()
                if api_k and api_k != '********':
                    set_setting('rtc_avatar_api_key', api_k[:300])
                flash('✅ 已保存商业实时数字人 WebRTC 配置', 'success')
                return redirect(url_for('admin_avatar_videos'))
            if act == 'generate_all':
                if not (_lq_asr_cfg(False) or {}).get('key'):
                    flash('请先在下方「自动视频生成引擎」填入一次阿里百炼 Key，系统将立即全自动批量生成全部真人视频', 'warning')
                    return redirect(url_for('admin_avatar_videos'))
                started = _trigger_avatar_auto_gen([k for k, _, _ in _HUMAN_AVATAR_META])
                flash(f'🚀 系统已自动启动后台生成 {started} 段真实 24fps 真人视频（生成后永久保存在本地秒播，页面会自动刷新进度）！', 'success')
                return redirect(url_for('admin_avatar_videos'))
            key = (request.form.get('avatar_key') or '').strip().lower()
            slot = (request.form.get('slot') or '').strip().lower()
            if key not in _VALID_HUMAN_AVATARS or slot not in ('idle', 'talk', 'dance'):
                flash('无效的形象或动作类型', 'danger')
                return redirect(url_for('admin_avatar_videos'))
            dst = os.path.join(_AVATAR_VIDEO_DIR, f'{key}_{slot}.mp4')
            if act == 'delete':
                if os.path.isfile(dst):
                    os.remove(dst)
                flash('已清除该段缓存视频，可随时重新自动生成', 'info')
                return redirect(url_for('admin_avatar_videos'))
            if act == 'generate_one':
                if not (_lq_asr_cfg(False) or {}).get('key'):
                    flash('请先在页面上方填入一次阿里百炼 Key，即可一键全自动生成真人视频', 'warning')
                    return redirect(url_for('admin_avatar_videos'))
                jid = f'{key}_{slot}'
                with _AVATAR_VIDEO_LOCK:
                    _AVATAR_VIDEO_JOBS[jid] = {'status': 'running'}
                threading.Thread(
                    target=_run_avatar_video_job,
                    args=(jid, key, slot, '', 'Cherry', dst, f'/static/avatars/videos/{key}_{slot}.mp4'),
                    daemon=True,
                ).start()
                flash(f'🎬 系统正在后台自动为 {key} 生成真实 24fps「{slot}」视频（约 30~60 秒自动就绪）！', 'success')
                return redirect(url_for('admin_avatar_videos'))
            return redirect(url_for('admin_avatar_videos'))

        vmap = _scan_avatar_videos()
        with _AVATAR_VIDEO_LOCK:
            jobs_snap = dict(_AVATAR_VIDEO_JOBS)
        has_running = any((v or {}).get('status') == 'running' for v in jobs_snap.values())
        rtc_cfg = {
            'enabled': (get_setting('rtc_avatar_enabled', '0') or '0') == '1',
            'provider': (get_setting('rtc_avatar_provider', 'volcengine') or 'volcengine').strip(),
            'avatar_id': (get_setting('rtc_avatar_id', '') or '').strip(),
            'endpoint': (get_setting('rtc_avatar_endpoint', '') or '').strip(),
            'has_key': bool((get_setting('rtc_avatar_api_key', '') or '').strip()),
        }
        return render_template(
            'zhixu/admin_avatar_videos.html',
            avatars=_HUMAN_AVATAR_META,
            vmap=vmap,
            jobs_snap=jobs_snap,
            has_running=has_running,
            rtc_cfg=rtc_cfg,
            has_ds_key=bool((_lq_asr_cfg(False) or {}).get('key')),
        )


    @app.route('/api/zhixu/ai-assistant/rtc-session', methods=['POST'])
    def zhixu_ai_assistant_rtc_session():
        """Optional Tier-3 Commercial Real-Time WebRTC Digital Human session broker (prioritizes free Tier-1/2 when off)."""
        owner_id, dev, rc, err = _resolve_assistant_actor()
        if err:
            return jsonify({'ok': False, 'error': err[0]}), err[1]
        if (get_setting('rtc_avatar_enabled', '0') or '0') != '1':
            return jsonify({'ok': False, 'fallback': 'free', 'error': '商业实时流未开启，已自动使用免费实时真动引擎'})
        provider = (get_setting('rtc_avatar_provider', 'volcengine') or 'volcengine').strip()
        endpoint = (get_setting('rtc_avatar_endpoint', '') or '').strip()
        avatar_id = (get_setting('rtc_avatar_id', '') or '').strip()
        api_key = (get_setting('rtc_avatar_api_key', '') or '').strip()
        if provider == 'custom_iframe' and endpoint.startswith(('https://', 'http://')):
            return jsonify({'ok': True, 'mode': 'iframe', 'url': endpoint, 'provider': provider})
        if provider == 'heygen' and api_key:
            try:
                import urllib.request as _ur
                req_body = json.dumps({'quality': 'medium', 'avatar_name': avatar_id or 'default'}).encode('utf-8')
                req = _ur.Request(
                    endpoint or 'https://api.heygen.com/v1/streaming.new',
                    data=req_body,
                    headers={'Content-Type': 'application/json', 'x-api-key': api_key},
                    method='POST',
                )
                with _ur.urlopen(req, timeout=12) as resp:
                    payload = json.loads(resp.read().decode('utf-8', errors='replace'))
                d = payload.get('data') or {}
                if d.get('url') or d.get('session_id'):
                    return jsonify({'ok': True, 'mode': 'webrtc', 'provider': 'heygen', 'session': d})
            except Exception as _he:
                return jsonify({'ok': False, 'fallback': 'free', 'error': f'HeyGen 实时流连接失败，已自动回落免费档：{_he}'})
        if endpoint.startswith(('https://', 'http://')):
            return jsonify({'ok': True, 'mode': 'iframe', 'url': endpoint, 'provider': provider})
        return jsonify({'ok': False, 'fallback': 'free', 'error': '实时流地址或密钥未配置完整，已自动回落免费实时真动引擎'})


    @app.route('/api/admin/avatar-videos/test-ds', methods=['POST'])
    @login_required
    def api_admin_test_avatar_ds():
        """Live connectivity test for DashScope Wan2.1/EMO auto-generation API Key."""
        if getattr(current_user, 'role', '') != 'admin':
            return jsonify({'ok': False, 'error': '仅管理员可测试'}), 403
        data = request.get_json(silent=True) or {}
        raw_key = str(data.get('key') or '').strip()
        if not raw_key or raw_key == '********':
            raw_key = ((_lq_asr_cfg(False) or {}).get('key') or get_setting('avatar_dashscope_key', '') or '').strip()
        if not raw_key:
            return jsonify({'ok': False, 'error': '尚未填写阿里百炼 API Key（sk- 开头）'})
        try:
            import urllib.request as _ur, urllib.error as _ue
            req = _ur.Request(
                'https://dashscope.aliyuncs.com/compatible-mode/v1/models',
                headers={'Authorization': f'Bearer {raw_key}', 'Accept': 'application/json'},
                method='GET',
            )
            with _ur.urlopen(req, timeout=10) as resp:
                code = getattr(resp, 'status', 200)
            return jsonify({'ok': True, 'msg': f'✅ 阿里百炼 Key 验证通过（HTTP {code}），Wan2.1 全身跳舞与 EMO 口型引擎可正常自动生成！'})
        except _ue.HTTPError as he:
            if he.code in (401, 403):
                return jsonify({'ok': False, 'error': f'❌ Key 鉴权失败（HTTP {he.code}），请检查阿里百炼 API Key 是否正确或已过期'})
            return jsonify({'ok': False, 'error': f'⚠ 接口返回 HTTP {he.code}，请稍后重试'})
        except Exception as exc:
            return jsonify({'ok': False, 'error': f'❌ 连接百炼服务器失败：{str(exc)[:120]}'})


    @app.route('/api/admin/avatar-videos/test-rtc', methods=['POST'])
    @login_required
    def api_admin_test_avatar_rtc():
        """Live connectivity test for Commercial Real-Time WebRTC Digital Human endpoint."""
        if getattr(current_user, 'role', '') != 'admin':
            return jsonify({'ok': False, 'error': '仅管理员可测试'}), 403
        data = request.get_json(silent=True) or {}
        provider = str(data.get('provider') or 'volcengine').strip()
        endpoint = str(data.get('endpoint') or '').strip()
        api_key = str(data.get('api_key') or '').strip()
        if not api_key or api_key == '********':
            api_key = (get_setting('rtc_avatar_api_key', '') or '').strip()
        if provider == 'dashscope' and not api_key:
            api_key = (
                (get_setting('avatar_dashscope_key', '') or '').strip()
                or (get_setting('lq_ai_key', '') or '').strip()
                or (get_setting('dashscope_api_key', '') or '').strip()
                or (get_setting('ai_api_key', '') or '').strip()
            )
        if not endpoint.startswith(('https://', 'http://')):
            return jsonify({'ok': False, 'error': '❌ 请先选择服务商自动填入有效的 https:// 实时流接入地址'})
        if provider != 'custom_iframe' and not api_key:
            return jsonify({'ok': False, 'error': '❌ 尚未填写 API Key / Token，请填入后再测试'})
        if provider == 'dashscope':
            try:
                import urllib.request as _ur, urllib.error as _ue
                req = _ur.Request(
                    'https://dashscope.aliyuncs.com/compatible-mode/v1/models',
                    headers={'Authorization': f'Bearer {api_key}', 'User-Agent': 'Zhixu-AI-RTC-Test/1.0'},
                    method='GET',
                )
                with _ur.urlopen(req, timeout=8) as resp:
                    return jsonify({'ok': True, 'msg': f'✅ 阿里百炼实时数字人通道鉴权通过（HTTP {getattr(resp, "status", 200)}），已自动复用百炼 API Key！'})
            except _ue.HTTPError as he:
                if he.code in (401, 403):
                    return jsonify({'ok': False, 'error': f'❌ 阿里百炼 API Key 鉴权被拒（HTTP {he.code}），请核对 sk- Key'})
                return jsonify({'ok': True, 'msg': f'✅ 阿里百炼服务端连通正常（HTTP {he.code}），可以正常启用！'})
            except Exception as exc:
                return jsonify({'ok': False, 'error': f'❌ 无法连接阿里百炼：{str(exc)[:120]}'})
        try:
            import urllib.request as _ur, urllib.error as _ue
            headers = {'User-Agent': 'Zhixu-AI-RTC-Test/1.0'}
            if provider == 'heygen':
                headers['x-api-key'] = api_key
            elif api_key:
                headers['Authorization'] = f'Bearer {api_key}'
            req = _ur.Request(endpoint, headers=headers, method='HEAD')
            try:
                with _ur.urlopen(req, timeout=8) as resp:
                    return jsonify({'ok': True, 'msg': f'✅ 实时流接入地址连通正常（HTTP {getattr(resp, "status", 200)}），可以正常启用！'})
            except _ue.HTTPError as he:
                if he.code in (400, 405, 422):
                    return jsonify({'ok': True, 'msg': f'✅ 服务器连通正常（端点响应 HTTP {he.code}，等待 POST 会话建立）'})
                if he.code in (401, 403):
                    return jsonify({'ok': False, 'error': f'❌ 地址可达，但 API Key / Token 鉴权被拒（HTTP {he.code}）'})
                return jsonify({'ok': False, 'error': f'⚠ 端点返回 HTTP {he.code}，请核对地址与服务商配置'})
        except Exception as exc:
            return jsonify({'ok': False, 'error': f'❌ 无法连接到 {endpoint}：{str(exc)[:120]}'})


    def _avatar_jpg_bytes(avatar_key):
        src = os.path.join(_HERE, 'static', 'avatars', f'{avatar_key}.webp')
        if not os.path.isfile(src):
            raise RuntimeError('未找到该形象原图')
        from PIL import Image as _PILImage
        import io as _io
        buf = _io.BytesIO()
        _PILImage.open(src).convert('RGB').save(buf, 'JPEG', quality=92)
        return buf.getvalue()


    def _download_mp4_to(url, dst_path):
        import urllib.request as _ur
        os.makedirs(os.path.dirname(dst_path), exist_ok=True)
        tmp = dst_path + '.tmp'
        with _ur.build_opener().open(_ur.Request(url), timeout=120) as r:
            data = r.read()
        if not data or len(data) < 2048:
            raise RuntimeError('下载的视频文件为空')
        with open(tmp, 'wb') as f:
            f.write(data)
        os.replace(tmp, dst_path)


    def _run_avatar_video_job(job_id, avatar_key, kind, text, voice, dst_path, rel_url):
        with _AVATAR_GEN_SEM:
          with app.app_context():
            try:
                jpg_bytes = _avatar_jpg_bytes(avatar_key)
                if kind == 'speak':
                    audio_url = _ds_tts(_lq_ds, text[:260], voice=voice or 'Cherry')
                    img_oss = _lq_ds_file(jpg_bytes, f'{avatar_key}.jpg', 'emo-detect-v1')
                    fb, eb = _ds_emo_detect(_lq_ds, img_oss)
                    img_oss2 = _lq_ds_file(jpg_bytes, f'{avatar_key}.jpg', 'emo-v1')
                    vurl, _ = _ds_emo_video(_lq_ds, lambda tid: _ds_wait(_lq_ds, tid, timeout_s=300, interval=4), img_oss2, audio_url, fb, eb)
                else:
                    # Real full-motion standing talking / full-body dancing via DashScope Wanx2.1 / Wan2.2 I2V
                    # Fixed background room; ONLY the human moves naturally with cinematic push-in / pull-out!
                    if kind == 'dance':
                        prompt = (
                            'Realistic 24fps live-action video of this young teacher standing in a fixed sunlit study room, '
                            'performing a joyful, energetic full-body celebration dance with natural rhythmic arm gestures, '
                            'body sway and bright smile. The room background stays completely solid and stationary while ONLY '
                            'the person dances naturally. Smooth cinematic camera gently pulls out to show full body dancing '
                            'and slowly pushes back in, ultra-realistic human motion, sharp natural lighting, no ghosting.'
                        )
                    elif kind == 'talk':
                        prompt = (
                            'Realistic 24fps live-action video of this young teacher standing naturally in a fixed sunlit study room, '
                            'speaking warmly to the camera with natural lip movement, eye blinking, expressive hand gestures '
                            'and gentle head nods as if tutoring a student. The background room stays completely still while '
                            'only the person speaks and gestures naturally, ultra-realistic photography.'
                        )
                    else:
                        prompt = (
                            'Realistic 24fps live-action video of this young teacher standing calmly in a fixed sunlit study room, '
                            'looking warmly at camera with natural eye blinking, gentle breathing and friendly smile. '
                            'The room background remains 100 percent stationary, only subtle realistic human micro-movements.'
                        )
                    t = None
                    last_err = None
                    for i2v_model in ('wanx2.1-i2v-turbo', 'wan2.2-i2v-flash', 'wanx2.1-i2v-plus', 'wan2.2-i2v-plus'):
                        try:
                            img_oss = _lq_ds_file(jpg_bytes, f'{avatar_key}.jpg', i2v_model)
                            t = _lq_ds('POST', '/api/v1/services/aigc/video-generation/video-synthesis', {
                                'model': i2v_model,
                                'input': {'img_url': img_oss, 'prompt': prompt},
                                'parameters': {'resolution': '720P', 'duration': 5, 'prompt_extend': True},
                            }, is_async=True)
                            break
                        except Exception as me:
                            last_err = me
                            if 'Model not exist' in str(me) or 'InvalidParameter' in str(me):
                                continue
                            raise
                    if not t:
                        raise last_err or RuntimeError('未找到可用的通义万相图生视频模型')
                    o = _ds_wait(_lq_ds, t['output']['task_id'], timeout_s=360, interval=5)
                    vurl = o.get('video_url') or (o.get('results') or {}).get('video_url')
                if not vurl:
                    raise RuntimeError('百炼未返回视频地址')
                _download_mp4_to(vurl, dst_path)
                with _AVATAR_VIDEO_LOCK:
                    _AVATAR_VIDEO_JOBS[job_id] = {'status': 'done', 'video_url': rel_url}
            except Exception as exc:
                with _AVATAR_VIDEO_LOCK:
                    _AVATAR_VIDEO_JOBS[job_id] = {'status': 'error', 'error': str(exc)[:220]}


    @app.route('/api/zhixu/ai-assistant/avatar-video', methods=['POST'])
    def zhixu_ai_assistant_avatar_video():
        owner_id, dev, rc, err = _resolve_assistant_actor()
        if err:
            return jsonify({'ok': False, 'error': err[0]}), err[1]
        data = request.get_json(silent=True) or {}
        avatar_key = str(data.get('avatar_key') or 'suqing').strip().lower()
        if avatar_key not in _VALID_HUMAN_AVATARS:
            return jsonify({'ok': False, 'error': '仅真人形象支持数字人视频驱动'}), 400
        kind = str(data.get('kind') or 'speak').strip().lower()
        if kind not in ('speak', 'dance', 'idle'):
            kind = 'speak'
        text = str(data.get('text') or '').strip()[:260]
        voice = str(data.get('voice') or 'Cherry').strip()[:40]

        os.makedirs(_AVATAR_VIDEO_DIR, exist_ok=True)
        if kind in ('dance', 'idle'):
            fname = f'{avatar_key}_{kind}.mp4'
        else:
            if not text:
                return jsonify({'ok': False, 'error': '缺少朗读文本'}), 400
            h = hashlib.md5(f'{avatar_key}|{voice}|{text}'.encode('utf-8')).hexdigest()[:12]
            fname = f'{avatar_key}_speak_{h}.mp4'

        dst_path = os.path.join(_AVATAR_VIDEO_DIR, fname)
        rel_url = f'/static/avatars/videos/{fname}'
        if os.path.isfile(dst_path) and os.path.getsize(dst_path) > 2048:
            return jsonify({'ok': True, 'ready': True, 'video_url': rel_url})

        if not (_lq_asr_cfg(False) or {}).get('key'):
            return jsonify({'ok': False, 'need_key': True, 'error': '尚未配置阿里百炼（通义）API Key：请在「家庭答题 → 全局设置」或「AI 设置」填入通义 Key 后即可自动生成真人说话与跳舞视频'}), 400

        job_id = fname[:-4]
        with _AVATAR_VIDEO_LOCK:
            cur = _AVATAR_VIDEO_JOBS.get(job_id)
            if cur and cur.get('status') == 'running':
                return jsonify({'ok': True, 'ready': False, 'job_id': job_id})
            _AVATAR_VIDEO_JOBS[job_id] = {'status': 'running'}
        th = threading.Thread(
            target=_run_avatar_video_job,
            args=(job_id, avatar_key, kind, text, voice, dst_path, rel_url),
            daemon=True,
        )
        th.start()
        return jsonify({'ok': True, 'ready': False, 'job_id': job_id})


    @app.route('/api/zhixu/ai-assistant/avatar-video/status', methods=['GET'])
    def zhixu_ai_assistant_avatar_video_status():
        job_id = re.sub(r'[^a-zA-Z0-9_-]+', '', request.args.get('job_id') or '')[:80]
        if not job_id:
            return jsonify({'ok': False, 'error': '无效任务'}), 400
        dst = os.path.join(_AVATAR_VIDEO_DIR, f'{job_id}.mp4')
        if os.path.isfile(dst) and os.path.getsize(dst) > 2048:
            return jsonify({'ok': True, 'ready': True, 'video_url': f'/static/avatars/videos/{job_id}.mp4'})
        with _AVATAR_VIDEO_LOCK:
            st = dict(_AVATAR_VIDEO_JOBS.get(job_id) or {'status': 'running'})
        if st.get('status') == 'done':
            return jsonify({'ok': True, 'ready': True, 'video_url': st.get('video_url')})
        if st.get('status') == 'error':
            return jsonify({'ok': False, 'ready': False, 'error': st.get('error') or '生成失败'})
        return jsonify({'ok': True, 'ready': False, 'status': 'running'})


    # ═══════ 智能截屏与电子书工坊：多格式转换（PDF/JPG/PNG/Word）+ 智能学习中心直存 + 插件下载 ═══════
    def _screen_plugin_dir(fname):
        for sub in ('plugins', 'downloads'):
            d = os.path.join(_HERE, 'static', sub)
            if os.path.isfile(os.path.join(d, fname)):
                return d
        return os.path.join(_HERE, 'static', 'plugins')


    @app.route('/zhixu/downloads/plugin/screen-watcher')
    @login_required
    def download_screen_watcher_plugin():
        fname = 'ZhixuAI-ScreenWatcher-Plugin-v4.2.zip'
        d = _screen_plugin_dir(fname)
        if not os.path.isfile(os.path.join(d, fname)):
            abort(404)
        return send_from_directory(d, fname, as_attachment=True)


    @app.route('/zhixu/downloads/plugin/screen-watcher-chrome')
    @login_required
    def download_screen_watcher_chrome():
        fname = 'ZhixuAI-ScreenWatcher-Chrome-v1.0.zip'
        d = _screen_plugin_dir(fname)
        if not os.path.isfile(os.path.join(d, fname)):
            abort(404)
        return send_from_directory(d, fname, as_attachment=True)


    def _trim_vertical_overlap(top_img, bot_img, max_ratio=0.35):
        """Lightweight Pillow overlap detector inspired by screen-watcher: trims duplicated vertical overlap."""
        from PIL import ImageChops as _IC
        w = min(top_img.width, bot_img.width)
        if w < 40 or top_img.height < 60 or bot_img.height < 60:
            return 0
        s_w = 120
        t_small = top_img.resize((s_w, max(20, int(top_img.height * s_w / top_img.width)))).convert('L')
        b_small = bot_img.resize((s_w, max(20, int(bot_img.height * s_w / bot_img.width)))).convert('L')
        max_ov = min(int(min(t_small.height, b_small.height) * max_ratio), 160)
        band_h = 18
        if max_ov <= band_h + 4:
            return 0
        t_tail = t_small.crop((0, t_small.height - band_h, s_w, t_small.height))
        best_y, best_diff = 0, 9999.0
        for y in range(4, max_ov - band_h, 3):
            b_slice = b_small.crop((0, y, s_w, y + band_h))
            diff = _IC.difference(t_tail, b_slice)
            hist = diff.histogram()
            mean_d = sum(i * c for i, c in enumerate(hist)) / max(1, s_w * band_h)
            if mean_d < best_diff:
                best_diff = mean_d
                best_y = y + band_h
        if best_diff < 8.5 and best_y > 8:
            return int(best_y * (bot_img.height / max(1, b_small.height)))
        return 0


    def _images_mean_diff(img_a, img_b):
        from PIL import ImageChops as _IC
        a = img_a.resize((96, 96)).convert('L')
        b = img_b.resize((96, 96)).convert('L')
        hist = _IC.difference(a, b).histogram()
        return sum(i * c for i, c in enumerate(hist)) / float(96 * 96)


    def _blur_score(im):
        """Fast edge-energy sharpness estimator (lower means blurrier mid-scroll frame)."""
        from PIL import ImageFilter as _IF
        s = im.resize((200, max(60, int(im.height * 200 / max(1, im.width))))).convert('L')
        edges = s.filter(_IF.FIND_EDGES)
        hist = edges.histogram()
        total = max(1, edges.width * edges.height)
        return round(sum(i * c for i, c in enumerate(hist)) / float(total), 2)


    def _auto_crop_borders(im, pad=8):
        """Auto-trim uniform outer black/gray/white borders (like CamScanner auto-crop)."""
        w, h = im.width, im.height
        if w < 120 or h < 120:
            return im
        sw = 200
        sh = max(60, int(h * sw / w))
        g = im.resize((sw, sh)).convert('L')
        px = g.load()

        def _row_uniform(y):
            vals = [px[x, y] for x in range(0, sw, 2)]
            return (max(vals) - min(vals)) < 14

        def _col_uniform(x):
            vals = [px[x, y] for y in range(0, sh, 2)]
            return (max(vals) - min(vals)) < 14

        top = 0
        while top < int(sh * 0.22) and _row_uniform(top):
            top += 1
        bot = sh - 1
        while bot > int(sh * 0.78) and _row_uniform(bot):
            bot -= 1
        left = 0
        while left < int(sw * 0.18) and _col_uniform(left):
            left += 1
        right = sw - 1
        while right > int(sw * 0.82) and _col_uniform(right):
            right -= 1

        if bot - top < int(sh * 0.5) or right - left < int(sw * 0.5):
            return im
        x0 = max(0, int(left * w / sw) - pad)
        y0 = max(0, int(top * h / sh) - pad)
        x1 = min(w, int((right + 1) * w / sw) + pad)
        y1 = min(h, int((bot + 1) * h / sh) + pad)
        if (x1 - x0) < int(w * 0.55) or (y1 - y0) < int(h * 0.55):
            return im
        return im.crop((x0, y0, x1, y1))


    def _detect_sticky_margins(imgs):
        """PixPin/Picsew-style static header/footer & right scrollbar detector across consecutive scroll frames."""
        if len(imgs) < 2:
            return 0, 0, 0
        from PIL import ImageChops as _IC
        ref_w = imgs[0].width
        ref_h = imgs[0].height
        sw = 200
        sh = max(80, int(ref_h * sw / max(1, ref_w)))
        sample = [im.resize((sw, sh)).convert('L') for im in imgs[:6]]

        pair_diffs = []
        for i in range(len(sample) - 1):
            d = _IC.difference(sample[i], sample[i + 1])
            mid = d.crop((0, int(sh * 0.25), sw, int(sh * 0.75)))
            mh = mid.histogram()
            mid_mean = sum(k * c for k, c in enumerate(mh)) / max(1, mid.width * mid.height)
            if mid_mean > 4.0:
                pair_diffs.append(d)
        if not pair_diffs:
            return 0, 0, 0

        def _row_diff(y):
            tot = 0.0
            for d in pair_diffs:
                row = d.crop((0, y, sw, y + 1)).histogram()
                tot += sum(k * c for k, c in enumerate(row)) / float(sw)
            return tot / len(pair_diffs)

        def _col_diff(x):
            tot = 0.0
            for d in pair_diffs:
                col = d.crop((x, int(sh * 0.2), x + 1, int(sh * 0.8))).histogram()
                tot += sum(k * c for k, c in enumerate(col)) / max(1, int(sh * 0.6))
            return tot / len(pair_diffs)

        top_s = 0
        while top_s < int(sh * 0.22) and _row_diff(top_s) < 2.8:
            top_s += 1
        bot_s = 0
        while bot_s < int(sh * 0.18) and _row_diff(sh - 1 - bot_s) < 2.8:
            bot_s += 1
        right_s = 0
        while right_s < 14 and _col_diff(sw - 1 - right_s) < 2.2:
            right_s += 1

        top_px = int(top_s * ref_h / sh) if top_s >= 6 else 0
        bot_px = int(bot_s * ref_h / sh) if bot_s >= 6 else 0
        right_px = int(right_s * ref_w / sw) if right_s >= 3 else 0
        return top_px, bot_px, right_px


    def _enhance_page_image(im, style='original'):
        """CamScanner-grade image enhancement: original / print_bw (whitened sharp text) / eyecare (warm parchment)."""
        if style not in ('print_bw', 'eyecare'):
            return im
        from PIL import ImageOps as _IOps, ImageEnhance as _IEnh, ImageFilter as _IF, Image as _PILImage
        out = _IOps.autocontrast(im, cutoff=1)
        out = out.filter(_IF.UnsharpMask(radius=1.4, percent=135, threshold=3))
        if style == 'print_bw':
            out = _IEnh.Contrast(out).enhance(1.38)
            out = _IEnh.Brightness(out).enhance(1.08)
            out = _IEnh.Color(out).enhance(0.25)
            return out
        # eyecare: crisp text on soft warm parchment background
        out = _IEnh.Contrast(out).enhance(1.16)
        tint = _PILImage.new('RGB', out.size, (251, 245, 232))
        return _PILImage.blend(out, tint, 0.14)


    def _smart_slice_pages(canvas, target_h):
        """Blank-line-aware vertical pagination: never slices through a line of text."""
        w, total_h = canvas.width, canvas.height
        if total_h <= int(target_h * 1.06):
            return [canvas]
        sw = min(240, w)
        g = canvas.resize((sw, total_h)).convert('L')
        px = g.load()

        def _row_ink_energy(y):
            # Low energy = pure whitespace / uniform blank gap between lines
            vals = [px[x, y] for x in range(0, sw, 2)]
            mean_v = sum(vals) / float(len(vals))
            var_v = sum(abs(v - mean_v) for v in vals) / float(len(vals))
            darkness = max(0.0, 245.0 - mean_v) * 0.35
            return var_v + darkness

        pages = []
        y = 0
        min_step = max(120, int(target_h * 0.55))
        while y < total_h:
            if total_h - y <= int(target_h * 1.06):
                pages.append(canvas.crop((0, y, w, total_h)))
                break
            ideal = y + target_h
            lo = max(y + min_step, int(ideal - target_h * 0.18))
            hi = min(total_h - 40, int(ideal + target_h * 0.05))
            best_y = ideal
            best_score = 1e9
            for cand in range(lo, hi, 2):
                sc = _row_ink_energy(cand)
                if sc < best_score:
                    best_score = sc
                    best_y = cand
            pages.append(canvas.crop((0, y, w, best_y)))
            y = best_y
        return pages


    def _load_cjk_font(size=22):
        from PIL import ImageFont as _IFont
        candidates = [
            '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc',
            '/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc',
            '/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc',
            '/usr/share/fonts/truetype/wqy/wqy-microhei.ttc',
            'C:/Windows/Fonts/msyh.ttc',
            'C:/Windows/Fonts/simhei.ttf',
        ]
        for p in candidates:
            if os.path.isfile(p):
                try:
                    return _IFont.truetype(p, size)
                except Exception:
                    continue
        return _IFont.load_default()


    def _draw_ebook_cover(pw, ph, title, subject, page_count, style='original'):
        from PIL import Image as _PILImage, ImageDraw as _PILDraw
        bg = (250, 245, 234) if style == 'eyecare' else (246, 250, 255)
        pg = _PILImage.new('RGB', (pw, ph), bg)
        dr = _PILDraw.Draw(pg)
        # Decorative frame & accent bar
        pad = int(pw * 0.07)
        dr.rounded_rectangle([pad, pad, pw - pad, ph - pad], radius=28, fill=(255, 255, 255), outline=(191, 219, 254), width=3)
        dr.rounded_rectangle([pad + 24, pad + 24, pw - pad - 24, pad + 110], radius=18, fill=(37, 99, 235))
        f_badge = _load_cjk_font(max(18, pw // 44))
        f_title = _load_cjk_font(max(30, pw // 22))
        f_sub = _load_cjk_font(max(20, pw // 40))
        dr.text((pad + 54, pad + 52), f'ZHIXU AI · 智能电子书 · {subject or "学习资料"}', fill=(255, 255, 255), font=f_badge)
        # Wrap title cleanly
        t = (title or '知序AI学习资料').strip()
        lines = [t[i:i + 14] for i in range(0, len(t), 14)][:4]
        ty = int(ph * 0.36)
        for ln in lines:
            dr.text((pad + 64, ty), ln, fill=(23, 37, 84), font=f_title)
            ty += int(pw * 0.068)
        dr.line([pad + 64, ty + 24, pw - pad - 64, ty + 24], fill=(147, 197, 253), width=3)
        dt_str = get_local_now().strftime('%Y-%m-%d')
        dr.text((pad + 64, ty + 52), f'正文共 {page_count} 页 · 自动防切字排版 · {dt_str}', fill=(100, 116, 139), font=f_sub)
        dr.text((pad + 64, ph - pad - 76), '由知序 AI「智能截屏与电子书工坊」生成 · 适合电脑端翻阅学习', fill=(148, 163, 184), font=f_badge)
        return pg


    def _ocr_image_via_ai(im, mode='text'):
        """Call configured system Vision AI model for real OCR text extraction or title/subject detection."""
        import io as _io, base64 as _b64
        w, h = im.width, im.height
        max_side = 1400
        if max(w, h) > max_side:
            scale = max_side / float(max(w, h))
            im = im.resize((max(1, int(w * scale)), max(1, int(h * scale))), im.Resampling.LANCZOS if hasattr(im, 'Resampling') else 1)
        buf = _io.BytesIO()
        im.save(buf, format='JPEG', quality=86)
        b64 = _b64.b64encode(buf.getvalue()).decode('ascii')
        if mode == 'meta':
            prompt = (
                '请查看这张学习资料/教材截图，提取最合适的电子书标题（不超过20字）和学科分类'
                '（从：语文、数学、英语、科学、绘本、复习资料、电子书 中选一个）。'
                '请严格只输出 JSON：{"title":"...","subject":"..."}'
            )
        else:
            prompt = (
                '请准确识别这张学习资料/教材截图中的所有文字内容，忠实还原标题、段落、古诗换行和题目编号，'
                '不要添加解释说明，直接输出干净可编辑的正文文本。'
            )
        msgs = [{
            'role': 'user',
            'content': [
                {'type': 'text', 'text': prompt},
                {'type': 'image_url', 'image_url': {'url': f'data:image/jpeg;base64,{b64}'}},
            ]
        }]
        v_model = None
        try:
            v_model = _lq_model('vision')
        except Exception:
            v_model = None
        ok, text = _ai_call(msgs, max_tokens=2000, source='screen_tools_ocr', user_input=mode, model=v_model or None)
        return ok, (text or '').strip()


    def _build_docx_from_images(imgs, title='知序AI学习资料', ocr_texts=None, word_mode='image'):
        """Pure-stdlib OOXML .docx builder supporting image-only, pure editable OCR text, or hybrid image+OCR text."""
        import io as _io, zipfile as _zf
        from xml.sax.saxutils import escape as _xml_esc

        max_w_emu = 5669280   # 6.2 inches (~15.7 cm)
        max_h_emu = 8229600   # 9.0 inches (~22.8 cm)

        rels = []
        body_parts = []
        if title:
            body_parts.append(
                '<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:after="200"/></w:pPr>'
                '<w:r><w:rPr><w:b/><w:sz w:val="34"/></w:rPr>'
                f'<w:t>{_xml_esc(title)}</w:t></w:r></w:p>'
            )

        def _append_text_paragraphs(txt):
            for ln in (txt or '').splitlines():
                s = ln.strip()
                if not s:
                    continue
                body_parts.append(
                    '<w:p><w:pPr><w:spacing w:after="100" w:line="320" w:lineRule="auto"/></w:pPr>'
                    '<w:r><w:rPr><w:sz w:val="22"/></w:rPr>'
                    f'<w:t xml:space="preserve">{_xml_esc(s)}</w:t></w:r></w:p>'
                )

        media_blobs = []
        ocr_list = ocr_texts or []
        for idx, im in enumerate(imgs, start=1):
            txt = ocr_list[idx - 1] if (idx - 1) < len(ocr_list) else ''
            include_img = (word_mode in ('image', 'hybrid')) or (word_mode == 'text' and not txt)
            if include_img:
                rid = f'rId{idx}'
                fname = f'image{idx}.jpg'
                ibuf = _io.BytesIO()
                im.save(ibuf, format='JPEG', quality=90, optimize=True)
                media_blobs.append((f'word/media/{fname}', ibuf.getvalue()))
                rels.append(
                    f'<Relationship Id="{rid}" '
                    'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" '
                    f'Target="media/{fname}"/>'
                )
                iw, ih = max(1, im.width), max(1, im.height)
                ratio = min(max_w_emu / float(iw), (max_h_emu * (0.65 if word_mode == 'hybrid' else 1.0)) / float(ih))
                cx = max(1, int(iw * ratio))
                cy = max(1, int(ih * ratio))
                body_parts.append(
                    '<w:p><w:pPr><w:jc w:val="center"/><w:spacing w:after="120"/></w:pPr><w:r><w:drawing>'
                    '<wp:inline distT="0" distB="0" distL="0" distR="0">'
                    f'<wp:extent cx="{cx}" cy="{cy}"/>'
                    f'<wp:docPr id="{idx}" name="Picture {idx}"/>'
                    '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
                    '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                    '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                    '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture">'
                    f'<pic:nvPicPr><pic:cNvPr id="{idx}" name="{fname}"/><pic:cNvPicPr/></pic:nvPicPr>'
                    f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
                    f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
                    '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
                    '</pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>'
                )
            if txt and word_mode in ('text', 'hybrid'):
                body_parts.append(
                    '<w:p><w:pPr><w:spacing w:before="80" w:after="80"/></w:pPr>'
                    f'<w:r><w:rPr><w:b/><w:color w:val="2563EB"/><w:sz w:val="22"/></w:rPr>'
                    f'<w:t>【第 {idx} 页 · AI 识别可编辑文字】</w:t></w:r></w:p>'
                )
                _append_text_paragraphs(txt)
            if idx < len(imgs):
                body_parts.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')

        content_types = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Default Extension="jpg" ContentType="image/jpeg"/>'
            '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            '</Types>'
        )
        root_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '</Relationships>'
        )
        doc_rels = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + ''.join(rels) + '</Relationships>'
        )
        doc_xml = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships" '
            'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing">'
            '<w:body>' + ''.join(body_parts) +
            '<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1080" w:right="1080" w:bottom="1080" w:left="1080"/></w:sectPr>'
            '</w:body></w:document>'
        )

        out = _io.BytesIO()
        with _zf.ZipFile(out, 'w', _zf.ZIP_DEFLATED) as zf:
            zf.writestr('[Content_Types].xml', content_types)
            zf.writestr('_rels/.rels', root_rels)
            zf.writestr('word/_rels/document.xml.rels', doc_rels)
            zf.writestr('word/document.xml', doc_xml)
            for p, data in media_blobs:
                zf.writestr(p, data)
        return out.getvalue()


    @app.route('/api/zhixu/screen-tools/ai-recognize', methods=['POST'])
    @login_required
    def api_zhixu_screen_tools_ai_recognize():
        """AI Vision auto-title & subject recognition from the first uploaded screenshot."""
        from PIL import Image as _PILImage
        f = request.files.get('image')
        if not f or not f.filename:
            return jsonify({'ok': False, 'error': '请先选择截图'}), 400
        try:
            im = _PILImage.open(f.stream).convert('RGB')
        except Exception:
            return jsonify({'ok': False, 'error': '图片格式无法识别'}), 400
        ok, raw = _ocr_image_via_ai(im, mode='meta')
        if not ok:
            return jsonify({'ok': False, 'error': raw or '系统暂未配置支持看图的 AI 视觉模型，请在系统设置中配置 AI Key'}), 200
        title, subject = '', '电子书'
        try:
            m = re.search(r'\{[\s\S]*\}', raw)
            if m:
                obj = json.loads(m.group(0))
                title = str(obj.get('title') or '').strip()[:40]
                subj = str(obj.get('subject') or '').strip()
                if subj in ('语文', '数学', '英语', '科学', '绘本', '复习资料', '电子书'):
                    subject = subj
        except Exception:
            title = raw.splitlines()[0][:30] if raw else ''
        return jsonify({'ok': True, 'title': title, 'subject': subject})


    @app.route('/api/zhixu/screen-tools/analyze', methods=['POST'])
    @login_required
    def api_zhixu_screen_tools_analyze():
        """Intelligent pre-flight analysis: resolution, duplicate, overlap, blur & sticky header/footer detection."""
        from PIL import Image as _PILImage
        files = request.files.getlist('images')
        if not files:
            return jsonify({'ok': False, 'error': '请先选择截图文件'}), 400
        imgs = []
        names = []
        for f in files[:60]:
            if not f or not f.filename:
                continue
            try:
                imgs.append(_PILImage.open(f.stream).convert('RGB'))
                names.append(f.filename)
            except Exception:
                continue
        if not imgs:
            return jsonify({'ok': False, 'error': '未能解析有效图片'}), 400

        sticky_top, sticky_bot, sticky_right = _detect_sticky_margins(imgs)
        items = []
        dup_count = 0
        overlap_count = 0
        blurry_count = 0
        prev_clean_idx = None
        for i, im in enumerate(imgs):
            dup_of = None
            overlap_px = 0
            bscore = _blur_score(im)
            is_blurry = bscore < 4.5
            if is_blurry:
                blurry_count += 1
            if prev_clean_idx is not None:
                diff = _images_mean_diff(imgs[prev_clean_idx], im)
                if diff < 2.2:
                    dup_of = prev_clean_idx
                    dup_count += 1
                else:
                    overlap_px = _trim_vertical_overlap(imgs[prev_clean_idx], im)
                    if overlap_px > 0:
                        overlap_count += 1
                    prev_clean_idx = i
            else:
                prev_clean_idx = i
            items.append({
                'idx': i,
                'name': names[i],
                'w': im.width,
                'h': im.height,
                'dup_of': dup_of,
                'overlap_px': overlap_px,
                'blur_score': bscore,
                'is_blurry': is_blurry,
            })
        clean_count = len(imgs) - dup_count
        rec = 'pdf'
        if clean_count >= 3 and overlap_count >= max(1, clean_count // 2):
            rec = 'jpg'
        return jsonify({
            'ok': True,
            'items': items,
            'total': len(imgs),
            'clean_count': clean_count,
            'dup_count': dup_count,
            'overlap_count': overlap_count,
            'blurry_count': blurry_count,
            'sticky_top_px': sticky_top,
            'sticky_bottom_px': sticky_bot,
            'sticky_right_px': sticky_right,
            'recommended_mode': rec,
        })


    @app.route('/zhixu/screen-tools', methods=['GET', 'POST'])
    @login_required
    def zhixu_screen_tools():
        if request.method == 'POST':
            files = request.files.getlist('images')
            if not files or not any(f.filename for f in files):
                flash('请先选择至少 1 张截图（支持多选批量上传）', 'warning')
                return redirect(url_for('zhixu_screen_tools'))
            from PIL import Image as _PILImage, ImageDraw as _PILDraw
            import io as _io, uuid as _uu

            raw_imgs = []
            for f in files[:60]:
                if not f or not f.filename:
                    continue
                try:
                    raw_imgs.append(_PILImage.open(f.stream).convert('RGB'))
                except Exception:
                    continue
            if not raw_imgs:
                flash('未能识别有效图片，请上传 PNG / JPG / WebP 格式截图', 'danger')
                return redirect(url_for('zhixu_screen_tools'))

            # Visual reorder / skip / rotate support
            skip_set = set()
            for tok in (request.form.get('skip_indices') or '').split(','):
                tok = tok.strip()
                if tok.isdigit():
                    skip_set.add(int(tok))
            rot_map = {}
            try:
                rot_raw = json.loads(request.form.get('rotations') or '{}')
                if isinstance(rot_raw, dict):
                    for k, v in rot_raw.items():
                        if str(k).isdigit():
                            rot_map[int(k)] = int(v) % 360
            except Exception:
                rot_map = {}
            order_list = []
            for tok in (request.form.get('order') or '').split(','):
                tok = tok.strip()
                if tok.isdigit():
                    idx = int(tok)
                    if 0 <= idx < len(raw_imgs) and idx not in order_list:
                        order_list.append(idx)
            if not order_list:
                order_list = list(range(len(raw_imgs)))

            imgs = []
            for idx in order_list:
                if idx in skip_set:
                    continue
                im = raw_imgs[idx]
                deg = rot_map.get(idx, 0)
                if deg in (90, 180, 270):
                    im = im.rotate(-deg, expand=True)
                imgs.append(im)
            if not imgs:
                flash('所有截图都已被跳过，请至少保留 1 张截图', 'warning')
                return redirect(url_for('zhixu_screen_tools'))

            mode = (request.form.get('mode') or 'pdf').strip().lower()
            if mode == 'long_png':
                mode = 'png'
            trim_ov = request.form.get('trim_overlap') == '1'
            strip_sticky = request.form.get('strip_sticky') == '1'
            auto_crop = request.form.get('auto_crop') == '1'
            enhance_style = (request.form.get('enhance_style') or 'original').strip()
            smart_paginate = request.form.get('smart_paginate') == '1'
            ebook_chrome = request.form.get('ebook_chrome') == '1'
            word_mode = (request.form.get('word_mode') or 'image').strip()
            doc_title = (request.form.get('doc_title') or '知序AI电子书资料').strip()[:60]
            _subj = (request.form.get('subject') or '电子书').strip()[:20]
            save_action = (request.form.get('action') or 'download').strip()
            save_to_learning = (request.form.get('save_to_learning') == '1') or (save_action == 'save_ebook')

            # 1. Detect sticky bars BEFORE per-page crop/enhancement
            sticky_top, sticky_bot, sticky_right = _detect_sticky_margins(imgs) if (strip_sticky and len(imgs) >= 2) else (0, 0, 0)

            def _prepare_clean_list():
                cleaned = []
                for i, im in enumerate(imgs):
                    cur = im
                    if sticky_top or sticky_bot or sticky_right:
                        x1 = max(80, cur.width - sticky_right)
                        y0 = sticky_top if i > 0 else 0
                        y1 = (cur.height - sticky_bot) if i < len(imgs) - 1 else cur.height
                        if y1 - y0 > 60:
                            cur = cur.crop((0, y0, x1, y1))
                    if auto_crop:
                        cur = _auto_crop_borders(cur)
                    if enhance_style in ('print_bw', 'eyecare'):
                        cur = _enhance_page_image(cur, enhance_style)
                    cleaned.append(cur)
                return cleaned

            def _stitch_vertical(src_list):
                target_w = min(max(im.width for im in src_list), 1800)
                norm = []
                for im in src_list:
                    if im.width != target_w:
                        im = im.resize((target_w, max(1, int(im.height * target_w / im.width))), _PILImage.LANCZOS)
                    norm.append(im)
                crops = [norm[0]]
                for i in range(1, len(norm)):
                    cut = _trim_vertical_overlap(crops[-1], norm[i]) if trim_ov else 0
                    crops.append(norm[i].crop((0, cut, norm[i].width, norm[i].height)) if cut > 0 and cut < norm[i].height - 20 else norm[i])
                total_h = sum(c.height for c in crops)
                canvas = _PILImage.new('RGB', (target_w, total_h), (255, 255, 255))
                y = 0
                for c in crops:
                    canvas.paste(c, (0, y))
                    y += c.height
                return canvas

            clean_imgs = _prepare_clean_list()

            if mode in ('jpg', 'png'):
                canvas = _stitch_vertical(clean_imgs)
                buf = _io.BytesIO()
                if mode == 'jpg':
                    canvas.save(buf, format='JPEG', quality=92, optimize=True)
                    out_bytes = buf.getvalue()
                    out_ext, out_mime, out_kind = '.jpg', 'image/jpeg', 'image'
                    out_name = f'{doc_title}_长图.jpg'
                else:
                    canvas.save(buf, format='PNG', optimize=True)
                    out_bytes = buf.getvalue()
                    out_ext, out_mime, out_kind = '.png', 'image/png', 'image'
                    out_name = f'{doc_title}_长图.png'
                page_count = len(clean_imgs)
            elif mode == 'docx':
                ocr_texts = []
                if word_mode in ('text', 'hybrid'):
                    for im in clean_imgs[:12]:
                        ok_ocr, txt = _ocr_image_via_ai(im, mode='text')
                        ocr_texts.append(txt if ok_ocr else '')
                out_bytes = _build_docx_from_images(clean_imgs, title=doc_title, ocr_texts=ocr_texts, word_mode=word_mode)
                out_ext, out_mime, out_kind = '.docx', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'word'
                out_name = f'{doc_title}.docx'
                page_count = len(clean_imgs)
            else:
                # PDF 智能排版模式（A4/A3/A5，竖向/横向，每页 1/2/4/6 张 + 智能防切字分页 + 电子书封面/页眉页码）
                paper_mm = {'A4': (210, 297), 'A3': (297, 420), 'A5': (148, 210)}.get(request.form.get('paper') or 'A4', (210, 297))
                if request.form.get('orientation') == 'landscape':
                    paper_mm = (paper_mm[1], paper_mm[0])
                dpi = 150
                pw = int(paper_mm[0] / 25.4 * dpi)
                ph = int(paper_mm[1] / 25.4 * dpi)
                per_page = int(request.form.get('per_page') or 1)
                grid_map = {1: (1, 1), 2: (1, 2), 4: (2, 2), 6: (2, 3)}
                cols, rows = grid_map.get(per_page, (1, 1))
                margin_x = int(dpi * 0.42)
                margin_top = int(dpi * (0.58 if ebook_chrome else 0.42))
                margin_bot = int(dpi * (0.54 if ebook_chrome else 0.42))
                gap = int(dpi * 0.16)
                cell_w = (pw - margin_x * 2 - gap * (cols - 1)) // cols
                cell_h = (ph - margin_top - margin_bot - gap * (rows - 1)) // rows

                # Smart blank-line pagination when per_page == 1 and smart_paginate enabled
                if smart_paginate and per_page == 1 and len(clean_imgs) >= 1:
                    stitched = _stitch_vertical(clean_imgs) if len(clean_imgs) >= 2 else clean_imgs[0]
                    target_slice_h = max(200, int(stitched.width * (cell_h / float(max(1, cell_w)))))
                    layout_imgs = _smart_slice_pages(stitched, target_slice_h)
                else:
                    layout_imgs = clean_imgs

                page_bg = (251, 245, 232) if enhance_style == 'eyecare' else (255, 255, 255)
                f_hdr = _load_cjk_font(max(14, pw // 62)) if ebook_chrome else None
                content_pages = []
                total_content = (len(layout_imgs) + per_page - 1) // per_page
                for p_idx, start in enumerate(range(0, len(layout_imgs), per_page), start=1):
                    batch = layout_imgs[start:start + per_page]
                    pg = _PILImage.new('RGB', (pw, ph), page_bg)
                    dr = _PILDraw.Draw(pg)
                    for idx_in_pg, im in enumerate(batch):
                        r, c = divmod(idx_in_pg, cols)
                        scale = min(cell_w / max(1, im.width), cell_h / max(1, im.height))
                        nw, nh = max(1, int(im.width * scale)), max(1, int(im.height * scale))
                        resized = im.resize((nw, nh), _PILImage.LANCZOS)
                        x0 = margin_x + c * (cell_w + gap) + (cell_w - nw) // 2
                        y0 = margin_top + r * (cell_h + gap) + (cell_h - nh) // 2
                        pg.paste(resized, (x0, y0))
                        dr.rectangle([x0, y0, x0 + nw, y0 + nh], outline=(226, 232, 240), width=1)
                    if ebook_chrome and f_hdr:
                        dr.text((margin_x, int(margin_top * 0.34)), f'{doc_title} · {_subj}', fill=(148, 163, 184), font=f_hdr)
                        dr.line([margin_x, margin_top - 10, pw - margin_x, margin_top - 10], fill=(226, 232, 240), width=1)
                        pg_txt = f'第 {p_idx} / {total_content} 页'
                        dr.text((pw // 2 - 42, ph - int(margin_bot * 0.68)), pg_txt, fill=(100, 116, 139), font=f_hdr)
                    content_pages.append(pg)

                pages = []
                if ebook_chrome and len(content_pages) >= 1:
                    pages.append(_draw_ebook_cover(pw, ph, doc_title, _subj, len(content_pages), style=enhance_style))
                pages.extend(content_pages)

                buf = _io.BytesIO()
                pages[0].save(buf, format='PDF', resolution=dpi, save_all=True, append_images=pages[1:])
                out_bytes = buf.getvalue()
                out_ext, out_mime, out_kind = '.pdf', 'application/pdf', 'pdf'
                out_name = f'{doc_title}.pdf'
                page_count = len(pages)

            if save_to_learning:
                try:
                    _mem = (request.form.get('member') or '').strip()[:40]
                    _own = _lq_mat_owner(_mem)
                    save_path = os.path.join(_lq_mat_dir(_own), _uu.uuid4().hex + out_ext)
                    with open(save_path, 'wb') as _wf:
                        _wf.write(out_bytes)
                    _mat = LqMaterial(
                        owner_id=_own,
                        member=_mem,
                        subject=_subj,
                        title=doc_title[:120],
                        note=f'由「智能截屏与电子书工坊」自动转换（{page_count} 页，{out_ext.upper().lstrip(".")}），已优化画质与排版，孩子可在电脑端直接当电子书翻阅',
                        kind=out_kind,
                        file_path=os.path.relpath(save_path, LQ_MEDIA_DIR),
                        file_name=out_name[:200],
                        size=len(out_bytes),
                        show_until='',
                    )
                    db.session.add(_mat)
                    db.session.commit()
                    if _mat.kind in ('pdf', 'word'):
                        try:
                            _lq_mat_prerender(_mat)
                        except Exception:
                            pass
                    audit('create', 'lockquiz', target='material', detail=f'截屏工坊直存电子书：{doc_title} ({out_ext})')
                    if save_action == 'save_ebook':
                        flash(f'📚 已将「{doc_title}」（{out_ext.upper().lstrip(".")}，共 {page_count} 页）转存到智能学习中心！孩子在电脑端「📎 作业资料」中即可当电子书翻阅。', 'success')
                        return redirect(url_for('lq_materials'))
                except Exception as _se:
                    db.session.rollback()
                    app.logger.warning('[截屏工坊] 直存学习中心失败：%r', _se)
                    if save_action == 'save_ebook':
                        flash('转存到智能学习中心时遇到异常，请稍后重试或直接下载文件后手动上传', 'danger')
                        return redirect(url_for('zhixu_screen_tools'))

            return send_file(_io.BytesIO(out_bytes), mimetype=out_mime, as_attachment=True, download_name=out_name)

        plug_fname = 'ZhixuAI-ScreenWatcher-Plugin-v4.2.zip'
        chrome_fname = 'ZhixuAI-ScreenWatcher-Chrome-v1.0.zip'
        plug_path = os.path.join(_screen_plugin_dir(plug_fname), plug_fname)
        chrome_path = os.path.join(_screen_plugin_dir(chrome_fname), chrome_fname)
        plug_kb = int(round(os.path.getsize(plug_path) / 1024)) if os.path.isfile(plug_path) else 0
        chrome_kb = int(round(os.path.getsize(chrome_path) / 1024)) if os.path.isfile(chrome_path) else 0
        members = []
        try:
            for dv in _lq_scope(LqDevice).filter_by(is_active=True).all():
                for m in (_lq_cfg(dv).get('members') or []):
                    if m.get('name') and m['name'] not in members:
                        members.append(m['name'])
        except Exception:
            members = []
        return render_template('zhixu/screen_tools.html', plugin_kb=plug_kb, chrome_kb=chrome_kb, members=members)


    # 知序 AI 桌面客户端：官网内下载入口。仅展示实际已发布的安装文件。
    @app.route('/zhixu/downloads')
    def zhixu_downloads():
        # Retired legacy page; the authenticated download center is the single source of truth.
        return redirect('/downloads')

    @app.after_request
    def _zhixu_static_cache_headers(resp):
        """Big-tech CDN/browser caching for versioned static media assets + security header."""
        p = request.path or ''
        if p.startswith(('/static/pets/', '/static/avatars/', '/static/ai_apps/', '/static/vendor/')):
            if request.args.get('v'):
                resp.headers['Cache-Control'] = 'public, max-age=2592000, immutable'
            elif 'Cache-Control' not in resp.headers:
                resp.headers['Cache-Control'] = 'public, max-age=86400'
        resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
        return resp


    @app.route('/zhixu/downloads/file/<path:filename>')
    def zhixu_desktop_download(filename):
        d = os.path.join(_HERE, 'static', 'downloads')
        safe = os.path.basename(filename)
        if safe != filename or not os.path.isfile(os.path.join(d, safe)):
            abort(404)
        return send_from_directory(d, safe, as_attachment=True)

    # 保持向后兼容：将路由与辅助函数回写到 lq_app 模块命名空间
    ctx['desktop_bound_space'] = desktop_bound_space
    ctx['zhixu_ai_assistant'] = zhixu_ai_assistant
    ctx['zhixu_ai_assistant_chat'] = zhixu_ai_assistant_chat
    ctx['zhixu_ai_assistant_chat_stream'] = zhixu_ai_assistant_chat_stream
    ctx['zhixu_ai_assistant_clear'] = zhixu_ai_assistant_clear
    ctx['zhixu_ai_assistant_tts'] = zhixu_ai_assistant_tts
    ctx['_scan_avatar_videos'] = _scan_avatar_videos
    ctx['_trigger_avatar_auto_gen'] = _trigger_avatar_auto_gen
    ctx['admin_avatar_videos'] = admin_avatar_videos
    ctx['zhixu_ai_assistant_rtc_session'] = zhixu_ai_assistant_rtc_session
    ctx['api_admin_test_avatar_ds'] = api_admin_test_avatar_ds
    ctx['api_admin_test_avatar_rtc'] = api_admin_test_avatar_rtc
    ctx['_avatar_jpg_bytes'] = _avatar_jpg_bytes
    ctx['_download_mp4_to'] = _download_mp4_to
    ctx['_run_avatar_video_job'] = _run_avatar_video_job
    ctx['zhixu_ai_assistant_avatar_video'] = zhixu_ai_assistant_avatar_video
    ctx['zhixu_ai_assistant_avatar_video_status'] = zhixu_ai_assistant_avatar_video_status
    ctx['_screen_plugin_dir'] = _screen_plugin_dir
    ctx['download_screen_watcher_plugin'] = download_screen_watcher_plugin
    ctx['download_screen_watcher_chrome'] = download_screen_watcher_chrome
    ctx['_trim_vertical_overlap'] = _trim_vertical_overlap
    ctx['_images_mean_diff'] = _images_mean_diff
    ctx['_blur_score'] = _blur_score
    ctx['_auto_crop_borders'] = _auto_crop_borders
    ctx['_detect_sticky_margins'] = _detect_sticky_margins
    ctx['_enhance_page_image'] = _enhance_page_image
    ctx['_smart_slice_pages'] = _smart_slice_pages
    ctx['_load_cjk_font'] = _load_cjk_font
    ctx['_draw_ebook_cover'] = _draw_ebook_cover
    ctx['_ocr_image_via_ai'] = _ocr_image_via_ai
    ctx['_build_docx_from_images'] = _build_docx_from_images
    ctx['api_zhixu_screen_tools_ai_recognize'] = api_zhixu_screen_tools_ai_recognize
    ctx['api_zhixu_screen_tools_analyze'] = api_zhixu_screen_tools_analyze
    ctx['zhixu_screen_tools'] = zhixu_screen_tools
    ctx['zhixu_downloads'] = zhixu_downloads
    ctx['_zhixu_static_cache_headers'] = _zhixu_static_cache_headers
    ctx['zhixu_desktop_download'] = zhixu_desktop_download
