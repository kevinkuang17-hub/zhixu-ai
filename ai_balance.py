# -*- coding: utf-8 -*-
"""AI 供应商余额查询（2026-09-11）。纯逻辑：只定义"问谁、怎么问、怎么读"，不发请求。

现场要求：装柜AI / AI智能体 / 数字员工 也要像客户资料查询那样显示总额与剩余。

## 先说清楚哪几家能查、哪几家不能 —— 这决定了页面上该显示什么

| 供应商 | 官方余额接口 | 我们的做法 |
|---|---|---|
| DeepSeek | 有（`/user/balance`） | 直接查，显示真实余额 |
| Kimi / Moonshot | 有（`/v1/users/me/balance`） | 直接查，显示真实余额 |
| OpenAI | **没有**（`credit_grants` 已下线；Usage/Costs API 要组织管理员 Key） | 显示"官方不提供"，可手工录入额度 |
| 阿里百炼 | **没有**（余额在阿里云费用中心，要 AK/SK 签名，不是模型 Key） | 同上 |

★ 关键判断：**拿不到就明说拿不到，不要拿"已用量"倒推余额**。
  倒推要先知道充了多少、单价多少、有没有赠额和过期 —— 任何一项猜错，
  页面上都会显示一个看着很确定、其实是错的数字。
  那比不显示更糟：人会照着它安排充值。
"""

# 每家的查法。url/method/headers 里的 {key} 由调用方替换。
PROVIDERS = {
    'deepseek': {
        'label': 'DeepSeek',
        'url': 'https://api.deepseek.com/user/balance',
        'method': 'GET',
        'headers': {'Authorization': 'Bearer {key}', 'Accept': 'application/json'},
        'doc': 'https://api-docs.deepseek.com/zh-cn/',
    },
    'moonshot': {
        'label': 'Kimi / Moonshot',
        'url': 'https://api.moonshot.cn/v1/users/me/balance',
        'method': 'GET',
        'headers': {'Authorization': 'Bearer {key}', 'Accept': 'application/json'},
        'doc': 'https://platform.kimi.com/docs/get-api-key',
    },
    # ★ 2026-09-17 现场：OpenRouter（聚合平台）跟 OpenAI 不一样 —— 它**有**用量接口。
    #   用 GET /api/v1/key（拿模型调用 Key 就能查，不用另一把管理密钥）：
    #     - Key 设了额度上限 → limit_remaining = 这把 Key 的剩余额度（balance）
    #     - Key 没设上限     → 只能给累计 usage = 本期已花费（cost），别冒充成剩余
    #   口径按 Key 实际情况在 parse_balance 里定（返回 kind 字段），不写死一个标签。
    #   账户级真实余额（total_credits-total_usage）要 /credits + 管理密钥，这里不强求。
    'openrouter': {
        'label': 'OpenRouter（聚合平台）',
        'url': 'https://openrouter.ai/api/v1/key',
        'method': 'GET',
        'headers': {'Authorization': 'Bearer {key}', 'Accept': 'application/json'},
        'kind': 'balance',                   # 默认按剩余；没设上限时 parse 会改成 cost
        'doc': 'https://openrouter.ai/docs/api_reference/limits',
    },
    # 下面两家没有"用模型 Key 就能查余额"的公开接口 —— 不编造调用，只说明原因。
    # ★ 2026-09-11 现场选了方案 B：接真实数据，但口径必须写死 ——
    #   OpenAI **没有**余额接口，能拿到的是「本期已花费」和「用量」。
    #   所以这一格叫「本月已花费」，绝不叫「剩余」：叫错一个词，
    #   人就会照着它判断"还能用多久"，而那是另一回事。
    'openai': {
        'label': 'OpenAI',
        'url': 'https://api.openai.com/v1/organization/costs',
        'method': 'GET',
        'headers': {'Authorization': 'Bearer {admin_key}', 'Accept': 'application/json'},
        'kind': 'cost',                      # cost = 花费，不是余额
        'key_setting': 'openai_admin_key',   # 单独的 Admin Key，不是模型调用 Key
        'why': ('OpenAI 没有公开的余额接口（预付额度只在控制台显示）。这里显示的是'
                '**本期已花费**，取自 Costs API，需要组织管理员 Key（sk-admin-…）。'),
        'doc': 'https://developers.openai.com/api/reference/overview',
    },
    # ★ 百炼同理：拿到的是**整个阿里云账户**的余额（账上还有 ECS/OSS 在花），
    #   所以这一格叫「阿里云账户余额」，不叫「百炼剩余」。
    #   凭证用 RAM 子账号 AK/SK + 只读费用权限（AliyunBSSReadOnlyAccess），
    #   主账号 AK 绝对不用 —— 那把钥匙能开整个账号。
    'bailian': {
        'label': '阿里百炼',
        'url': 'https://business.aliyuncs.com/',
        'method': 'POST',
        'kind': 'aliyun_bss',                # 需要签名，单独走一条路
        'key_setting': 'aliyun_bss_ak',
        'secret_setting': 'aliyun_bss_sk',
        'why': ('百炼的模型 Key 只能调模型。这里显示的是**阿里云账户余额**'
                '（取自费用中心 BSS 接口）—— 账上还有其它产品在花，'
                '它不等于"百炼还能用多少"。凭证请用 RAM 子账号 + '
                'AliyunBSSReadOnlyAccess 只读权限，不要用主账号 AK。'),
        'doc': 'https://docs.bailian.console.aliyun.com/zh/model-studio/get-api-key',
    },
}


def parse_balance(provider, data):
    """把各家返回读成统一结构。返回 dict：
       {'ok', 'currency', 'total', 'granted', 'topped_up', 'raw_note'}

    ★ 各家字段名完全不同，所以逐家写死映射，不做"猜字段名"的通用解析 ——
      猜错一个字段，页面上就是一个看着正常的错数字。
    """
    _out = {'ok': False, 'currency': '', 'total': None,
            'granted': None, 'topped_up': None, 'raw_note': ''}
    if not isinstance(data, dict):
        _out['raw_note'] = '返回不是对象，看不懂'
        return _out
    if provider == 'deepseek':
        # {"is_available":true,"balance_infos":[{"currency":"CNY",
        #   "total_balance":"110.00","granted_balance":"10.00","topped_up_balance":"100.00"}]}
        _infos = data.get('balance_infos') or []
        if not _infos:
            _out['raw_note'] = '返回里没有 balance_infos'
            return _out
        _i = _infos[0]
        _out.update(ok=True, currency=_i.get('currency') or '',
                    total=_to_num(_i.get('total_balance')),
                    granted=_to_num(_i.get('granted_balance')),
                    topped_up=_to_num(_i.get('topped_up_balance')))
        if data.get('is_available') is False:
            _out['raw_note'] = '余额不足，接口已停止服务'
        return _out
    if provider == 'moonshot':
        # {"code":0,"data":{"available_balance":100.0,"voucher_balance":0.0,"cash_balance":100.0}}
        _d = data.get('data') if isinstance(data.get('data'), dict) else data
        _av = _to_num(_d.get('available_balance'))
        if _av is None:
            _out['raw_note'] = '返回里没有 available_balance'
            return _out
        _out.update(ok=True, currency='CNY', total=_av,
                    granted=_to_num(_d.get('voucher_balance')),
                    topped_up=_to_num(_d.get('cash_balance')))
        return _out
    if provider == 'openai':
        # Costs API 的返回有几种形状（2026-09-15 现场：一直报"返回里没有 amount"）：
        #   ① {"data":[{"results":[{"amount":{"value":1.2,"currency":"usd"}}]}]}   分桶+明细
        #   ② {"data":[{"amount":{"value":1.2,...}}]}                              分桶直接带 amount
        #   ③ {"data":[{"results":[]}]} 或 {"data":[]}                             **本期还没花费**
        #   ④ 字段名可能是 amount_value / total / cost 之类（不同版本/兼容层）
        # 原来只认 ①，②③④ 一律报"没有 amount" —— 尤其 ③ 其实是正常的 0，报错才是错的。
        _sum = 0.0
        _cur = ''
        _hit = False
        _seen_bucket = False

        def _take(_obj):
            """从一个 dict 里尽力取出金额与币种。返回 True 表示取到了。"""
            nonlocal _sum, _cur, _hit
            if not isinstance(_obj, dict):
                return False
            _amt = _obj.get('amount')
            if isinstance(_amt, dict):
                _v = _to_num(_amt.get('value'))
                if _v is not None:
                    _sum += _v
                    _hit = True
                    _cur = _cur or (_amt.get('currency') or '').upper()
                    return True
            for _k in ('amount', 'amount_value', 'total', 'total_amount', 'cost', 'value'):
                _v = _to_num(_obj.get(_k))
                if _v is not None:
                    _sum += _v
                    _hit = True
                    _cur = _cur or (_obj.get('currency') or '').upper()
                    return True
            return False
        for _b in (data.get('data') or []):
            _seen_bucket = True
            _rs = _b.get('results')
            if isinstance(_rs, list):
                for _r in _rs:
                    _take(_r)
            _take(_b)                        # 分桶本身也可能直接带 amount
        if not _hit:
            if _seen_bucket or isinstance(data.get('data'), list):
                # 有桶但没金额，或桶是空的 —— 本期确实没花费，这是正常的 0，不是错误
                _out.update(ok=True, currency='USD', total=0.0,
                            raw_note='本期还没有产生花费（Costs API 返回的分桶里没有金额）')
                return _out
            _out['raw_note'] = ('返回里没有 amount，也没有 data 分桶 —— 多半是 Key 不对或没权限。'
                                '原文前 200 字：%s' % str(data)[:200])
            return _out
        _out.update(ok=True, currency=_cur or 'USD', total=round(_sum, 2),
                    raw_note='这是本期已花费，不是剩余额度')
        return _out
    if provider == 'openrouter':
        # GET /api/v1/key -> {"data":{"label","usage","limit","limit_remaining","is_free_tier",...}}
        # ★ 口径跟着 Key 有没有设上限走 —— 见 PROVIDERS['openrouter'] 上方注释。
        _d = data.get('data') if isinstance(data.get('data'), dict) else data
        _usage = _to_num(_d.get('usage'))
        _limit = _to_num(_d.get('limit'))          # null=不限额
        _rem = _to_num(_d.get('limit_remaining'))  # 只有设了上限才有值
        if _rem is not None:
            # 设了上限：这是「这把 Key 还能花多少」的封顶线，**不是账户里的钱**。
            # ★ 2026-09-26 现场：卡片显示「剩余 40.02（赠额 50·充值 9.98）」，调用却报 402 余额不足 ——
            #   原来把 上限/已用 塞进了 granted/topped_up，页面就印成「赠额/充值」，看着像账户有 50 块。
            #   现在单独给 cap/used；账户余额另查 /credits（要管理 Key），见 app.py。
            _out.update(ok=True, currency='USD', total=_rem, kind='balance', cap=_limit, used=_usage,
                        raw_note='这是这把 Key 的使用上限还剩多少，不是账户里的钱 —— '
                                 '账户余额不够时，这里还有额度也会报「余额不足（402）」')
        elif _usage is not None:
            # 没设上限：只能给已花费，绝不叫"剩余"
            _out.update(ok=True, currency='USD', total=_usage, kind='cost',
                        raw_note='这把 Key 未设额度上限，只能给已用量（美元）；'
                                 '要看账户真实余额请到 OpenRouter 后台，'
                                 '或给它设一个额度上限就能显示剩余')
        else:
            _out['raw_note'] = ('返回里没有 usage / limit_remaining —— 多半是 Key 不对或没权限。'
                                '原文前 200 字：%s' % str(data)[:200])
        return _out
    if provider == 'bailian':
        # BSS QueryAccountBalance: {"Data":{"AvailableAmount":"123.45","Currency":"CNY"}}
        _d = data.get('Data') if isinstance(data.get('Data'), dict) else {}
        _av = _to_num(str(_d.get('AvailableAmount') or '').replace(',', ''))
        if _av is None:
            _out['raw_note'] = (data.get('Message')
                                or '返回里没有 AvailableAmount —— 多半是签名或权限问题')
            return _out
        _out.update(ok=True, currency=_d.get('Currency') or 'CNY', total=_av,
                    raw_note='这是阿里云账户余额，账上还有其它产品在花')
        return _out
    _out['raw_note'] = '这家没有可用的余额接口'
    return _out


def parse_openrouter_credits(data):
    """GET /api/v1/credits（要 OpenRouter 管理 Key）→ 账户真实余额：{'total','used','left'}；解析不了返回 None。"""
    _d = data.get('data') if isinstance(data, dict) and isinstance(data.get('data'), dict) else (data or {})
    t, u = _to_num(_d.get('total_credits')), _to_num(_d.get('total_usage'))
    if t is None or u is None:
        return None
    return {'total': round(t, 2), 'used': round(u, 2), 'left': round(t - u, 2)}


def _to_num(v):
    if v in (None, ''):
        return None
    try:
        return round(float(str(v).replace(',', '')), 2)
    except (TypeError, ValueError):
        return None


def supports(provider):
    """这家能不能取到数（不等于取到的是"余额"，见 kind_of）。"""
    return bool((PROVIDERS.get(provider) or {}).get('url'))


# 查不了的两类（2026-09-14）：给页面一句明白话，不冒充成别家
PROVIDERS.setdefault('compat_unknown', {
    'label': '第三方聚合平台', 'kind': 'balance',
    'why': '聚合平台背后是哪家系统不知道 —— 到 AI 设置里选「实际厂商」（千问/DeepSeek/Kimi/OpenAI），额度按那家查；平台自己的余额去平台后台看'})
PROVIDERS.setdefault('anthropic', {
    'label': 'Anthropic Claude', 'kind': 'balance',
    'why': 'Anthropic 没有公开的余额/用量接口，去 console.anthropic.com 看'})
# ★ 2026-09-21：Gemini 同理 —— 模型 Key 只能调模型，配额/用量在 Google 控制台，
#   没有\"拿调用 Key 就能查余额\"的公开接口。不编造调用，直说去哪看。
PROVIDERS.setdefault('gemini', {
    'label': 'Google Gemini', 'kind': 'balance',
    'why': ('Gemini 没有公开的余额接口（模型 Key 只能调模型）—— '
            '用量与配额去 Google AI Studio / Google Cloud 控制台看')})


def kind_of(provider):
    """取到的是什么口径：balance 余额 / cost 已花费 / aliyun_bss 账户余额。

    ★ 口径必须跟着数一起传到页面上：OpenAI 给的是花费，百炼给的是整个云账户余额，
      两者都不是"这个模块还能用多少"。标签写错，人就会照着它判断还能用多久。
    """
    return (PROVIDERS.get(provider) or {}).get('kind') or 'balance'


KIND_LABELS = {'balance': '剩余额度', 'cost': '本期已花费', 'aliyun_bss': '阿里云账户余额'}


def why_not(provider):
    """查不了的原因（给页面直接显示，不用人去猜）。"""
    return (PROVIDERS.get(provider) or {}).get('why') or ''


def usable_pct(total, quota):
    """剩余占比。quota 为空或 0 时返回 None —— 不拿 0 当分母，也不显示 0%。"""
    if total is None or not quota:
        return None
    try:
        return max(0.0, min(100.0, round(float(total) / float(quota) * 100, 1)))
    except (TypeError, ValueError, ZeroDivisionError):
        return None
