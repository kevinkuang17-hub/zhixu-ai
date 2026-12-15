/* 知序 AI · 3D 电子百拼实体零件高精 SVG 渲染引擎（电池盒/宝蓝按扣导线/拨动开关/玻璃灯泡/直流电机/DIP芯片/色环电阻/音乐IC） */
(function () {
  function snapStud(cx, cy, r) {
    r = r || 5.2;
    return `
      <circle cx="${cx}" cy="${cy + 1.4}" r="${r}" fill="rgba(15,23,42,.45)"/>
      <circle cx="${cx}" cy="${cy}" r="${r}" fill="url(#zxSnapMetal)" stroke="#475569" stroke-width="0.8"/>
      <circle cx="${cx}" cy="${cy}" r="${(r * 0.56).toFixed(1)}" fill="url(#zxSnapInner)" stroke="rgba(255,255,255,.7)" stroke-width="0.6"/>
      <circle cx="${cx - r * 0.28}" cy="${cy - r * 0.28}" r="${(r * 0.22).toFixed(1)}" fill="rgba(255,255,255,.85)"/>`;
  }

  function sharedDefs() {
    if (document.getElementById('zxSnap3dDefs')) return;
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.id = 'zxSnap3dDefs';
    svg.setAttribute('width', '0');
    svg.setAttribute('height', '0');
    svg.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden;pointer-events:none';
    svg.innerHTML = `<defs>
      <radialGradient id="zxSnapMetal" cx="35%" cy="30%" r="70%">
        <stop offset="0%" stop-color="#f8fafc"/>
        <stop offset="45%" stop-color="#cbd5e1"/>
        <stop offset="85%" stop-color="#64748b"/>
        <stop offset="100%" stop-color="#334155"/>
      </radialGradient>
      <radialGradient id="zxSnapInner" cx="35%" cy="30%" r="65%">
        <stop offset="0%" stop-color="#ffffff"/>
        <stop offset="60%" stop-color="#94a3b8"/>
        <stop offset="100%" stop-color="#475569"/>
      </radialGradient>
      <linearGradient id="zxBatGreen" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#34d399"/>
        <stop offset="55%" stop-color="#16a34a"/>
        <stop offset="100%" stop-color="#15803d"/>
      </linearGradient>
      <linearGradient id="zxWireBlue" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#60a5fa"/>
        <stop offset="45%" stop-color="#2563eb"/>
        <stop offset="100%" stop-color="#1d4ed8"/>
      </linearGradient>
      <linearGradient id="zxLampGold" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#fde047"/>
        <stop offset="55%" stop-color="#f59e0b"/>
        <stop offset="100%" stop-color="#d97706"/>
      </linearGradient>
      <radialGradient id="zxBulbGlass" cx="35%" cy="28%" r="70%">
        <stop offset="0%" stop-color="#ffffff" stop-opacity=".95"/>
        <stop offset="40%" stop-color="#fef9c3" stop-opacity=".75"/>
        <stop offset="80%" stop-color="#fde047" stop-opacity=".42"/>
        <stop offset="100%" stop-color="#d97706" stop-opacity=".5"/>
      </radialGradient>
      <radialGradient id="zxBulbLive" cx="45%" cy="40%" r="65%">
        <stop offset="0%" stop-color="#ffffff"/>
        <stop offset="35%" stop-color="#fef08a"/>
        <stop offset="72%" stop-color="#facc15"/>
        <stop offset="100%" stop-color="#f59e0b"/>
      </radialGradient>
      <linearGradient id="zxMotorRed" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#fb7185"/>
        <stop offset="50%" stop-color="#ef4444"/>
        <stop offset="100%" stop-color="#b91c1c"/>
      </linearGradient>
      <linearGradient id="zxChipPurple" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#a78bfa"/>
        <stop offset="55%" stop-color="#7c3aed"/>
        <stop offset="100%" stop-color="#5b21b6"/>
      </linearGradient>
      <linearGradient id="zxMusicOrange" x1="0%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="#fdba74"/>
        <stop offset="55%" stop-color="#f97316"/>
        <stop offset="100%" stop-color="#c2410c"/>
      </linearGradient>
      <linearGradient id="zxCellCopper" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#d97706"/>
        <stop offset="45%" stop-color="#fbbf24"/>
        <stop offset="100%" stop-color="#92400e"/>
      </linearGradient>
      <linearGradient id="zxCellDark" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#1e293b"/>
        <stop offset="45%" stop-color="#475569"/>
        <stop offset="100%" stop-color="#0f172a"/>
      </linearGradient>
    </defs>`;
    document.body.appendChild(svg);
  }

  function renderPartSvg(part, opts) {
    sharedDefs();
    opts = opts || {};
    const role = (part && part.role) || 'wire';
    const code = (part && part.code) || '';
    const isOn = opts.on !== false;
    const isLive = !!opts.live;
    const isMini = !!opts.mini;

    // 1. 电池盒（绿色立体电池仓 + 双节黑金5号干电池 + 丝印编号）
    if (role === 'bat') {
      return `<svg viewBox="0 0 84 68" class="zx-3d-svg" aria-hidden="true">
        <rect x="6" y="13" width="72" height="48" rx="11" fill="#065f46"/>
        <rect x="6" y="8" width="72" height="48" rx="11" fill="url(#zxBatGreen)" stroke="#6ee7b7" stroke-width="1.3"/>
        <rect x="11" y="13" width="38" height="38" rx="6" fill="#064e3b" stroke="#047857" stroke-width="1"/>
        <!-- 左电池 -->
        <rect x="15" y="17" width="13" height="30" rx="3.5" fill="url(#zxCellDark)"/>
        <rect x="15" y="17" width="13" height="10" rx="3" fill="url(#zxCellCopper)"/>
        <rect x="19" y="14.5" width="5" height="3" rx="1" fill="#e2e8f0"/>
        <!-- 右电池 -->
        <rect x="31" y="17" width="13" height="30" rx="3.5" fill="url(#zxCellDark)"/>
        <rect x="31" y="17" width="13" height="10" rx="3" fill="url(#zxCellCopper)"/>
        <rect x="35" y="14.5" width="5" height="3" rx="1" fill="#e2e8f0"/>
        <!-- 右侧圆标与金属按扣 -->
        <circle cx="62" cy="32" r="10" fill="rgba(255,255,255,.16)" stroke="rgba(255,255,255,.6)" stroke-width="1.1"/>
        <text x="62" y="35.5" text-anchor="middle" fill="#fff" font-size="8.5" font-weight="900">${code || 'B1'}</text>
        ${snapStud(54, 13, 4.2)}
        ${snapStud(70, 50, 4.2)}
      </svg>`;
    }

    // 2. 宝蓝按扣导线（用于右侧零件箱预览图；底板连线由自动互联3D蓝条渲染）
    if (role === 'wire') {
      return `<svg viewBox="0 0 84 68" class="zx-3d-svg" aria-hidden="true">
        <g transform="rotate(-18 42 34)">
          <rect x="10" y="29" width="64" height="16" rx="8" fill="#1e3a8a"/>
          <rect x="10" y="24" width="64" height="16" rx="8" fill="url(#zxWireBlue)" stroke="#93c5fd" stroke-width="1.2"/>
          <line x1="22" y1="28" x2="62" y2="28" stroke="rgba(255,255,255,.45)" stroke-width="1.6" stroke-linecap="round"/>
          ${snapStud(20, 32, 5.5)}
          ${snapStud(42, 32, 4.6)}
          ${snapStud(64, 32, 5.5)}
        </g>
      </svg>`;
    }

    // 3. 森林绿3D机械拨动开关（带真实物理滑块与通断符号）
    if (role === 'sw') {
      const knobX = isOn ? 46 : 28;
      const bodyGrad = isOn ? 'url(#zxBatGreen)' : '#475569';
      const wallCol = isOn ? '#14532d' : '#1e293b';
      return `<svg viewBox="0 0 84 68" class="zx-3d-svg" aria-hidden="true">
        <rect x="6" y="20" width="72" height="34" rx="14" fill="${wallCol}"/>
        <rect x="6" y="15" width="72" height="34" rx="14" fill="${bodyGrad}" stroke="${isOn ? '#86efac' : '#94a3b8'}" stroke-width="1.3"/>
        <!-- 滑动槽与机械拨钮 -->
        <rect x="24" y="24" width="36" height="14" rx="7" fill="rgba(15,23,42,.65)" stroke="rgba(255,255,255,.35)" stroke-width="1"/>
        <circle cx="${knobX}" cy="31" r="6" fill="${isOn ? '#fef08a' : '#cbd5e1'}" stroke="#0f172a" stroke-width="1"/>
        <text x="42" y="45" text-anchor="middle" fill="#fff" font-size="7.5" font-weight="900">${isOn ? 'ON · 闭合' : 'OFF · 断开'}</text>
        ${snapStud(16, 32, 4.8)}
        ${snapStud(68, 32, 4.8)}
      </svg>`;
    }

    // 4. 暖金3D玻璃灯泡座 / 七彩RGB灯
    if (role === 'led' || role === 'rgb') {
      const glow = isLive
        ? `<circle cx="42" cy="24" r="24" fill="${role === 'rgb' ? 'rgba(192,132,252,.45)' : 'rgba(250,204,21,.45)'}"/>`
        : '';
      return `<svg viewBox="0 0 84 68" class="zx-3d-svg" aria-hidden="true">
        ${glow}
        <rect x="8" y="34" width="68" height="24" rx="11" fill="#92400e"/>
        <rect x="8" y="29" width="68" height="24" rx="11" fill="url(#zxLampGold)" stroke="#fef08a" stroke-width="1.2"/>
        <!-- 金属灯座螺口 -->
        <rect x="33" y="27" width="18" height="11" rx="3" fill="#94a3b8" stroke="#475569" stroke-width="1"/>
        <line x1="34" y1="31" x2="50" y2="31" stroke="#cbd5e1" stroke-width="1.2"/>
        <line x1="34" y1="34.5" x2="50" y2="34.5" stroke="#cbd5e1" stroke-width="1.2"/>
        <!-- 3D 玻璃泡罩 -->
        <circle cx="42" cy="20" r="13.5" fill="${isLive ? 'url(#zxBulbLive)' : 'url(#zxBulbGlass)'}" stroke="rgba(255,255,255,.85)" stroke-width="1.2"/>
        <!-- 内部钨丝与玻璃高光 -->
        <path d="M38 27 L39.5 18 Q42 15 44.5 18 L46 27" fill="none" stroke="${isLive ? '#ffffff' : '#b45309'}" stroke-width="1.4" stroke-linecap="round"/>
        <ellipse cx="37" cy="15" rx="3.2" ry="2" transform="rotate(-30 37 15)" fill="rgba(255,255,255,.85)"/>
        ${snapStud(18, 41, 4.6)}
        ${snapStud(66, 41, 4.6)}
      </svg>`;
    }

    // 5. 红色3D直流电机与旋翼风扇
    if (role === 'fan') {
      return `<svg viewBox="0 0 84 68" class="zx-3d-svg" aria-hidden="true">
        <rect x="10" y="35" width="64" height="22" rx="10" fill="#991b1b"/>
        <rect x="10" y="30" width="64" height="22" rx="10" fill="url(#zxMotorRed)" stroke="#fda4af" stroke-width="1.2"/>
        <!-- 圆柱马达机身 -->
        <rect x="24" y="14" width="36" height="26" rx="8" fill="url(#zxMotorRed)" stroke="#fecdd3" stroke-width="1.2"/>
        <ellipse cx="26" cy="27" rx="5" ry="12" fill="#cbd5e1" stroke="#475569" stroke-width="1"/>
        <!-- 可旋转扇叶中心 -->
        <g class="${isLive && !isMini ? 'sc-fan-spin' : ''}" style="transform-origin:42px 27px">
          <circle cx="42" cy="27" r="4.5" fill="#f8fafc" stroke="#334155" stroke-width="1"/>
          <ellipse cx="42" cy="16" rx="3.8" ry="8" fill="#38bdf8" stroke="#e0f2fe" stroke-width="0.9"/>
          <ellipse cx="51" cy="32" rx="3.8" ry="8" transform="rotate(120 51 32)" fill="#38bdf8" stroke="#e0f2fe" stroke-width="0.9"/>
          <ellipse cx="33" cy="32" rx="3.8" ry="8" transform="rotate(240 33 32)" fill="#38bdf8" stroke="#e0f2fe" stroke-width="0.9"/>
        </g>
        ${snapStud(19, 41, 4.4)}
        ${snapStud(65, 41, 4.4)}
      </svg>`;
    }

    // 6. 橙色3D音乐芯片 / 紫色声学喇叭
    if (role === 'music' || role === 'buzz') {
      const isMus = role === 'music';
      const wall = isMus ? '#9a3412' : '#4c1d95';
      const fill = isMus ? 'url(#zxMusicOrange)' : 'url(#zxChipPurple)';
      const brd = isMus ? '#fed7aa' : '#ddd6fe';
      return `<svg viewBox="0 0 84 68" class="zx-3d-svg" aria-hidden="true">
        <rect x="10" y="18" width="64" height="38" rx="10" fill="${wall}"/>
        <rect x="10" y="13" width="64" height="38" rx="10" fill="${fill}" stroke="${brd}" stroke-width="1.3"/>
        ${isMus
          ? `<rect x="22" y="20" width="40" height="24" rx="5" fill="rgba(15,23,42,.35)" stroke="rgba(255,255,255,.45)" stroke-width="1"/>
             <text x="42" y="35" text-anchor="middle" fill="#fff" font-size="11" font-weight="900">${code || 'U1'} 🎵</text>`
          : `<circle cx="42" cy="32" r="13" fill="#1e1b4b" stroke="#c4b5fd" stroke-width="1.4"/>
             <circle cx="42" cy="32" r="6" fill="#6366f1"/>
             <circle cx="42" cy="32" r="2.2" fill="#f8fafc"/>`}
        ${snapStud(17, 22, 4)}
        ${snapStud(67, 22, 4)}
        ${snapStud(17, 42, 4)}
        ${snapStud(67, 42, 4)}
      </svg>`;
    }

    // 7. 色环电阻 / 光敏传感器 / 电解电容
    if (role === 'res' || role === 'ldr' || role === 'cap') {
      return `<svg viewBox="0 0 84 68" class="zx-3d-svg" aria-hidden="true">
        <rect x="8" y="25" width="68" height="24" rx="11" fill="#1e3a8a"/>
        <rect x="8" y="20" width="68" height="24" rx="11" fill="url(#zxWireBlue)" stroke="#7dd3fc" stroke-width="1.2"/>
        <!-- 色环电阻陶瓷体 -->
        <rect x="26" y="24" width="32" height="16" rx="5" fill="#fde68a" stroke="#b45309" stroke-width="1.1"/>
        <rect x="31" y="24.5" width="3.5" height="15" fill="#dc2626"/>
        <rect x="38" y="24.5" width="3.5" height="15" fill="#7c3aed"/>
        <rect x="45" y="24.5" width="3.5" height="15" fill="#059669"/>
        <rect x="51" y="24.5" width="3" height="15" fill="#eab308"/>
        ${snapStud(17, 32, 4.6)}
        ${snapStud(67, 32, 4.6)}
      </svg>`;
    }

    // 8. 紫色3D DIP集成电路芯片 / 逻辑门 / 二极管
    return `<svg viewBox="0 0 84 68" class="zx-3d-svg" aria-hidden="true">
      <!-- 芯片金属引脚 -->
      <g fill="#cbd5e1" stroke="#475569" stroke-width="0.6">
        <rect x="22" y="10" width="4" height="8" rx="1"/><rect x="33" y="10" width="4" height="8" rx="1"/>
        <rect x="44" y="10" width="4" height="8" rx="1"/><rect x="55" y="10" width="4" height="8" rx="1"/>
        <rect x="22" y="50" width="4" height="8" rx="1"/><rect x="33" y="50" width="4" height="8" rx="1"/>
        <rect x="44" y="50" width="4" height="8" rx="1"/><rect x="55" y="50" width="4" height="8" rx="1"/>
      </g>
      <rect x="13" y="20" width="58" height="32" rx="7" fill="#3b0764"/>
      <rect x="13" y="16" width="58" height="32" rx="7" fill="url(#zxChipPurple)" stroke="#ddd6fe" stroke-width="1.2"/>
      <circle cx="20" cy="32" r="3" fill="rgba(255,255,255,.35)"/>
      <text x="45" y="35.5" text-anchor="middle" fill="#fff" font-size="11" font-weight="900">${code || 'IC1'}</text>
    </svg>`;
  }

  window.ZXSnap3D = { renderPartSvg: renderPartSvg, ensureDefs: sharedDefs };
})();
