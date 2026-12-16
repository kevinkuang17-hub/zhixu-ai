/* ============================================================================
 * 知序多邻国 · 1:1 多邻国「选择你的造型」捏脸换装 + 鲜绿 Duo 小鸟 & 国际学伴天团
 * 1:1 复刻多邻国扁平几何矢量画风（偏分酷拽直发、大杏眼、水滴鼻、高领毛衣）与
 * 「装扮套装 / 个人头像」双主栏 + 5 枚矢量图标子栏（脸型肤色、服装、眼睛表情、发型发色、眼镜配饰）
 * ============================================================================ */
(function () {
  if (window.ZXDuoCast) return;

  var AVATAR_KEY = 'zx_duo_zoe_avatar_v2';

  var BG_COLORS = [
    { id: '#8c6ad9', name: '经典多邻国紫' },
    { id: '#1cb0f6', name: '天空蓝' },
    { id: '#58cc02', name: '多邻国绿' },
    { id: '#ff9600', name: '活力橙' },
    { id: '#ff4b4b', name: '番茄红' },
    { id: '#ec4899', name: '樱花粉' },
    { id: '#334155', name: '酷炫深灰' }
  ];

  var EYE_COLORS = [
    { id: '#383838', name: '曜石黑' },
    { id: '#8f3a00', name: '琥珀棕' },
    { id: '#996b00', name: '榛果金' },
    { id: '#479400', name: '翡翠绿' },
    { id: '#008b8b', name: '湖水青' },
    { id: '#0077d4', name: '海洋蓝' },
    { id: '#7c3aed', name: '星云紫' }
  ];

  var EXPRESSIONS = [
    { id: 'cool', name: '酷拽侧瞄' },
    { id: 'smile', name: '微微一笑' },
    { id: 'tongue', name: '调皮吐舌' },
    { id: 'laugh', name: '开心大笑' },
    { id: 'star', name: '星星眼' },
    { id: 'shy', name: '害羞脸红' }
  ];

  var HAIR_STYLES = [
    { id: 'asym_bob', name: '经典偏分拽姐' },
    { id: 'short_bob', name: '齐耳波波头' },
    { id: 'twin_buns', name: '元气双丸子' },
    { id: 'high_pony', name: '飒爽高马尾' },
    { id: 'curly', name: '蓬松卷发' },
    { id: 'spiky', name: '酷盖短发' }
  ];

  var HAIR_COLORS = [
    { id: '#3b3b3b', dark: '#262626', name: '经典炭黑' },
    { id: '#7c3aed', dark: '#5b21b6', name: '拽姐紫' },
    { id: '#b45309', dark: '#78350f', name: '栗子棕' },
    { id: '#ec4899', dark: '#be185d', name: '樱花粉' },
    { id: '#2563eb', dark: '#1d4ed8', name: '电光蓝' },
    { id: '#eab308', dark: '#a16207', name: '焦糖金' },
    { id: '#10b981', dark: '#047857', name: '薄荷绿' }
  ];

  var OUTFITS = [
    { id: 'turtleneck', name: '经典紫高领', c1: '#b685cc', c2: '#9b5bb8', c3: '#81429e' },
    { id: 'hoodie', name: '暗夜连帽衫', c1: '#334155', c2: '#1e293b', c3: '#0f172a' },
    { id: 'blazer', name: '学院小西装', c1: '#1d4ed8', c2: '#eff6ff', c3: '#ef4444' },
    { id: 'sport', name: '活力运动衫', c1: '#16a34a', c2: '#bbf7d0', c3: '#15803d' },
    { id: 'space', name: '星际宇航服', c1: '#e0f2fe', c2: '#0284c7', c3: '#f59e0b' },
    { id: 'pink_knit', name: '甜酷针织衫', c1: '#f472b6', c2: '#db2777', c3: '#be185d' }
  ];

  var SKINS = [
    { id: '#ffe1d2', nose: '#f29b82', name: '白皙蜜桃' },
    { id: '#f6d0b1', nose: '#e5956c', name: '自然暖白' },
    { id: '#e3ae82', nose: '#cc8654', name: '元气小麦' },
    { id: '#c58756', nose: '#a6683a', name: '健康蜜糖' },
    { id: '#8d5524', nose: '#6e3f17', name: '阳光古铜' }
  ];

  var ACCS = [
    { id: 'none', name: '无配饰' },
    { id: 'round_glass', name: '复古圆框镜' },
    { id: 'shades', name: '酷炫黑墨镜' },
    { id: 'headphones', name: '头戴式耳机' },
    { id: 'crown', name: '闪耀小皇冠' },
    { id: 'starclip', name: '星星发夹' }
  ];

  var PRESETS = [
    { id: 'preset_bird', name: '鲜绿 Duo 小鸟', tag: '默认形象', cfg: { mode: 'greenbird' } },
    { id: 'preset_lily', name: '经典拽姐造型', tag: '图2同款', cfg: { mode: 'zoe', bg: '#8c6ad9', hair: 'asym_bob', hairColor: '#3b3b3b', eyeColor: '#383838', expr: 'cool', outfit: 'turtleneck', skin: '#ffe1d2', acc: 'none' } },
    { id: 'preset_purple', name: '紫发酷拽学霸', tag: '高人气', cfg: { mode: 'zoe', bg: '#8c6ad9', hair: 'asym_bob', hairColor: '#7c3aed', eyeColor: '#7c3aed', expr: 'smile', outfit: 'hoodie', skin: '#ffe1d2', acc: 'headphones' } },
    { id: 'preset_school', name: '英伦校园优等生', tag: '学霸装', cfg: { mode: 'zoe', bg: '#1cb0f6', hair: 'short_bob', hairColor: '#b45309', eyeColor: '#8f3a00', expr: 'smile', outfit: 'blazer', skin: '#f6d0b1', acc: 'round_glass' } },
    { id: 'preset_space', name: '星际英语探险家', tag: '科幻风', cfg: { mode: 'zoe', bg: '#334155', hair: 'high_pony', hairColor: '#2563eb', eyeColor: '#0077d4', expr: 'star', outfit: 'space', skin: '#ffe1d2', acc: 'starclip' } },
    { id: 'preset_princess', name: '甜酷双丸子公主', tag: '萌酷风', cfg: { mode: 'zoe', bg: '#ec4899', hair: 'twin_buns', hairColor: '#ec4899', eyeColor: '#383838', expr: 'tongue', outfit: 'pink_knit', skin: '#ffe1d2', acc: 'crown' } }
  ];

  function defaultAvatar() {
    return {
      mode: 'greenbird',
      bg: '#8c6ad9',
      hair: 'asym_bob',
      hairColor: '#3b3b3b',
      eyeColor: '#383838',
      expr: 'cool',
      outfit: 'turtleneck',
      skin: '#ffe1d2',
      acc: 'none'
    };
  }

  function loadAvatar() {
    try {
      var s = JSON.parse(localStorage.getItem(AVATAR_KEY) || '{}') || {};
      var d = defaultAvatar();
      return {
        mode: s.mode || d.mode,
        bg: s.bg || d.bg,
        hair: s.hair || d.hair,
        hairColor: s.hairColor || d.hairColor,
        eyeColor: s.eyeColor || d.eyeColor,
        expr: s.expr || d.expr,
        outfit: s.outfit || d.outfit,
        skin: s.skin || d.skin,
        acc: s.acc || d.acc
      };
    } catch (_) {
      return defaultAvatar();
    }
  }

  function saveAvatar(a) {
    try { localStorage.setItem(AVATAR_KEY, JSON.stringify(a)); } catch (_) {}
  }

  /* ===== 1:1 多邻国扁平几何矢量人像渲染器 ===== */
  function renderZoeSvg(cfg, size, mood, opts) {
    var a = Object.assign(defaultAvatar(), cfg || loadAvatar());
    var sz = size || 84;
    var hcObj = HAIR_COLORS.find(function (x) { return x.id === a.hairColor; }) || HAIR_COLORS[0];
    var hc = hcObj.id, hd = hcObj.dark;
    var skObj = SKINS.find(function (x) { return x.id === a.skin; }) || SKINS[0];
    var sk = skObj.id, ns = skObj.nose;
    var ofObj = OUTFITS.find(function (x) { return x.id === a.outfit; }) || OUTFITS[0];
    var ec = a.eyeColor || '#383838';
    var bg = a.bg || '#8c6ad9';
    var flatBg = opts && opts.flatBg;

    // 1. 背景层（大舞台无缝铺底，小图标圆角/圆形裁切）
    var clipId = 'zxAvClip_' + Math.random().toString(36).slice(2, 8);
    var bgShape = flatBg
      ? '<rect x="0" y="0" width="160" height="160" fill="' + bg + '"/>'
      : '<rect x="2" y="2" width="156" height="156" rx="34" fill="' + bg + '"/>';

    // 2. 身体与高领毛衣/穿搭（1:1 复刻图2梯形肩线 + 高领 + 腰带）
    var outfitSvg = ''
      + '<rect x="68" y="102" width="24" height="18" fill="' + ofObj.c1 + '"/>'
      + '<path d="M36 160 L50 116 Q56 106 80 106 Q104 106 110 116 L124 160 Z" fill="' + ofObj.c1 + '"/>';
    if (a.outfit === 'turtleneck') {
      outfitSvg += '<rect x="52" y="148" width="56" height="12" fill="' + ofObj.c2 + '"/>'
        + '<rect x="65" y="148" width="6" height="12" fill="' + ofObj.c3 + '"/>'
        + '<rect x="89" y="148" width="6" height="12" fill="' + ofObj.c3 + '"/>';
    } else if (a.outfit === 'hoodie') {
      outfitSvg += '<path d="M58 110 Q80 124 102 110" fill="none" stroke="' + ofObj.c2 + '" stroke-width="6" stroke-linecap="round"/>'
        + '<line x1="71" y1="118" x2="71" y2="140" stroke="#cbd5e1" stroke-width="3" stroke-linecap="round"/>'
        + '<line x1="89" y1="118" x2="89" y2="140" stroke="#cbd5e1" stroke-width="3" stroke-linecap="round"/>';
    } else if (a.outfit === 'blazer') {
      outfitSvg += '<polygon points="65,108 80,136 95,108" fill="' + ofObj.c2 + '"/>'
        + '<polygon points="75,120 85,120 80,144" fill="' + ofObj.c3 + '"/>';
    } else if (a.outfit === 'sport') {
      outfitSvg += '<path d="M62 108 Q80 122 98 108" fill="none" stroke="' + ofObj.c2 + '" stroke-width="6"/>'
        + '<rect x="64" y="132" width="32" height="7" rx="3.5" fill="' + ofObj.c2 + '"/>';
    } else if (a.outfit === 'space') {
      outfitSvg += '<rect x="62" y="124" width="36" height="18" rx="6" fill="' + ofObj.c2 + '"/>'
        + '<circle cx="72" cy="133" r="3.5" fill="' + ofObj.c3 + '"/><circle cx="84" cy="133" r="3.5" fill="#4ade80"/>';
    } else if (a.outfit === 'pink_knit') {
      outfitSvg += '<path d="M60 112 Q80 124 100 112" fill="none" stroke="#fff" stroke-width="4" stroke-dasharray="6 5" stroke-linecap="round"/>'
        + '<rect x="52" y="148" width="56" height="12" fill="' + ofObj.c2 + '"/>';
    }

    // 3. 后发（按发型几何构型）
    var hairBack = '';
    var hairFront = '';
    if (a.hair === 'asym_bob') {
      // 1:1 图2 经典偏分直发：圆润顶部 + 右侧微外扩直发 + 左侧直线大偏分帘
      hairBack = '<path d="M36 120 L48 56 C52 28 68 20 84 20 C106 20 118 36 122 66 L132 120 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M46 58 C50 28 68 20 84 20 C100 20 112 28 117 44 L108 46 C94 46 80 42 74 36 L74 114 L36 120 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'short_bob') {
      hairBack = '<path d="M42 102 C40 42 54 20 82 20 C110 20 122 42 120 102 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M46 58 C48 28 64 20 82 20 C102 20 116 30 118 56 Q98 46 82 48 Q64 46 46 58 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'twin_buns') {
      hairBack = '<circle cx="44" cy="34" r="18" fill="' + hc + '"/><circle cx="118" cy="34" r="18" fill="' + hc + '"/>'
        + '<path d="M48 84 C46 36 60 22 82 22 C104 22 116 36 114 84 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M50 56 C52 30 66 22 82 22 C100 22 112 32 114 54 Q96 44 82 46 Q66 44 50 56 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'high_pony') {
      hairBack = '<path d="M98 20 C128 14 142 42 132 84 C122 72 114 56 106 42 Z" fill="' + hd + '"/>'
        + '<path d="M48 84 C48 34 62 22 82 22 C104 22 116 36 114 84 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M50 56 C52 28 66 22 82 22 C100 22 112 30 114 52 Q92 42 66 54 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'curly') {
      hairBack = '<circle cx="48" cy="48" r="18" fill="' + hc + '"/><circle cx="62" cy="30" r="18" fill="' + hc + '"/>'
        + '<circle cx="84" cy="24" r="20" fill="' + hc + '"/><circle cx="106" cy="32" r="18" fill="' + hc + '"/>'
        + '<circle cx="118" cy="52" r="17" fill="' + hc + '"/><circle cx="46" cy="76" r="16" fill="' + hc + '"/>'
        + '<circle cx="118" cy="78" r="16" fill="' + hc + '"/>';
      hairFront = '<path d="M52 50 Q68 38 84 44 Q100 38 114 50 Q106 32 84 30 Q62 32 52 50 Z" fill="' + hc + '"/>';
    } else {
      hairBack = '<path d="M48 76 L50 38 L66 18 L80 30 L96 16 L106 30 L120 26 L116 54 L114 78 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M50 52 L64 32 L80 42 L98 30 L114 48 L112 36 L82 24 L52 36 Z" fill="' + hc + '"/>';
    }

    // 4. 脸部轮廓（1:1 图2 圆角方脸 + 右侧圆耳 + 脖子）
    var faceSvg = ''
      + '<rect x="70" y="92" width="20" height="18" rx="8" fill="' + sk + '"/>'
      + '<circle cx="112" cy="64" r="9.5" fill="' + sk + '"/>'
      + '<rect x="52" y="42" width="60" height="58" rx="18" fill="' + sk + '"/>';

    // 5. 眼睛 + 水滴鼻 + 表情（1:1 图2 眼睛、鼻子与 6 种生动表情）
    var expr = mood === 'talk' ? 'laugh' : (a.expr || 'cool');
    var eyesSvg = '';
    if (expr === 'star') {
      eyesSvg = '<polygon points="73,60 75.5,66 82,66.5 77,70.5 78.5,77 73,73.5 67.5,77 69,70.5 64,66.5 70.5,66" fill="#facc15" stroke="' + ec + '" stroke-width="1.2"/>'
        + '<polygon points="94,60 96.5,66 103,66.5 98,70.5 99.5,77 94,73.5 88.5,77 90,70.5 85,66.5 91.5,66" fill="#facc15" stroke="' + ec + '" stroke-width="1.2"/>';
    } else {
      // 经典多邻国大白眼仁 + 向右偏移有色瞳孔
      eyesSvg = '<ellipse cx="75" cy="69" rx="7.5" ry="9" fill="#fff"/>'
        + '<ellipse cx="73.5" cy="69.5" rx="4.2" ry="5.6" fill="' + ec + '"/>'
        + '<circle cx="72" cy="67" r="1.5" fill="#fff"/>'
        + '<ellipse cx="95" cy="69" rx="8.5" ry="9.2" fill="#fff"/>'
        + '<ellipse cx="91.5" cy="69.5" rx="4.4" ry="5.8" fill="' + ec + '"/>'
        + '<circle cx="90" cy="67" r="1.5" fill="#fff"/>';
      if (expr === 'cool') {
        // 微微淡定酷感
        eyesSvg += '<path d="M67 61 L83 62" stroke="' + hd + '" stroke-width="2.2" stroke-linecap="round" opacity=".55"/>';
      }
    }

    // 水滴小鼻（图2标志性）
    var noseSvg = '<path d="M84 73 C81 79 81 84 85 84 C89 84 89 79 86 73 Z" fill="' + ns + '"/>';

    // 嘴巴表情
    var mouthSvg = '';
    if (expr === 'cool') {
      mouthSvg = '<path d="M74 87 Q80 91 86 89" fill="none" stroke="' + ns + '" stroke-width="3.2" stroke-linecap="round"/>';
    } else if (expr === 'smile') {
      mouthSvg = '<path d="M72 86 Q82 95 92 86" fill="none" stroke="' + ns + '" stroke-width="3.2" stroke-linecap="round"/>';
    } else if (expr === 'tongue') {
      mouthSvg = '<path d="M73 86 Q82 92 91 86" fill="none" stroke="#9f1239" stroke-width="3" stroke-linecap="round"/>'
        + '<path d="M81 88 Q85 97 90 89 Z" fill="#ef4444"/>';
    } else if (expr === 'laugh') {
      mouthSvg = '<path d="M73 85 Q82 97 92 85 Z" fill="#9f1239"/><path d="M76 86 L89 86" stroke="#fff" stroke-width="2.5" stroke-linecap="round"/>';
    } else if (expr === 'shy') {
      mouthSvg = '<ellipse cx="66" cy="80" rx="5.5" ry="3.2" fill="#fb7185" opacity=".55"/>'
        + '<ellipse cx="101" cy="80" rx="5.5" ry="3.2" fill="#fb7185" opacity=".55"/>'
        + '<path d="M77 88 Q82 92 87 88" fill="none" stroke="' + ns + '" stroke-width="3" stroke-linecap="round"/>';
    } else {
      mouthSvg = '<path d="M74 86 Q82 94 90 86" fill="none" stroke="' + ns + '" stroke-width="3.2" stroke-linecap="round"/>';
    }

    // 6. 眼镜与配饰
    var accSvg = '';
    if (a.acc === 'round_glass') {
      accSvg = '<circle cx="74" cy="69" r="11" fill="rgba(255,255,255,.15)" stroke="#1e293b" stroke-width="3"/>'
        + '<circle cx="96" cy="69" r="11" fill="rgba(255,255,255,.15)" stroke="#1e293b" stroke-width="3"/>'
        + '<line x1="85" y1="69" x2="85.5" y2="69" stroke="#1e293b" stroke-width="3"/>';
    } else if (a.acc === 'shades') {
      accSvg = '<rect x="61" y="60" width="23" height="16" rx="6" fill="#0f172a"/>'
        + '<rect x="87" y="60" width="23" height="16" rx="6" fill="#0f172a"/>'
        + '<line x1="84" y1="66" x2="87" y2="66" stroke="#0f172a" stroke-width="3.5"/>'
        + '<line x1="65" y1="64" x2="73" y2="64" stroke="#38bdf8" stroke-width="2.2" stroke-linecap="round" opacity=".8"/>';
    } else if (a.acc === 'headphones') {
      accSvg = '<path d="M44 64 A38 38 0 0 1 120 64" fill="none" stroke="#ec4899" stroke-width="7" stroke-linecap="round"/>'
        + '<rect x="38" y="54" width="12" height="24" rx="6" fill="#a855f7"/>'
        + '<rect x="114" y="54" width="12" height="24" rx="6" fill="#a855f7"/>';
    } else if (a.acc === 'crown') {
      accSvg = '<polygon points="62,30 66,12 76,23 82,10 88,23 98,12 102,30" fill="#facc15" stroke="#d97706" stroke-width="2" stroke-linejoin="round"/>';
    } else if (a.acc === 'starclip') {
      accSvg = '<polygon points="103,38 106,44 113,45 108,49 109,56 103,52 97,56 98,49 93,45 100,44" fill="#facc15" stroke="#fff" stroke-width="1.6"/>';
    }

    return '<svg viewBox="0 0 160 160" width="' + sz + '" height="' + sz + '" style="display:block">'
      + '<defs><clipPath id="' + clipId + '">' + (flatBg ? '<rect x="0" y="0" width="160" height="160"/>' : '<rect x="2" y="2" width="156" height="156" rx="34"/>') + '</clipPath></defs>'
      + bgShape
      + '<g clip-path="url(#' + clipId + ')">'
      + hairBack + outfitSvg + faceSvg + eyesSvg + noseSvg + mouthSvg + hairFront + accSvg
      + '</g></svg>';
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

  function renderGreenBirdSvg(size, mood, opts) {
    var sz = size || 84;
    var flatBg = opts && opts.flatBg;
    var beak = mood === 'talk'
      ? '<polygon points="52,62 68,62 60,76" fill="#f59e0b"/><polygon points="55,64 65,64 60,71" fill="#991b1b"/>'
      : '<polygon points="51,61 69,61 60,74" fill="#fbbf24" stroke="#d97706" stroke-width="1.5" stroke-linejoin="round"/>';
    return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block;overflow:visible">'
      + (flatBg ? '<rect x="0" y="0" width="120" height="120" fill="#58cc02" opacity=".16"/>' : '<rect x="2" y="2" width="116" height="116" rx="28" fill="#ecfccb"/>')
      + '<ellipse cx="52" cy="18" rx="7" ry="13" transform="rotate(-18 52 18)" fill="#58cc02"/>'
      + '<ellipse cx="64" cy="16" rx="8" ry="14" transform="rotate(14 64 16)" fill="#58cc02"/>'
      + '<ellipse cx="22" cy="68" rx="12" ry="20" transform="rotate(18 22 68)" fill="#46a302"/>'
      + '<ellipse cx="98" cy="68" rx="12" ry="20" transform="rotate(-18 98 68)" fill="#46a302"/>'
      + '<rect x="24" y="24" width="72" height="78" rx="36" fill="#58cc02"/>'
      + '<ellipse cx="60" cy="84" rx="22" ry="14" fill="#89e219" opacity=".65"/>'
      + '<circle cx="44" cy="52" r="17" fill="#89e219"/><circle cx="76" cy="52" r="17" fill="#89e219"/>'
      + '<circle cx="44" cy="52" r="13.5" fill="#fff"/><circle cx="76" cy="52" r="13.5" fill="#fff"/>'
      + '<circle cx="46" cy="52" r="7.2" fill="#111827"/><circle cx="74" cy="52" r="7.2" fill="#111827"/>'
      + '<circle cx="49" cy="48" r="2.8" fill="#fff"/><circle cx="77" cy="48" r="2.8" fill="#fff"/>'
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

  /* ===== 1:1 多邻国「选择你的造型」弹窗（与图2完全一致） ===== */
  var SUBTAB_ICONS = [
    { id: 'face', label: '肤色背景', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M9 13 C9 8 13 6 16 6 C19 6 23 8 23 13 C25 13 26 15 26 17 C26 19 24.5 20 23 20 C22.5 24 19.5 26 16 26 C12.5 26 9.5 24 9 20 C7.5 20 6 19 6 17 C6 15 7.5 13 9 13 Z"/></svg>' },
    { id: 'body', label: '穿搭服装', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="16" cy="9.5" r="4"/><path d="M8 26 C8 20 11 17 16 17 C21 17 24 20 24 26"/></svg>' },
    { id: 'eyes', label: '眼睛表情', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><ellipse cx="11.5" cy="13" rx="3.4" ry="4.5"/><circle cx="12.2" cy="13.5" r="1.4" fill="currentColor"/><ellipse cx="20.5" cy="13" rx="3.4" ry="4.5"/><circle cx="21.2" cy="13.5" r="1.4" fill="currentColor"/><path d="M12.5 22 Q16 25 19.5 22"/></svg>' },
    { id: 'hair', label: '发型发色', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M7 22 L22 7 C24 9 24 12 22 14 L14 22 Z"/><path d="M11 18 L14 21 M14 15 L17 18 M17 12 L20 15"/></svg>' },
    { id: 'acc', label: '眼镜配饰', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><rect x="4.5" y="12" width="9.5" height="8" rx="3.2"/><rect x="18" y="12" width="9.5" height="8" rx="3.2"/><path d="M14 15.5 L18 15.5"/></svg>' }
  ];

  function openDressUpModal() {
    var old = document.getElementById('zxZoeDressModal');
    if (old) old.remove();
    var st = loadAvatar();
    var mainTab = st.mode === 'zoe' ? 'custom' : 'presets';
    var subTab = 'eyes';

    var m = document.createElement('div');
    m.id = 'zxZoeDressModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99998;background:rgba(15,23,42,.68);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:12px;font-family:"DIN Round Pro","PingFang SC","Microsoft YaHei",sans-serif';
    m.onclick = function (e) { if (e.target === m) m.remove(); };

    function renderSwatches(list, key, curVal) {
      return '<div style="display:flex;gap:10px;overflow-x:auto;padding:4px 2px 8px;scrollbar-width:none">'
        + list.map(function (it) {
          var act = curVal === it.id;
          return '<button type="button" data-k="' + key + '" data-v="' + it.id + '" title="' + it.name + '" style="flex-shrink:0;width:54px;height:54px;border-radius:16px;padding:6px;cursor:pointer;background:' + (act ? '#ddf4ff' : '#fff') + ';border:2.5px solid ' + (act ? '#1cb0f6' : '#e5e5e5') + ';display:flex;align-items:center;justify-content:center">'
            + '<span style="width:100%;height:100%;border-radius:10px;background:' + it.id + ';display:block"></span></button>';
        }).join('') + '</div>';
    }

    function renderLiveGrid(list, key, curVal) {
      return '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px">'
        + list.map(function (it) {
          var act = curVal === it.id;
          var previewCfg = Object.assign({}, st, { mode: 'zoe', bg: '#ffffff' });
          previewCfg[key] = it.id;
          return '<button type="button" data-k="' + key + '" data-v="' + it.id + '" style="border-radius:18px;padding:8px 6px 6px;cursor:pointer;background:' + (act ? '#ddf4ff' : '#fff') + ';border:2.5px solid ' + (act ? '#1cb0f6' : '#e5e5e5') + ';display:flex;flex-direction:column;align-items:center;gap:4px">'
            + '<div style="width:82px;height:82px;overflow:hidden;border-radius:12px;display:flex;align-items:center;justify-content:center">' + renderZoeSvg(previewCfg, 82, 'idle', { flatBg: true }) + '</div>'
            + '<span style="font-size:11.5px;font-weight:800;color:' + (act ? '#1899d6' : '#4b5563') + '">' + it.name + '</span></button>';
        }).join('') + '</div>';
    }

    function renderBody() {
      var stageBg = st.mode === 'zoe' ? (st.bg || '#8c6ad9') : '#58cc02';
      var heroSvg = st.mode === 'zoe'
        ? renderZoeSvg(st, 196, 'idle', { flatBg: true })
        : renderGreenBirdSvg(186, 'talk', { flatBg: true });

      var contentHtml = '';
      if (mainTab === 'presets') {
        contentHtml = '<div style="padding:14px 16px 20px">'
          + '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin-bottom:10px">热门造型套装（一键切换 / 恢复绿鸟）</div>'
          + '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px">'
          + PRESETS.map(function (p) {
            var isBird = p.cfg.mode === 'greenbird';
            var act = isBird ? (st.mode !== 'zoe') : (st.mode === 'zoe' && st.hair === p.cfg.hair && st.outfit === p.cfg.outfit && st.hairColor === p.cfg.hairColor);
            var ico = isBird ? renderGreenBirdSvg(78, 'idle') : renderZoeSvg(p.cfg, 78, 'idle');
            return '<button type="button" data-preset="' + p.id + '" style="border-radius:18px;padding:10px 6px 8px;cursor:pointer;background:' + (act ? '#ddf4ff' : '#fff') + ';border:2.5px solid ' + (act ? '#1cb0f6' : '#e5e5e5') + ';display:flex;flex-direction:column;align-items:center;gap:5px">'
              + ico
              + '<span style="font-size:12px;font-weight:900;color:#1e293b">' + p.name + '</span>'
              + '<span style="font-size:10px;font-weight:800;padding:1px 7px;border-radius:999px;background:' + (isBird ? '#dcfce7;color:#15803d' : '#f3e8ff;color:#6d28d9') + '">' + p.tag + '</span></button>';
          }).join('') + '</div></div>';
      } else {
        var subBar = '<div style="display:flex;border-bottom:2px solid #f1f5f9;background:#fff">'
          + SUBTAB_ICONS.map(function (t) {
            var act = subTab === t.id;
            return '<button type="button" data-sub="' + t.id + '" title="' + t.label + '" style="flex:1;border:0;background:transparent;padding:10px 4px;cursor:pointer;display:flex;flex-direction:column;align-items:center;color:' + (act ? '#1cb0f6' : '#afafaf') + ';border-bottom:3px solid ' + (act ? '#1cb0f6' : 'transparent') + ';margin-bottom:-2px">' + t.svg + '</button>';
          }).join('') + '</div>';

        var panel = '';
        if (subTab === 'eyes') {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:6px 0 8px">眼睛颜色</div>'
            + renderSwatches(EYE_COLORS, 'eyeColor', st.eyeColor)
            + '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:12px 0 10px">表情</div>'
            + renderLiveGrid(EXPRESSIONS, 'expr', st.expr);
        } else if (subTab === 'hair') {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:6px 0 8px">发色</div>'
            + renderSwatches(HAIR_COLORS, 'hairColor', st.hairColor)
            + '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:12px 0 10px">发型</div>'
            + renderLiveGrid(HAIR_STYLES, 'hair', st.hair);
        } else if (subTab === 'body') {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:6px 0 10px">服装穿搭</div>'
            + renderLiveGrid(OUTFITS, 'outfit', st.outfit);
        } else if (subTab === 'face') {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:6px 0 8px">肤色</div>'
            + renderSwatches(SKINS, 'skin', st.skin)
            + '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:12px 0 8px">头像背景色</div>'
            + renderSwatches(BG_COLORS, 'bg', st.bg);
        } else {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:6px 0 10px">眼镜与配饰</div>'
            + renderLiveGrid(ACCS, 'acc', st.acc);
        }
        contentHtml = subBar + '<div style="padding:12px 16px 20px">' + panel + '</div>';
      }

      m.innerHTML = '<div style="background:#fff;border-radius:26px;max-width:440px;width:100%;max-height:92dvh;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 24px 64px rgba(0,0,0,.42)">'
        /* 顶部纯色大舞台：✕ | 选择你的造型 | 保存 */
        + '<div style="background:' + stageBg + ';padding:14px 16px 0;display:flex;flex-direction:column;align-items:center;position:relative">'
        + '<div style="width:100%;display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">'
        + '<button type="button" id="zxZoeCancel" style="border:0;background:transparent;color:#fff;font-size:24px;font-weight:700;cursor:pointer;line-height:1;padding:2px 6px">✕</button>'
        + '<strong style="color:#fff;font-size:17px;font-weight:900;letter-spacing:.3px">选择你的造型</strong>'
        + '<button type="button" id="zxZoeSave" style="border:0;background:#fff;color:#3c3c3c;border-radius:12px;padding:6px 14px;font-size:13.5px;font-weight:900;cursor:pointer;box-shadow:0 3px 0 rgba(0,0,0,.14)">保存</button>'
        + '</div>'
        + '<div style="width:196px;height:186px;display:flex;align-items:flex-end;justify-content:center;overflow:hidden">' + heroSvg + '</div>'
        + '</div>'
        /* 一级双 Tab：装扮套装 | 个人头像 */
        + '<div style="display:flex;background:#fff;border-bottom:2px solid #e5e5e5">'
        + '<button type="button" data-main="presets" style="flex:1;border:0;background:transparent;padding:12px 8px;font-size:14.5px;font-weight:900;cursor:pointer;color:' + (mainTab === 'presets' ? '#1cb0f6' : '#777') + ';border-bottom:3px solid ' + (mainTab === 'presets' ? '#1cb0f6' : 'transparent') + ';margin-bottom:-2px">装扮套装</button>'
        + '<button type="button" data-main="custom" style="flex:1;border:0;background:transparent;padding:12px 8px;font-size:14.5px;font-weight:900;cursor:pointer;color:' + (mainTab === 'custom' ? '#1cb0f6' : '#777') + ';border-bottom:3px solid ' + (mainTab === 'custom' ? '#1cb0f6' : 'transparent') + ';margin-bottom:-2px">个人头像</button>'
        + '</div>'
        /* 滚动定制区 */
        + '<div style="flex:1;overflow-y:auto;-webkit-overflow-scrolling:touch">' + contentHtml + '</div>'
        + '</div>';

      m.querySelector('#zxZoeCancel').onclick = function () { m.remove(); };
      m.querySelector('#zxZoeSave').onclick = function () {
        saveAvatar(st);
        refreshTopAvatar();
        if (window.ZXCreative) ZXCreative.sfx('ok');
        m.remove();
      };
      m.querySelectorAll('[data-main]').forEach(function (b) {
        b.onclick = function () {
          mainTab = b.getAttribute('data-main');
          if (mainTab === 'custom' && st.mode !== 'zoe') st.mode = 'zoe';
          renderBody();
        };
      });
      m.querySelectorAll('[data-sub]').forEach(function (b) {
        b.onclick = function () { subTab = b.getAttribute('data-sub'); renderBody(); };
      });
      m.querySelectorAll('[data-preset]').forEach(function (b) {
        b.onclick = function () {
          var pid = b.getAttribute('data-preset');
          var p = PRESETS.find(function (x) { return x.id === pid; });
          if (p) {
            st = Object.assign(defaultAvatar(), st, p.cfg);
            if (window.ZXCreative) ZXCreative.sfx('pop');
            renderBody();
          }
        };
      });
      m.querySelectorAll('[data-k]').forEach(function (b) {
        b.onclick = function () {
          var k = b.getAttribute('data-k'), v = b.getAttribute('data-v');
          st[k] = v;
          st.mode = 'zoe';
          if (window.ZXCreative) ZXCreative.sfx('pop');
          renderBody();
        };
      });
    }

    renderBody();
    document.body.appendChild(m);
  }

  function renderActiveAvatarSvg(size, mood) {
    var st = loadAvatar();
    return st.mode === 'zoe' ? renderZoeSvg(st, size, mood) : renderGreenBirdSvg(size, mood);
  }

  function refreshTopAvatar() {
    var st = loadAvatar();
    var slot = document.getElementById('zxZoeMiniPortrait');
    if (slot) slot.innerHTML = renderActiveAvatarSvg(46, 'idle');
    var rightHero = document.getElementById('duoRightHeroAva');
    if (rightHero) {
      rightHero.style.background = st.mode === 'zoe' ? (st.bg || '#8c6ad9') : '#ecfccb';
      rightHero.innerHTML = st.mode === 'zoe'
        ? renderZoeSvg(st, 112, 'idle', { flatBg: true })
        : renderGreenBirdSvg(106, 'idle', { flatBg: true });
    }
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
    CAST: CAST,
    loadAvatar: loadAvatar,
    saveAvatar: saveAvatar
  };
})();
