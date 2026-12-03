(() => {
try { if (window.__aiGradeHost) window.__aiGradeHost.remove(); } catch (e) {}
window.__aiGrade = 1;
const DASH = 'https://portal.aikstar.com';
const D = { delay: 3, batch: 0, full: 8, api: DASH + '/api/grade', token: '', thr: 0.8, spot: 10, mode: 'manual', dash: DASH, question: '', rubric: 'P1:2:第一个得分点\nP2:2:第二个得分点\nP3:2:第三个得分点\nP4:2:第四个得分点', sel: { area: '', score: '', submit: '', next: '', sid: '', q: '' }, exam: '', subject: '', qname: '', netKey: '', netNo: '', netName: '', keepImg: false, upImg: false, qlevel: 'normal', hist: [], pos: 0 };
let t0 = 0, t1 = 0, stage = '', imgData = '', extLocale = 'zh';
let C = { ...D, sel: { ...D.sel } }, rows = [], run = false, msg = '未开始', pick = null, open = true, tab = 'run', cur = null;
const host = document.createElement('div');
host.style.cssText = 'all:initial;position:fixed;top:0;right:0;z-index:2147483647';
const sh = host.attachShadow({ mode: 'open' });
document.documentElement.appendChild(host); window.__aiGradeHost = host;
const $ = s => sh.querySelector(s), sleep = t => new Promise(r => setTimeout(r, t));
const send = m => new Promise(r => chrome.runtime.sendMessage(m, r));
let netSid = null, draft = null, outbox = [], upOk = 0, upErr = '', corr = [], rv = null, cdCancel = false;
const save = () => { if (rows.length > 2000) rows.splice(0, rows.length - 2000); chrome.storage.local.set({ cfg: C, rows, ob: outbox, corr }); };

chrome.storage.onChanged.addListener((changes, area) => {
  if (area !== 'local' || !changes.accountSync) return;
  const state = changes.accountSync.newValue || {};
  if (state.status === 'reauth_required') {
    run = false;
    msg = '账号安全信息已变更或阅卷令牌已撤销，请登录网页版重新生成访问令牌并更新扩展设置。';
    render();
  } else if (state.status === 'ok' && state.changed) {
    msg = '账号资料已从网页版同步：' + String((state.account && state.account.display_name) || (state.account && state.account.username) || '');
    render();
  }
});
const upUrl = () => C.api && C.token && C.exam && C.subject ? C.api.replace(/\/api\/grade$/, '/api/scores') : '';
function readSid() {
  if (C.netKey && netSid && Date.now() - netSid.at < 180000) return { examNo: netSid.examNo, name: netSid.name };
  if (!C.sel.sid) return {}; const e = document.querySelector(C.sel.sid); if (!e) return {};
  const t = (e.value || e.innerText || e.textContent || '').trim(), no = (t.match(/\d{4,}/) || [''])[0], nm = (t.replace(/[\d\s]/g, '').match(/[\u4e00-\u9fa5·]{2,6}/) || [''])[0];
  return { examNo: no, name: nm };
}
function sidOf(res) {
  const pg = readSid(); if (pg.examNo || pg.name) return pg;
  const ai = res && res.student; return ai && (ai.examNo || ai.name) ? { examNo: ai.examNo || '', name: ai.name || '', ai: 1 } : {};
}
const sidKey = s => s && (s.examNo || s.name) || '';
function checkRow(row, res) {   // 智能发现问题：同一学生重复、页面与试卷考号不一致
  const prev = rows[rows.length - 1], k = sidKey(row.sid);
  if (k && prev && prev.st !== '待复核' && sidKey(prev.sid) === k) return '与上一张是同一个学生（' + k + '），可能没有翻页，请检查';
  const ai = res && res.student, pg = readSid();
  if (ai && ai.examNo && pg.examNo && ai.examNo.replace(/^0+/, '') !== pg.examNo.replace(/^0+/, '')) return '试卷上的考号（' + ai.examNo + '）与页面显示的（' + pg.examNo + '）不一致，请核对';
  return '';
}
function queue(row) {
  if (!upUrl() || row.up) return;
  if (!row.sid || (!row.sid.examNo && !row.sid.name)) { row.up = '无学生信息'; upErr = '未识别到学生考号/姓名，成绩没有上传（请在“适配”页录制学生信息位置）'; return; }
  const status = row.st === '存疑' ? 'flag' : row.st === '陪跑已记录' ? 'shadow' : row.act === row.sug ? (C.mode === 'host' ? 'auto' : 'confirmed') : 'manual';
  const total = row.st === '存疑' || row.st === '陪跑已记录' || row.act === '' ? row.sug : +row.act;
  outbox.push({ examNo: row.sid.examNo, name: row.sid.name, total, status, conf: row.conf, ai: row.sug, points: row.pts, img: row._img || undefined, exam: C.exam, subject: C.subject, question: C.qname || '总分', full: C.full }); row.up = '待上传'; delete row._img;
}
let flushing = false;
async function flush() {
  const u = upUrl(); if (!u || flushing || !outbox.length) return; flushing = true;
  try {
    while (outbox.length) {
      const part = outbox.slice(0, outbox.some(x => x.img) ? 8 : 50), r = await send({ type: 'grade', url: u, token: C.token, body: { source: 'plugin', exam: C.exam, subject: C.subject, full: C.full, records: part } });
      if (!r || !r.j) { upErr = '上传失败，稍后自动重试：' + ((r && r.e) || '无响应'); break; }
      outbox.splice(0, part.length); upOk += part.length; upErr = r.j.rejected ? '有 ' + r.j.rejected + ' 条被拒绝：' + ((r.j.errors || [])[0] || '') : '';
    }
  } finally { flushing = false; save(); }
}
const css = `
:host{all:initial}
*{box-sizing:border-box}
.p{--bg:#fff;--tx:#1b2a38;--mu:#667788;--ln:#e0e8ef;--hd:#f3f7fa;--ac:#17798a;--acf:#fff;--ok:#1f8a4c;--wn:#c9831a;--no:#d1304f;
width:340px;height:100vh;display:flex;flex-direction:column;background:var(--bg);color:var(--tx);font:13px/1.5 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;border-left:1px solid var(--ln);box-shadow:-6px 0 20px #0002}
@media (prefers-color-scheme:dark){.p{--bg:#17222b;--tx:#e4ecf3;--mu:#8fa1b2;--ln:#263440;--hd:#1c2934;--ac:#4cc3d3;--acf:#06212a;--ok:#4fc27f;--wn:#e0a54a;--no:#f0627f}}
.hd{cursor:grab;display:flex;align-items:center;justify-content:space-between;gap:8px;padding:10px 12px;border-bottom:1px solid var(--ln)}
.ttl{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:700}
.dot{width:8px;height:8px;border-radius:50%;background:var(--mu)}.dot.on{background:var(--ok);box-shadow:0 0 0 3px #1f8a4c33}
.tabs{display:grid;grid-template-columns:repeat(4,1fr);border-bottom:1px solid var(--ln)}
.tabs button{border:0;border-bottom:2px solid transparent;background:none;border-radius:0;padding:8px 0;color:var(--mu)}
.tabs button.on{color:var(--ac);border-bottom-color:var(--ac);font-weight:600}
.bd{flex:1;overflow:auto;padding:12px;display:flex;flex-direction:column;gap:12px}
.ft{padding:8px 12px;border-top:1px solid var(--ln);background:var(--hd);color:var(--mu);font-size:12px;display:flex;justify-content:space-between;gap:8px}
.ft span:first-child{flex:1;min-width:0}
button{font:inherit;color:inherit;border:1px solid var(--ln);background:var(--hd);border-radius:7px;padding:5px 10px;cursor:pointer}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:2px solid var(--ac);outline-offset:1px}
button.pri{background:var(--ac);border-color:var(--ac);color:var(--acf);font-weight:600}
button.ghost{background:none}button.dng{color:var(--no)}
button:disabled{opacity:.45;cursor:default}
.big{width:100%;padding:9px;font-size:14px}
.seg{display:grid;grid-template-columns:repeat(3,1fr)}.seg button{border-radius:0;margin-left:-1px}.seg button:first-child{border-radius:7px 0 0 7px;margin:0}.seg button:last-child{border-radius:0 7px 7px 0}
.seg button.on{background:var(--ac);border-color:var(--ac);color:var(--acf)}
.lb{font-size:12px;color:var(--mu);margin:0 0 4px;display:block}
.hint{font-size:12px;color:var(--mu);margin:4px 0 0}
input[type=text],input[type=number],textarea{width:100%;font:inherit;color:var(--tx);background:var(--bg);border:1px solid var(--ln);border-radius:7px;padding:5px 8px}
.box{border:1px solid var(--ln);border-radius:10px;padding:10px 12px}
.sg{display:flex;align-items:baseline;gap:8px}.sg b{font-size:30px;line-height:1.1}.sg small{color:var(--mu)}
.chip{display:inline-block;font-size:11px;padding:0 8px;border-radius:9px;background:var(--hd);color:var(--mu);line-height:1.7}
.chip.ok{color:var(--ok)}.chip.wn{color:var(--wn)}.chip.no{color:var(--no)}
.meter{height:6px;border-radius:3px;background:var(--ln);overflow:hidden;margin:6px 0}.meter i{display:block;height:100%}
.pt{display:flex;justify-content:space-between;padding:3px 0;border-bottom:1px solid var(--ln)}.pt:last-child{border:0}
.ok{color:var(--ok)}.no{color:var(--no)}
.acts{display:grid;grid-template-columns:1fr 1fr;gap:6px;margin-top:8px}
.acts .full{grid-column:1/-1}
.grid2{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;text-align:center}.grid2 b{display:block;font-size:18px}.grid2 span{font-size:11px;color:var(--mu)}
.rec{display:flex;align-items:center;justify-content:space-between;gap:8px;padding:6px 0;border-bottom:1px solid var(--ln)}.rec:last-child{border:0}
.rec .s{font-size:12px}.rec .s.y{color:var(--ok)}.rec .s.n{color:var(--mu)}
table{width:100%;border-collapse:collapse;font-size:12px}td,th{padding:4px;border-bottom:1px solid var(--ln);text-align:center}th{color:var(--mu);font-weight:600}
.row{display:flex;gap:8px;align-items:center}
.btn-l{display:inline-block;border:1px solid var(--ln);border-radius:8px;padding:6px 10px;font:600 12px system-ui,sans-serif;cursor:pointer;background:var(--bg);color:var(--tx)}
.pill{position:fixed;right:0;top:38vh;writing-mode:vertical-rl;background:var(--ac,#17798a);color:#fff;border:0;border-radius:10px 0 0 10px;padding:14px 8px;font:600 13px system-ui,"Microsoft YaHei",sans-serif;box-shadow:-2px 2px 10px #0003;cursor:pointer}
kbd{font:11px ui-monospace,monospace;border:1px solid var(--ln);border-radius:4px;padding:0 4px;background:var(--hd)}
`;
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
function pts() { return C.rubric.split('\n').map(l => l.trim()).filter(Boolean).map(l => { const [a, b] = l.split(':'); return { id: a.trim(), max: +b || 0 }; }); }
function selOf(el) { if (el.id) return '#' + CSS.escape(el.id); const p = []; while (el && el.nodeType === 1 && p.length < 6) { let s = el.tagName.toLowerCase(); const q = el.parentElement; if (q) s += ':nth-child(' + ([...q.children].indexOf(el) + 1) + ')'; p.unshift(s); el = q; } return p.join('>'); }
document.addEventListener('click', e => { if (!pick || e.composedPath().includes(host)) return; e.preventDefault(); e.stopPropagation(); C.sel[pick] = selOf(e.target); pick = null; msg = '已录制，可继续录制其他控件'; save(); render(); }, true);
function mock() { const points = pts().map(p => ({ id: p.id, max: p.max, score: Math.random() < .85 ? p.max : 0 })); points.forEach(x => x.ok = x.score === x.max); return { points, total: points.reduce((a, x) => a + x.score, 0), confidence: Math.random() < .1 ? .65 : .85 + Math.random() * .14 }; }
async function crop(d, r) { const img = new Image(); img.src = d; await img.decode(); const k = img.width / innerWidth, c = document.createElement('canvas'); const z = Math.min(1, 1600 / (r.width * k)); c.width = r.width * k * z; c.height = r.height * k * z; c.getContext('2d').drawImage(img, r.left * k, r.top * k, r.width * k, r.height * k, 0, 0, c.width, c.height); return c.toDataURL('image/jpeg', 0.88); }
function setScore(v) { const i = document.querySelector(C.sel.score); if (!i) throw '未找到分数框'; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(i, String(v)); i.dispatchEvent(new Event('input', { bubbles: true })); i.dispatchEvent(new Event('change', { bubbles: true })); }
const clickSel = s => { const e = document.querySelector(s); if (!e) throw '未找到按钮：' + s; e.click(); };
async function writeAndNext(row, v) {
  setScore(v); await sleep(120); clickSel(C.sel.submit); row.act = v; row.st = 'submitted';
  if (C.sel.next) { await sleep(250); clickSel(C.sel.next); }
}
async function step() {
  if (C.api && /\/api\/grade$/.test(C.api) && !C.token) { msg = '请先在“适配”页签填写访问令牌（后台“我的账号”里生成）'; return 0; }
  if (C.api && C.mode === 'host' && !(C.sel.score && C.sel.submit)) { msg = '自动确认需要先录制分数框和提交按钮'; return 0; }
  const a = C.api ? document.querySelector(C.sel.area) : document.body;
  if (!a || (C.api && !C.sel.area)) { msg = '未找到答题区，请先在“适配”页签录制'; return 0; }
  if (C.api) { a.scrollIntoView({ block: 'center' }); await sleep(150); }
  stage = '截图'; msg = '截图中…'; t1 = Date.now(); render();
  let res;
  try {
    if (C.api) {
      host.style.visibility = 'hidden'; await sleep(80);
      const c = await send({ type: 'capture' }); host.style.visibility = 'visible';
      if (!c || !c.d) throw (c && c.e) || '截图失败';
      stage = 'AI 判分'; msg = 'AI 判分中…（未返回前绝不提交）'; render(); const gb = { image: await crop(c.d, a.getBoundingClientRect()), rubric: C.rubric, full: C.full, question: C.question, level: C.qlevel }; imgData = gb.image; let r; for (let i = 0; i < 3; i++) { r = await send({ type: 'grade', url: C.api, token: C.token, body: gb }); if ((r && r.j) || C.mode !== 'host' || !run) break; stage = '重试 ' + (i + 1) + '/2'; msg = '评分服务暂时出错，' + 2 * (i + 1) + ' 秒后自动重试…'; render(); await sleep(2000 * (i + 1)); }
      if (!r || !r.j) throw (r && r.e) || '评分服务无响应';
      res = r.j;
    } else { await sleep(1200); res = mock(); }
    if (!Array.isArray(res.points) || typeof res.total !== 'number') throw '评分结果格式不正确';
  } catch (e) { host.style.visibility = 'visible'; msg = '出错已暂停：' + e; run = false; return 0; }
  const row = { ms: Date.now() - t1, n: rows.length + 1, p: res.points.map(x => x.ok ? 1 : 0), sug: res.total, act: '', conf: +res.confidence || 0, st: '', why: String(res.reason || ''), tr: String(res.transcript || ''), v: res.votes || 1, pts: (res.points || []).map(x => ({ id: x.id, max: x.max, score: x.score })), sid: sidOf(res) };
  cur = row; if (C.upImg && imgData && upUrl()) row._img = await thumb(imgData);
  if (C.keepImg && imgData) { row.k = Date.now() + '-' + row.n; imgPut(row.k, imgData); } imgData = '';
  row.warn = C.api ? checkRow(row, res) : ''; if (row.warn) row.why = row.warn + (row.why ? ' · ' + row.why : '');
  if (row.warn) { row.st = '待复核'; run = false; msg = row.warn; }
  else if (row.conf < C.thr) { row.st = '待复核'; run = false; msg = '置信度低于阈值，已暂停，请老师处理这一张'; }
  else if (!C.api) row.st = '演示记录';
  else if (C.mode === 'shadow') row.st = '陪跑已记录';
  else if (C.mode === 'host' && Math.random() * 100 < C.spot) { row.st = '待确认'; run = false; msg = '随机抽检：请老师确认这一张'; }
  else if (C.mode === 'host') {
    try {
      if (C.delay > 0 && !await countdown(C.delay)) { row.st = '待确认'; run = false; msg = '已取消自动提交，请老师确认这一张'; }
      else { stage = '写入并提交'; msg = '写入分数并提交…'; render(); await writeAndNext(row, res.total); }
    }
    catch (e) { row.st = '提交失败'; run = false; msg = '出错已暂停：' + e; }
  } else { row.st = '待确认'; run = false; msg = '请确认建议分：采纳、修改或跳过'; }
  if (row.st === 'submitted' || row.st === '陪跑已记录') queue(row);
  rows.push(row); save(); flush(); render(); return 1;
}
async function countdown(n) {
  cdCancel = false; stage = '倒计时';
  for (let i = n; i > 0; i--) { if (cdCancel || !run) return false; msg = '将在 ' + i + ' 秒后自动提交（可取消，改为人工确认）'; render(); await sleep(1000); }
  return !cdCancel && run;
}
async function loop() {
  if (+C.batch > 0 && rows.length >= +C.batch) { msg = '已达到本批目标 ' + C.batch + ' 份，已暂停（可在“阅卷”页调大本批总份数）'; run = false; render(); return; } if (!t0) t0 = Date.now(); while (run) { if (!await step()) break; if (+C.batch > 0 && rows.length >= +C.batch) { run = false; msg = '已达到本批目标 ' + C.batch + ' 份，已暂停'; break; } await sleep(300); } run = false; stage = ''; if (msg.startsWith('AI')) msg = '已暂停'; render(); }
function resume() { if (!run) { run = true; msg = '继续阅卷'; loop(); } }
async function decide(kind, v) {
  const row = cur; if (!row || row.st !== '待确认') return;
  try {
    if (kind === 'skip') { row.st = '已跳过'; if (C.sel.next) clickSel(C.sel.next); }
    else if (kind === 'flag') { row.st = '存疑'; }
    else { await writeAndNext(row, v); if (kind === 'adopt' && +v !== +row.sug) { corr.push({ sug: row.sug, act: +v, tr: row.tr, why: row.why, full: C.full }); if (corr.length > 30) corr.shift(); } }
  } catch (e) { msg = '出错已暂停：' + e; save(); render(); return; }
  if (row.st === 'submitted' || row.st === '存疑') queue(row);
  save(); flush(); render(); await sleep(600); resume();
}
function stats() { const P = pts(), n = rows.length, t = rows.map(x => x.sug); return { n, sub: rows.filter(x => x.st === 'submitted').length, rev: rows.filter(x => x.st === '待复核' || x.st === '存疑').length, avg: n ? (t.reduce((a, b) => a + b, 0) / n).toFixed(1) : '-', rate: P.map((p, i) => { const r = rows.filter(x => x.p[i] !== undefined); return r.length ? Math.round(r.filter(x => x.p[i]).length / r.length * 100) : 0; }) }; }
function exportCsv() { const P = pts(), h = ['卷', ...P.map(p => p.id), '建议', '实得', '置信', '状态'], l = [h.join(',')].concat(rows.map(r => [r.n, ...P.map((p, i) => r.p[i] ? '√' : '×'), r.sug, r.act, r.conf.toFixed(2), r.st].join(','))); const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob(['﻿' + l.join('\n')], { type: 'text/csv' })); a.download = '阅卷记录.csv'; a.click(); }
const MODES = [['shadow', '陪跑'], ['manual', '人工确认'], ['host', '自动确认']];
const MHINT = { shadow: '只判分和记录，不写分、不提交。建议先跑这个模式，和老师评分对比。', manual: '每张出建议分，老师采纳、修改或跳过后才写入。', host: '自动打分：置信度达标就写分、点提交确认并翻到下一张。低置信度和随机抽检的会停下等老师。' };
function prog() {
  const n = rows.length, T = +C.batch || 0, ms = rows.slice(-10).filter(r => r.ms).map(r => r.ms), avg = ms.length ? ms.reduce((a, b) => a + b, 0) / ms.length / 1000 : 0;
  const pct = T ? Math.min(100, Math.round(n / T * 100)) : 0, left = T && avg ? Math.max(0, T - n) * (avg + 0.4) : 0;
  const fmt = x => x >= 3600 ? Math.floor(x / 3600) + ' 小时 ' + Math.round(x % 3600 / 60) + ' 分' : x >= 60 ? Math.round(x / 60) + ' 分钟' : Math.round(x) + ' 秒';
  return '<div class="box"><div class="row" style="justify-content:space-between"><span class="lb" style="margin:0">阅卷进度</span><b>' + n + (T ? ' / ' + T + ' 份' : ' 份') + (T ? ' · ' + pct + '%' : '') + '</b></div>'
    + '<div class="meter"><i style="width:' + (T ? pct : (run ? 100 : 0)) + '%;background:var(--ac);' + (!T && run ? 'opacity:.35' : '') + '"></i></div>'
    + '<div class="hint" style="margin:0">' + (run && stage ? '当前：' + stage + ' · ' : '') + (avg ? '平均 ' + avg.toFixed(1) + ' 秒/份' : '') + (left ? ' · 预计还需 ' + fmt(left) : '') + (t0 && run ? ' · 已用 ' + fmt((Date.now() - t0) / 1000) : '') + '</div>'
    + '<div class="row" style="margin-top:6px"><span class="hint" style="margin:0;flex:1">本批总份数（可选，用于进度与剩余时间）</span><input type="number" data-k="batch" min="0" style="width:80px" value="' + (T || '') + '"></div></div>';
}
function tabRun(s) {
  const P = pts(), c = cur;
  let h = '<button class="pri big" id="go">' + (run ? '运行中 · 第 ' + (s.n + 1) + ' 张（点击暂停）' : (s.n ? '继续阅卷' : '开始阅卷')) + '</button>';
  h += prog();
  if (stage === '倒计时' && run) h += '<button class="pri" id="cdx" style="background:#c42b49">取消自动提交（改人工确认）</button>';
  h += '<p class="hint" style="margin:0">' + (upUrl() ? '成绩上传：已传 ' + upOk + ' 条，待传 ' + outbox.length + ' 条' + (upErr ? ' · ' + esc(upErr) : '') : '成绩上传未启用（在“适配”页填考试、科目并录制学生信息）') + '</p>';
  h += '<div><span class="lb">阅卷模式' + (C.api ? '' : '（未填评分服务，当前为演示）') + '</span><div class="seg">' + MODES.map(m => '<button data-m="' + m[0] + '" class="' + (C.mode === m[0] ? 'on' : '') + '">' + m[1] + '</button>').join('') + '</div><p class="hint">' + MHINT[C.mode] + '</p></div>';
  if (c) {
    const col = c.conf >= .9 ? 'var(--ok)' : c.conf >= C.thr ? 'var(--wn)' : 'var(--no)';
    const cc = c.st === '待复核' || c.st === '存疑' ? 'no' : c.st === '待确认' ? 'wn' : 'ok';
    h += '<div class="box"><div class="row" style="justify-content:space-between"><span class="lb" style="margin:0">第 ' + c.n + ' 张 · AI 建议</span><span class="chip ' + cc + '">' + esc(c.st || '—') + '</span></div>'
      + '<div class="sg"><b>' + c.sug + '</b><small>/ ' + C.full + ' 分</small></div>'
      + '<div class="row" style="justify-content:space-between"><span class="hint" style="margin:0">置信度</span><b>' + Math.round(c.conf * 100) + '%</b></div><div class="meter"><i style="width:' + Math.round(c.conf * 100) + '%;background:' + col + '"></i></div>'
      + (c.why ? '<p class="hint" style="margin:6px 0">' + esc(c.why) + (c.v > 1 ? '（已多次复核）' : '') + '</p>' : '') + (c.tr ? '<p class="hint" style="margin:6px 0">AI 读到的作答：' + esc(c.tr) + '</p>' : '')
      + P.map((p, i) => '<div class="pt"><span>' + esc(p.id) + '（' + p.max + ' 分）</span><b class="' + (c.p[i] ? 'ok">✓' : 'no">✗') + '</b></div>').join('');
    if (c.st === '待确认') {
      h += '<div class="acts"><button class="pri" id="ad">采纳 <kbd>Alt+A</kbd></button><button id="sk">跳过 <kbd>Alt+S</kbd></button>'
        + '<div class="row full"><input type="number" id="mv" step="0.5" min="0" max="' + C.full + '" value="' + c.sug + '" aria-label="修改后的分数"><button id="am">修改后采纳</button></div>'
        + '<button class="full ghost" id="fl">标记存疑 <kbd>Alt+Q</kbd></button></div>';
    } else if (c.st === '待复核' && !run) h += '<div class="acts"><button class="pri full" id="rs">我已处理，继续</button></div>';
    h += '</div>';
  } else h += '<div class="box hint" style="margin:0">还没有记录。点“开始阅卷”后，建议分和得分点会显示在这里。</div>';
  h += '<div class="grid2"><div><b>' + s.n + '</b><span>已记录</span></div><div><b>' + s.sub + '</b><span>已提交</span></div><div><b>' + s.rev + '</b><span>待复核</span></div></div>';
  return h;
}
/* ---- 网络响应取学生信息 ---- */
const pushCfg = () => window.postMessage({ aik: 'cfg', key: C.netKey || '' }, '*');
function dig(o, k) { if (!k || o == null || typeof o !== 'object') return ''; const path = k.split('.'); let c = o; for (const s of path) { c = c && c[s]; } if (c != null && typeof c !== 'object') return String(c); const q = [o]; let n = 0; while (q.length && n++ < 2000) { const x = q.shift(); if (x && typeof x === 'object') { if (x[k] != null && typeof x[k] !== 'object') return String(x[k]); for (const v in x) if (x[v] && typeof x[v] === 'object') q.push(x[v]); } } return ''; }
window.addEventListener('message', e => {
  const d = e.data; if (e.source !== window || !d || d.aik !== 'net' || !C.netKey || String(d.url).indexOf(C.netKey) < 0) return;
  try { const j = JSON.parse(d.body), no = dig(j, C.netNo), nm = dig(j, C.netName); if (no || nm) { netSid = { examNo: no.trim(), name: nm.replace(/\s/g, ''), at: Date.now() }; } } catch (x) { }
});
/* ---- 试卷截图（IndexedDB）与记录包 ---- */
const idb = () => new Promise((ok, no) => { const r = indexedDB.open('aik-img', 1); r.onupgradeneeded = () => r.result.createObjectStore('img'); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
async function imgPut(k, dataUrl) { try { const db = await idb(), tx = db.transaction('img', 'readwrite'), s = tx.objectStore('img'); s.put(dataUrl, k); const c = s.count(); c.onsuccess = () => { if (c.result > 800) { const cur = s.openCursor(); let n = c.result - 800; cur.onsuccess = () => { const x = cur.result; if (x && n-- > 0) { x.delete(); x.continue(); } }; } }; } catch (e) { } }
async function imgGet(k) { try { const db = await idb(); return await new Promise(ok => { const r = db.transaction('img').objectStore('img').get(k); r.onsuccess = () => ok(r.result); r.onerror = () => ok(null); }); } catch (e) { return null; } }
async function imgClear() { try { const db = await idb(); db.transaction('img', 'readwrite').objectStore('img').clear(); } catch (e) { } }
const CRC = (() => { const t = new Uint32Array(256); for (let n = 0; n < 256; n++) { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; t[n] = c >>> 0; } return b => { let c = ~0; for (let i = 0; i < b.length; i++) c = t[(c ^ b[i]) & 255] ^ (c >>> 8); return ~c >>> 0; }; })();
function zipStore(files) {   // files: [{name, data:Uint8Array}] —— 不压缩（图片本来就是压缩过的）
  const enc = new TextEncoder(), parts = [], cd = []; let off = 0;
  for (const f of files) {
    const nm = enc.encode(f.name), crc = CRC(f.data), h = new DataView(new ArrayBuffer(30)); h.setUint32(0, 0x04034b50, true); h.setUint16(4, 20, true); h.setUint16(6, 0x0800, true); h.setUint32(14, crc, true); h.setUint32(18, f.data.length, true); h.setUint32(22, f.data.length, true); h.setUint16(26, nm.length, true);
    parts.push(new Uint8Array(h.buffer), nm, f.data);
    const c = new DataView(new ArrayBuffer(46)); c.setUint32(0, 0x02014b50, true); c.setUint16(4, 20, true); c.setUint16(6, 20, true); c.setUint16(8, 0x0800, true); c.setUint32(16, crc, true); c.setUint32(20, f.data.length, true); c.setUint32(24, f.data.length, true); c.setUint16(28, nm.length, true); c.setUint32(42, off, true);
    cd.push(new Uint8Array(c.buffer), nm); off += 30 + nm.length + f.data.length;
  }
  const csz = cd.reduce((a, b) => a + b.length, 0), e = new DataView(new ArrayBuffer(22)); e.setUint32(0, 0x06054b50, true); e.setUint16(8, files.length, true); e.setUint16(10, files.length, true); e.setUint32(12, csz, true); e.setUint32(16, off, true);
  return new Blob([...parts, ...cd, new Uint8Array(e.buffer)], { type: 'application/zip' });
}
const dl = (blob, name) => { const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = name; document.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); };
async function exportPack() {
  msg = '正在打包…'; render(); const enc = new TextEncoder(), files = [{ name: '阅卷记录.json', data: enc.encode(JSON.stringify({ exam: C.exam, subject: C.subject, question: C.qname, full: C.full, rubric: C.rubric, rows }, null, 1)) }]; let n = 0;
  for (const r of rows) { if (!r.k) continue; const d = await imgGet(r.k); if (!d) continue; const b = atob(d.split(',')[1]), u = new Uint8Array(b.length); for (let i = 0; i < b.length; i++) u[i] = b.charCodeAt(i); files.push({ name: 'images/' + String(r.n).padStart(4, '0') + '_' + ((r.sid && (r.sid.examNo || r.sid.name)) || 'x').replace(/[\\/:*?"<>|]/g, '') + '.jpg', data: u }); n++; }
  dl(zipStore(files), '阅卷记录包.zip'); msg = '已导出记录包（含 ' + n + ' 张截图）'; render();
}
/* ---- 参考答案/细则草稿 + 版本 ---- */
const pushHist = () => { C.hist = (C.hist || []).concat([{ t: Date.now(), rubric: C.rubric, question: C.question, full: C.full }]).slice(-10); };
async function draftRubric() {
  if (!C.token || !C.api) { msg = '请先在“适配”页填写评分服务地址和访问令牌'; render(); return; }
  const el = C.sel.q && document.querySelector(C.sel.q); if (!el) { msg = '请先在“适配”页录制“题目区域”'; render(); return; }
  msg = '正在截取题目并生成草稿…'; render(); host.style.visibility = 'hidden'; await sleep(80);
  const c = await send({ type: 'capture' }); host.style.visibility = 'visible'; if (!c || !c.d) { msg = '截图失败'; render(); return; }
  const r = await send({ type: 'grade', url: C.api.replace(/\/api\/grade$/, '/api/rubric/draft'), token: C.token, body: { image: await crop(c.d, el.getBoundingClientRect()), full: C.full, hint: C.subject } });
  if (!r || !r.j || !r.j.rubric) { msg = '生成失败：' + ((r && r.e) || '无响应'); render(); return; }
  draft = r.j; msg = '已生成草稿，请检查后决定是否采用'; render();
}
function cfgExport() { const o = JSON.parse(JSON.stringify(C)); delete o.token; dl(new Blob([JSON.stringify(o, null, 1)], { type: 'application/json' }), 'AI阅卷插件配置.json'); msg = '已导出配置（不含访问令牌）'; render(); }
function cfgImport(f) { const r = new FileReader(); r.onload = () => { try { const o = JSON.parse(r.result); if (typeof o !== 'object' || !o) throw 0; const t = C.token; C = { ...D, ...o, sel: { ...D.sel, ...(o.sel || {}) }, token: o.token || t }; save(); pushCfg(); msg = '配置已导入'; } catch (e) { msg = '配置文件格式不正确'; } render(); }; r.readAsText(f); }
async function thumb(d) { try { const i = new Image(); i.src = d; await i.decode(); const k = Math.min(1, 1000 / i.width), c = document.createElement('canvas'); c.width = i.width * k; c.height = i.height * k; c.getContext('2d').drawImage(i, 0, 0, c.width, c.height); return c.toDataURL('image/jpeg', 0.7); } catch (e) { return ''; } }
async function reviseRubric() {
  if (!C.token) { msg = '请先在“适配”页填写访问令牌'; render(); return; }
  msg = 'AI 正在分析改分记录…'; render();
  const r = await send({ type: 'grade', url: C.api.replace(/\/api\/grade$/, '/api/rubric/revise'), token: C.token, body: { rubric: C.rubric, question: C.question, full: C.full, cases: corr } });
  if (!r || !r.j || !r.j.rubric) { msg = '优化失败：' + ((r && r.e) || '无响应'); render(); return; }
  rv = r.j; msg = '已生成新细则，请检查后决定是否采用'; render();
}
function tabRubric() {
  return '<div><label class="lb" for="f-full">题目满分</label><input type="number" id="f-full" data-k="full" value="' + C.full + '"></div>'
    + '<div><label class="lb" for="f-thr">存疑阈值（置信度低于它则暂停）</label><input type="number" id="f-thr" step="0.05" min="0" max="1" data-k="thr" value="' + C.thr + '"></div>'
    + '<div><label class="lb" for="f-q">题目与标准答案（可选，写得越清楚判得越准）</label><textarea id="f-q" rows="5" data-k="question">' + esc(C.question) + '</textarea></div>'
    + '<div><label class="lb" for="f-rub">评分细则（每行 得分点:分值:说明）</label><textarea id="f-rub" rows="6" data-k="rubric">' + esc(C.rubric) + '</textarea><p class="hint">说明要写清给分条件，例如 P1:2:写出顶点式。分值之和应等于满分。</p></div>'
    + '<div><label class="lb" for="f-lv">题型（决定用哪个模型，服务器可配置快/强两档）</label><select id="f-lv" data-k="qlevel"><option value="normal"' + (C.qlevel === 'normal' ? ' selected' : '') + '>默认</option><option value="fast"' + (C.qlevel === 'fast' ? ' selected' : '') + '>客观题 / 简短答案（快、省）</option><option value="strong"' + (C.qlevel === 'strong' ? ' selected' : '') + '>主观大题 / 作文（强、准）</option></select></div>'
    + '<div><label class="lb" for="f-delay">自动确认时，提交前倒计时（秒，0 为立即提交）</label><input type="number" id="f-delay" min="0" max="30" data-k="delay" value="' + C.delay + '"><p class="hint">倒计时内可点“取消”，改为人工确认。</p></div>'
    + '<div class="box"><span class="lb">参考答案与细则草稿（根据题目截图）</span><p class="hint">在“适配”页录制“题目区域”后，点按钮让 AI 先写一份答案和细则草稿，你再修改。</p>'
    + (draft ? '<p class="hint">满分 ' + draft.full + (draft.mismatch ? '（与你填的 ' + C.full + ' 不一致，采用后会改成 ' + draft.full + '）' : '') + '</p><textarea rows="4" readonly>' + esc(draft.question) + '</textarea><textarea rows="5" readonly>' + esc(draft.rubric) + '</textarea><div class="row"><button class="pri" id="drok">采用</button><button id="drno">放弃</button></div>' : '<button class="pri" id="dr">从题目截图生成草稿</button>')
    + ((C.hist || []).length ? '<div class="row" style="margin-top:8px"><select id="hs">' + C.hist.map((h, i) => '<option value="' + i + '">' + new Date(h.t).toLocaleString() + ' · ' + h.rubric.split('\n').length + ' 个得分点</option>').reverse().join('') + '</select><button id="hsr">恢复该版本</button></div>' : '') + '</div>'
    + '<div class="box"><span class="lb">根据老师改分优化细则</span><p class="hint">已收集 ' + corr.length + ' 条老师改分（AI 建议分与老师给分不同）。攒到 5 条以上再优化效果更好。</p>'
    + (rv ? '<p class="hint">' + esc(rv.notes) + '</p><textarea rows="6" readonly>' + esc(rv.rubric) + '</textarea><div class="row"><button class="pri" id="rvok">采用新细则</button><button id="rvno">放弃</button></div>'
      : '<div class="row"><button class="pri" id="rv"' + (corr.length ? '' : ' disabled') + '>让 AI 优化细则</button><button id="rvclr"' + (corr.length ? '' : ' disabled') + '>清空改分记录</button></div>') + '</div>'
    + '<div><label class="lb" for="f-spot">自动确认时的随机抽检比例（%）</label><input type="number" id="f-spot" min="0" max="100" data-k="spot" value="' + C.spot + '"><p class="hint">被抽中的卷子会停下，由老师确认后再写入。</p></div>';
}
function tabAdapt() {
  const rec = (k, t) => '<div class="rec"><span>' + t + '</span><span class="row"><span class="s ' + (C.sel[k] ? 'y' : 'n') + '">' + (C.sel[k] ? '已录制' : '未录制') + '</span><button data-p="' + k + '">' + (C.sel[k] ? '重录' : '录制') + '</button></span></div>';
  const done = ['area', 'score', 'submit', 'next'].filter(k => C.sel[k]).length;
  return '<div class="box"><span class="lb">站点适配 · 点按钮后在页面上点选对应控件（' + done + '/4）</span>' + rec('area', '答题区') + rec('score', '分数框') + rec('submit', '提交按钮') + rec('next', '下一张按钮') + rec('sid', '学生考号/姓名（上传成绩用）') + rec('q', '题目区域（生成答案/细则用，可选）') + '</div>'
    + '<div class="box"><span class="lb">成绩上传到后台（外置阅卷软件页面同样适用）</span><label class="lb" for="f-ex">考试名称</label><input type="text" id="f-ex" data-k="exam" value="' + esc(C.exam) + '" placeholder="如 八上期中"><label class="lb" for="f-sj">科目</label><input type="text" id="f-sj" data-k="subject" value="' + esc(C.subject) + '" placeholder="如 数学"><label class="lb" for="f-qn">题号</label><input type="text" id="f-qn" data-k="qname" value="' + esc(C.qname) + '" placeholder="如 第18题（留空为总分）"><label class="hint" style="display:flex;gap:6px;align-items:center"><input type="checkbox" data-k="upImg"' + (C.upImg ? ' checked' : '') + '>同时上传试卷截图到后台（教师和家长可回看原卷；服务器需开启 STORE_IMAGES）</label><p class="hint">三项都填并录制学生信息位置后，每批完一张自动上传；断网会暂存，恢复后自动补传。</p></div>'
    + '<div class="box"><span class="lb">从网络接口取学生信息（高级，可选）</span><label class="lb" for="f-nk">接口地址包含的关键字</label><input type="text" id="f-nk" data-k="netKey" value="' + esc(C.netKey) + '" placeholder="如 getPaperInfo"><label class="lb" for="f-nn">考号字段名</label><input type="text" id="f-nn" data-k="netNo" value="' + esc(C.netNo) + '" placeholder="如 examNo 或 data.student.no"><label class="lb" for="f-nm">姓名字段名</label><input type="text" id="f-nm" data-k="netName" value="' + esc(C.netName) + '" placeholder="如 studentName"><p class="hint">阅卷平台加载每份试卷时会请求一个接口，里面通常带学生信息。在浏览器按 F12 → Network 找到它，把地址里的关键字和字段名填在这里，学生就不会和试卷错位。最近一次读到：' + (netSid ? esc((netSid.examNo || '') + ' ' + (netSid.name || '')) : '还没有') + '</p></div>'
    + '<div class="box"><span class="lb">配置</span><div class="row"><button id="cfx">导出配置</button><label class="btn-l"><input type="file" id="cfi" accept="application/json,.json" hidden>导入配置</label></div></div>'
    + '<div><label class="lb" for="f-api">评分服务地址（留空为演示模式）</label><input type="text" id="f-api" data-k="api" value="' + esc(C.api) + '" placeholder="https://"></div>'
    + '<div><label class="lb" for="f-tk">访问令牌（后台“我的账号”里生成）</label><input type="password" id="f-tk" data-k="token" value="' + esc(C.token) + '" autocomplete="off"></div>'
    + '<div><label class="lb" for="f-dash">后台看板地址</label><input type="text" id="f-dash" data-k="dash" value="' + esc(C.dash) + '"></div>'
    + '<p class="hint">适配失败时只显示建议分，由老师手动填写。使用前请确认学校和平台允许此类工具。</p>';
}
function tabLog(s) {
  const P = pts();
  return '<div class="row"><label class="hint" style="margin:0;display:flex;gap:6px;align-items:center"><input type="checkbox" data-k="keepImg"' + (C.keepImg ? ' checked' : '') + '>保存试卷截图（记录包用）</label></div><div class="row"><button id="csv">导出 CSV</button><button id="jsn">导出 JSON</button><button id="pkg">导出记录包</button><button class="dng" id="clr">清空记录</button><span class="hint" style="margin:0 0 0 auto">平均 ' + s.avg + ' / ' + C.full + '</span></div>'
    + '<div>' + P.map((p, i) => '<div class="row" style="justify-content:space-between"><span class="hint" style="margin:0">' + esc(p.id) + ' 得分率</span><b>' + s.rate[i] + '%</b></div><div class="meter"><i style="width:' + s.rate[i] + '%;background:var(--ac)"></i></div>').join('') + '</div>'
    + (rows.length ? '<table><tr><th>卷</th>' + P.map(p => '<th>' + esc(p.id) + '</th>').join('') + '<th>建议</th><th>实得</th><th>状态</th></tr>' + rows.slice().reverse().slice(0, 15).map(r => '<tr><td>' + r.n + '</td>' + P.map((p, i) => '<td class="' + (r.p[i] ? 'ok">✓' : 'no">✗') + '</td>').join('') + '<td>' + r.sug + '</td><td>' + r.act + '</td><td>' + esc(r.st) + '</td></tr>').join('') + '</table>' : '<p class="hint">暂无记录。</p>');
}
function render() {
  if (!open) { sh.innerHTML = '<style>' + css + '</style><button class="pill" id="pill">AI 阅卷' + (run ? ' ●' : '') + '</button>'; $('#pill').onclick = () => { open = true; render(); }; return; }
  const s = stats(), T = [['run', '阅卷'], ['rub', '细则'], ['ad', '适配'], ['log', '记录']];

  const panelDict = {
    'AI 阅卷':'AI Grading','AI 智能阅卷':'AI Grading','后台看板':'Dashboard','收起':'Collapse',
    '阅卷':'Grading','细则':'Rubric','适配':'Setup','记录':'Records','暂无记录。':'No records yet.',
    '暂无记录':'No records','未开始':'Not started','开始':'Start','暂停':'Pause','继续':'Resume',
    '停止':'Stop','保存':'Save','取消':'Cancel','确定':'Confirm','删除':'Delete','清空':'Clear',
    '导出':'Export','上传':'Upload','下载':'Download','刷新':'Refresh','设置':'Settings',
    '题目':'Question','科目':'Subject','考试':'Exam','试卷':'Exam paper','学生':'Student',
    '考号':'Student ID','姓名':'Name','分数':'Score','总分':'Total score','满分':'Maximum score',
    '得分':'Score','状态':'Status','操作':'Actions','待复核':'Pending review','待确认':'Pending confirmation',
    '已确认':'Confirmed','存疑':'Flagged','陪跑已记录':'Shadow record','待上传':'Pending upload',
    '无学生信息':'No student information','未识别到学生考号/姓名，成绩没有上传（请在“适配”页录制学生信息位置）':'Student ID or name was not detected. Scores were not uploaded. Configure the student information selector in Setup.',
    '与上一张是同一个学生':'Same student as the previous paper',
    '请在页面上点击对应的元素…':'Click the matching element on the page…',
    '已录制，可继续录制其他控件':'Recorded. You can configure another field.',
    '请选择':'Please select','请输入':'Please enter','自动':'Automatic','手动':'Manual',
    '自动阅卷':'Automatic grading','人工复核':'Manual review','智能阅卷':'AI grading',
    '置信度':'Confidence','阈值':'Threshold','延迟':'Delay','批量':'Batch size',
    '评分细则':'Scoring rubric','添加得分点':'Add scoring point','得分点':'Scoring point',
    '运行中':'Running','已停止':'Stopped','成功':'Success','失败':'Failed',
    '上传成功':'Uploaded successfully','上传失败':'Upload failed','等待上传':'Waiting to upload',
    '配置':'Configuration','接口地址':'API endpoint','接口令牌':'API token','测试':'Test',
    '录制':'Capture','录制控件':'Capture field','学生信息':'Student information',
    '页面适配':'Page setup','后台连接':'Dashboard connection','成绩上传':'Score upload',
    '阅卷记录':'Grading records','清空记录':'Clear records','确认清空全部记录？':'Clear all records?',
    '确定清空':'Confirm clear','已载入':'Loaded','加载失败':'Failed to load',
    '上传中…':'Uploading…','处理中…':'Processing…','等待中…':'Waiting…',
    '请先填写':'Please enter first','分':'points','张':'papers','条':'records',
    'AI 智能阅卷助手':'AI Grading Assistant'
  };
  function translatePanel() {
    if (extLocale !== 'en') return;
    const walk = node => {
      if (node.nodeType === 3) {
        const raw = node.__zhixuRawText || node.nodeValue;
        node.__zhixuRawText = raw;
        const key = raw.replace(/\s+/g, ' ').trim();
        if (panelDict[key]) node.nodeValue = raw.replace(key, panelDict[key]);
      } else if (node.nodeType === 1 && !/^(SCRIPT|STYLE|TEXTAREA|INPUT|SELECT|OPTION)$/.test(node.tagName)) {
        ['title','aria-label','placeholder'].forEach(a => {
          if (node.hasAttribute(a)) {
            node.__zhixuRawAttrs = node.__zhixuRawAttrs || {};
            if (!(a in node.__zhixuRawAttrs)) node.__zhixuRawAttrs[a] = node.getAttribute(a);
            const key = node.__zhixuRawAttrs[a].replace(/\s+/g, ' ').trim();
            if (panelDict[key]) node.setAttribute(a, panelDict[key]);
          }
        });
        Array.from(node.childNodes).forEach(walk);
      }
    };
    Array.from(sh.childNodes).forEach(walk);
  }

  sh.innerHTML = '<style>' + css + '</style><div class="p"><div class="hd"><div class="ttl"><i class="dot ' + (run ? 'on' : '') + '"></i>AI 智能阅卷</div><div class="row"><select id="gradeLang" aria-label="Language" style="max-width:90px;padding:4px;border:1px solid var(--ln);border-radius:6px;background:var(--bg);color:var(--tx)"><option value="zh">中文</option><option value="en">English</option></select><button class="ghost" id="dash">后台看板</button><button class="ghost" id="min" aria-label="收起">收起</button></div></div>'
    + '<div class="tabs" role="tablist">' + T.map(t => '<button role="tab" data-t="' + t[0] + '" class="' + (tab === t[0] ? 'on' : '') + '">' + t[1] + '</button>').join('') + '</div>'
    + '<div class="bd">' + (tab === 'run' ? tabRun(s) : tab === 'rub' ? tabRubric() : tab === 'ad' ? tabAdapt() : tabLog(s)) + '</div>'
    + '<div class="ft"><span>' + esc(msg) + '</span><span>' + s.n + ' 张</span></div></div>';
  translatePanel();
  const langSelect = $('#gradeLang'); if (langSelect) { langSelect.value = extLocale; langSelect.onchange = () => { extLocale = langSelect.value === 'en' ? 'en' : 'zh'; chrome.storage.local.set({ locale: extLocale }, render); }; }
  { const hd = sh.querySelector('.hd'); if (hd) hd.onpointerdown = e => { if (e.target.closest('button')) return; const sx = e.clientX, r0 = parseFloat(host.style.right) || 0; hd.setPointerCapture(e.pointerId); hd.style.cursor = 'grabbing';
      hd.onpointermove = m => { host.style.right = Math.max(0, Math.min(innerWidth - 380, r0 - (m.clientX - sx))) + 'px'; };
      hd.onpointerup = () => { hd.onpointermove = null; hd.onpointerup = null; hd.style.cursor = ''; C.pos = parseFloat(host.style.right) || 0; save(); }; }; }
  sh.querySelectorAll('[data-t]').forEach(b => b.onclick = () => { tab = b.dataset.t; render(); });
  sh.querySelectorAll('[data-k]').forEach(e => e.onchange = () => { const k = e.dataset.k; C[k] = e.type === 'number' ? +e.value : e.type === 'checkbox' ? e.checked : e.value; save(); if (k === 'netKey') pushCfg(); });
  sh.querySelectorAll('[data-p]').forEach(b => b.onclick = () => { pick = b.dataset.p; msg = '请在页面上点击对应的元素…'; render(); });
  sh.querySelectorAll('[data-m]').forEach(b => b.onclick = () => { C.mode = b.dataset.m; save(); render(); });
  const on = (id, f) => { const e = $(id); if (e) e.onclick = f; };
  on('#go', () => { if (run) { run = false; msg = '已暂停'; render(); } else resume(); });
  on('#min', () => { open = false; render(); });
  on('#dash', () => { if (C.dash) window.open(C.dash, '_blank'); else { tab = 'ad'; msg = '请先填写后台看板地址'; render(); } });
  on('#cdx', () => { cdCancel = true; });
  on('#rv', reviseRubric);
  on('#dr', draftRubric); on('#drno', () => { draft = null; render(); });
  on('#drok', () => { pushHist(); C.rubric = draft.rubric; C.question = draft.question; C.full = draft.full; draft = null; msg = '已采用草稿'; save(); render(); });
  on('#hsr', () => { const h = C.hist[+$('#hs').value]; if (h) { pushHist(); C.rubric = h.rubric; C.question = h.question; C.full = h.full; msg = '已恢复到所选版本'; save(); render(); } });
  on('#cfx', cfgExport); on('#pkg', exportPack); on('#jsn', () => dl(new Blob([JSON.stringify(rows, null, 1)], { type: 'application/json' }), '阅卷记录.json'));
  { const f = $('#cfi'); if (f) f.onchange = () => f.files[0] && cfgImport(f.files[0]); }
  on('#rvok', () => { pushHist(); C.rubric = rv.rubric; corr = []; rv = null; msg = '已采用新细则'; save(); render(); });
  on('#rvno', () => { rv = null; render(); });
  on('#rvclr', () => { corr = []; rv = null; save(); render(); });
  on('#ad', () => decide('adopt', cur.sug));
  on('#am', () => decide('adopt', +$('#mv').value));
  on('#sk', () => decide('skip'));
  on('#fl', () => decide('flag'));
  on('#rs', resume);
  on('#clr', () => { rows = []; cur = null; imgClear(); save(); render(); });
  on('#csv', exportCsv);
}
setInterval(() => { if (run && open && tab === 'run') { const e = $('.bd'); if (e && !sh.activeElement) render(); } }, 1000);
document.addEventListener('keydown', e => {
  if (!e.altKey || !cur || cur.st !== '待确认') return;
  const k = e.key.toLowerCase();
  if (k === 'a') { e.preventDefault(); decide('adopt', cur.sug); }
  else if (k === 's') { e.preventDefault(); decide('skip'); }
  else if (k === 'q') { e.preventDefault(); decide('flag'); }
}, true);
chrome.runtime.onMessage.addListener(m => { if (m.type === 'toggle') { open = !open; render(); } });
chrome.storage.local.get(['cfg', 'rows', 'ob', 'corr', 'locale', 'accountSync'], v => {
  extLocale = v.locale === 'en' || (!v.locale && /^en(?:-|$)/i.test(navigator.language || '')) ? 'en' : 'zh';
  outbox = v.ob || []; corr = v.corr || [];
  if (v.cfg) {
    const o = v.cfg;
    if (!o.mode) o.mode = o.shadow ? 'shadow' : o.host === false ? 'manual' : 'host';
    C = { ...D, ...o, sel: { ...D.sel, ...(o.sel || {}) } };
    if (!C.dash) C.dash = DASH;
    if (C.api === '' && o.api === undefined) C.api = D.api;
  }
  if (v.accountSync && v.accountSync.status === 'reauth_required') msg = '账号安全信息已变更或阅卷令牌已撤销，请登录网页版重新生成访问令牌并更新扩展设置。';
  rows = v.rows || []; cur = rows[rows.length - 1] || null; if (C.pos) host.style.right = C.pos + 'px'; pushCfg(); render(); flush();
});
})();
