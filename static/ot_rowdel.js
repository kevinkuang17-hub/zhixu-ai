/* ★ 2026-10-21 列表里「删除」不整页刷新（现场：「删除内容页面会闪一下……确定删除页面好像又是重新定位刷新闪一下，检查其余模块是否有这个问题，如果有一起修复」）。
 *
 * 原来：点删除 → 确认 → 提交表单 → 整页重新加载 → 再把滚动位置挪回去（keep_scroll）—— 白一下、跳一下。
 * 现在：列表行里的删除表单（行里的 form，按钮 / 动作是删除）确认后改成后台提交：
 *   · 成功：这一行淡出收起，右上角提示后台给的结果（如「已删除」）；页面不刷新、不跳位置
 *   · 后台说删不了（出错 / 请注意类提示）：行留着，弹出后台的原话
 *   · 删完后台跳去了别的页面（如详情页删整张单据）：跟过去；网络出错：照旧整页提交（保证行为不变）
 * 不想走后台提交的表单加 data-no-ajax。全站生效（base.html / layout_embed.html 引入）。 */
(function () {
  if (window.__otRowDel) { return; }
  window.__otRowDel = true;
  var DEL_TXT = /^(删除|删掉|移除|删除附件|彻底删除)$/;
  var DEL_VAL = /^(delete|del|remove|purge|del_.*|delete_.*)$/i;
  var DEL_URL = /\/(delete|del|remove)(\/|$|\?)|_delete(\/|$|\?)/i;
  function isDelete(f, sb) {
    if (f.hasAttribute('data-no-ajax') || (f.getAttribute('method') || 'get').toLowerCase() !== 'post' || f.enctype === 'multipart/form-data' && f.querySelector('input[type=file]')) { return false; }
    if (f.target && f.target !== '_self') { return false; }
    var t = sb ? (sb.textContent || sb.value || '').replace(/\s+/g, '') : '';
    var v = sb ? (sb.value || '') : '';
    var act = (f.querySelector('input[type=hidden][name=act], input[type=hidden][name=action]') || {}).value || '';
    return DEL_TXT.test(t) || (sb && sb.name && DEL_VAL.test(v)) || DEL_VAL.test(act) || DEL_URL.test(f.getAttribute('action') || '');
  }
  function rowOf(f) {
    var r = f.closest('tr, li.list-group-item, .list-group-item, [data-row]') || f.closest('.card');
    if (!r || r.closest('.modal')) { return null; }
    if (r.tagName === 'TR' && r.parentNode && r.parentNode.tagName === 'THEAD') { return null; }
    return r;
  }
  function flashOf(html) {
    try {
      var d = new DOMParser().parseFromString(html, 'text/html');
      var fa = d.getElementById('flashAlert');
      if (!fa) { return {msgs: [], bad: false, login: !!d.querySelector('#loginForm')}; }
      return {msgs: Array.prototype.map.call(fa.querySelectorAll('.flash-msg'), function (x) { return (x.textContent || '').trim(); }).filter(Boolean),
              bad: !!fa.getAttribute('data-bs-backdrop'), login: false};
    } catch (e) { return {msgs: [], bad: false, login: false}; }
  }
  var _origSubmit = HTMLFormElement.prototype.submit;
  function viaAjax(f, sb) {
    var row = rowOf(f);
    var fd = new FormData(f);
    if (sb && sb.name) { fd.append(sb.name, sb.value || ''); }
    try { ['crm_after_post', 'crm_last_post', 'crm-keep-scroll'].forEach(function (k) { sessionStorage.removeItem(k); }); } catch (x) {}
    var btns = f.querySelectorAll('button, input[type=submit]');
    btns.forEach(function (b) { b.disabled = true; });
    fetch(f.action || location.href, {method: 'POST', body: fd, credentials: 'same-origin', redirect: 'follow', headers: {'X-Requested-With': 'ot-rowdel'}})
      .then(function (r) { return r.text().then(function (t) { return {ok: r.ok, text: t, ct: r.headers.get('content-type') || '', url: r.url || '', redirected: r.redirected}; }); })
      .then(function (r) {
        var info = {msgs: [], bad: false, login: false};
        if (r.ct.indexOf('json') >= 0) {
          try { var j = JSON.parse(r.text); info.bad = j.ok === false; info.msgs = [j.msg || j.error || ''].filter(Boolean); } catch (x) {}
        } else { info = flashOf(r.text); }
        if (!r.ok || info.login) { _origSubmit.call(f); return; }      // 出错 / 登录过期：照旧整页提交
        if (r.redirected && r.url) {                                    // 删完跳去了别的页面（如详情页删了整张单据回列表）：跟过去
          try { var u = new URL(r.url, location.href); if (u.pathname !== location.pathname) { location.href = r.url; return; } } catch (x) {}
        }
        btns.forEach(function (b) { b.disabled = false; b.classList.remove('ot-busy'); });
        if (info.bad) { (window.otAlert || window.alert)(info.msgs.join('\n') || '没删成'); return; }
        var tb = row.parentNode;
        row.classList.add('ot-row-gone');
        setTimeout(function () {
          row.remove();
          if (tb && tb.tagName === 'TBODY' && window.otStdInitEmpty) { window.otStdInitEmpty(); }
        }, 260);
        if (window.otToast) { window.otToast(info.msgs.join('；') || '已删除', 'success', 2500); }
      })
      .catch(function () { _origSubmit.call(f); });
  }
  document.addEventListener('submit', function (e) {
    var f = e.target;
    if (e.defaultPrevented || !f || f.tagName !== 'FORM' || !window.fetch || !window.FormData) { return; }
    var sb = e.submitter || null;
    if (!isDelete(f, sb) || !rowOf(f)) { return; }
    e.preventDefault();
    viaAjax(f, sb);
  });
  // 页面脚本里 otConfirm 之后直接 form.submit()（不走 submit 事件）的删除表单也一样处理
  HTMLFormElement.prototype.submit = function () {
    if (window.fetch && window.FormData && isDelete(this, null) && rowOf(this)) { return viaAjax(this, null); }
    return _origSubmit.call(this);
  };
})();
