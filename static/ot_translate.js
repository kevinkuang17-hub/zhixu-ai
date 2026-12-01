/* 全站「选中文字翻译」（2026-10-12「系统翻译可以加上 DeepL」）：
 * 在任何页面（邮件、询盘、客户沟通、报表…）用鼠标 / 手指选中一段文字 → 旁边出现「译」按钮 → 点它就地显示译文（中文 → 英文，其他 → 中文）。
 * 走 /api/mt：按「系统设置 → AI → 翻译引擎」用 DeepL 或 AI。输入框里的文字不弹（不打扰输入）。不想要可以在译文框里点「关闭此功能」。 */
(function () {
  'use strict';
  try { if (localStorage.getItem('ot_mt_off') === '1') { return; } } catch (e) { /* 无痕模式 */ }
  var btn = null, pop = null, curText = '';
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function css() {
    if (document.getElementById('otMtCss')) { return; }
    var st = document.createElement('style'); st.id = 'otMtCss';
    st.textContent = '.ot-mt-btn{position:absolute;z-index:2000;border:0;border-radius:8px;padding:3px 9px;font-size:13px;background:var(--primary,#2563eb);color:#fff;box-shadow:0 4px 14px rgba(0,0,0,.18);cursor:pointer}'
      + '.ot-mt-pop{position:absolute;z-index:2001;max-width:min(460px,92vw);background:var(--surface,#fff);color:var(--ink,#111);border:1px solid var(--border,#ddd);border-radius:12px;box-shadow:0 10px 30px rgba(0,0,0,.18);padding:10px 12px;font-size:14px;line-height:1.6}'
      + '.ot-mt-pop .t{white-space:pre-wrap;word-break:break-word;max-height:50vh;overflow:auto}.ot-mt-pop .f{display:flex;gap:8px;align-items:center;margin-top:8px;font-size:12px;color:var(--ink-soft,#666)}'
      + '.ot-mt-pop .f a,.ot-mt-pop .f button{font-size:12px;border:0;background:none;color:var(--primary,#2563eb);cursor:pointer;padding:0}';
    document.head.appendChild(st);
  }
  function hideAll() { if (btn) { btn.remove(); btn = null; } if (pop) { pop.remove(); pop = null; } }
  function selText() {
    var s = window.getSelection && window.getSelection();
    if (!s || s.isCollapsed || !s.rangeCount) { return null; }
    var t = String(s).trim();
    if (t.length < 2 || t.length > 3000) { return null; }
    var node = s.anchorNode && (s.anchorNode.nodeType === 1 ? s.anchorNode : s.anchorNode.parentElement);
    if (!node || node.closest('input,textarea,select,[contenteditable="true"],#sidebar,.sidebar,.topbar,.ot-mt-pop,.ot-mt-btn,.modal-header,nav')) { return null; }
    if (/^[\d\s.,:;/\\\-+%()#]+$/.test(t)) { return null; }      // 纯数字 / 编号不翻
    return { text: t, rect: s.getRangeAt(0).getBoundingClientRect() };
  }
  function place(el, rect, below) {
    var x = rect.left + window.scrollX, y = (below ? rect.bottom + 8 : rect.top - 34) + window.scrollY;
    if (y < window.scrollY + 4) { y = rect.bottom + 8 + window.scrollY; }
    el.style.left = Math.max(8, Math.min(x, window.scrollX + document.documentElement.clientWidth - el.offsetWidth - 8)) + 'px';
    el.style.top = y + 'px';
  }
  function show() {
    var s = selText();
    if (!s) { return; }
    css(); hideAll(); curText = s.text;
    btn = document.createElement('button'); btn.type = 'button'; btn.className = 'ot-mt-btn'; btn.textContent = '译 翻译';
    btn.setAttribute('data-std-icon', 'off');
    document.body.appendChild(btn); place(btn, s.rect, false);
    btn.addEventListener('mousedown', function (e) { e.preventDefault(); });
    btn.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      var r = btn.getBoundingClientRect(); btn.remove(); btn = null;
      pop = document.createElement('div'); pop.className = 'ot-mt-pop'; pop.innerHTML = '<div class="t">翻译中…</div>';
      document.body.appendChild(pop); place(pop, r, true);
      fetch('/api/mt', { method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json', 'Accept': 'application/json' }, body: JSON.stringify({ text: curText }) })
        .then(function (x) { return x.json(); }).then(function (d) {
          if (!pop) { return; }
          pop.innerHTML = '<div class="t">' + esc(d.ok ? d.text : ('翻译失败：' + (d.error || ''))) + '</div><div class="f"><span>' + esc(d.engine ? d.engine + ' 翻译' : '') + '</span>'
            + (d.ok ? '<button type="button" data-act="copy">复制</button>' : '') + '<span style="flex:1"></span><button type="button" data-act="off">关闭此功能</button><button type="button" data-act="x">关闭</button></div>';
          pop.querySelectorAll('[data-act]').forEach(function (b) {
            b.onclick = function () {
              if (b.dataset.act === 'copy') { try { navigator.clipboard.writeText(d.text); b.textContent = '已复制'; } catch (e2) { /* 不支持就算了 */ } return; }
              if (b.dataset.act === 'off') { try { localStorage.setItem('ot_mt_off', '1'); } catch (e3) { /* */ } }
              hideAll();
            };
          });
        }).catch(function () { if (pop) { pop.innerHTML = '<div class="t">网络错误，稍后再试</div>'; } });
    });
  }
  document.addEventListener('mouseup', function (e) { if (e.target.closest && e.target.closest('.ot-mt-pop,.ot-mt-btn')) { return; } setTimeout(show, 10); });
  document.addEventListener('touchend', function () { setTimeout(show, 350); });
  document.addEventListener('mousedown', function (e) { if (!(e.target.closest && e.target.closest('.ot-mt-pop,.ot-mt-btn'))) { hideAll(); } });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { hideAll(); } });
  window.addEventListener('scroll', function () { if (btn) { hideAll(); } }, true);
})();
