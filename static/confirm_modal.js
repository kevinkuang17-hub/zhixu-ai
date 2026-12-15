/* 全局确认框 —— 2026-09-21 现场："这个弹窗怎么没有匹配原先设计的弹窗；弹窗颜色要跟主题匹配"。
 *
 * 系统里有 228 处用的是浏览器原生 confirm()（标题写着"xxx 显示"，样式跟系统完全不搭）。
 * 原生 confirm 会**阻塞**等你点，自己画的弹窗做不到阻塞，所以用「先拦下、确认后重放」：
 *   ① 捕获阶段记住你刚点的元素 / 刚提交的表单；
 *   ② 页面代码调 confirm(msg) 时：弹系统样式的确认框，并返回 false（先拦下这次操作）；
 *   ③ 点「确定」→ 把同一个操作重放一遍（再点一次那个元素 / 再提交一次那个表单），
 *      重放期间 confirm 直接返回 true，于是原来的代码照常往下走。
 *   不是用户点击触发的（定时器、异步回调里弹的）→ 拿不到可重放的操作 → 退回原生 confirm，
 *   绝不出现"点了确定却没反应"。
 * 删除 / 清空 / 停用 / 吊销 这类不可逆操作，「确定」是红色按钮。颜色跟主题变量走。
 */
(function () {
  if (window.__crmConfirm) return;
  window.__crmConfirm = true;
  var nativeConfirm = window.confirm.bind(window);
  var lastEv = null, bypass = false, modal = null, onOk = null;

  // live：只在"这次点击 / 提交的处理过程中"有效，处理完（下一个任务）立即失效。
  //   不能按时间判断 —— "点按钮 → 发请求 → 回来再 confirm"若被当成可重放，
  //   重放会再发请求、回来再弹，无限循环。异步里弹的一律走原生 confirm。
  function mark(ev) { lastEv = ev; ev.live = true; setTimeout(function () { ev.live = false; }, 0); }
  document.addEventListener('click', function (e) { mark({ type: 'click', el: e.target }); }, true);
  document.addEventListener('submit', function (e) {
    mark({ type: 'submit', form: e.target, submitter: e.submitter || null });
  }, true);

  var DANGER = /删除|清空|停用|吊销|锁定|作废|撤销|覆盖|不可恢复|永久|移出|解绑|重置/;

  function build() {
    if (modal) return modal;
    var box = document.createElement('div');
    box.className = 'modal fade zx-sys-modal zx-kind-question';
    box.id = 'crmConfirm';
    box.tabIndex = -1;
    box.setAttribute('aria-hidden', 'true');
    box.innerHTML =
      '<div class="modal-dialog modal-dialog-centered"><div class="modal-content">' +
      '<div class="modal-header"><h6 class="modal-title d-flex align-items-center"><span class="zx-m-badge" id="crmConfirmBadge">💬</span><span>请确认</span></h6>' +
      // ★ 2026-10-08「弹窗要有复制功能」：确认框也带「复制」
      '<div class="ms-auto d-flex align-items-center gap-2"><button type="button" class="btn btn-sm" id="crmConfirmCopy" title="把弹窗内容连同页面地址、时间一起复制走"><i class="bi bi-clipboard"></i> 复制</button>' +
      '<button type="button" class="btn-close btn-sm" data-bs-dismiss="modal" aria-label="关闭"></button></div></div>' +
      '<div class="modal-body"><div class="d-flex align-items-start gap-2">' +
      '<i class="bi bi-exclamation-triangle-fill mt-1 flex-shrink-0" id="crmConfirmIcon" style="font-size:17px"></i>' +
      '<div class="flash-msg flex-grow-1" id="crmConfirmMsg" style="white-space:pre-wrap"></div></div></div>' +
      '<div class="modal-footer">' +
      '<button type="button" class="btn btn-outline-secondary btn-sm" data-bs-dismiss="modal">取消</button>' +
      '<button type="button" class="btn btn-primary btn-sm" id="crmConfirmOk">确定</button></div>' +
      '</div></div>';
    document.body.appendChild(box);
    if (window.otCopyBtn) { window.otCopyBtn(box.querySelector('#crmConfirmCopy'), function () { return box.querySelector('#crmConfirmMsg').textContent; }); }
    box.querySelector('#crmConfirmOk').addEventListener('click', function () {
      var f = onOk; onOk = null;
      modal.hide();
      if (f) setTimeout(f, 0);           // 等弹窗开始收起再重放，避免重放出的新弹窗与它叠在一起
    });
    box.addEventListener('shown.bs.modal', function () {
      var b = box.querySelector('#crmConfirmOk'); if (b) b.focus();
    });
    modal = new window.bootstrap.Modal(box);
    return modal;
  }

  function show(msg, ok) {
    var m = build(), box = document.getElementById('crmConfirm');
    var danger = DANGER.test(msg);
    box.classList.toggle('zx-kind-danger', danger);
    box.classList.toggle('zx-kind-question', !danger);
    var bdg = box.querySelector('#crmConfirmBadge');
    if (bdg) bdg.textContent = danger ? '🛡️' : '💬';
    box.querySelector('#crmConfirmMsg').textContent = msg;       // textContent：不当 HTML 解析
    var okBtn = box.querySelector('#crmConfirmOk');
    okBtn.className = 'btn btn-sm ' + (danger ? 'btn-danger' : 'btn-primary');
    okBtn.textContent = danger ? '确定执行' : '确定';
    var ic = box.querySelector('#crmConfirmIcon');
    ic.className = 'bi mt-1 flex-shrink-0 ' + (danger ? 'bi-exclamation-octagon-fill' : 'bi-question-circle-fill');
    ic.style.color = danger ? '#c0392b' : 'var(--primary)';
    onOk = ok;
    m.show();
  }

  function replay(ev) {
    bypass = true;
    try {
      if (ev.type === 'submit') {
        if (!ev.form.isConnected) return;
        if (ev.form.requestSubmit) {
          var sb = ev.submitter && ev.submitter.form === ev.form ? ev.submitter : undefined;
          ev.form.requestSubmit(sb);
        } else { ev.form.submit(); }
      } else {
        var el = ev.el && ev.el.closest ? (ev.el.closest('button, a, input, label, [onclick]') || ev.el) : ev.el;
        if (el && el.isConnected) el.click();
      }
    } finally { bypass = false; }
  }

  window.confirm = function (msg) {
    if (bypass) return true;
    var ev = lastEv;
    // 不是用户刚刚点击 / 提交触发的，或页面没加载 Bootstrap —— 退回原生，保证行为不变
    if (!ev || !ev.live || !window.bootstrap || !window.bootstrap.Modal) return nativeConfirm(msg);
    lastEv = null;
    show(String(msg == null ? '' : msg), function () { replay(ev); });
    return false;
  };
})();

/* 弹窗拖动（全局）—— 2026-09-21 现场："弹窗需要可以使用鼠标拖动"。
 * 按住标题栏拖（标题栏上的按钮照常点）；拖动范围限制在窗口内；关掉后下次打开回到居中。 */
(function () {
  if (window.__crmModalDrag) return;
  window.__crmModalDrag = true;
  var drag = null;
  document.addEventListener('mousedown', function (e) {
    if (e.button !== 0 || !e.target.closest) return;
    var h = e.target.closest('.modal-header');
    if (!h || e.target.closest('button, a, input, select, textarea, label, .btn-close')) return;
    var dlg = h.closest('.modal-dialog'); if (!dlg) return;
    var m = /translate\(([-\d.]+)px,\s*([-\d.]+)px\)/.exec(dlg.style.transform || '');
    var r = dlg.getBoundingClientRect();
    drag = { dlg: dlg, x: e.clientX, y: e.clientY, ox: m ? +m[1] : 0, oy: m ? +m[2] : 0, w: r.width, l: r.left - (m ? +m[1] : 0), t: r.top - (m ? +m[2] : 0) };
    e.preventDefault();
  });
  document.addEventListener('mousemove', function (e) {
    if (!drag) return;
    var dx = drag.ox + e.clientX - drag.x, dy = drag.oy + e.clientY - drag.y;
    // 至少留 80px 在窗口里、标题栏不跑出顶部，免得拖丢了找不回来
    dx = Math.max(-drag.l - drag.w + 80, Math.min(window.innerWidth - drag.l - 80, dx));
    dy = Math.max(-drag.t, Math.min(window.innerHeight - drag.t - 40, dy));
    drag.dlg.style.transform = 'translate(' + dx + 'px,' + dy + 'px)';
  });
  document.addEventListener('mouseup', function () { drag = null; });
  document.addEventListener('hidden.bs.modal', function (e) {
    var d = e.target && e.target.querySelector && e.target.querySelector('.modal-dialog');
    if (d) d.style.transform = '';
  });
})();
