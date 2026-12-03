chrome.action.onClicked.addListener(async t => {
  try { await chrome.tabs.sendMessage(t.id, { type: 'toggle' }); return; } catch (e) {}
  // 页面里还没有面板（装插件前就打开的页面、或插件刚重新加载）：现场注入，不需要手动刷新
  try {
    await chrome.scripting.executeScript({ target: { tabId: t.id }, files: ['content.js'] });
    chrome.action.setBadgeText({ tabId: t.id, text: '' });
  } catch (e) {
    chrome.action.setBadgeBackgroundColor({ color: '#d1304f' });
    chrome.action.setBadgeText({ tabId: t.id, text: '!' });
    chrome.action.setTitle({ tabId: t.id, title: '这个页面不允许使用插件（如 chrome:// 页面、应用商店）。请切换到阅卷网页后再点。' });
  }
});
chrome.runtime.onMessage.addListener((m, s, reply) => {
  if (m.type === 'capture') {
    chrome.tabs.captureVisibleTab(s.tab.windowId, { format: 'png' }).then(d => reply({ d }), e => reply({ e: String(e) }));
    return true;
  }
  if (m.type === 'grade') {
    const h = { 'Content-Type': 'application/json' }; if (m.token) h.Authorization = 'Bearer ' + m.token;
    fetch(m.url, { method: 'POST', headers: h, body: JSON.stringify(m.body) }).then(async x => {
      let j = null; try { j = await x.json(); } catch (e) {}
      if (!x.ok) return reply({ e: (j && j.error) || 'HTTP ' + x.status });
      reply({ j });
    }, e => reply({ e: String(e) }));
    return true;
  }
});

/* Keep Chrome's bearer-token client aligned with the account's server-side revision. */
async function syncZhixuAccount() {
  try {
    const stored = await chrome.storage.local.get(['cfg', 'accountSync']);
    const cfg = stored.cfg || {};
    if (!cfg.api || !cfg.token || !/\/api\/grade\/?$/.test(cfg.api)) return;
    const previous = stored.accountSync || {};
    const endpoint = cfg.api.replace(/\/api\/grade\/?$/, '/api/grading/client-sync');
    const url = new URL(endpoint);
    if (previous.account && previous.account.sync_revision) {
      url.searchParams.set('since', String(previous.account.sync_revision));
    }
    const response = await fetch(url.toString(), {
      method: 'GET',
      headers: { 'Accept': 'application/json', 'Authorization': 'Bearer ' + cfg.token },
      cache: 'no-store'
    });
    let payload = {};
    try { payload = await response.json(); } catch (_) {}
    if (response.status === 401 || response.status === 403) {
      await chrome.storage.local.set({
        accountSync: {
          status: 'reauth_required',
          reason: String(payload.error || 'invalid_or_revoked_token'),
          checkedAt: new Date().toISOString()
        }
      });
      return;
    }
    if (!response.ok || !payload.ok || !payload.account) return;
    const account = payload.account;
    const changed = Boolean(previous.account &&
      Number(previous.account.sync_revision) !== Number(account.sync_revision));
    await chrome.storage.local.set({
      accountSync: {
        status: 'ok',
        account,
        changed,
        checkedAt: new Date().toISOString()
      }
    });
  } catch (_) {
    /* Temporary network failures do not erase the last known account state. */
  }
}
chrome.runtime.onInstalled.addListener(() => {
  chrome.alarms.create('zhixu-account-sync', { periodInMinutes: 1 });
  syncZhixuAccount();
});
chrome.runtime.onStartup.addListener(() => {
  chrome.alarms.create('zhixu-account-sync', { periodInMinutes: 1 });
  syncZhixuAccount();
});
chrome.alarms.onAlarm.addListener(alarm => {
  if (alarm && alarm.name === 'zhixu-account-sync') syncZhixuAccount();
});
