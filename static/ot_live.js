/* 页面实时更新（标准件，2026-10-13）
 * 现场：「组织架构改了信息，马上到花名册那边打开第一次没信息，关了再开才有 —— 需要实时更新，打开马上刷新」。
 * 用法：服务端数据变了调 live_bump('主题')（人员资料已自动：Employee / User 一落库就 bump 'person'）；
 *       页面里 OT_LIVE.watch('person', '{{ 当前版本号 }}')。
 * 切回这个标签页 / 窗口获得焦点 / 每 20 秒（页面可见时）比一次版本号，变了就刷新页面；
 * 正开着弹窗（在填表）时不打断，等弹窗关了再刷新。同一浏览器其它标签页保存后通过 BroadcastChannel 立刻通知。 */
(function () {
  if (window.OT_LIVE) { return; }
  var topics = {}, busy = false, pending = false, bc = null;
  try { bc = new BroadcastChannel('ot-live'); } catch (e) { bc = null; }
  function modalOpen() { return !!document.querySelector('.modal.show'); }
  function reload() {
    if (modalOpen()) {
      if (!pending) {
        pending = true;
        if (window.otToast) { window.otToast('资料已在别处更新，关闭弹窗后自动刷新', 'info', 3000); }
        document.addEventListener('hidden.bs.modal', function h() { if (!modalOpen()) { document.removeEventListener('hidden.bs.modal', h); location.reload(); } });
      }
      return;
    }
    try { sessionStorage.setItem('ot_live_reloaded', '1'); } catch (e) { /* 无痕模式 */ }
    location.reload();
  }
  function check() {
    var keys = Object.keys(topics);
    if (!keys.length || busy || document.hidden) { return; }
    busy = true;
    fetch('/api/live/ver?topics=' + encodeURIComponent(keys.join(',')), { headers: { 'X-Requested-With': 'fetch' }, cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (js) {
        busy = false;
        if (!js || !js.ver) { return; }
        var changed = keys.filter(function (k) { return js.ver[k] && topics[k].ver && js.ver[k] !== topics[k].ver; });
        changed.forEach(function (k) { topics[k].ver = js.ver[k]; });
        changed.forEach(function (k) { (topics[k].cb || reload)(js.ver[k]); });
      }, function () { busy = false; });
  }
  window.OT_LIVE = {
    watch: function (topic, ver, cb) { topics[topic] = { ver: String(ver || ''), cb: cb }; },
    set: function (topic, ver) { if (topics[topic]) { topics[topic].ver = String(ver || ''); } },
    check: check,
    notify: function (topic) { try { if (bc) { bc.postMessage({ topic: topic }); } } catch (e) { /* */ } }
  };
  if (bc) { bc.onmessage = function (ev) { if (ev.data && topics[ev.data.topic]) { check(); } }; }
  document.addEventListener('visibilitychange', function () { if (!document.hidden) { check(); } });
  window.addEventListener('focus', check);
  setInterval(check, 20000);
  // 表单保存（整页提交）后通知同浏览器的其它标签页马上比一次
  document.addEventListener('submit', function (ev) {
    var f = ev.target;
    if (f && f.method && f.method.toLowerCase() === 'post' && Object.keys(topics).length) {
      setTimeout(function () { Object.keys(topics).forEach(function (k) { window.OT_LIVE.notify(k); }); }, 1500);
    }
  }, true);
  window.addEventListener('pageshow', function () {
    try {
      if (sessionStorage.getItem('ot_live_reloaded') === '1') {
        sessionStorage.removeItem('ot_live_reloaded');
        setTimeout(function () { if (window.otToast) { window.otToast('已刷新为最新资料', 'success', 1800); } }, 300);
      }
    } catch (e) { /* */ }
  });
})();
