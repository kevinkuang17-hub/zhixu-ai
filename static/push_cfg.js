/* ★ 2026-10-09 统一推送设置（个人资料页「消息推送」、系统设置「消息推送」共用）。
 * pushCfgMount(容器, 接口, 'user'|'sys') */
(function () {
  function esc(t) { var d = document.createElement('div'); d.textContent = t == null ? '' : t; return d.innerHTML; }
  var HELP = {
    wechat: '填 <b>PushPlus</b> 令牌（pushplus.plus 微信扫码登录 → 复制 token），或 <b>Server酱</b> SendKey（sct.ftqq.com 微信扫码 → SendKey，SCT 开头）。关注它的公众号后，消息直接进微信。',
    whatsapp: '用 <b>CallMeBot</b>（免费）：按 callmebot.com 上 WhatsApp 页面的说明，用你的 WhatsApp 给它的号码发一句授权语，它会回你一个 apikey。手机号带国家码，如 +8613800138000。',
    telegram: '',
    wecom: '企业微信群 → 群设置 → 群机器人 → 添加 → 复制 Webhook 地址。',
    dingtalk: '钉钉群 → 群设置 → 机器人 → 自定义 → 安全设置选「自定义关键词」，关键词填站点名（每条消息开头都有【站点名】）→ 复制 Webhook 地址。'
  };
  // ★ 2026-10-09「把配置链接加进去，或者如果可以一键配置最好了」：每个渠道都给「去哪儿拿」的直达链接；Telegram 有公司机器人时一键绑定
  var LINKS = {
    wechat: [['PushPlus：微信扫码登录 → 复制令牌', 'https://www.pushplus.plus/push1.html'], ['Server酱：微信扫码 → SendKey', 'https://sct.ftqq.com/sendkey']],
    whatsapp: [['CallMeBot：WhatsApp 拿 apikey 的说明', 'https://www.callmebot.com/blog/free-api-whatsapp-messages/']],
    telegram: [['@userinfobot（查自己的数字 ID）', 'https://t.me/userinfobot'], ['@BotFather（自己建机器人）', 'https://t.me/BotFather']],
    wecom: [['企业微信群机器人怎么加', 'https://developer.work.weixin.qq.com/document/path/91770']],
    dingtalk: [['钉钉自定义机器人怎么加', 'https://open.dingtalk.com/document/robots/custom-robot-access']]
  };
  var FIELDS = {
    wechat: [['key', 'PushPlus 令牌 / Server酱 SendKey']],
    whatsapp: [['phone', '手机号（带国家码）'], ['apikey', 'CallMeBot apikey']],
    telegram: [['chat', 'chat id（数字；群为 -100 开头）'], ['token', '机器人令牌（系统配了公共机器人可不填）']],
    wecom: [['url', 'https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=…']],
    dingtalk: [['url', 'https://oapi.dingtalk.com/robot/send?access_token=…']]
  };
  window.pushCfgMount = function (box, api, mode) {
    var sys = mode === 'sys';
    function load() {
      box.innerHTML = '<div class="text-secondary small py-3">加载中…</div>';
      fetch(api + (sys ? '?format=json' : ''), { credentials: 'same-origin' }).then(function (r) { return r.json(); }).then(draw)
        .catch(function () { box.innerHTML = '<div class="text-danger small">加载失败</div>'; });
    }
    function collect() {
      var ch = {};
      box.querySelectorAll('[data-ch]').forEach(function (row) {
        var k = row.dataset.ch, v = { on: row.querySelector('[data-on]').checked };
        row.querySelectorAll('[data-f]').forEach(function (i) { if (i.value.trim()) { v[i.dataset.f] = i.value.trim(); } });
        ch[k] = v;
      });
      var body = { ch: ch };
      if (sys) {
        body.cats = {}; box.querySelectorAll('[data-cat]').forEach(function (c) { body.cats[c.dataset.cat] = c.checked; });
        body.digest_time = box.querySelector('[data-dt]').value;
        body.tg_token = box.querySelector('[data-tgt]').value.trim();
        body.tg_name = box.querySelector('[data-tgn]').value.trim();
      } else {
        body.ev = {}; box.querySelectorAll('[data-ev]').forEach(function (c) { body.ev[c.dataset.ev] = c.checked; });
      }
      return body;
    }
    function post(body) {
      return fetch(api, { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(function (r) { return r.json(); });
    }
    function toast(t, kind) { if (window.otToast) { otToast(t, kind || 'success'); } else { alert(t); } }
    function draw(d) {
      if (!d.ok) { box.innerHTML = '<div class="text-danger small">' + esc(d.error || '打不开') + '</div>'; return; }
      var h = '';
      if (sys) {
        h += '<div class="row g-2 mb-3"><div class="col-md-6"><label class="form-label small mb-1">公共 Telegram 机器人令牌</label>'
          + '<input class="form-control form-control-sm" data-tgt value="' + esc(d.tg_token) + '" placeholder="找 @BotFather 建一个机器人拿到的令牌"></div>'
          + '<div class="col-md-3"><label class="form-label small mb-1">机器人用户名</label><input class="form-control form-control-sm" data-tgn value="' + esc(d.tg_name) + '" placeholder="如 acme_crm_bot"></div>'
          + '<div class="col-md-3"><label class="form-label small mb-1">每日早报时间</label><input type="time" class="form-control form-control-sm" data-dt value="' + esc(d.digest_time || '08:50') + '"></div>'
          + '<div class="col-12 small text-secondary">配了公共机器人，员工在个人资料里只要填自己的 chat id（先给机器人发一句 /start）。现在有 <b>' + d.users_on + '</b> 个人开了个人推送。</div></div>'
          + '<div class="fw-semibold small mb-1">公司群渠道（系统告警发这里）</div>';
      } else {
        h += '<div class="small text-secondary mb-2">开了哪个就推到哪个；可以同时开几个。只推给你自己，别人看不到你的设置。</div>';
      }
      d.channels.forEach(function (c) {
        var v = d.ch[c.k] || {}, help = HELP[c.k];
        if (c.k === 'telegram') {
          help = sys ? '公司群：把机器人拉进群，群里发一句话，再用 @RawDataBot 之类的机器人看群的 chat id（-100 开头）。'
            : (d.sys_tg && d.sys_tg_name ? '最省事：点右边「⚡ 一键绑定」→ 在打开的 Telegram 里点「开始 / START」，这里自动填好、自动打开（不用查数字 ID）。'
              : d.sys_tg ? '在 Telegram 里搜公司机器人，发一句 /start；再找 @userinfobot 拿你的数字 ID 填到 chat id。机器人令牌留空。'
              : '系统还没配公共机器人：自己找 @BotFather 建一个机器人填令牌，给它发 /start，再找 @userinfobot 拿你的数字 ID。');
        }
        h += '<div class="border rounded p-2 mb-2" data-ch="' + c.k + '"><div class="d-flex align-items-center gap-2 mb-1">'
          + '<div class="form-check form-switch m-0"><input class="form-check-input" type="checkbox" data-on' + (v.on ? ' checked' : '') + ' id="pc_' + mode + c.k + '">'
          + '<label class="form-check-label fw-semibold" for="pc_' + mode + c.k + '">' + c.i + ' ' + esc(c.n) + '</label></div>'
          + (!sys && c.k === 'telegram' && d.sys_tg && d.sys_tg_name ? '<button type="button" class="btn btn-sm btn-primary ms-auto" data-tgbind>⚡ 一键绑定</button>' : '')
          + '<button type="button" class="btn btn-sm btn-outline-secondary' + (!sys && c.k === 'telegram' && d.sys_tg && d.sys_tg_name ? '' : ' ms-auto') + '" data-test="' + c.k + '">发一条测试</button></div>'
          + '<div class="row g-2">' + FIELDS[c.k].map(function (f) {
              if (!sys && c.k === 'telegram' && f[0] === 'token' && d.sys_tg && !v.token) { return ''; }
              if (sys && c.k === 'telegram' && f[0] === 'token') { return ''; }
              return '<div class="col-md"><input class="form-control form-control-sm" data-f="' + f[0] + '" value="' + esc(v[f[0]] || '') + '" placeholder="' + esc(f[1]) + '"></div>';
            }).join('') + '</div>'
          + '<div class="small text-secondary mt-1">' + help + '</div>'
          + '<div class="small mt-1 d-flex flex-wrap gap-3">' + (LINKS[c.k] || []).filter(function (l) { return !(sys && /userinfobot/.test(l[1])); }).map(function (l) {
              return '<a href="' + l[1] + '" target="_blank" rel="noopener"><i class="bi bi-box-arrow-up-right"></i> ' + esc(l[0]) + '</a>'; }).join('') + '</div></div>';
      });
      if (sys) {
        h += '<div class="fw-semibold small mt-3 mb-1">公司群收哪些系统告警</div><div class="d-flex flex-wrap gap-3 mb-2">'
          + d.sys_cats.map(function (c) { return '<label class="form-check m-0"><input type="checkbox" class="form-check-input" data-cat="' + c.k + '"' + (d.cats[c.k] !== false ? ' checked' : '') + '> ' + esc(c.n) + '</label>'; }).join('') + '</div>';
      } else {
        h += '<div class="fw-semibold small mt-3 mb-1">推哪些消息</div>'
          + d.events.map(function (e) { return '<label class="form-check mb-1"><input type="checkbox" class="form-check-input" data-ev="' + e.k + '"' + (d.ev[e.k] !== false ? ' checked' : '') + '> <b>' + esc(e.n) + '</b> <span class="small text-secondary">— ' + esc(e.d) + '</span></label>'; }).join('');
      }
      h += '<div class="mt-2"><button type="button" class="btn btn-primary btn-sm" data-save>保存</button></div>';
      if (d.logs && d.logs.length) {
        h += '<div class="fw-semibold small mt-3 mb-1">最近推送</div><div class="table-responsive"><table class="table table-sm small mb-0"><tbody>'
          + d.logs.map(function (x) {
              return '<tr><td class="text-secondary text-nowrap">' + esc(x.at) + '</td>' + (sys ? '<td class="text-nowrap">' + esc(x.who) + '</td>' : '') + '<td class="text-nowrap">' + esc(x.ch) + '</td>'
                + '<td>' + esc(x.title) + '</td><td class="text-nowrap">' + (x.ok ? '<span class="text-success">✓ 已送达</span>' : '<span class="text-danger" title="' + esc(x.msg) + '">✗ ' + esc((x.msg || '').slice(0, 30)) + '</span>') + '</td></tr>';
            }).join('') + '</tbody></table></div>';
      }
      box.innerHTML = h;
      box.querySelector('[data-save]').onclick = function () {
        post(collect()).then(function (r) { if (r.ok) { toast('推送设置已保存'); load(); } else { toast(r.error || '保存失败', 'danger'); } });
      };
      var tb = box.querySelector('[data-tgbind]');
      if (tb) {
        tb.onclick = function () {
          post({ act: 'tg_bind_start' }).then(function (r) {
            if (!r.ok) { toast(r.error || '开不了', 'danger'); return; }
            window.open(r.url, '_blank');
            tb.disabled = true; tb.textContent = '等你在 Telegram 里点「开始」…';
            var n = 0, timer = setInterval(function () {
              n++;
              post({ act: 'tg_bind_check', code: r.code }).then(function (x) {
                if (x.ok && x.done) { clearInterval(timer); toast('Telegram 已绑定' + (x.who ? '（' + x.who + '）' : '') + '，机器人发了一条确认消息'); load(); }
                else if (!x.ok || n > 60) { clearInterval(timer); tb.disabled = false; tb.textContent = '⚡ 一键绑定'; toast(x.ok ? '没等到（3 分钟），再点一次试试' : x.error, 'danger'); }
              });
            }, 3000);
          });
        };
      }
      box.querySelectorAll('[data-test]').forEach(function (b) {
        b.onclick = function () {
          var body = collect(); body.test = b.dataset.test; b.disabled = true; b.textContent = '发送中…';
          post(body).then(function (r) {
            b.disabled = false; b.textContent = '发一条测试';
            if (r.ok) { toast('测试消息已发出，去看看收到没有'); } else { toast('没发出去：' + (r.error || ''), 'danger'); }
          }).catch(function () { b.disabled = false; b.textContent = '发一条测试'; });
        };
      });
    }
    load();
  };
})();
