/* ★ 2026-11-09 网页自带拼音输入（语文默写「拼音打字」）：电脑锁屏打开的网页里系统输入法常常弹不出来 / 切不了，
   所以页面自己带一个：屏幕拼音键盘（触屏、鼠标都能点）+ 实体键盘直接打拼音，上面一排候选词，点一下 / 按数字选。
   全拼 beijing、简拼 bj、打一半 beij、一整句按音节一个个选；空格 = 第一个；退格先删拼音；回车 = 提交。
   字库 /static/lq_pinyin.json（和电脑锁屏 pinyin_ime_data 同一份：3 万常用词 + 7 千常用字），第一次用才下载。
   系统输入法要是能用，照样能用（正在用系统输入法打字时这里不抢键）。
   用法：LqPinyin.attach(inputEl, containerEl, {onEnter: fn}) → {destroy()} */
(function () {
  var D = null, KEYS = null, loading = null;
  function load() {
    if (D) { return Promise.resolve(D); }
    if (!loading) {
      loading = fetch('/static/lq_pinyin.json').then(function (r) { return r.json(); }).then(function (j) {
        D = j || {}; KEYS = Object.keys(D).filter(function (k) { return k.charAt(0) !== '#'; }).sort(); return D;
      }).catch(function () { D = {}; KEYS = []; return D; });
    }
    return loading;
  }
  function lb(a, x) { var lo = 0, hi = a.length; while (lo < hi) { var m = (lo + hi) >> 1; if (a[m] < x) { lo = m + 1; } else { hi = m; } } return lo; }
  function cands(buf) {
    buf = String(buf || '').toLowerCase().replace(/[^a-z]/g, '');
    if (!buf || !D) { return []; }
    var out = [], seen = {};
    function add(ws, n) { ws.forEach(function (w) { if (w && !seen[w] && out.length < 48) { seen[w] = 1; out.push([w, n]); } }); }
    add((D[buf] || '').split(' '), buf.length);
    if (buf.length >= 2) { add((D['#' + buf] || '').split(' '), buf.length); }
    if (buf.length >= 2 && out.length < 48) {
      var i = lb(KEYS, buf), more = [];
      while (i < KEYS.length && KEYS[i].indexOf(buf) === 0 && more.length < 300) { if (KEYS[i] !== buf) { more.push(KEYS[i]); } i++; }
      more.sort(function (a, b) { return a.length - b.length; });
      more.slice(0, 40).forEach(function (k) { add(D[k].split(' ').slice(0, 2), buf.length); });
    }
    for (var j = buf.length - 1; j > 0; j--) { if (D[buf.slice(0, j)]) { add(D[buf.slice(0, j)].split(' '), j); break; } }
    return out;
  }
  function el(tag, cls, txt) { var e = document.createElement(tag); if (cls) { e.className = cls; } if (txt != null) { e.textContent = txt; } return e; }
  var CSS = '.lqpy{margin:10px auto 0;max-width:760px;background:#F4F7FB;border-radius:14px;padding:10px;user-select:none}' +
    '.lqpy .top{display:flex;gap:6px;align-items:center;min-height:46px;flex-wrap:wrap}' +
    '.lqpy .buf{background:#FFF6D9;color:#8A5A00;font-weight:700;font-size:20px;border-radius:8px;padding:4px 10px;min-width:80px}' +
    '.lqpy .c{border:0;background:#E8F1FF;border-radius:8px;font-size:24px;padding:4px 12px;cursor:pointer}.lqpy .c:hover{background:#D6E4F5}' +
    '.lqpy .row{display:flex;justify-content:center;gap:5px;margin-top:6px}' +
    '.lqpy .k{border:0;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.15);border-radius:8px;font-size:20px;font-weight:700;min-width:44px;height:46px;cursor:pointer}' +
    '.lqpy .k:active{background:#D6E4F5}.lqpy .k.red{color:#D14343;background:#FCE4E4}.lqpy .k.wide{min-width:180px;font-size:16px}.lqpy .tip{color:#7A8699;font-size:15px}';
  function attach(input, box, opt) {
    opt = opt || {};
    if (!document.getElementById('lqpyCss')) { var st = el('style'); st.id = 'lqpyCss'; st.textContent = CSS; document.head.appendChild(st); }
    var buf = '', page = 0, PER = 8, list = [];
    var pad = el('div', 'lqpy'), top = el('div', 'top'), bl = el('span', 'buf', '拼音'), cb = el('span');
    cb.style.cssText = 'display:flex;gap:6px;flex-wrap:wrap';
    top.appendChild(bl); top.appendChild(cb); pad.appendChild(top);
    function key(t, fn, cls) { var b = el('button', 'k' + (cls ? ' ' + cls : ''), t); b.type = 'button';
      b.addEventListener('mousedown', function (e) { e.preventDefault(); }); b.onclick = function () { fn(); input.focus(); }; return b; }
    ['qwertyuiop', 'asdfghjkl', 'zxcvbnm'].forEach(function (r, ri) {
      var row = el('div', 'row');
      r.split('').forEach(function (ch) { row.appendChild(key(ch, function () { type(ch); })); });
      if (ri === 2) { row.appendChild(key('⌫', back, 'red')); }
      pad.appendChild(row);
    });
    var r4 = el('div', 'row');
    r4.appendChild(key('空格（选第一个）', space, 'wide'));
    r4.appendChild(key('清空', function () { buf = ''; input.value = ''; draw(); }, 'red'));
    pad.appendChild(r4);
    box.appendChild(pad);
    function ins(s) {
      var a = input.selectionStart == null ? input.value.length : input.selectionStart, b = input.selectionEnd == null ? a : input.selectionEnd;
      input.value = input.value.slice(0, a) + s + input.value.slice(b);
      try { input.setSelectionRange(a + s.length, a + s.length); } catch (e) { /* 忽略 */ }
      input.dispatchEvent(new Event('input', { bubbles: true }));
    }
    function type(ch) { buf = (buf + ch).slice(0, 30); page = 0; load().then(draw); }
    function back() {
      if (buf) { buf = buf.slice(0, -1); page = 0; draw(); return; }
      var a = input.selectionStart == null ? input.value.length : input.selectionStart;
      if (a > 0) { input.value = input.value.slice(0, a - 1) + input.value.slice(a); try { input.setSelectionRange(a - 1, a - 1); } catch (e) { /* 忽略 */ } }
    }
    function pick(i) { var c = list[page * PER + i]; if (!c) { return; } ins(c[0]); buf = buf.slice(c[1]); page = 0; draw(); }
    function space() { if (list.length) { pick(0); } }
    function draw() {
      bl.textContent = buf || '拼音';
      cb.innerHTML = '';
      list = buf ? cands(buf) : [];
      var pg = list.slice(page * PER, (page + 1) * PER);
      if (buf && !pg.length) { cb.appendChild(el('span', 'tip', D ? '没有这个拼音，按退格改一改' : '字库加载中…')); }
      pg.forEach(function (c, i) {
        var b = el('button', 'c', (i + 1) + ' ' + c[0]); b.type = 'button';
        b.addEventListener('mousedown', function (e) { e.preventDefault(); }); b.onclick = function () { pick(i); input.focus(); }; cb.appendChild(b);
      });
      if (page > 0) { cb.appendChild(key('◀', function () { page--; draw(); })); }
      if ((page + 1) * PER < list.length) { cb.appendChild(key('▶', function () { page++; draw(); })); }
    }
    function onKey(e) {
      if (e.isComposing || e.key === 'Process' || e.ctrlKey || e.metaKey || e.altKey) { return; }   // 系统输入法正在打字：不抢
      var k = e.key;
      if (/^[a-zA-Z]$/.test(k)) { e.preventDefault(); type(k.toLowerCase()); return; }
      if (!buf) { if (k === 'Enter' && opt.onEnter) { e.preventDefault(); opt.onEnter(); } return; }
      if (k === 'Backspace') { e.preventDefault(); back(); } else if (k === ' ') { e.preventDefault(); space(); }
      else if (/^[1-8]$/.test(k)) { e.preventDefault(); pick(+k - 1); } else if (k === 'Escape') { e.preventDefault(); buf = ''; draw(); }
      else if (k === 'Enter') { e.preventDefault(); space(); }
      else if ((k === 'PageDown' || k === '=' || k === 'ArrowRight') && (page + 1) * PER < list.length) { e.preventDefault(); page++; draw(); }
      else if ((k === 'PageUp' || k === '-' || k === 'ArrowLeft') && page > 0) { e.preventDefault(); page--; draw(); }
    }
    input.addEventListener('keydown', onKey);
    load(); draw();
    return { destroy: function () { input.removeEventListener('keydown', onKey); if (pad.parentNode) { pad.parentNode.removeChild(pad); } }, pending: function () { return buf; } };
  }
  window.LqPinyin = { attach: attach, load: load, cands: function (b) { return cands(b); } };
})();
