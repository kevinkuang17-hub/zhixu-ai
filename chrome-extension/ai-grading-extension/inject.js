/* 运行在页面本身（MAIN world）：仅当用户在插件里配置了“接口关键字”，才读取匹配接口的响应，用来拿到当前试卷对应的学生信息。 */
(() => {
  if (window.__aikNet) return; window.__aikNet = 1;
  let key = '';
  window.addEventListener('message', e => { if (e.source === window && e.data && e.data.aik === 'cfg') key = String(e.data.key || ''); });
  const post = (u, t) => { try { window.postMessage({ aik: 'net', url: String(u).slice(0, 500), body: String(t).slice(0, 300000) }, '*'); } catch (e) { } };
  const hit = u => key && String(u).indexOf(key) >= 0;
  const F = window.fetch;
  window.fetch = function (...a) {
    const p = F.apply(this, a);
    try { const u = (a[0] && a[0].url) || a[0]; if (hit(u)) p.then(r => r.clone().text().then(t => post(u, t))).catch(() => { }); } catch (e) { }
    return p;
  };
  const O = XMLHttpRequest.prototype.open;
  XMLHttpRequest.prototype.open = function (m, u) {
    if (hit(u)) this.addEventListener('load', () => { try { if (this.responseType === '' || this.responseType === 'text') post(u, this.responseText); } catch (e) { } });
    return O.apply(this, arguments);
  };
})();
