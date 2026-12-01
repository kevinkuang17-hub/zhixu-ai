/* ★ 2026-09-28 现场截图：「地区需要可以支持下拉选择」—— 全局：带 data-region-picker 的输入框前面加 省 / 市 / 区县 三级下拉，
   选完写回输入框（「江西省 南昌市 东湖区」，和地区默认课本的匹配口径一致：去空格后按开头匹配）；输入框仍可手填（乡镇、学校等）。
   数据：static/vendor/china_pca.json（china-division，MIT），首次用到才加载。 */
(function () {
  var DATA = null, WAIT = [];
  var SKIP = { '市辖区': 1, '县': 1, '省直辖县级行政区划': 1, '自治区直辖县级行政区划': 1 };
  function load(cb) {
    if (DATA) { cb(DATA); return; }
    WAIT.push(cb);
    if (WAIT.length > 1) { return; }
    var tag = document.querySelector('script[data-region-src]');
    var src = tag ? tag.getAttribute('data-region-src') : '/static/vendor/china_pca.json';
    fetch(src).then(function (r) { return r.json(); }).then(function (d) { DATA = d; WAIT.splice(0).forEach(function (f) { f(d); }); })
      .catch(function () { WAIT.splice(0); });
  }
  function opt(sel, list, ph) {
    sel.innerHTML = '';
    var o = document.createElement('option'); o.value = ''; o.textContent = ph; sel.appendChild(o);
    list.forEach(function (x) { var p = document.createElement('option'); p.value = x; p.textContent = x; sel.appendChild(p); });
    sel.disabled = !list.length;
  }
  function init(inp) {
    if (inp._rp) { return; }
    inp._rp = true;
    var box = document.createElement('div');
    box.className = 'd-flex gap-1 mb-1 flex-wrap';
    var sp = document.createElement('select'), sc = document.createElement('select'), sa = document.createElement('select');
    [sp, sc, sa].forEach(function (s) { s.className = 'form-select form-select-sm'; s.style.width = 'auto'; s.style.minWidth = '7em'; if (inp.disabled) { s.disabled = true; } box.appendChild(s); });
    inp.parentNode.insertBefore(box, inp);
    function cities(p) { return p && DATA[p] ? Object.keys(DATA[p]) : []; }
    function areas(p, c) { return p && c && DATA[p] && DATA[p][c] ? DATA[p][c] : []; }
    function write() {
      var parts = [sp.value, SKIP[sc.value] ? '' : sc.value, sa.value].filter(function (x) { return x; });
      var rest = inp.value.split(/\s+/).filter(function (x) { return x && !known(x); });   // 手填的乡镇 / 学校留着
      inp.value = parts.concat(rest).join(' ');
      inp.dispatchEvent(new Event('change', { bubbles: true }));
    }
    function known(x) {
      if (DATA[x]) { return true; }
      for (var p in DATA) { if (DATA[p][x]) { return true; } for (var c in DATA[p]) { if (DATA[p][c].indexOf(x) >= 0) { return true; } } }
      return false;
    }
    load(function () {
      opt(sp, Object.keys(DATA), '省'); opt(sc, [], '市'); opt(sa, [], '区县');
      var v = inp.value.replace(/\s+/g, '');
      var p = Object.keys(DATA).filter(function (x) { return v.indexOf(x) === 0; })[0];
      if (p) {
        sp.value = p; opt(sc, cities(p), '市');
        var rest = v.slice(p.length);
        var c = cities(p).filter(function (x) { return rest.indexOf(x) === 0 && !SKIP[x]; })[0] ||
          cities(p).filter(function (x) { return SKIP[x] && areas(p, x).some(function (a) { return rest.indexOf(a) === 0; }); })[0];
        if (c) {
          sc.value = c; opt(sa, areas(p, c), '区县');
          var r2 = SKIP[c] ? rest : rest.slice(c.length);
          var a = areas(p, c).filter(function (x) { return r2.indexOf(x) === 0; })[0];
          if (a) { sa.value = a; }
        }
      }
    });
    sp.addEventListener('change', function () { opt(sc, cities(sp.value), '市'); opt(sa, [], '区县'); write(); });
    sc.addEventListener('change', function () { opt(sa, areas(sp.value, sc.value), '区县'); write(); });
    sa.addEventListener('change', write);
  }
  function scan(root) { (root.querySelectorAll ? root.querySelectorAll('input[data-region-picker]') : []).forEach(init); }
  document.addEventListener('DOMContentLoaded', function () {
    scan(document);
    if (window.MutationObserver) {                          // 设备页「加一个答题成员」是动态加的行
      new MutationObserver(function (ms) { ms.forEach(function (m) { m.addedNodes.forEach(function (n) { if (n.nodeType === 1) { if (n.matches && n.matches('input[data-region-picker]')) { init(n); } scan(n); } }); }); })
        .observe(document.body, { childList: true, subtree: true });
    }
  });
})();
