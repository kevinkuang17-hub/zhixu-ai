/* ★ 2026-11-08「语音播放会把表情也会说出来」：浏览器朗读前统一去掉表情和装饰符号（😀 ⭐ ✔ 🔊 ▶ …），整页所有 SpeechSynthesisUtterance 都走这里 */
(function () {
  var O = window.SpeechSynthesisUtterance;
  var RE = /[\u{1F000}-\u{1FAFF}\u{1F1E6}-\u{1F1FF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{2190}-\u{21FF}\u{25A0}-\u{25FF}\u{2300}-\u{23FF}\u{3030}\u{303D}\u{3297}\u{3299}\u{FE0F}\u{200D}\u{20E3}\u{E0020}-\u{E007F}]/gu;
  function clean(t) { return String(t == null ? '' : t).replace(RE, ' ').replace(/\s{2,}/g, ' ').trim(); }
  window.lqNoEmoji = clean;
  if (!O) { return; }
  function N(t) { var u = new O(clean(t)); return u; }
  N.prototype = O.prototype;
  try { window.SpeechSynthesisUtterance = N; } catch (e) { /* 只读就算了 */ }
})();
