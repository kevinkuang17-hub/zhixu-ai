/* 人员编辑弹窗共用（标准件，2026-10-13）：组织架构「编辑员工」、部门和用户设置「编辑用户」打开时现取这个人的最新资料，
 * 公司邮箱显示同一个状态（已开通 / 服务器上没有 / 连不上），不再一边勾了一边没勾。 */
(function () {
  if (window.OT_PERSON) { return; }
  function fetchPerson(kind, id) {
    return fetch('/org/person.json?' + kind + '=' + encodeURIComponent(id), { headers: { 'X-Requested-With': 'fetch' }, cache: 'no-store' })
      .then(function (r) { return r.ok ? r.json() : null; })
      .then(function (js) {
        if (js && js.ok) {
          if (window.OT_LIVE && js.person.ver) { window.OT_LIVE.set('person', js.person.ver); }
          return js.person;
        }
        return null;
      }, function () { return null; });
  }
  function esc(s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]; }); }
  /* o = {row, cb, cfg, cfgClass（cfg 用 d-none 类显隐时 true）, prefix, domain, label, email, lock}（元素）；mb = person.mailbox */
  function mailboxUI(o, mb) {
    if (!o.row || !mb) { return; }
    if (o.label && !o.label.dataset.orig) { o.label.dataset.orig = o.label.innerHTML; }
    o.row.style.display = '';
    o.cb.disabled = false; o.cb.checked = false;
    if (o.cfg) { if (o.cfgClass) { o.cfg.classList.add('d-none'); } else { o.cfg.style.display = 'none'; } }
    var corp = mb.corp && mb.address, local = corp ? mb.address.split('@')[0] : '', dom = corp ? mb.address.split('@')[1] : '';
    if (o.email) { o.email.readOnly = mb.state === 'ok'; }
    if (o.lock) { o.lock.style.display = mb.state === 'ok' ? '' : 'none'; }
    if (mb.state === 'ok') {
      o.cb.checked = true; o.cb.disabled = true;           // 已开通：显示勾上（disabled 不提交，不会重复开通）
      if (o.label) { o.label.innerHTML = '<span class="text-success"><i class="bi bi-check-circle-fill"></i> 已开通公司邮箱 <b>' + esc(mb.address) + '</b></span>'; }
      return;
    }
    if (o.prefix) { o.prefix.value = local || mb.suggest_prefix || o.prefix.value || ''; o.prefix.dataset.auto = local ? '' : '1'; }
    if (o.domain && dom) { o.domain.value = dom; }
    if (!o.label) { return; }
    if (mb.state === 'missing') {
      o.label.innerHTML = '<span class="text-warning"><i class="bi bi-exclamation-triangle"></i> 登记了公司邮箱 <b>' + esc(mb.address) + '</b>，但邮箱服务器上还没有 —— 勾选立即开通</span>';
    } else if (mb.state === 'unknown' && corp) {
      o.label.innerHTML = '<span class="text-secondary">公司邮箱 <b>' + esc(mb.address) + '</b>（连不上邮箱服务器，状态未知）</span>';
    } else {
      o.label.innerHTML = o.label.dataset.orig;
    }
  }
  window.OT_PERSON = { fetch: fetchPerson, mailboxUI: mailboxUI };
})();
