/* 全局「正在加载」提示 —— 2026-09-21 现场：
 *   "整个系统点击在加载中，需要显示这个图标，显示位置跟系统提示一样居中"。
 *   做成共用脚本：base.html 与弹窗内嵌页 layout_embed.html 都引它，一处写、处处生效
 *   （与"系统通知统一走模态弹窗"同一思路，不逐页改模板）。
 *
 * 什么时候出现
 *   ① 点站内链接跳页；② 提交表单；③ 点了按钮后发起的后台请求（fetch / XHR，如「测一次」「拉取模型」）。
 *   都**延迟一小会儿才出**（跳页/提交 300ms、后台请求 400ms）—— 快的操作一闪而过反而晃眼。
 *
 * 什么时候**不**出现（这些要么不离开页面、要么会让图标卡住不消失）
 *   · 新窗口打开（target=_blank）、按住 Ctrl/⌘/Shift 点、中键点
 *   · 页内锚点（#xxx）、javascript:、mailto:、tel:、外站链接
 *   · Bootstrap 的折叠/弹窗/标签按钮（data-bs-toggle）
 *   · 下载/导出（download 属性，或地址里带 export / download / template / .xlsx .csv .pdf …）
 *     —— 下载文件时页面不会跳走，图标一出就收不回来
 *   · 被取消的操作（confirm 点了「取消」、表单校验没过、脚本拦下了跳转）
 *   · 定时轮询之类**不是人点出来的**后台请求（只认点了按钮 / 链接 / 下拉等可操作的东西之后 1 秒内发起的请求；点空白处、点窗口本身不算）
 *   · 任何元素或其祖先带 data-no-loading 的（个别页面要单独关掉时用）
 *
 * 兜底：60 秒后自己收起（万一哪种下载没认出来，不会一直挂在屏幕中间）；
 *       浏览器"后退"回到本页（bfcache）时也立刻收起。
 *   不拦截点击（pointer-events:none）—— 宁可不防重复提交，也不能让一个没收起的图标把整页锁死。
 *
 * ★ 2026-09-23 现场改口径："加载中这个时间应该跟弹窗一样整个页面都不能编辑"：
 *   系统设置「弹窗提示与加载中 → 加载时锁定整页」打开（默认开）时，转圈同时铺一层整屏遮罩，
 *   点击、输入一律拦住（防重复提交、误操作），与弹窗一样；为了不"锁死"：
 *   ① 加载框上带「关闭」可手动收起；② 60 秒兜底自动收起；③ 后退回本页（bfcache）立即收起。
 *   关掉该项则回到旧行为（只转圈，不拦点击）。
 */
(function () {
  if (window.pageLoading) return;

  var NAV_DELAY = 300, AJAX_DELAY = 400, FAILSAFE = 60000, USER_WINDOW = 1000;
  var box = null, mask = null, showTimer = null, safeTimer = null, leaving = false, inflight = 0, lastUser = 0;
  function blocking() { var c = window.OT_POPUP; return !c || c.loading_block !== false; }   // 默认锁

  function text() {
    if (window.OT_LOADING_TEXT) { return window.OT_LOADING_TEXT; }   // 2026-10-21 公开页（防伪查询）按所选语言给文字
    var l = (document.documentElement.getAttribute('lang') || '').toLowerCase();
    return l.indexOf('en') === 0 ? 'Loading' : '正在加载';
  }

  function ensureBox() {
    if (box) return box;
    var st = document.createElement('style');
    st.textContent =
      '#pageLoading{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);z-index:10800;' +
      'min-width:110px;padding:18px 16px 14px;border-radius:12px;background:rgba(48,48,48,.82);' +
      'color:#fff;font-size:13px;text-align:center;pointer-events:none;opacity:0;visibility:hidden;' +
      'transition:opacity .15s ease;box-shadow:0 6px 24px rgba(0,0,0,.18)}' +
      '#pageLoading.on{opacity:1;visibility:visible}' +
      '#pageLoading.lock{pointer-events:auto}' +
      '#pageLoadingMask{position:fixed;inset:0;z-index:10790;background:rgba(0,0,0,.12);cursor:progress;' +
      'opacity:0;visibility:hidden;transition:opacity .15s ease}' +
      '#pageLoadingMask.on{opacity:1;visibility:visible}' +
      '#pageLoading .pl-close{display:none;margin-top:8px;font-size:12px;color:#fff;opacity:.75;' +
      'background:none;border:1px solid rgba(255,255,255,.4);border-radius:10px;padding:1px 10px;cursor:pointer}' +
      '#pageLoading.lock .pl-close{display:inline-block}' +
      '#pageLoading .pl-close:hover{opacity:1}' +
      '#pageLoading .pl-note{display:none;margin-top:8px;font-size:12px;color:#ffe9a8;max-width:220px;line-height:1.5}' +
      '#pageLoading .pl-note.on{display:block}' +
      '#plNote{position:fixed;top:50%;left:50%;transform:translate(-50%,-50%);z-index:10810;padding:10px 16px;border-radius:10px;' +
      'background:rgba(48,48,48,.88);color:#fff;font-size:13px;pointer-events:none;opacity:0;transition:opacity .15s ease;max-width:80vw;text-align:center}' +
      '#plNote.on{opacity:1}' +
      '#pageLoading .pl-spin{position:relative;width:34px;height:34px;margin:0 auto 10px}' +
      '#pageLoading .pl-spin i{position:absolute;left:15px;top:0;width:4px;height:10px;border-radius:2px;' +
      'background:#fff;transform-origin:2px 17px;opacity:.15;animation:plFade 1s linear infinite}' +
      '@keyframes plFade{0%{opacity:1}100%{opacity:.15}}' +
      '@media (prefers-reduced-motion:reduce){#pageLoading .pl-spin i{animation-duration:2s}}';
    document.head.appendChild(st);
    box = document.createElement('div');
    box.id = 'pageLoading';
    box.setAttribute('role', 'status');
    box.setAttribute('aria-live', 'polite');
    var spin = document.createElement('div');
    spin.className = 'pl-spin';
    for (var i = 0; i < 12; i++) {           // 12 根短条围一圈，依次变亮 —— 截图里那种转圈
      var bar = document.createElement('i');
      bar.style.transform = 'rotate(' + (i * 30) + 'deg)';
      bar.style.animationDelay = (-(12 - i) / 12).toFixed(3) + 's';
      spin.appendChild(bar);
    }
    var label = document.createElement('div');
    label.className = 'pl-text';
    label.textContent = text();
    box.appendChild(spin);
    box.appendChild(label);
    var cl = document.createElement('button');            // 锁页时的「关闭」：万一卡住，自己收起
    cl.type = 'button'; cl.className = 'pl-close'; cl.textContent = window.OT_LOADING_CLOSE || '关闭';
    cl.addEventListener('click', function (e) { e.stopPropagation(); hide(); });
    box.appendChild(cl);
    var nt = document.createElement('div');                // ★ 2026-10-20「点击的提示应该放在加载中下面，在右上角用户都无法发现」
    nt.className = 'pl-note';
    box.appendChild(nt);
    mask = document.createElement('div');                 // 整屏遮罩：加载期间点不到、输不进页面
    mask.id = 'pageLoadingMask';
    mask.addEventListener('click', function () { note('正在处理，请等它出结果再操作；等不及可以点上面的「关闭」'); });
    (document.body || document.documentElement).appendChild(mask);
    (document.body || document.documentElement).appendChild(box);
    return box;
  }

  function show(delay) {
    clearTimeout(showTimer);
    showTimer = setTimeout(function () {
      ensureBox().classList.add('on');
      var lk = blocking();
      box.classList.toggle('lock', lk);
      if (lk && mask) {
        mask.classList.add('on');
        try { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); } catch (e) {}
      }
    }, delay == null ? NAV_DELAY : delay);
    clearTimeout(safeTimer);
    safeTimer = setTimeout(hide, FAILSAFE);
  }
  function hide() {
    clearTimeout(showTimer); clearTimeout(safeTimer);
    leaving = false;
    if (box) box.classList.remove('on', 'lock');
    if (mask) mask.classList.remove('on');
    var n = box && box.querySelector('.pl-note'); if (n) { n.classList.remove('on'); }
  }
  // ★ 2026-10-20 现场（「正在处理，请等它出结果再操作」弹在右上角，用户根本看不到）：这类提示一律放在屏幕正中 ——
  //   「正在加载」框开着就写在框里「关闭」下面，没开就在同一位置单独出一个小提示，2 秒后消失。
  var noteTimer = null;
  function note(msg, ms) {
    clearTimeout(noteTimer);
    if (box && box.classList.contains('on')) {
      var n = box.querySelector('.pl-note'); n.textContent = msg; n.classList.add('on');
      noteTimer = setTimeout(function () { n.classList.remove('on'); }, ms || 2500);
      return true;
    }
    var el = document.getElementById('plNote');
    if (!el) { ensureBox(); el = document.createElement('div'); el.id = 'plNote'; (document.body || document.documentElement).appendChild(el); }
    el.textContent = msg; el.classList.add('on');
    noteTimer = setTimeout(function () { el.classList.remove('on'); }, ms || 2000);
    return true;
  }
  // 锁页期间键盘也拦住（输入、回车重复提交），只放行 Esc = 关闭加载框
  document.addEventListener('keydown', function (e) {
    if (!mask || !mask.classList.contains('on')) return;
    if (e.key === 'Escape') { hide(); return; }
    e.preventDefault(); e.stopPropagation();
  }, true);
  function showForNav() { leaving = true; show(NAV_DELAY); }

  // 对外：个别页面想手动控制时用 window.pageLoading.show() / hide()
  window.pageLoading = { show: function () { show(0); }, hide: hide, note: note };

  function optedOut(el) { return !!(el && el.closest && el.closest('[data-no-loading]')); }
  // ★ 2026-10-20 现场（「我正在选择对应路由器，都没有选择到就在加载中」）：点开下拉框 / 勾选框本身不算「人点了」——
  //   要等真的选了一项（change 事件）才算；不然点开下拉的那一下，页面自己每秒一次的刷新就被当成点出来的请求，弹「正在加载」。
  var ACT_SEL = 'a[href],button,[role="button"],[role="menuitem"],[role="tab"],input[type="button"],input[type="submit"],'
              + '[onclick]:not(select):not(input),[data-action],.btn,.dropdown-item';
  function actionable(el) { return !!(el && el.closest && el.closest(ACT_SEL)); }
  // 只认系统里真实的下载写法（按全部路由核对过）：/export…、/xxx/import/template、/download、文件后缀。
  // 不能宽到只要带 template 就算 ——「权限模板」「邮件模板」「提单模板」都是普通页面，会被误判成下载而不显示。
  function looksLikeDownload(url) {
    var path = String(url || '').split('#')[0].split('?')[0];
    return /(^|\/)(export[\w.]*|download|downloads(?=\/))(\/|$)/i.test(path)
        || /import\/template(\/|$)/i.test(path)
        || /\.(xlsx?|csv|pdf|zip|exe|msi|crx|docx?|json)$/i.test(path);
  }

  // 「人点了」的标记放在捕获阶段：按钮自己的 onclick 先于冒泡到 document 的监听执行，放冒泡阶段时按钮里发的请求已经发出去了，认不出来
  document.addEventListener('click', function (e) {
    if (!optedOut(e.target) && actionable(e.target)) { lastUser = Date.now(); }
  }, true);
  document.addEventListener('keydown', function (e) {
    if ((e.key === 'Enter' || e.key === ' ') && !optedOut(e.target) && actionable(e.target)) { lastUser = Date.now(); }
  }, true);
  document.addEventListener('change', function (e) {          // 下拉真的选了一项 / 勾选框真的勾了 → 算「人点了」
    var t = e.target;
    if (t && !optedOut(t) && (t.tagName === 'SELECT' || (t.tagName === 'INPUT' && /^(checkbox|radio|file)$/i.test(t.type)))) { lastUser = Date.now(); }
  }, true);

  // ① 点链接跳页
  document.addEventListener('click', function (e) {
    // ★ 2026-10-20 现场：在终端浮窗里点一下，终端自己的轮询请求被当成「人点出来的请求」→ 弹出全屏「正在加载」遮罩把页面锁住。
    //   点在 data-no-loading 区域里（终端 / 网页浮窗）不算「人点了按钮」。
    if (optedOut(e.target)) return;
    // ★ 2026-10-20 现场（路由器监控「OpenClash 运行日志」窗口：只是点一下窗口就弹「正在加载」锁住页面）：
    //   原来页面上任何地方点一下都算「人点了」，之后 1 秒内页面自己的定时刷新（日志 / 流量每秒拉一次）就被当成点出来的请求。
    //   现在只有点在真正能操作的东西上（按钮、链接、下拉、勾选框……）才算；点空白处 / 文字 / 窗口本身不算。
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target && e.target.closest ? e.target.closest('a[href]') : null;
    if (!a || optedOut(a)) return;
    if (a.target && a.target !== '_self') return;
    if (a.hasAttribute('download') || a.hasAttribute('data-bs-toggle')) return;
    var raw = a.getAttribute('href') || '';
    if (!raw || raw.charAt(0) === '#' || /^(javascript:|mailto:|tel:)/i.test(raw)) return;
    var u; try { u = new URL(a.href, location.href); } catch (x) { return; }
    if (u.origin !== location.origin) return;
    if (u.pathname === location.pathname && u.search === location.search && u.hash) return;
    if (looksLikeDownload(u.pathname + u.search)) return;
    // 等本次点击的所有处理器都跑完再看：别的脚本若拦下了跳转（preventDefault），就不显示
    setTimeout(function () { if (!e.defaultPrevented) showForNav(); }, 0);
  }, false);

  // ② 提交表单
  document.addEventListener('submit', function (e) {
    if (!optedOut(e.target)) { lastUser = Date.now(); }
    var f = e.target;
    setTimeout(function () {
      if (e.defaultPrevented || !f || optedOut(f)) return;   // 校验没过 / confirm 取消 / 脚本改走异步
      if (f.target && f.target !== '_self') return;
      if (looksLikeDownload(f.getAttribute('action') || '')) return;
      showForNav();
    }, 0);
  }, false);

  // ③ 点了按钮之后发起的后台请求
  function begin() { inflight++; show(AJAX_DELAY); }
  function end() { inflight = Math.max(0, inflight - 1); if (!inflight && !leaving) hide(); }
  // ★ 2026-10-20 页面自己定时刷新的地址（30 秒内有过一次「不是人点出来的」请求）一律不算：哪怕刚好在点按钮后 1 秒内发出也不弹遮罩
  var auto = {};
  function byUser(url) {
    var k = String(url || '').split('#')[0].split('?')[0], now = Date.now();
    if (now - lastUser >= USER_WINDOW) { auto[k] = now; return false; }
    return !(auto[k] && now - auto[k] < 30000);
  }

  if (window.fetch) {
    var _fetch = window.fetch;
    window.fetch = function (input) {
      var mine = byUser(typeof input === 'string' ? input : (input && input.url) || '');
      if (mine) begin();
      var p = _fetch.apply(this, arguments);
      if (mine) p.then(end, end);
      return p;
    };
  }
  if (window.XMLHttpRequest) {
    var _open = XMLHttpRequest.prototype.open, _send = XMLHttpRequest.prototype.send;
    XMLHttpRequest.prototype.open = function (m, u) { this._plUrl = u; return _open.apply(this, arguments); };
    XMLHttpRequest.prototype.send = function () {
      if (byUser(this._plUrl || '')) {
        begin();
        this.addEventListener('loadend', end);
      }
      return _send.apply(this, arguments);
    };
  }

  // 后退回到本页（浏览器从缓存里直接恢复页面，不会重新执行脚本）→ 收起
  window.addEventListener('pageshow', function () { inflight = 0; hide(); });
})();
