/* 保存后停在原处（2026-09-22 现场："改的内容在页面最下面，保存后又回到页面顶部 —— 正常应该定位在更改的地方"）。
 *
 * 保存 = 提交表单 → 后台处理完跳回页面 → 浏览器从顶部开始显示。这里在提交前记下"哪个表单 / 哪张卡片 / 在屏幕什么位置"，
 * 跳回**同一页面**后（1 分钟内）把那张卡片滚回原来的屏幕位置，并短暂高亮，让人知道刚保存的是哪一块。
 *   · 跳到了别的页面（比如保存后进详情页）、网址本身带 #锚点 的：不插手
 *   · 设置页这类会切页签、卡片重新排版的页面：等页签和排版就绪后再定位（多试几次）
 *   · 表单在弹窗里：弹窗跳回后已关，回到打开弹窗时的滚动位置
 */
(function () {
  if (window.__keepScroll) return;
  window.__keepScroll = true;
  var KEY = 'crm-keep-scroll';

  function txt(el) { return ((el && (el.innerText || el.textContent)) || '').replace(/\s+/g, ' ').trim().slice(0, 60); }
  function describe(form) {
    var card = form.closest('.card, .settings-sec, section, .modal');
    var inModal = !!form.closest('.modal');
    var head = card && !inModal ? card.querySelector(':scope > .card-header, h5, h6') : null;
    var all = Array.prototype.slice.call(document.querySelectorAll('form'));
    return {
      path: location.pathname + location.search, t: Date.now(), y: window.scrollY,
      modal: inModal, formId: form.id || '', action: form.getAttribute('action') || '',
      kind: (form.querySelector('input[name="kind"], input[name="act"], input[name="action"]') || {}).value || '',
      head: txt(head), idx: all.indexOf(form),
      top: card && !inModal ? Math.round(card.getBoundingClientRect().top) : null,
      tab: (document.querySelector('#settingsTabs .nav-link.active, #secTabs .nav-link.active') || {}).textContent || ''
    };
  }
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (!f || !f.tagName || f.tagName !== 'FORM') return;
    if ((f.getAttribute('method') || 'get').toLowerCase() !== 'post') return;
    if (f.target && f.target !== '_self') return;
    try { sessionStorage.setItem(KEY, JSON.stringify(describe(f))); } catch (err) {}
  }, true);

  function findTarget(s) {
    var forms = Array.prototype.slice.call(document.querySelectorAll('form'));
    var f = null;
    if (s.formId) f = document.getElementById(s.formId);
    if (!f && s.kind) f = forms.filter(function (x) {
      var k = x.querySelector('input[name="kind"], input[name="act"], input[name="action"]');
      return k && k.value === s.kind && (x.getAttribute('action') || '') === s.action;
    })[0];
    if (!f && s.head) {                                        // 按卡片标题找
      var hs = Array.prototype.slice.call(document.querySelectorAll('.card > .card-header, .card h5, .card h6'));
      var h = hs.filter(function (x) { return txt(x) === s.head; })[0];
      if (h) return h.closest('.card');
    }
    if (!f && s.idx >= 0 && forms[s.idx] && (forms[s.idx].getAttribute('action') || '') === s.action) f = forms[s.idx];
    return f ? (f.closest('.card') || f) : null;
  }
  function visible(el) { var r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0; }
  function restore() {
    var s;
    try { s = JSON.parse(sessionStorage.getItem(KEY) || 'null'); } catch (e) { s = null; }
    if (!s) return;
    if (Date.now() - s.t > 60000 || s.path.split('?')[0] !== location.pathname || location.hash) {
      try { sessionStorage.removeItem(KEY); } catch (e) {}
      return;
    }
    if (s.tab) {                                               // 设置页：先回到保存时的页签
      var tb = Array.prototype.filter.call(document.querySelectorAll('#settingsTabs .nav-link, #secTabs .nav-link'),
        function (a) { return a.textContent === s.tab && !a.classList.contains('active'); })[0];
      if (tb) tb.click();
    }
    var tries = 0;
    (function go() {
      tries++;
      var el = s.modal ? null : findTarget(s);
      if (el && visible(el)) {
        var want = (s.top != null && s.top > 60 && s.top < window.innerHeight - 80) ? s.top : 110;
        window.scrollTo({top: window.scrollY + el.getBoundingClientRect().top - want});
        if (tries >= 3) {                                      // 排版稳定后高亮一下
          el.classList.add('ks-flash'); setTimeout(function () { el.classList.remove('ks-flash'); }, 1800);
          try { sessionStorage.removeItem(KEY); } catch (e) {}
          return;
        }
      } else if (!el && (s.modal || tries >= 3)) {
        window.scrollTo({top: s.y});                           // 找不到那块了（或在弹窗里保存的）：回到原来的滚动位置
        if (tries >= 3) { try { sessionStorage.removeItem(KEY); } catch (e) {} return; }
      }
      if (tries < 6) setTimeout(go, tries < 3 ? 250 : 400);    // 页签切换、瀑布流排版、异步内容都要一点时间
      else { try { sessionStorage.removeItem(KEY); } catch (e) {} }
    })();
  }
  if (document.readyState === 'complete') restore(); else window.addEventListener('load', restore);
})();
