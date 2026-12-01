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
