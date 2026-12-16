/* ============================================================================
 * 知序多邻国 · 拽姐换装衣帽间 & 国际学伴天团 (zhixu_duo_cast.js)
 * 1. 拽姐小紫 1:1 酷拽卡通形象：支持自由换发型(6)、发色(6)、衣服(6)、肤色(5)、配饰(6)
 * 2. 6 位国际特色学伴（拽姐小紫、棕熊大壮、阳光少女莱拉、运动少年里奥、酷奶奶露西、小知猫头鹰）
 *    在听力辨音与句子积木题中轮流立体登场说话（带张嘴动效 + 专属性格台词 + 角色音色）
 * ============================================================================ */
(function () {
  if (window.ZXDuoCast) return;

  var AVATAR_KEY = 'zx_duo_zoe_avatar_v1';

  var HAIR_STYLES = [
    { id: 'long', name: '经典齐刘海长直' },
    { id: 'twin', name: '甜酷双马尾' },
    { id: 'bun', name: '元气丸子头' },
    { id: 'bob', name: '酷飒短波波' },
    { id: 'wave', name: '星河大波浪' },
    { id: 'high', name: '活力高马尾' }
  ];
  var HAIR_COLORS = [
    { id: '#7c3aed', dark: '#5b21b6', name: '拽姐紫' },
    { id: '#ec4899', dark: '#be185d', name: '樱花粉' },
    { id: '#2563eb', dark: '#1d4ed8', name: '星空蓝' },
    { id: '#1e293b', dark: '#0f172a', name: '酷炫黑' },
    { id: '#d97706', dark: '#92400e', name: '蜂蜜金' },
    { id: '#10b981', dark: '#047857', name: '薄荷绿' }
  ];
  var OUTFITS = [
    { id: 'hoodie', name: '经典紫卫衣', c1: '#6d28d9', c2: '#4c1d95' },
    { id: 'jacket', name: '酷炫皮夹克', c1: '#1e293b', c2: '#0f172a' },
    { id: 'jk', name: '学院风衬衫', c1: '#f8fafc', c2: '#e11d48' },
    { id: 'space', name: '星际宇航服', c1: '#e0f2fe', c2: '#0284c7' },
    { id: 'hanfu', name: '国风小汉服', c1: '#f472b6', c2: '#db2777' },
    { id: 'street', name: '街头潮T恤', c1: '#06b6d4', c2: '#0e7490' }
  ];
  var SKINS = [
    { id: '#fde8d7', cheek: '#fca5a5', name: '瓷白' },
    { id: '#f5d0b5', cheek: '#f87171', name: '自然暖白' },
    { id: '#e5b28a', cheek: '#ea580c', name: '元气小麦' },
    { id: '#c68b59', cheek: '#b45309', name: '健康蜜糖' },
    { id: '#8d5524', cheek: '#7c2d12', name: '阳光古铜' }
  ];
  var ACCS = [
    { id: 'none', name: '无配饰' },
    { id: 'shades', name: '🕶️ 酷炫墨镜' },
    { id: 'headphones', name: '🎧 猫耳耳机' },
    { id: 'crown', name: '👑 迷你皇冠' },
    { id: 'starclip', name: '⭐ 星星发卡' },
    { id: 'choker', name: '💜 酷女孩颈链' }
  ];

  function loadAvatar() {
    try {
      var s = JSON.parse(localStorage.getItem(AVATAR_KEY) || '{}') || {};
      return {
        mode: s.mode || 'greenbird',
        hair: s.hair || 'long',
        hairColor: s.hairColor || '#7c3aed',
        outfit: s.outfit || 'hoodie',
        skin: s.skin || '#fde8d7',
        acc: s.acc || 'none'
      };
    } catch (_) {
      return { mode: 'greenbird', hair: 'long', hairColor: '#7c3aed', outfit: 'hoodie', skin: '#fde8d7', acc: 'none' };
    }
  }
  function saveAvatar(a) {
    try { localStorage.setItem(AVATAR_KEY, JSON.stringify(a)); } catch (_) {}
  }

  function renderZoeSvg(cfg, size, mood) {
    var a = cfg || loadAvatar();
    var sz = size || 84;
    var hcObj = HAIR_COLORS.find(function (x) { return x.id === a.hairColor; }) || HAIR_COLORS[0];
    var hc = hcObj.id, hd = hcObj.dark;
    var skObj = SKINS.find(function (x) { return x.id === a.skin; }) || SKINS[0];
    var sk = skObj.id, ch = skObj.cheek;
    var ofObj = OUTFITS.find(function (x) { return x.id === a.outfit; }) || OUTFITS[0];

    var hairBack = '';
    if (a.hair === 'long') hairBack = '<path d="M22 46 Q20 96 28 112 L92 112 Q100 96 98 46 Q96 14 60 14 Q24 14 22 46 Z" fill="' + hd + '"/>';
    else if (a.hair === 'twin') hairBack = '<circle cx="20" cy="60" r="16" fill="' + hd + '"/><ellipse cx="16" cy="86" rx="11" ry="22" fill="' + hc + '"/><circle cx="100" cy="60" r="16" fill="' + hd + '"/><ellipse cx="104" cy="86" rx="11" ry="22" fill="' + hc + '"/><path d="M26 48 Q26 16 60 16 Q94 16 94 48 Z" fill="' + hd + '"/>';
    else if (a.hair === 'bun') hairBack = '<circle cx="60" cy="14" r="16" fill="' + hc + '"/><circle cx="60" cy="14" r="12" fill="none" stroke="' + hd + '" stroke-width="2.5"/><path d="M26 52 Q26 18 60 18 Q94 18 94 52 Z" fill="' + hd + '"/>';
    else if (a.hair === 'bob') hairBack = '<path d="M24 52 Q22 80 34 86 L86 86 Q98 80 96 52 Q94 16 60 16 Q26 16 24 52 Z" fill="' + hd + '"/>';
    else if (a.hair === 'wave') hairBack = '<path d="M18 50 Q12 72 22 88 Q16 102 28 112 L92 112 Q104 102 98 88 Q108 72 102 50 Q98 14 60 14 Q22 14 18 50 Z" fill="' + hd + '"/>';
    else hairBack = '<ellipse cx="86" cy="28" rx="16" ry="22" transform="rotate(24 86 28)" fill="' + hc + '"/><path d="M26 52 Q26 18 60 18 Q94 18 94 52 Z" fill="' + hd + '"/>';

    var outfitSvg = '<path d="M24 118 Q28 92 60 92 Q92 92 96 118 Z" fill="' + ofObj.c1 + '"/>';
    if (a.outfit === 'hoodie') outfitSvg += '<path d="M40 94 Q60 108 80 94" fill="none" stroke="' + ofObj.c2 + '" stroke-width="5" stroke-linecap="round"/><line x1="52" y1="101" x2="52" y2="114" stroke="#e9d5ff" stroke-width="2.5" stroke-linecap="round"/><line x1="68" y1="101" x2="68" y2="114" stroke="#e9d5ff" stroke-width="2.5" stroke-linecap="round"/>';
    else if (a.outfit === 'jk') outfitSvg += '<polygon points="48,93 60,108 72,93" fill="#fff"/><polygon points="56,102 64,102 60,115" fill="' + ofObj.c2 + '"/>';
    else if (a.outfit === 'jacket') outfitSvg += '<polygon points="46,93 60,112 74,93" fill="#e11d48"/><line x1="60" y1="102" x2="60" y2="118" stroke="#94a3b8" stroke-width="2"/>';
    else if (a.outfit === 'hanfu') outfitSvg += '<path d="M42 94 L68 118 M78 94 L56 114" stroke="#fff" stroke-width="4" stroke-linecap="round"/>';
    else if (a.outfit === 'space') outfitSvg += '<rect x="44" y="102" width="32" height="12" rx="4" fill="' + ofObj.c2 + '"/><circle cx="52" cy="108" r="2.5" fill="#facc15"/><circle cx="60" cy="108" r="2.5" fill="#4ade80"/>';

    var accSvg = '';
    if (a.acc === 'shades') accSvg = '<rect x="34" y="51" width="22" height="13" rx="5" fill="#0f172a"/><rect x="64" y="51" width="22" height="13" rx="5" fill="#0f172a"/><line x1="56" y1="56" x2="64" y2="56" stroke="#0f172a" stroke-width="3"/><line x1="38" y1="54" x2="46" y2="54" stroke="#38bdf8" stroke-width="2" opacity=".7"/>';
    else if (a.acc === 'headphones') accSvg = '<path d="M24 58 A36 36 0 0 1 96 58" fill="none" stroke="#ec4899" stroke-width="6"/><polygon points="32,26 42,20 40,34" fill="#ec4899"/><polygon points="88,26 78,20 80,34" fill="#ec4899"/><rect x="18" y="48" width="11" height="22" rx="5" fill="#a855f7"/><rect x="91" y="48" width="11" height="22" rx="5" fill="#a855f7"/>';
    else if (a.acc === 'crown') accSvg = '<polygon points="42,24 46,8 55,18 60,6 65,18 74,8 78,24" fill="#facc15" stroke="#d97706" stroke-width="2"/>';
    else if (a.acc === 'starclip') accSvg = '<polygon points="82,32 85,38 92,39 87,43 88,50 82,46 76,50 77,43 72,39 79,38" fill="#facc15" stroke="#fff" stroke-width="1.5"/>';
    else if (a.acc === 'choker') accSvg = '<rect x="49" y="88" width="22" height="6" rx="3" fill="#1e1b4b"/><circle cx="60" cy="91" r="2.8" fill="#c084fc"/>';

    var mouth = mood === 'talk'
      ? '<ellipse cx="60" cy="76" rx="5.5" ry="4" fill="#9f1239"/>'
      : '<path d="M53 76 Q60 73 68 75" fill="none" stroke="#4c1d95" stroke-width="2.6" stroke-linecap="round"/>';

    return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block;overflow:visible">'
      + '<circle cx="60" cy="60" r="56" fill="#f3e8ff"/>'
      + hairBack + outfitSvg
      + '<rect x="52" y="80" width="16" height="16" rx="6" fill="' + sk + '"/>'
      + '<circle cx="60" cy="58" r="29" fill="' + sk + '"/>'
      + '<ellipse cx="42" cy="67" rx="5" ry="2.8" fill="' + ch + '" opacity=".4"/>'
      + '<ellipse cx="78" cy="67" rx="5" ry="2.8" fill="' + ch + '" opacity=".4"/>'
      /* 经典拽姐半眯酷眼神 */
      + '<circle cx="46" cy="58" r="5.5" fill="#fff"/><circle cx="47" cy="58" r="3.2" fill="#1e1b4b"/>'
      + '<circle cx="74" cy="58" r="5.5" fill="#fff"/><circle cx="75" cy="58" r="3.2" fill="#1e1b4b"/>'
      + '<path d="M39 54 L54 55" stroke="' + hd + '" stroke-width="3.6" stroke-linecap="round"/>'
      + '<path d="M66 55 L81 54" stroke="' + hd + '" stroke-width="3.6" stroke-linecap="round"/>'
      + mouth
      /* 齐刘海/前发 */
      + '<path d="M30 48 Q34 24 60 24 Q86 24 90 48 Q74 42 60 45 Q46 42 30 48 Z" fill="' + hc + '"/>'
      + accSvg + '</svg>';
  }

  function renderBearSvg(size, mood) {
    var sz = size || 84;
    var m = mood === 'talk' ? '<ellipse cx="60" cy="75" rx="6" ry="4.5" fill="#7c2d12"/>' : '<path d="M52 74 Q60 80 68 74" fill="none" stroke="#451a03" stroke-width="2.8" stroke-linecap="round"/>';
    return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block">'
      + '<circle cx="60" cy="60" r="56" fill="#fef3c7"/>'
      + '<path d="M22 118 Q26 90 60 90 Q94 90 98 118 Z" fill="#dc2626"/>'
      + '<circle cx="32" cy="30" r="14" fill="#92400e"/><circle cx="32" cy="30" r="7" fill="#d97706"/>'
      + '<circle cx="88" cy="30" r="14" fill="#92400e"/><circle cx="88" cy="30" r="7" fill="#d97706"/>'
      + '<circle cx="60" cy="58" r="33" fill="#92400e"/>'
      + '<rect x="28" y="34" width="64" height="10" rx="5" fill="#ef4444"/><rect x="28" y="38" width="64" height="3" fill="#fff"/>'
      + '<ellipse cx="60" cy="68" rx="17" ry="13" fill="#fde68a"/>'
      + '<ellipse cx="60" cy="63" rx="6" ry="4" fill="#451a03"/>'
      + '<circle cx="46" cy="54" r="4" fill="#1c1917"/><circle cx="74" cy="54" r="4" fill="#1c1917"/>'
      + m + '</svg>';
  }

  function renderLailaSvg(size, mood) {
    var sz = size || 84;
    var m = mood === 'talk' ? '<ellipse cx="60" cy="74" rx="5.5" ry="4" fill="#be123c"/>' : '<path d="M50 72 Q60 81 70 72" fill="none" stroke="#9f1239" stroke-width="2.8" stroke-linecap="round"/>';
    return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block">'
      + '<circle cx="60" cy="60" r="56" fill="#e0f2fe"/>'
      + '<path d="M22 118 Q24 22 60 22 Q96 22 98 118 Z" fill="#0284c7"/>'
      + '<circle cx="60" cy="58" r="25" fill="#e5b28a"/>'
      + '<circle cx="49" cy="56" r="4.2" fill="#1e293b"/><circle cx="71" cy="56" r="4.2" fill="#1e293b"/>'
      + '<ellipse cx="42" cy="65" rx="4.5" ry="2.5" fill="#fb7185" opacity=".45"/><ellipse cx="78" cy="65" rx="4.5" ry="2.5" fill="#fb7185" opacity=".45"/>'
      + m + '<path d="M32 45 Q60 28 88 45" fill="none" stroke="#38bdf8" stroke-width="4"/></svg>';
  }

  function renderLeoSvg(size, mood) {
    var sz = size || 84;
    var m = mood === 'talk' ? '<ellipse cx="60" cy="75" rx="6" ry="4.2" fill="#b91c1c"/>' : '<path d="M51 73 Q60 80 69 73" fill="none" stroke="#7c2d12" stroke-width="2.8" stroke-linecap="round"/>';
    return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block">'
      + '<circle cx="60" cy="60" r="56" fill="#dcfce7"/>'
      + '<path d="M26 118 Q30 92 60 92 Q90 92 94 118 Z" fill="#16a34a"/>'
      + '<circle cx="40" cy="30" r="14" fill="#1e293b"/><circle cx="60" cy="24" r="16" fill="#1e293b"/><circle cx="80" cy="30" r="14" fill="#1e293b"/><circle cx="30" cy="44" r="11" fill="#1e293b"/><circle cx="90" cy="44" r="11" fill="#1e293b"/>'
      + '<circle cx="60" cy="60" r="27" fill="#c68b59"/>'
      + '<circle cx="49" cy="58" r="4.2" fill="#0f172a"/><circle cx="71" cy="58" r="4.2" fill="#0f172a"/>'
      + m + '</svg>';
  }

  function renderLucySvg(size, mood) {
    var sz = size || 84;
    var m = mood === 'talk' ? '<ellipse cx="60" cy="75" rx="5" ry="3.8" fill="#be185d"/>' : '<path d="M52 74 Q60 79 68 74" fill="none" stroke="#9d174d" stroke-width="2.6" stroke-linecap="round"/>';
    return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block">'
      + '<circle cx="60" cy="60" r="56" fill="#fce7f3"/>'
      + '<path d="M26 118 Q30 92 60 92 Q90 92 94 118 Z" fill="#db2777"/>'
      + '<circle cx="60" cy="18" r="14" fill="#e2e8f0"/>'
      + '<circle cx="60" cy="56" r="30" fill="#cbd5e1"/>'
      + '<circle cx="60" cy="60" r="26" fill="#fde8d7"/>'
      + '<circle cx="48" cy="58" r="8" fill="none" stroke="#334155" stroke-width="2.5"/><circle cx="72" cy="58" r="8" fill="none" stroke="#334155" stroke-width="2.5"/><line x1="56" y1="58" x2="64" y2="58" stroke="#334155" stroke-width="2.5"/>'
      + '<circle cx="48" cy="58" r="3" fill="#0f172a"/><circle cx="72" cy="58" r="3" fill="#0f172a"/>'
      + m + '</svg>';
  }

  function renderGreenBirdSvg(size, mood) {
    var sz = size || 84;
    var beak = mood === 'talk'
      ? '<polygon points="52,62 68,62 60,76" fill="#f59e0b"/><polygon points="55,64 65,64 60,71" fill="#991b1b"/>'
      : '<polygon points="51,61 69,61 60,74" fill="#fbbf24" stroke="#d97706" stroke-width="1.5" stroke-linejoin="round"/>';
    return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block;overflow:visible">'
      + '<circle cx="60" cy="60" r="56" fill="#ecfccb"/>'
      /* 萌绿圆滚滚小鸟身体 + 头顶呆毛 */
      + '<ellipse cx="52" cy="18" rx="7" ry="13" transform="rotate(-18 52 18)" fill="#58cc02"/>'
      + '<ellipse cx="64" cy="16" rx="8" ry="14" transform="rotate(14 64 16)" fill="#58cc02"/>'
      + '<ellipse cx="22" cy="68" rx="12" ry="20" transform="rotate(18 22 68)" fill="#46a302"/>'
      + '<ellipse cx="98" cy="68" rx="12" ry="20" transform="rotate(-18 98 68)" fill="#46a302"/>'
      + '<rect x="24" y="24" width="72" height="78" rx="36" fill="#58cc02"/>'
      + '<ellipse cx="60" cy="84" rx="22" ry="14" fill="#89e219" opacity=".65"/>'
      /* 标志性大圆眼圈 + 亮晶晶大眼睛 */
      + '<circle cx="44" cy="52" r="17" fill="#89e219"/><circle cx="76" cy="52" r="17" fill="#89e219"/>'
      + '<circle cx="44" cy="52" r="13.5" fill="#fff"/><circle cx="76" cy="52" r="13.5" fill="#fff"/>'
      + '<circle cx="46" cy="52" r="7.2" fill="#111827"/><circle cx="74" cy="52" r="7.2" fill="#111827"/>'
      + '<circle cx="49" cy="48" r="2.8" fill="#fff"/><circle cx="77" cy="48" r="2.8" fill="#fff"/>'
      /* 萌黄小嘴与小脚丫 */
      + beak
      + '<ellipse cx="46" cy="103" rx="9" ry="5" fill="#f59e0b"/><ellipse cx="74" cy="103" rx="9" ry="5" fill="#f59e0b"/>'
      + '</svg>';
  }

  var CAST = [
    { id: 'zoe', name: '拽姐小紫', tag: '酷拽学霸', line: '听好了，这句我只读一遍哦🙄', pitch: 0.92, rate: 0.92, render: function (sz, m) { return renderZoeSvg(null, sz, m); } },
    { id: 'greenbird', name: '绿鸟多宝', tag: '元气绿鸟', line: '冲呀！跟着绿鸟多宝大声读💚', pitch: 1.12, rate: 0.96, render: renderGreenBirdSvg },
    { id: 'bear', name: '棕熊大壮', tag: '暖心健身熊', line: '放轻松，听大壮稳稳读给你听🐻', pitch: 0.72, rate: 0.88, render: renderBearSvg },
    { id: 'laila', name: '阳光莱拉', tag: '国际学伴', line: '太棒啦！一起大声听读吧🌟', pitch: 1.15, rate: 0.96, render: renderLailaSvg },
    { id: 'leo', name: '少年里奥', tag: '活力运动王', line: '冲冲冲！听清每个单词⚡', pitch: 1.08, rate: 1.0, render: renderLeoSvg },
    { id: 'lucy', name: '酷奶奶露西', tag: '优雅侦探', line: '小家伙，考考你的耳朵灵不灵😎', pitch: 0.96, rate: 0.9, render: renderLucySvg }
  ];

  function getSpeaker(seed) {
    var idx = Math.abs(Number(seed || 0)) % CAST.length;
    return CAST[idx];
  }

  function openDressUpModal() {
    var old = document.getElementById('zxZoeDressModal');
    if (old) old.remove();
    var st = loadAvatar();
    var m = document.createElement('div');
    m.id = 'zxZoeDressModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99998;background:rgba(15,23,42,.74);backdrop-filter:blur(8px);display:flex;align-items:center;justify-content:center;padding:14px';
    m.onclick = function (e) { if (e.target === m) m.remove(); };

    function renderModalBody() {
      var pills = function (list, key, isColor) {
        return list.map(function (it) {
          var act = st[key] === it.id;
          return '<button type="button" data-k="' + key + '" data-v="' + it.id + '" style="border:' + (act ? '2px solid #7c3aed' : '1px solid #e2e8f0') + ';background:' + (act ? '#f3e8ff' : '#fff') + ';border-radius:999px;padding:5px 11px;font-size:12px;font-weight:800;color:#1e293b;cursor:pointer;display:inline-flex;align-items:center;gap:5px">'
            + (isColor ? '<span style="width:14px;height:14px;border-radius:50%;background:' + it.id + ';border:1px solid rgba(0,0,0,.15)"></span>' : '')
            + it.name + '</button>';
        }).join('');
      };
      var previewSvg = st.mode === 'zoe' ? renderZoeSvg(st, 126, 'idle') : renderGreenBirdSvg(126, 'talk');
      var quoteTxt = st.mode === 'zoe' ? '“哼，这套拽姐造型还算有点品位～”' : '“啾啾！元气绿鸟多宝随时陪你冲连胜💚”';
      m.innerHTML = '<div style="background:#fff;border-radius:28px;max-width:440px;width:100%;max-height:90dvh;overflow-y:auto;padding:18px 18px 20px;box-shadow:0 24px 64px rgba(0,0,0,.38)">'
        + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">'
        + '<strong style="font-size:16px;color:#15803d">🎨 多邻国形象与拽姐换装</strong>'
        + '<button type="button" id="zxZoeClose" style="border:0;background:#f1f5f9;border-radius:999px;padding:5px 12px;font-size:12px;font-weight:800;cursor:pointer">完成</button></div>'
        + '<div style="display:flex;gap:8px;margin-bottom:10px">'
        + '<button type="button" data-k="mode" data-v="greenbird" style="flex:1;padding:8px;border-radius:14px;border:' + (st.mode !== 'zoe' ? '2px solid #58cc02;background:#ecfccb;color:#166534' : '1px solid #e2e8f0;background:#fff;color:#475569') + ';font-size:13px;font-weight:900;cursor:pointer">💚 绿鸟多宝（默认）</button>'
        + '<button type="button" data-k="mode" data-v="zoe" style="flex:1;padding:8px;border-radius:14px;border:' + (st.mode === 'zoe' ? '2px solid #7c3aed;background:#f3e8ff;color:#5b21b6' : '1px solid #e2e8f0;background:#fff;color:#475569') + ';font-size:13px;font-weight:900;cursor:pointer">💜 拽姐小紫（换装）</button></div>'
        + '<div style="display:flex;flex-direction:column;align-items:center;background:linear-gradient(135deg,#ecfccb,#f3e8ff);border-radius:22px;padding:14px;margin-bottom:12px">'
        + previewSvg
        + '<div style="margin-top:6px;font-size:12px;font-weight:800;color:#4c1d95">' + quoteTxt + '</div></div>'
        + '<div style="font-size:12px;font-weight:900;color:#475569;margin:8px 0 5px">💇 换发型（拽姐专属）</div><div style="display:flex;flex-wrap:wrap;gap:6px">' + pills(HAIR_STYLES, 'hair', false) + '</div>'
        + '<div style="font-size:12px;font-weight:900;color:#475569;margin:10px 0 5px">🎨 换发色</div><div style="display:flex;flex-wrap:wrap;gap:6px">' + pills(HAIR_COLORS, 'hairColor', true) + '</div>'
        + '<div style="font-size:12px;font-weight:900;color:#475569;margin:10px 0 5px">👕 换衣服</div><div style="display:flex;flex-wrap:wrap;gap:6px">' + pills(OUTFITS, 'outfit', false) + '</div>'
        + '<div style="font-size:12px;font-weight:900;color:#475569;margin:10px 0 5px">✨ 换肤色</div><div style="display:flex;flex-wrap:wrap;gap:6px">' + pills(SKINS, 'skin', true) + '</div>'
        + '<div style="font-size:12px;font-weight:900;color:#475569;margin:10px 0 5px">🕶️ 换配饰</div><div style="display:flex;flex-wrap:wrap;gap:6px">' + pills(ACCS, 'acc', false) + '</div>'
        + '<button type="button" id="zxRestoreBird" style="width:100%;margin-top:12px;border:1px solid #bbf7d0;background:#f0fdf4;color:#15803d;border-radius:999px;padding:8px;font-size:12.5px;font-weight:800;cursor:pointer">🔄 一键恢复默认鲜绿小鸟头像</button>'
        + '</div>';
      m.querySelector('#zxZoeClose').onclick = function () { m.remove(); };
      m.querySelector('#zxRestoreBird').onclick = function () {
        st.mode = 'greenbird'; saveAvatar(st); renderModalBody(); refreshTopAvatar();
      };
      m.querySelectorAll('[data-k]').forEach(function (b) {
        b.onclick = function () {
          var k = b.getAttribute('data-k'), v = b.getAttribute('data-v');
          st[k] = v;
          if (k !== 'mode') st.mode = 'zoe';
          saveAvatar(st);
          if (window.ZXCreative) ZXCreative.sfx('pop');
          renderModalBody();
          refreshTopAvatar();
        };
      });
    }
    renderModalBody();
    document.body.appendChild(m);
  }

  function renderActiveAvatarSvg(size, mood) {
    var st = loadAvatar();
    return st.mode === 'zoe' ? renderZoeSvg(st, size, mood) : renderGreenBirdSvg(size, mood);
  }

  function refreshTopAvatar() {
    var slot = document.getElementById('zxZoeMiniPortrait');
    if (slot) slot.innerHTML = renderActiveAvatarSvg(46, 'idle');
    var barIco = document.getElementById('zxBarDuoIcon');
    if (barIco) barIco.innerHTML = renderActiveAvatarSvg(18, 'idle');
    document.querySelectorAll('.zx-duo-mini-ava').forEach(function (el) {
      el.innerHTML = renderActiveAvatarSvg(18, 'idle');
    });
    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage({ type: 'zxDuoAvatarSync', svg: renderActiveAvatarSvg(24, 'idle') }, location.origin);
      }
    } catch (_) {}
  }

  window.ZXDuoCast = {
    getSpeaker: getSpeaker,
    renderZoeSvg: renderZoeSvg,
    renderGreenBirdSvg: renderGreenBirdSvg,
    renderActiveAvatarSvg: renderActiveAvatarSvg,
    openDressUpModal: openDressUpModal,
    refreshTopAvatar: refreshTopAvatar,
    renderSpeakerHtml: function (seed) {
      var sp = getSpeaker(seed);
      return '<div style="display:flex;flex-direction:column;align-items:center;flex-shrink:0">'
        + '<div style="cursor:pointer" onclick="' + (sp.id === 'zoe' ? 'ZXDuoCast.openDressUpModal()' : '') + '">' + sp.render(80, 'talk') + '</div>'
        + '<span style="margin-top:3px;font-size:10.5px;font-weight:900;padding:2px 8px;border-radius:999px;background:#f3e8ff;color:#6d28d9">' + sp.name + '</span>'
        + '</div>';
    }
  };
})();
