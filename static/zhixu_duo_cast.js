/* ============================================================================
 * 知序多邻国 · 1:1 复刻多邻国「选择你的造型」捏脸系统 + 鲜绿 Duo 小鸟 & 国际学伴天团
 * - 1:1 复刻图2多邻国扁平几何矢量拽姐（梯形圆顶大偏分直发、斜弧发际线、大杏眼、水滴鼻、高领毛衣腰带）
 * - 海量捏脸选项：12 表情 · 12 发型 · 12 发色 · 10 瞳色 · 10 肤色 · 10 背景 · 12 穿搭 · 12 配饰 · 12 套装
 * ============================================================================ */
(function () {
  if (window.ZXDuoCast) return;

  var AVATAR_KEY = 'zx_duo_zoe_avatar_v4';

  var BG_COLORS = [
    { id: '#8c6ad9', name: '经典多邻国紫' },
    { id: '#1cb0f6', name: '天空蓝' },
    { id: '#58cc02', name: '多邻国绿' },
    { id: '#ff9600', name: '活力橙' },
    { id: '#ff4b4b', name: '番茄红' },
    { id: '#ec4899', name: '樱花粉' },
    { id: '#00cd9c', name: '薄荷青' },
    { id: '#facc15', name: '柠檬黄' },
    { id: '#6366f1', name: '靛蓝紫' },
    { id: '#334155', name: '酷炫深灰' }
  ];

  var EYE_COLORS = [
    { id: '#383838', name: '曜石黑' },
    { id: '#8f3a00', name: '琥珀棕' },
    { id: '#996b00', name: '榛果金' },
    { id: '#479400', name: '翡翠绿' },
    { id: '#008b8b', name: '湖水青' },
    { id: '#0077d4', name: '海洋蓝' },
    { id: '#7c3aed', name: '星云紫' },
    { id: '#db2777', name: '玫瑰粉' },
    { id: '#dc2626', name: '绯红瞳' },
    { id: '#64748b', name: '银灰瞳' }
  ];

  var EXPRESSIONS = [
    { id: 'cool', name: '酷拽侧瞄' },
    { id: 'smile', name: '微微一笑' },
    { id: 'tongue', name: '调皮吐舌' },
    { id: 'laugh', name: '开心露齿' },
    { id: 'wink', name: '眨眼放电' },
    { id: 'smug', name: '自信挑眉' },
    { id: 'star', name: '闪亮星星眼' },
    { id: 'heart', name: '心动爱心眼' },
    { id: 'shy', name: '害羞脸红' },
    { id: 'surprised', name: '惊喜张嘴' },
    { id: 'sleepy', name: '淡定半眯' },
    { id: 'cheer', name: '元气大笑' }
  ];

  var HAIR_STYLES = [
    { id: 'asym_bob', name: '经典偏分拽姐' },
    { id: 'long_part', name: '中分长直发' },
    { id: 'short_bob', name: '齐耳波波头' },
    { id: 'twin_buns', name: '元气双丸子' },
    { id: 'high_pony', name: '飒爽高马尾' },
    { id: 'twin_tails', name: '甜酷双马尾' },
    { id: 'curly', name: '蓬松泡面卷' },
    { id: 'air_bangs', name: '空气刘海长发' },
    { id: 'low_bun', name: '优雅低丸子' },
    { id: 'spiky', name: '酷盖刺猬短发' },
    { id: 'side_wave', name: '侧分波浪发' },
    { id: 'afro', name: '活力蓬蓬头' }
  ];

  var HAIR_COLORS = [
    { id: '#3b3b3b', dark: '#262626', name: '经典炭黑' },
    { id: '#7c3aed', dark: '#5b21b6', name: '拽姐紫' },
    { id: '#92400e', dark: '#6b2f09', name: '栗子棕' },
    { id: '#d97706', dark: '#92400e', name: '蜂蜜金' },
    { id: '#ec4899', dark: '#be185d', name: '樱花粉' },
    { id: '#2563eb', dark: '#1d4ed8', name: '电光蓝' },
    { id: '#0d9488', dark: '#115e59', name: '海盐青' },
    { id: '#dc2626', dark: '#991b1b', name: '烈焰红' },
    { id: '#facc15', dark: '#ca8a04', name: '阳光浅金' },
    { id: '#94a3b8', dark: '#64748b', name: '奶奶银灰' },
    { id: '#10b981', dark: '#047857', name: '薄荷绿' },
    { id: '#f97316', dark: '#c2410c', name: '元气橘' }
  ];

  var OUTFITS = [
    { id: 'turtleneck', name: '经典紫高领', c1: '#b685cc', c2: '#9b5bb8', c3: '#81429e' },
    { id: 'hoodie', name: '暗夜连帽衫', c1: '#334155', c2: '#1e293b', c3: '#cbd5e1' },
    { id: 'blazer', name: '学院小西装', c1: '#1d4ed8', c2: '#eff6ff', c3: '#ef4444' },
    { id: 'varsity', name: '美式棒球服', c1: '#dc2626', c2: '#ffffff', c3: '#facc15' },
    { id: 'sport', name: '活力运动衫', c1: '#16a34a', c2: '#bbf7d0', c3: '#15803d' },
    { id: 'space', name: '星际宇航服', c1: '#e0f2fe', c2: '#0284c7', c3: '#f59e0b' },
    { id: 'pink_knit', name: '甜酷针织衫', c1: '#f472b6', c2: '#db2777', c3: '#ffffff' },
    { id: 'sailor', name: '条纹海魂衫', c1: '#ffffff', c2: '#0284c7', c3: '#ef4444' },
    { id: 'overalls', name: '牛仔背带裤', c1: '#fbbf24', c2: '#2563eb', c3: '#1d4ed8' },
    { id: 'hanfu', name: '国风立领衫', c1: '#fb7185', c2: '#fff1f2', c3: '#f59e0b' },
    { id: 'wizard', name: '魔法学院袍', c1: '#4c1d95', c2: '#facc15', c3: '#7c3aed' },
    { id: 'biker', name: '酷飒机车服', c1: '#18181b', c2: '#f43f5e', c3: '#94a3b8' }
  ];

  var SKINS = [
    { id: '#ffe1d2', nose: '#ef957c', name: '白皙蜜桃' },
    { id: '#ffd8be', nose: '#e88e6e', name: '粉嫩奶油' },
    { id: '#f6d0b1', nose: '#df8f65', name: '自然暖白' },
    { id: '#eac096', nose: '#d08857', name: '柔和浅麦' },
    { id: '#e0a978', nose: '#c27e4c', name: '元气小麦' },
    { id: '#cc8f5d', nose: '#aa6a3c', name: '健康焦糖' },
    { id: '#b57647', nose: '#92562d', name: '阳光蜜糖' },
    { id: '#995c34', nose: '#7a4220', name: '深邃古铜' },
    { id: '#7c4726', nose: '#5e3218', name: '可可棕' },
    { id: '#5c341c', nose: '#422312', name: '巧克力深棕' }
  ];

  var ACCS = [
    { id: 'none', name: '无配饰' },
    { id: 'round_glass', name: '复古圆框镜' },
    { id: 'square_glass', name: '学霸方框镜' },
    { id: 'shades', name: '酷炫黑墨镜' },
    { id: 'pink_shades', name: '甜酷粉墨镜' },
    { id: 'headphones', name: '头戴式耳机' },
    { id: 'crown', name: '闪耀小皇冠' },
    { id: 'starclip', name: '星星发夹' },
    { id: 'beret', name: '法式贝雷帽' },
    { id: 'cap', name: '潮流棒球帽' },
    { id: 'bow', name: '大蝴蝶结' },
    { id: 'choker', name: '酷女孩颈链' }
  ];

  var PRESETS = [
    { id: 'preset_bird', name: '鲜绿 Duo 小鸟', tag: '默认形象', cfg: { mode: 'greenbird' } },
    { id: 'preset_lily', name: '经典拽姐造型', tag: '1:1 图2同款', cfg: { mode: 'zoe', bg: '#8c6ad9', hair: 'asym_bob', hairColor: '#3b3b3b', eyeColor: '#383838', expr: 'cool', outfit: 'turtleneck', skin: '#ffe1d2', acc: 'none' } },
    { id: 'preset_purple', name: '紫发酷拽学霸', tag: '人气必选', cfg: { mode: 'zoe', bg: '#8c6ad9', hair: 'asym_bob', hairColor: '#7c3aed', eyeColor: '#7c3aed', expr: 'smug', outfit: 'hoodie', skin: '#ffe1d2', acc: 'headphones' } },
    { id: 'preset_cheeky', name: '调皮吐舌拽姐', tag: '表情包', cfg: { mode: 'zoe', bg: '#8c6ad9', hair: 'asym_bob', hairColor: '#3b3b3b', eyeColor: '#383838', expr: 'tongue', outfit: 'turtleneck', skin: '#ffe1d2', acc: 'none' } },
    { id: 'preset_school', name: '英伦校园优等生', tag: '学霸装', cfg: { mode: 'zoe', bg: '#1cb0f6', hair: 'short_bob', hairColor: '#92400e', eyeColor: '#8f3a00', expr: 'smile', outfit: 'blazer', skin: '#f6d0b1', acc: 'round_glass' } },
    { id: 'preset_space', name: '星际英语探险家', tag: '科幻风', cfg: { mode: 'zoe', bg: '#334155', hair: 'high_pony', hairColor: '#2563eb', eyeColor: '#0077d4', expr: 'star', outfit: 'space', skin: '#ffe1d2', acc: 'starclip' } },
    { id: 'preset_princess', name: '甜酷双丸子公主', tag: '萌酷风', cfg: { mode: 'zoe', bg: '#ec4899', hair: 'twin_buns', hairColor: '#ec4899', eyeColor: '#db2777', expr: 'wink', outfit: 'pink_knit', skin: '#ffe1d2', acc: 'crown' } },
    { id: 'preset_sport', name: '美式棒球活力王', tag: '运动风', cfg: { mode: 'zoe', bg: '#ff9600', hair: 'spiky', hairColor: '#3b3b3b', eyeColor: '#383838', expr: 'laugh', outfit: 'varsity', skin: '#e0a978', acc: 'cap' } },
    { id: 'preset_wizard', name: '魔法学院优等生', tag: '奇幻风', cfg: { mode: 'zoe', bg: '#6366f1', hair: 'long_part', hairColor: '#d97706', eyeColor: '#479400', expr: 'star', outfit: 'wizard', skin: '#ffe1d2', acc: 'round_glass' } },
    { id: 'preset_paris', name: '巴黎艺术小画家', tag: '文艺风', cfg: { mode: 'zoe', bg: '#00cd9c', hair: 'side_wave', hairColor: '#92400e', eyeColor: '#8f3a00', expr: 'shy', outfit: 'sailor', skin: '#ffd8be', acc: 'beret' } },
    { id: 'preset_biker', name: '机车墨镜酷盖', tag: '超酷风', cfg: { mode: 'zoe', bg: '#ff4b4b', hair: 'twin_tails', hairColor: '#94a3b8', eyeColor: '#383838', expr: 'smug', outfit: 'biker', skin: '#ffe1d2', acc: 'shades' } },
    { id: 'preset_hanfu', name: '国风元气小仙女', tag: '国潮风', cfg: { mode: 'zoe', bg: '#facc15', hair: 'low_bun', hairColor: '#3b3b3b', eyeColor: '#383838', expr: 'heart', outfit: 'hanfu', skin: '#ffe1d2', acc: 'bow' } }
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

  function _validId(list, val, fallback) {
    if (!val) return fallback;
    for (var i = 0; i < list.length; i++) {
      if (list[i].id === val) return val;
    }
    return fallback;
  }

  function loadAvatar() {
    var d = defaultAvatar();
    try {
      var raw = localStorage.getItem(AVATAR_KEY);
      if (!raw) {
        // 仅当 v3 存在且发型/服装全部合法时迁移；拒绝迁移旧版 v1/v2 脏数据（避免变成橙色爆炸头/粉色汉服）
        var v3Raw = localStorage.getItem('zx_duo_zoe_avatar_v3');
        if (v3Raw) {
          var v3 = JSON.parse(v3Raw) || {};
          var hairOk = HAIR_STYLES.some(function (x) { return x.id === v3.hair; });
          var outfitOk = OUTFITS.some(function (x) { return x.id === v3.outfit; });
          if (hairOk && outfitOk && v3.hair !== 'afro') {
            raw = v3Raw;
          }
        }
      }
      var s = JSON.parse(raw || '{}') || {};
      return {
        mode: (s.mode === 'zoe' || s.mode === 'greenbird') ? s.mode : d.mode,
        bg: _validId(BG_COLORS, s.bg, d.bg),
        hair: _validId(HAIR_STYLES, s.hair, d.hair),
        hairColor: _validId(HAIR_COLORS, s.hairColor, d.hairColor),
        eyeColor: _validId(EYE_COLORS, s.eyeColor, d.eyeColor),
        expr: _validId(EXPRESSIONS, s.expr, d.expr),
        outfit: _validId(OUTFITS, s.outfit, d.outfit),
        skin: _validId(SKINS, s.skin, d.skin),
        acc: _validId(ACCS, s.acc, d.acc)
      };
    } catch (_) {
      return d;
    }
  }

  function saveAvatar(a) {
    try { localStorage.setItem(AVATAR_KEY, JSON.stringify(a)); } catch (_) {}
  }

  /* ===== 1:1 多邻国扁平几何矢量人像渲染器（严格复刻图2比例与神韵） ===== */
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

    var clipId = 'zxAvC_' + Math.random().toString(36).slice(2, 8);
    var bgShape = flatBg
      ? '<rect x="0" y="0" width="160" height="160" fill="' + bg + '"/>'
      : '<rect x="2" y="2" width="156" height="156" rx="34" fill="' + bg + '"/>';

    // 1. 身体与穿搭（1:1 图2 宽梯形肩线 + 高领 + 腰带）
    var outfitSvg = ''
      + '<rect x="66" y="104" width="28" height="16" fill="' + ofObj.c1 + '"/>'
      + '<path d="M40 162 L56 116 Q60 109 80 109 Q100 109 104 116 L120 162 Z" fill="' + ofObj.c1 + '"/>';
    if (a.outfit === 'turtleneck') {
      outfitSvg += '<rect x="55" y="148" width="50" height="14" fill="' + ofObj.c2 + '"/>'
        + '<rect x="66" y="148" width="5.5" height="14" fill="' + ofObj.c3 + '"/>'
        + '<rect x="88.5" y="148" width="5.5" height="14" fill="' + ofObj.c3 + '"/>';
    } else if (a.outfit === 'hoodie') {
      outfitSvg += '<path d="M58 113 Q80 128 102 113" fill="none" stroke="' + ofObj.c2 + '" stroke-width="6" stroke-linecap="round"/>'
        + '<line x1="71" y1="120" x2="71" y2="144" stroke="' + ofObj.c3 + '" stroke-width="3.2" stroke-linecap="round"/>'
        + '<line x1="89" y1="120" x2="89" y2="144" stroke="' + ofObj.c3 + '" stroke-width="3.2" stroke-linecap="round"/>';
    } else if (a.outfit === 'blazer') {
      outfitSvg += '<polygon points="64,110 80,140 96,110" fill="' + ofObj.c2 + '"/>'
        + '<polygon points="75,123 85,123 80,149" fill="' + ofObj.c3 + '"/>';
    } else if (a.outfit === 'varsity') {
      outfitSvg += '<path d="M40 162 L56 116 L66 116 L54 162 Z" fill="' + ofObj.c2 + '"/>'
        + '<path d="M120 162 L104 116 L94 116 L106 162 Z" fill="' + ofObj.c2 + '"/>'
        + '<rect x="75" y="114" width="10" height="48" fill="' + ofObj.c2 + '"/>'
        + '<circle cx="80" cy="128" r="2.5" fill="' + ofObj.c3 + '"/><circle cx="80" cy="142" r="2.5" fill="' + ofObj.c3 + '"/>';
    } else if (a.outfit === 'sport') {
      outfitSvg += '<path d="M62 111 Q80 124 98 111" fill="none" stroke="' + ofObj.c2 + '" stroke-width="6"/>'
        + '<rect x="64" y="133" width="32" height="8" rx="4" fill="' + ofObj.c2 + '"/>';
    } else if (a.outfit === 'space') {
      outfitSvg += '<rect x="61" y="126" width="38" height="20" rx="6" fill="' + ofObj.c2 + '"/>'
        + '<circle cx="72" cy="136" r="3.8" fill="' + ofObj.c3 + '"/><circle cx="85" cy="136" r="3.8" fill="#4ade80"/>';
    } else if (a.outfit === 'pink_knit') {
      outfitSvg += '<path d="M60 115 Q80 127 100 115" fill="none" stroke="#fff" stroke-width="4" stroke-dasharray="6 5" stroke-linecap="round"/>'
        + '<rect x="55" y="148" width="50" height="14" fill="' + ofObj.c2 + '"/>';
    } else if (a.outfit === 'sailor') {
      outfitSvg += '<rect x="46" y="124" width="68" height="6" fill="' + ofObj.c2 + '"/><rect x="43" y="138" width="74" height="6" fill="' + ofObj.c2 + '"/>'
        + '<polygon points="72,112 88,112 80,126" fill="' + ofObj.c3 + '"/>';
    } else if (a.outfit === 'overalls') {
      outfitSvg += '<rect x="60" y="113" width="9" height="49" fill="' + ofObj.c2 + '"/><rect x="91" y="113" width="9" height="49" fill="' + ofObj.c2 + '"/>'
        + '<rect x="56" y="132" width="48" height="30" fill="' + ofObj.c2 + '"/>'
        + '<circle cx="64.5" cy="136" r="2.8" fill="#fde047"/><circle cx="95.5" cy="136" r="2.8" fill="#fde047"/>';
    } else if (a.outfit === 'hanfu') {
      outfitSvg += '<path d="M64 112 L96 158 M96 112 L68 152" stroke="' + ofObj.c2 + '" stroke-width="5" stroke-linecap="round"/>'
        + '<circle cx="80" cy="130" r="3.5" fill="' + ofObj.c3 + '"/>';
    } else if (a.outfit === 'wizard') {
      outfitSvg += '<polygon points="64,112 80,144 96,112" fill="' + ofObj.c3 + '"/>'
        + '<path d="M58 112 L74 160 M102 112 L86 160" stroke="' + ofObj.c2 + '" stroke-width="3.5"/>';
    } else if (a.outfit === 'biker') {
      outfitSvg += '<polygon points="62,110 80,138 98,110" fill="' + ofObj.c2 + '"/>'
        + '<line x1="80" y1="130" x2="80" y2="162" stroke="' + ofObj.c3 + '" stroke-width="3"/>';
    }

    // 2. 12 种多邻国几何发型（默认 asym_bob 严格 1:1 复刻图2！）
    var hairBack = '';
    var hairFront = '';
    if (a.hair === 'asym_bob') {
      // 1:1 图2 宽梯形圆顶黑直发 + 左侧垂直大偏分帘 + 右侧斜弧发际线
      hairBack = '<path d="M22 117 L40 50 C46 23 64 16 80 16 C98 16 114 26 121 52 L136 117 Q137 121 132 121 L26 121 Q21 121 22 117 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M40 50 C46 23 64 16 80 16 C98 16 114 26 121 52 L114 48 C96 48 80 42 71 34 L71 114 Q71 119 66 119 L25 119 Q21 119 22 115 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'long_part') {
      hairBack = '<path d="M26 126 L38 50 C44 22 62 16 80 16 C98 16 116 22 122 50 L134 126 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M40 54 C44 24 62 16 80 16 C98 16 116 24 120 54 Q100 44 80 34 Q60 44 40 54 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'short_bob') {
      hairBack = '<path d="M36 102 C36 38 52 18 80 18 C108 18 124 38 124 102 Q124 108 116 108 L44 108 Q36 108 36 102 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M42 54 C46 26 62 18 80 18 C98 18 114 26 118 54 Q98 44 80 46 Q62 44 42 54 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'twin_buns') {
      hairBack = '<circle cx="38" cy="34" r="19" fill="' + hc + '"/><circle cx="122" cy="34" r="19" fill="' + hc + '"/>'
        + '<path d="M44 96 C42 36 58 20 80 20 C102 20 118 36 116 96 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M46 56 C48 28 62 20 80 20 C98 20 112 28 114 56 Q96 42 80 44 Q64 42 46 56 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'high_pony') {
      hairBack = '<path d="M98 18 C132 14 146 46 134 94 C122 80 114 60 106 42 Z" fill="' + hd + '"/>'
        + '<path d="M44 92 C44 34 60 20 80 20 C102 20 116 34 116 92 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M46 54 C48 28 62 20 80 20 C98 20 112 28 114 54 Q90 40 60 54 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'twin_tails') {
      hairBack = '<path d="M36 52 Q16 74 22 124 L44 118 Z" fill="' + hd + '"/><path d="M124 52 Q144 74 138 124 L116 118 Z" fill="' + hd + '"/>'
        + '<path d="M44 90 C44 34 60 20 80 20 C102 20 116 34 116 90 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M46 54 C48 28 62 20 80 20 C98 20 112 28 114 54 Q96 44 80 46 Q64 44 46 54 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'curly') {
      hairBack = '<circle cx="42" cy="52" r="20" fill="' + hc + '"/><circle cx="56" cy="30" r="20" fill="' + hc + '"/>'
        + '<circle cx="80" cy="22" r="22" fill="' + hc + '"/><circle cx="104" cy="30" r="20" fill="' + hc + '"/>'
        + '<circle cx="118" cy="52" r="20" fill="' + hc + '"/><circle cx="40" cy="84" r="18" fill="' + hc + '"/>'
        + '<circle cx="120" cy="84" r="18" fill="' + hc + '"/>';
      hairFront = '<path d="M48 52 Q64 38 80 44 Q96 38 112 52 Q104 30 80 28 Q56 30 48 52 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'air_bangs') {
      hairBack = '<path d="M30 124 L40 50 C46 22 62 18 80 18 C98 18 114 22 120 50 L130 124 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M44 52 C46 26 62 18 80 18 C98 18 114 26 116 52 L104 42 L94 52 L80 40 L66 52 L56 42 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'low_bun') {
      hairBack = '<circle cx="80" cy="108" r="22" fill="' + hd + '"/><path d="M44 92 C44 34 60 20 80 20 C102 20 116 34 116 92 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M46 54 C48 28 62 20 80 20 C98 20 112 28 114 54 Q96 42 80 36 Q64 42 46 54 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'spiky') {
      hairBack = '<path d="M44 82 L46 38 L62 14 L78 28 L96 12 L108 28 L122 24 L118 54 L116 82 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M48 52 L62 30 L80 42 L98 28 L114 50 L112 34 L80 20 L48 36 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'side_wave') {
      hairBack = '<path d="M26 120 Q18 88 34 56 C42 24 62 16 80 16 C100 16 118 28 124 60 Q138 92 126 120 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M42 54 C46 24 64 16 80 16 C100 16 116 26 118 54 Q94 46 66 42 Q50 54 42 74 Z" fill="' + hc + '"/>';
    } else if (a.hair === 'afro') {
      hairBack = '<circle cx="80" cy="54" r="46" fill="' + hc + '"/>';
      hairFront = '<path d="M48 48 Q64 36 80 42 Q96 36 112 48 Q104 28 80 26 Q56 28 48 48 Z" fill="' + hc + '"/>';
    } else {
      // 兜底永远回到 1:1 经典偏分拽姐，绝不误渲染爆炸头
      hairBack = '<path d="M22 117 L40 50 C46 23 64 16 80 16 C98 16 114 26 121 52 L136 117 Q137 121 132 121 L26 121 Q21 121 22 117 Z" fill="' + hc + '"/>';
      hairFront = '<path d="M40 50 C46 23 64 16 80 16 C98 16 114 26 121 52 L114 48 C96 48 80 42 71 34 L71 114 Q71 119 66 119 L25 119 Q21 119 22 115 Z" fill="' + hc + '"/>';
    }

    // 3. 脸部（1:1 图2 宽圆角方脸 + 右侧圆耳 + 脖子）
    var faceSvg = ''
      + '<rect x="68" y="96" width="24" height="18" rx="8" fill="' + sk + '"/>'
      + '<circle cx="115" cy="59" r="9.5" fill="' + sk + '"/>'
      + (a.hair !== 'asym_bob' ? '<circle cx="45" cy="59" r="9.5" fill="' + sk + '"/>' : '')
      + '<rect x="49" y="38" width="66" height="64" rx="18" fill="' + sk + '"/>';

    // 4. 眼睛（1:1 图2 多邻国标志性大白杏仁眼 + 向右看的椭圆瞳孔）+ 12 种表情
    var expr = mood === 'talk' ? 'laugh' : (a.expr || 'cool');
    var eyesSvg = '';
    if (expr === 'star') {
      eyesSvg = '<polygon points="73,57 76,64 83,64.5 77.5,69 79,76 73,72 67,76 68.5,69 63,64.5 70,64" fill="#facc15" stroke="' + ec + '" stroke-width="1.3"/>'
        + '<polygon points="95,57 98,64 105,64.5 99.5,69 101,76 95,72 89,76 90.5,69 85,64.5 92,64" fill="#facc15" stroke="' + ec + '" stroke-width="1.3"/>';
    } else if (expr === 'heart') {
      eyesSvg = '<path d="M73 73 C64 66 64 58 70 58 C72 58 73 60 73 61 C73 60 74 58 76 58 C82 58 82 66 73 73 Z" fill="#f43f5e"/>'
        + '<path d="M95 73 C86 66 86 58 92 58 C94 58 95 60 95 61 C95 60 96 58 98 58 C104 58 104 66 95 73 Z" fill="#f43f5e"/>';
    } else if (expr === 'wink') {
      eyesSvg = '<path d="M62 65 Q71 54 83 63 Q74 75 62 65 Z" fill="#fff"/>'
        + '<ellipse cx="73" cy="65" rx="4.6" ry="6.2" fill="' + ec + '"/><circle cx="71.2" cy="62" r="1.7" fill="#fff"/>'
        + '<path d="M86 66 Q95 58 104 66" fill="none" stroke="' + ec + '" stroke-width="4" stroke-linecap="round"/>';
    } else {
      // 经典多邻国大白杏眼（图2核心灵魂！）
      eyesSvg = '<path d="M61 65 Q71 54 83 63 Q75 76 61 65 Z" fill="#fff"/>'
        + '<ellipse cx="73.5" cy="65" rx="4.7" ry="6.4" fill="' + ec + '"/>'
        + '<circle cx="71.5" cy="62" r="1.7" fill="#fff"/>'
        + '<path d="M85 65 Q95 54 108 63 Q99 76 85 65 Z" fill="#fff"/>'
        + '<ellipse cx="92.5" cy="65" rx="4.9" ry="6.6" fill="' + ec + '"/>'
        + '<circle cx="90.5" cy="62" r="1.7" fill="#fff"/>';
      if (expr === 'smug') {
        eyesSvg += '<path d="M64 54 L82 57 M86 57 L105 53" stroke="' + hd + '" stroke-width="3.2" stroke-linecap="round"/>';
      } else if (expr === 'sleepy') {
        eyesSvg += '<rect x="60" y="56" width="24" height="8" rx="4" fill="' + sk + '"/><rect x="84" y="56" width="24" height="8" rx="4" fill="' + sk + '"/>';
      }
    }

    // 标志性暖桃色水滴小鼻（图2同款）
    var noseSvg = '<path d="M83.5 70 C79.5 77 79.5 83 84 83 C88.5 83 88.5 77 84.5 70 Z" fill="' + ns + '"/>';

    // 12 种嘴巴/脸颊表情
    var mouthSvg = '';
    if (expr === 'cool' || expr === 'sleepy') {
      mouthSvg = '<path d="M72 86 Q77 91 84 90" fill="none" stroke="' + ns + '" stroke-width="3.6" stroke-linecap="round"/>';
    } else if (expr === 'smile' || expr === 'wink' || expr === 'smug') {
      mouthSvg = '<path d="M71 86 Q82 95 92 86" fill="none" stroke="' + ns + '" stroke-width="3.6" stroke-linecap="round"/>';
    } else if (expr === 'tongue') {
      mouthSvg = '<path d="M72 86 Q81 92 90 86" fill="none" stroke="#881337" stroke-width="3.2" stroke-linecap="round"/>'
        + '<path d="M76 87 Q82 97 89 88 Z" fill="#dc2626"/>';
    } else if (expr === 'laugh' || expr === 'cheer') {
      mouthSvg = '<path d="M70 84 Q82 99 95 84 Z" fill="#9f1239"/>'
        + '<path d="M73 86 L92 86" stroke="#fff" stroke-width="3" stroke-linecap="round"/>';
    } else if (expr === 'surprised') {
      mouthSvg = '<ellipse cx="82" cy="90" rx="6.5" ry="7.5" fill="#9f1239"/>';
    } else if (expr === 'shy') {
      mouthSvg = '<ellipse cx="64" cy="79" rx="6.5" ry="3.8" fill="#fb7185" opacity=".55"/>'
        + '<ellipse cx="102" cy="79" rx="6.5" ry="3.8" fill="#fb7185" opacity=".55"/>'
        + '<path d="M75 88 Q82 93 89 88" fill="none" stroke="' + ns + '" stroke-width="3.4" stroke-linecap="round"/>';
    } else {
      mouthSvg = '<path d="M72 86 Q82 95 92 86" fill="none" stroke="' + ns + '" stroke-width="3.6" stroke-linecap="round"/>';
    }

    // 5. 12 种眼镜与配饰
    var accSvg = '';
    if (a.acc === 'round_glass') {
      accSvg = '<circle cx="72" cy="65" r="11.5" fill="rgba(255,255,255,.14)" stroke="#1e293b" stroke-width="3.2"/>'
        + '<circle cx="96" cy="65" r="11.5" fill="rgba(255,255,255,.14)" stroke="#1e293b" stroke-width="3.2"/>'
        + '<line x1="83.5" y1="65" x2="84.5" y2="65" stroke="#1e293b" stroke-width="3.2"/>';
    } else if (a.acc === 'square_glass') {
      accSvg = '<rect x="59" y="54" width="23" height="20" rx="4" fill="rgba(255,255,255,.14)" stroke="#1e293b" stroke-width="3.2"/>'
        + '<rect x="86" y="54" width="23" height="20" rx="4" fill="rgba(255,255,255,.14)" stroke="#1e293b" stroke-width="3.2"/>'
        + '<line x1="82" y1="62" x2="86" y2="62" stroke="#1e293b" stroke-width="3.2"/>';
    } else if (a.acc === 'shades') {
      accSvg = '<rect x="58" y="56" width="25" height="17" rx="6" fill="#0f172a"/>'
        + '<rect x="86" y="56" width="25" height="17" rx="6" fill="#0f172a"/>'
        + '<line x1="83" y1="62" x2="86" y2="62" stroke="#0f172a" stroke-width="3.5"/>'
        + '<line x1="63" y1="60" x2="72" y2="60" stroke="#38bdf8" stroke-width="2.4" stroke-linecap="round" opacity=".8"/>';
    } else if (a.acc === 'pink_shades') {
      accSvg = '<rect x="58" y="56" width="25" height="17" rx="8" fill="#ec4899" stroke="#fff" stroke-width="2.2"/>'
        + '<rect x="86" y="56" width="25" height="17" rx="8" fill="#ec4899" stroke="#fff" stroke-width="2.2"/>'
        + '<line x1="83" y1="63" x2="86" y2="63" stroke="#fff" stroke-width="2.6"/>';
    } else if (a.acc === 'headphones') {
      accSvg = '<path d="M40 60 A41 41 0 0 1 122 60" fill="none" stroke="#ec4899" stroke-width="7" stroke-linecap="round"/>'
        + '<rect x="34" y="50" width="12" height="25" rx="6" fill="#a855f7"/>'
        + '<rect x="116" y="50" width="12" height="25" rx="6" fill="#a855f7"/>';
    } else if (a.acc === 'crown') {
      accSvg = '<polygon points="60,28 64,9 75,21 82,7 89,21 100,9 104,28" fill="#facc15" stroke="#d97706" stroke-width="2" stroke-linejoin="round"/>';
    } else if (a.acc === 'starclip') {
      accSvg = '<polygon points="105,36 108,42 115,43 110,47 111,54 105,50 99,54 100,47 95,43 102,42" fill="#facc15" stroke="#fff" stroke-width="1.6"/>';
    } else if (a.acc === 'beret') {
      accSvg = '<ellipse cx="82" cy="24" rx="38" ry="13" transform="rotate(-8 82 24)" fill="#e11d48"/>'
        + '<rect x="78" y="8" width="5" height="9" rx="2.5" fill="#9f1239"/>';
    } else if (a.acc === 'cap') {
      accSvg = '<path d="M44 38 C48 14 112 14 116 38 Z" fill="#2563eb"/>'
        + '<path d="M42 36 L132 36 Q136 42 124 44 L44 42 Z" fill="#1d4ed8"/>';
    } else if (a.acc === 'bow') {
      accSvg = '<ellipse cx="66" cy="22" rx="14" ry="9" transform="rotate(-18 66 22)" fill="#f43f5e"/>'
        + '<ellipse cx="94" cy="22" rx="14" ry="9" transform="rotate(18 94 22)" fill="#f43f5e"/>'
        + '<circle cx="80" cy="24" r="6" fill="#be123c"/>';
    } else if (a.acc === 'choker') {
      accSvg = '<rect x="66" y="102" width="28" height="7" rx="3.5" fill="#18181b"/><circle cx="80" cy="105.5" r="3" fill="#c084fc"/>';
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
    var noBg = opts && opts.noBg;
    var logoCard = opts && opts.logoCard;
    var bgRect = noBg ? '' : (flatBg
      ? '<rect x="0" y="0" width="120" height="120" fill="#58cc02" opacity="0"/>'
      : (logoCard
        ? '<rect x="2" y="2" width="116" height="116" rx="28" fill="url(#zxDuoLogoBg)"/>'
        : '<rect x="2" y="2" width="116" height="116" rx="28" fill="#dcfce7"/>'));
    if (mood === 'cheer') {
      // 图2右侧：年度/月度报告跃起欢呼鲜绿 Duo 小鸟
      return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block;overflow:visible">'
        + bgRect
        + '<path d="M24 62 Q10 38 24 27 Q37 31 37 56 Z" fill="#58cc02"/>'
        + '<path d="M88 68 Q108 72 106 86 Q94 90 83 80 Z" fill="#46a302"/>'
        + '<path d="M26 54 C24 28 40 17 55 24 Q60 27 65 24 C80 17 96 28 94 54 C95 85 80 102 60 102 C40 102 25 85 26 54 Z" fill="#58cc02"/>'
        + '<path d="M29 44 C31 24 44 19 56 26 Q60 29 64 26 C76 19 89 24 91 44 C82 34 70 32 60 36 C50 32 38 34 29 44 Z" fill="#89e219"/>'
        + '<path d="M40 76 Q46 82 52 76 M54 81 Q60 87 66 81 M46 88 Q52 93 58 88" fill="none" stroke="#89e219" stroke-width="3.2" stroke-linecap="round"/>'
        + '<ellipse cx="44" cy="49" rx="14.5" ry="15.5" transform="rotate(-8 44 49)" fill="#fff"/>'
        + '<ellipse cx="76" cy="49" rx="14.5" ry="15.5" transform="rotate(8 76 49)" fill="#fff"/>'
        + '<ellipse cx="46" cy="46" rx="8.6" ry="10" fill="#1e293b"/>'
        + '<ellipse cx="74" cy="46" rx="8.6" ry="10" fill="#1e293b"/>'
        + '<circle cx="49" cy="42" r="3.2" fill="#fff"/><circle cx="77" cy="42" r="3.2" fill="#fff"/>'
        + '<path d="M51 62 Q60 54 69 62 Q66 75 60 76 Q54 75 51 62 Z" fill="#ffb020"/>'
        + '<path d="M54 64 Q60 60 66 64 Q64 73 60 74 Q56 73 54 64 Z" fill="#7c2d12"/>'
        + '<ellipse cx="60" cy="71" rx="4.2" ry="2.6" fill="#fb7185"/>'
        + '<ellipse cx="43" cy="102" rx="9" ry="5.5" transform="rotate(14 43 102)" fill="#d97706"/>'
        + '<ellipse cx="73" cy="95" rx="6" ry="10" transform="rotate(-10 73 95)" fill="#f59e0b"/>'
        + '</svg>';
    }
    // 图1右侧 & 图2左侧：1:1 正面站立双尖耳鲜绿 Duo 小鸟（含浅绿双圆眼罩、3片肚皮羽毛、对称展开小翅与橙色双脚）
    return '<svg viewBox="0 0 120 120" width="' + sz + '" height="' + sz + '" style="display:block;overflow:visible">'
      + '<defs><linearGradient id="zxDuoLogoBg" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#0ea5e9"/><stop offset="100%" stop-color="#2563eb"/></linearGradient></defs>'
      + bgRect
      /* 柔和地面阴影 */
      + '<ellipse cx="60" cy="106" rx="28" ry="4.5" fill="rgba(0,0,0,.14)"/>'
      /* 左右对称展开圆润小翅膀 */
      + '<path d="M29 63 C16 66 11 78 17 85 C23 90 33 84 36 74 Z" fill="#46a302"/>'
      + '<path d="M91 63 C104 66 109 78 103 85 C97 90 87 84 84 74 Z" fill="#46a302"/>'
      /* 饱满圆润绿身 + 头顶双尖猫头鹰耳簇 */
      + '<path d="M28 52 C27 32 33 17 44 21 C49 23 54 27 60 27 C66 27 71 23 76 21 C87 17 93 32 92 52 C94 82 81 98 60 98 C39 98 26 82 28 52 Z" fill="#58cc02"/>'
      /* 标志性浅绿双圆连接大眼罩 */
      + '<circle cx="44" cy="51" r="19" fill="#89e219"/>'
      + '<circle cx="76" cy="51" r="19" fill="#89e219"/>'
      + '<rect x="44" y="38" width="32" height="24" fill="#89e219"/>'
      /* 大白椭圆眼 + 乌黑圆润瞳孔 + 亮白高光 */
      + '<ellipse cx="44" cy="51" rx="13" ry="14.5" fill="#ffffff"/>'
      + '<ellipse cx="76" cy="51" rx="13" ry="14.5" fill="#ffffff"/>'
      + '<ellipse cx="46" cy="51" rx="7.6" ry="9" fill="#1e293b"/>'
      + '<ellipse cx="74" cy="51" rx="7.6" ry="9" fill="#1e293b"/>'
      + '<circle cx="43.5" cy="47" r="3" fill="#ffffff"/>'
      + '<circle cx="71.5" cy="47" r="3" fill="#ffffff"/>'
      /* 胸前 3 片浅绿羽毛波纹 */
      + '<path d="M44 77 Q49 82 54 77" fill="none" stroke="#89e219" stroke-width="3.6" stroke-linecap="round"/>'
      + '<path d="M66 77 Q71 82 76 77" fill="none" stroke="#89e219" stroke-width="3.6" stroke-linecap="round"/>'
      + '<path d="M54 84 Q60 90 66 84" fill="none" stroke="#89e219" stroke-width="3.8" stroke-linecap="round"/>'
      /* 圆润橙黄微笑小喙 */
      + '<path d="M53 59 Q60 53 67 59 Q64 69 60 70 Q56 69 53 59 Z" fill="#ffb020"/>'
      + '<path d="M55 62 Q60 66 65 62" fill="none" stroke="#d97706" stroke-width="1.6" stroke-linecap="round"/>'
      /* 对称橙色圆脚丫 */
      + '<ellipse cx="46" cy="99" rx="8.5" ry="5.2" fill="#f59e0b"/>'
      + '<ellipse cx="74" cy="99" rx="8.5" ry="5.2" fill="#f59e0b"/>'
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

  /* ===== 1:1 多邻国「选择你的造型」弹窗（与图2一致，默认直达海量个人头像定制） ===== */
  var SUBTAB_ICONS = [
    { id: 'face', label: '肤色背景', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M9 13 C9 8 13 6 16 6 C19 6 23 8 23 13 C25 13 26 15 26 17 C26 19 24.5 20 23 20 C22.5 24 19.5 26 16 26 C12.5 26 9.5 24 9 20 C7.5 20 6 19 6 17 C6 15 7.5 13 9 13 Z"/></svg>' },
    { id: 'body', label: '穿搭服装', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="16" cy="9.5" r="4"/><path d="M8 26 C8 20 11 17 16 17 C21 17 24 20 24 26"/></svg>' },
    { id: 'eyes', label: '眼睛表情', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><ellipse cx="11.5" cy="13" rx="3.4" ry="4.5"/><circle cx="12.2" cy="13.5" r="1.4" fill="currentColor"/><ellipse cx="20.5" cy="13" rx="3.4" ry="4.5"/><circle cx="21.2" cy="13.5" r="1.4" fill="currentColor"/><path d="M12.5 22 Q16 25 19.5 22"/></svg>' },
    { id: 'hair', label: '发型发色', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><path d="M7 22 L22 7 C24 9 24 12 22 14 L14 22 Z"/><path d="M11 18 L14 21 M14 15 L17 18 M17 12 L20 15"/></svg>' },
    { id: 'acc', label: '眼镜配饰', svg: '<svg viewBox="0 0 32 32" width="26" height="26" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><rect x="4.5" y="12" width="9.5" height="8" rx="3.2"/><rect x="18" y="12" width="9.5" height="8" rx="3.2"/><path d="M14 15.5 L18 15.5"/></svg>' }
  ];

  function openDressUpModal(initialTab) {
    var old = document.getElementById('zxZoeDressModal');
    if (old) old.remove();
    var st = loadAvatar();
    // 支持传参：'presets' 直达图1右侧「装扮套装 · 12套造型/鲜绿小鸟」，默认直达图1左侧「个人头像 · 1:1拽姐捏脸」
    var mainTab = (initialTab === 'presets') ? 'presets' : 'custom';
    var subTab = 'eyes';
    var previewZoe = st.mode === 'zoe';

    var m = document.createElement('div');
    m.id = 'zxZoeDressModal';
    m.style.cssText = 'position:fixed;inset:0;z-index:99998;background:rgba(15,23,42,.68);backdrop-filter:blur(6px);display:flex;align-items:center;justify-content:center;padding:10px;font-family:"DIN Round Pro","PingFang SC","Microsoft YaHei",sans-serif';
    m.onclick = function (e) { if (e.target === m) m.remove(); };

    function renderSwatches(list, key, curVal) {
      return '<div style="display:flex;gap:9px;overflow-x:auto;padding:4px 2px 8px;scrollbar-width:none">'
        + list.map(function (it) {
          var act = curVal === it.id;
          return '<button type="button" data-k="' + key + '" data-v="' + it.id + '" title="' + it.name + '" style="flex-shrink:0;width:54px;height:54px;border-radius:16px;padding:6px;cursor:pointer;background:' + (act ? '#ddf4ff' : '#fff') + ';border:2.5px solid ' + (act ? '#1cb0f6' : '#e5e5e5') + ';display:flex;align-items:center;justify-content:center">'
            + '<span style="width:100%;height:100%;border-radius:10px;background:' + it.id + ';display:flex;align-items:center;justify-content:center;color:#fff;font-size:18px;font-weight:900;text-shadow:0 1px 2px rgba(0,0,0,.35)">' + (act ? '✓' : '') + '</span></button>';
        }).join('') + '</div>';
    }

    function renderLiveGrid(list, key, curVal) {
      return '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px">'
        + list.map(function (it) {
          var act = curVal === it.id;
          var previewCfg = Object.assign({}, st, { mode: 'zoe', bg: '#ffffff' });
          previewCfg[key] = it.id;
          return '<button type="button" data-k="' + key + '" data-v="' + it.id + '" style="border-radius:18px;padding:6px 4px 5px;cursor:pointer;background:' + (act ? '#ddf4ff' : '#fff') + ';border:2.5px solid ' + (act ? '#1cb0f6' : '#e5e5e5') + ';display:flex;flex-direction:column;align-items:center;gap:3px">'
            + '<div style="width:88px;height:86px;overflow:hidden;border-radius:12px;display:flex;align-items:center;justify-content:center">' + renderZoeSvg(previewCfg, 88, 'idle', { flatBg: true }) + '</div>'
            + '<span style="font-size:11px;font-weight:800;color:' + (act ? '#1899d6' : '#4b5563') + '">' + it.name + '</span></button>';
        }).join('') + '</div>';
    }

    function renderBody() {
      var showZoeOnStage = (mainTab === 'custom') ? true : (st.mode === 'zoe');
      if (mainTab === 'custom' && !previewZoe) {
        // 浏览「个人头像」时舞台先展示 1:1 拽姐实时造型，点保存即生效
        st.mode = 'zoe';
        previewZoe = true;
      }
      var stageBg = showZoeOnStage ? (st.bg || '#8c6ad9') : '#58cc02';
      var heroSvg = showZoeOnStage
        ? renderZoeSvg(st, 206, 'idle', { flatBg: true })
        : renderGreenBirdSvg(188, 'talk', { flatBg: true });

      var contentHtml = '';
      if (mainTab === 'presets') {
        contentHtml = '<div style="padding:12px 14px 20px">'
          + '<div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px">'
          + '<span style="font-size:15px;font-weight:900;color:#3c3c3c">12 套精选造型（一键切换 / 恢复绿鸟）</span>'
          + '</div>'
          + '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px">'
          + PRESETS.map(function (p) {
            var isBird = p.cfg.mode === 'greenbird';
            var act = isBird ? (st.mode !== 'zoe') : (st.mode === 'zoe' && st.hair === p.cfg.hair && st.outfit === p.cfg.outfit && st.hairColor === p.cfg.hairColor && st.expr === p.cfg.expr);
            var ico = isBird ? renderGreenBirdSvg(78, 'idle') : renderZoeSvg(p.cfg, 78, 'idle');
            return '<button type="button" data-preset="' + p.id + '" style="border-radius:18px;padding:8px 5px 7px;cursor:pointer;background:' + (act ? '#ddf4ff' : '#fff') + ';border:2.5px solid ' + (act ? '#1cb0f6' : '#e5e5e5') + ';display:flex;flex-direction:column;align-items:center;gap:4px">'
              + ico
              + '<span style="font-size:11.5px;font-weight:900;color:#1e293b;line-height:1.2">' + p.name + '</span>'
              + '<span style="font-size:10px;font-weight:800;padding:1px 7px;border-radius:999px;background:' + (isBird ? '#dcfce7;color:#15803d' : '#f3e8ff;color:#6d28d9') + '">' + p.tag + '</span></button>';
          }).join('') + '</div></div>';
      } else {
        var subBar = '<div style="display:flex;border-bottom:2px solid #f1f5f9;background:#fff;position:sticky;top:0;z-index:5">'
          + SUBTAB_ICONS.map(function (t) {
            var act = subTab === t.id;
            return '<button type="button" data-sub="' + t.id + '" title="' + t.label + '" style="flex:1;border:0;background:transparent;padding:10px 4px;cursor:pointer;display:flex;flex-direction:column;align-items:center;color:' + (act ? '#1cb0f6' : '#afafaf') + ';border-bottom:3px solid ' + (act ? '#1cb0f6' : 'transparent') + ';margin-bottom:-2px">' + t.svg + '</button>';
          }).join('') + '</div>';

        var panel = '';
        if (subTab === 'eyes') {
          panel = '<div style="display:flex;align-items:center;justify-content:space-between;margin:4px 0 6px"><span style="font-size:15px;font-weight:900;color:#3c3c3c">眼睛颜色（10色）</span><button type="button" id="zxResetLilyBtn" style="border:1.5px solid #d8b4fe;background:#faf5ff;color:#7c3aed;border-radius:999px;padding:3px 10px;font-size:11px;font-weight:900;cursor:pointer">↺ 恢复经典拽姐</button></div>'
            + renderSwatches(EYE_COLORS, 'eyeColor', st.eyeColor)
            + '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:10px 0 8px">表情（12种）</div>'
            + renderLiveGrid(EXPRESSIONS, 'expr', st.expr);
        } else if (subTab === 'hair') {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:4px 0 6px">发色（12色）</div>'
            + renderSwatches(HAIR_COLORS, 'hairColor', st.hairColor)
            + '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:10px 0 8px">发型（12款）</div>'
            + renderLiveGrid(HAIR_STYLES, 'hair', st.hair);
        } else if (subTab === 'body') {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:4px 0 8px">服装穿搭（12套）</div>'
            + renderLiveGrid(OUTFITS, 'outfit', st.outfit);
        } else if (subTab === 'face') {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:4px 0 6px">肤色（10色）</div>'
            + renderSwatches(SKINS, 'skin', st.skin)
            + '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:10px 0 6px">头像背景色（10色）</div>'
            + renderSwatches(BG_COLORS, 'bg', st.bg);
        } else {
          panel = '<div style="font-size:15px;font-weight:900;color:#3c3c3c;margin:4px 0 8px">眼镜与配饰（12款）</div>'
            + renderLiveGrid(ACCS, 'acc', st.acc);
        }
        contentHtml = subBar + '<div style="padding:10px 14px 20px">' + panel + '</div>';
      }

      m.innerHTML = '<div style="background:#fff;border-radius:26px;max-width:440px;width:100%;max-height:92dvh;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 24px 64px rgba(0,0,0,.42)">'
        /* 顶部纯色大舞台：✕ | 选择你的造型 | 保存 */
        + '<div style="background:' + stageBg + ';padding:12px 16px 0;display:flex;flex-direction:column;align-items:center;position:relative">'
        + '<div style="width:100%;display:flex;align-items:center;justify-content:space-between;margin-bottom:4px">'
        + '<button type="button" id="zxZoeCancel" style="border:0;background:transparent;color:#fff;font-size:24px;font-weight:700;cursor:pointer;line-height:1;padding:2px 6px">✕</button>'
        + '<strong style="color:#fff;font-size:17px;font-weight:900;letter-spacing:.3px">选择你的造型</strong>'
        + '<button type="button" id="zxZoeSave" style="border:0;background:#fff;color:#3c3c3c;border-radius:12px;padding:6px 14px;font-size:13.5px;font-weight:900;cursor:pointer;box-shadow:0 3px 0 rgba(0,0,0,.14)">保存</button>'
        + '</div>'
        + '<div style="width:206px;height:192px;display:flex;align-items:flex-end;justify-content:center;overflow:hidden">' + heroSvg + '</div>'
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
          if (mainTab === 'custom') st.mode = 'zoe';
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
      var resetBtn = m.querySelector('#zxResetLilyBtn');
      if (resetBtn) {
        resetBtn.onclick = function () {
          st = Object.assign(defaultAvatar(), { mode: 'zoe' });
          if (window.ZXCreative) ZXCreative.sfx('pop');
          renderBody();
        };
      }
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
    var brandLogo = document.getElementById('duoBrandLogoSlot');
    if (brandLogo) {
      brandLogo.innerHTML = st.mode === 'zoe'
        ? renderZoeSvg(st, 42, 'idle', { flatBg: true })
        : renderGreenBirdSvg(42, 'idle', { logoCard: true });
    }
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
      el.innerHTML = renderActiveAvatarSvg(22, 'idle');
    });
    try {
      if (window.parent && window.parent !== window) {
        window.parent.postMessage({ type: 'zxDuoAvatarSync', svg: renderActiveAvatarSvg(24, 'idle') }, location.origin);
      }
    } catch (_) {}
  }

  setTimeout(refreshTopAvatar, 220);
  setTimeout(refreshTopAvatar, 900);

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
