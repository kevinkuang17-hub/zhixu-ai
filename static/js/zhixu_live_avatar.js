/**
 * Zhixu AI — Free 60fps Real-Time Articulated Full-Body Avatar Engine
 * Zero API cost · Fixed sunlit study room · Real-time lip-sync · Eye blinking · Expressive gestures · Full-body dance + cinematic zoom
 */
(function (global) {
  'use strict';

  const THEMES = {
    live_tangtang: {
      gender: 'f', hair: '#2e1f1c', hairHi: '#5a3d36', skin: '#fde2d0', blush: '#f8a5b8',
      top: '#f7b2c4', topShade: '#e58ca5', collar: '#fff7f9', bottom: '#f5efe6', bottomType: 'skirt',
      shoe: '#ffffff', shoeAccent: '#f472b6', style: 'ponytail', eye: '#3b2621'
    },
    live_suqing: {
      gender: 'f', hair: '#4a2e20', hairHi: '#7c503a', skin: '#fde4d4', blush: '#f6a8a8',
      top: '#f6efe4', topShade: '#e0d3be', collar: '#ffffff', bottom: '#d8c3a5', bottomType: 'skirt',
      shoe: '#ffffff', shoeAccent: '#d97706', style: 'longwavy', eye: '#3d251a'
    },
    live_luyan: {
      gender: 'm', hair: '#1e2430', hairHi: '#424e66', skin: '#f7d8c2', blush: '#f1a79b',
      top: '#93c5fd', topShade: '#60a5fa', collar: '#ffffff', bottom: '#d6c7b2', bottomType: 'pants',
      shoe: '#ffffff', shoeAccent: '#2563eb', style: 'shortboy', eye: '#1e293b'
    },
    live_chloe: {
      gender: 'f', hair: '#d9a441', hairHi: '#f3cf7a', skin: '#ffe7d9', blush: '#f9a8b8',
      top: '#a7f3d0', topShade: '#6ee7b7', collar: '#ffffff', bottom: '#93c5fd', bottomType: 'pants',
      shoe: '#f5e6d3', shoeAccent: '#10b981', style: 'longwavy', eye: '#2563eb'
    }
  };

  class ZhixuLiveAvatar {
    constructor(canvas) {
      this.canvas = canvas;
      this.ctx = canvas.getContext('2d');
      this.presetKey = 'live_tangtang';
      this.mode = 'idle'; // idle | talk | dance
      this.speaking = false;
      this.mouthLevel = 0;
      this.targetMouth = 0;
      this.speechEnergy = 0;
      this.blinkTimer = 2.4;
      this.blinkProgress = 0;
      this.camZoom = 1.0;
      this.camY = 0;
      this.t = 0;
      this.raf = null;
      this.lastTs = 0;
      this.notes = [];
    }

    setPreset(key) {
      this.presetKey = THEMES[key] ? key : 'live_tangtang';
    }

    setMode(mode) {
      this.mode = mode || 'idle';
      this.speaking = (mode === 'talk');
      if (mode === 'dance') {
        this.notes = [];
        for (let i = 0; i < 6; i++) {
          this.notes.push({
            x: (Math.random() - 0.5) * 180,
            y: -60 - Math.random() * 140,
            vy: -18 - Math.random() * 16,
            phase: Math.random() * 6.28,
            sym: i % 2 === 0 ? '♪' : '✦',
            col: ['#f472b6', '#60a5fa', '#fbbf24', '#34d399'][i % 4]
          });
        }
      }
    }

    pulseSpeech(strength) {
      this.speechEnergy = Math.min(1, Math.max(0.25, strength || 0.85));
    }

    start() {
      if (this.raf) return;
      this.lastTs = performance.now();
      const loop = (now) => {
        const dt = Math.min(0.05, (now - this.lastTs) / 1000);
        this.lastTs = now;
        this.update(dt);
        this.render();
        this.raf = requestAnimationFrame(loop);
      };
      this.raf = requestAnimationFrame(loop);
    }

    stop() {
      if (this.raf) {
        cancelAnimationFrame(this.raf);
        this.raf = null;
      }
    }

    update(dt) {
      this.t += dt;
      // Natural blinking every 2.5 ~ 4.6s
      this.blinkTimer -= dt;
      if (this.blinkTimer <= 0) {
        this.blinkProgress += dt * 9.5;
        if (this.blinkProgress >= Math.PI) {
          this.blinkProgress = 0;
          this.blinkTimer = 2.4 + Math.random() * 2.2;
        }
      }
      // Lip-sync syllable oscillation
      if (this.speaking || this.mode === 'talk') {
        const syl = Math.abs(Math.sin(this.t * 14.5)) * 0.65 + Math.abs(Math.sin(this.t * 23.0)) * 0.35;
        this.targetMouth = Math.min(1, syl * (0.65 + this.speechEnergy * 0.35));
        this.speechEnergy = Math.max(0.2, this.speechEnergy - dt * 1.4);
      } else if (this.mode === 'dance') {
        this.targetMouth = 0.28 + Math.abs(Math.sin(this.t * 5.2)) * 0.22;
      } else {
        this.targetMouth = 0;
      }
      this.mouthLevel += (this.targetMouth - this.mouthLevel) * Math.min(1, dt * 18);

      // Smooth cinematic camera (有近有远: idle=1.02, talk=1.24 half-body, dance=pull-out 0.96 <-> 1.07)
      let wantZoom = 1.02;
      let wantY = 0;
      if (this.mode === 'talk') {
        wantZoom = 1.24;
        wantY = 48;
      } else if (this.mode === 'dance') {
        wantZoom = 0.98 + Math.sin(this.t * 1.35) * 0.06;
        wantY = Math.sin(this.t * 1.35) * 14;
      }
      this.camZoom += (wantZoom - this.camZoom) * Math.min(1, dt * 3.2);
      this.camY += (wantY - this.camY) * Math.min(1, dt * 3.2);

      // Floating music/sparkle notes during dance
      if (this.mode === 'dance') {
        for (const n of this.notes) {
          n.y += n.vy * dt;
          if (n.y < -270) {
            n.y = -40;
            n.x = (Math.random() - 0.5) * 190;
          }
        }
      }
    }

    drawRoom(ctx, w, h) {
      // Warm sunlit study room wall (100% stationary background!)
      const wallGrad = ctx.createLinearGradient(0, 0, 0, h * 0.78);
      wallGrad.addColorStop(0, '#fdf6eb');
      wallGrad.addColorStop(1, '#f4e6d2');
      ctx.fillStyle = wallGrad;
      ctx.fillRect(0, 0, w, h * 0.78);

      // Sunlit window on left
      ctx.fillStyle = '#fffdf7';
      ctx.fillRect(w * 0.06, h * 0.11, w * 0.28, h * 0.34);
      ctx.strokeStyle = '#d9c2a3';
      ctx.lineWidth = 4;
      ctx.strokeRect(w * 0.06, h * 0.11, w * 0.28, h * 0.34);
      ctx.beginPath();
      ctx.moveTo(w * 0.20, h * 0.11); ctx.lineTo(w * 0.20, h * 0.45);
      ctx.moveTo(w * 0.06, h * 0.28); ctx.lineTo(w * 0.34, h * 0.28);
      ctx.stroke();

      // Soft sunlight ray
      const ray = ctx.createLinearGradient(w * 0.08, h * 0.12, w * 0.72, h * 0.75);
      ray.addColorStop(0, 'rgba(255,248,220,0.42)');
      ray.addColorStop(1, 'rgba(255,248,220,0)');
      ctx.fillStyle = ray;
      ctx.beginPath();
      ctx.moveTo(w * 0.06, h * 0.11);
      ctx.lineTo(w * 0.34, h * 0.11);
      ctx.lineTo(w * 0.85, h * 0.78);
      ctx.lineTo(w * 0.22, h * 0.78);
      ctx.closePath();
      ctx.fill();

      // Wooden bookshelf on right
      const bx = w * 0.68, by = h * 0.15, bw = w * 0.26, bh = h * 0.56;
      ctx.fillStyle = '#d9b991';
      ctx.fillRect(bx, by, bw, bh);
      ctx.fillStyle = '#c49d72';
      for (let r = 0; r < 4; r++) {
        const sy = by + 18 + r * (bh / 4);
        ctx.fillRect(bx + 6, sy, bw - 12, 8);
        const bookCols = ['#60a5fa', '#f472b6', '#fbbf24', '#34d399', '#a78bfa'];
        for (let b = 0; b < 5; b++) {
          ctx.fillStyle = bookCols[(r + b) % bookCols.length];
          ctx.fillRect(bx + 12 + b * ((bw - 24) / 5), sy - 26 - ((b * 7) % 10), (bw - 32) / 5 - 3, 26 + ((b * 7) % 10));
        }
        ctx.fillStyle = '#c49d72';
      }

      // Potted green plant on bottom-left
      ctx.fillStyle = '#d69e72';
      ctx.beginPath();
      ctx.moveTo(w * 0.10, h * 0.70); ctx.lineTo(w * 0.22, h * 0.70);
      ctx.lineTo(w * 0.20, h * 0.79); ctx.lineTo(w * 0.12, h * 0.79);
      ctx.closePath(); ctx.fill();
      ctx.fillStyle = '#4ade80';
      for (let i = -2; i <= 2; i++) {
        ctx.beginPath();
        ctx.ellipse(w * 0.16 + i * 10, h * 0.66 - Math.abs(i) * 4, 12, 22, i * 0.35, 0, Math.PI * 2);
        ctx.fill();
      }

      // Warm oak wood floor
      const flGrad = ctx.createLinearGradient(0, h * 0.76, 0, h);
      flGrad.addColorStop(0, '#e3c7a1');
      flGrad.addColorStop(1, '#cfa97a');
      ctx.fillStyle = flGrad;
      ctx.fillRect(0, h * 0.76, w, h * 0.24);

      // Cozy round rug
      ctx.fillStyle = 'rgba(255,250,242,0.72)';
      ctx.beginPath();
      ctx.ellipse(w * 0.5, h * 0.85, w * 0.36, h * 0.055, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    drawLimb(ctx, x1, y1, x2, y2, width, color) {
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(x1, y1);
      ctx.lineTo(x2, y2);
      ctx.stroke();
    }

    render() {
      const c = this.canvas;
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      const cw = c.clientWidth || 410;
      const ch = c.clientHeight || 640;
      if (c.width !== Math.round(cw * dpr) || c.height !== Math.round(ch * dpr)) {
        c.width = Math.round(cw * dpr);
        c.height = Math.round(ch * dpr);
      }
      const ctx = this.ctx;
      ctx.save();
      ctx.scale(dpr, dpr);

      // Apply smooth cinematic camera (有近有远)
      ctx.translate(cw / 2, ch * 0.42 + this.camY);
      ctx.scale(this.camZoom, this.camZoom);
      ctx.translate(-cw / 2, -ch * 0.42);

      // 1. Stationary sunlit study room
      this.drawRoom(ctx, cw, ch);

      // 2. Articulated full-body character kinematics
      const th = THEMES[this.presetKey] || THEMES.live_tangtang;
      const isDance = this.mode === 'dance';
      const isTalk = this.mode === 'talk';
      const beat = this.t * 6.2;

      const rootX = cw * 0.5 + (isDance ? Math.sin(beat * 0.5) * 20 : 0);
      const bounce = isDance ? Math.abs(Math.sin(beat)) * 16 : Math.sin(this.t * 2.1) * 2.5;
      const footY = ch * 0.84;
      const hipY = footY - 135 - bounce;
      const shoulderY = hipY - 92;
      const headY = shoulderY - 56;
      const sway = isDance ? Math.sin(beat * 0.5) * 0.11 : (isTalk ? Math.sin(this.t * 2.6) * 0.03 : Math.sin(this.t * 1.4) * 0.015);

      // Floor shadow tracking character
      ctx.fillStyle = 'rgba(72,48,24,0.16)';
      ctx.beginPath();
      ctx.ellipse(rootX, footY + 6, 46 - bounce * 0.4, 11, 0, 0, Math.PI * 2);
      ctx.fill();

      // Legs & alternating dance steps
      const lStep = isDance ? Math.max(0, Math.sin(beat)) * 18 : 0;
      const rStep = isDance ? Math.max(0, -Math.sin(beat)) * 18 : 0;
      const lFootX = rootX - 18 - (isDance ? Math.sin(beat * 0.5) * 10 : 0);
      const rFootX = rootX + 18 + (isDance ? Math.sin(beat * 0.5) * 10 : 0);
      const legCol = th.bottomType === 'pants' ? th.bottom : th.skin;
      this.drawLimb(ctx, rootX - 15, hipY + 12, lFootX, footY - lStep, 17, legCol);
      this.drawLimb(ctx, rootX + 15, hipY + 12, rFootX, footY - rStep, 17, legCol);

      // Sneakers
      const drawShoe = (sx, sy) => {
        ctx.fillStyle = th.shoe;
        ctx.beginPath(); ctx.ellipse(sx, sy + 2, 16, 8, 0, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = th.shoeAccent;
        ctx.fillRect(sx - 10, sy + 5, 20, 3);
      };
      drawShoe(lFootX, footY - lStep);
      drawShoe(rFootX, footY - rStep);

      ctx.save();
      ctx.translate(rootX, hipY);
      ctx.rotate(sway);

      // Back hair (behind torso)
      ctx.fillStyle = th.hair;
      if (th.style === 'longwavy') {
        const hw = Math.sin(this.t * (isDance ? 6.2 : 2.0)) * (isDance ? 8 : 2);
        ctx.beginPath();
        ctx.moveTo(-40, -140);
        ctx.quadraticCurveTo(-54 + hw, -70, -44 + hw, -18);
        ctx.lineTo(44 + hw, -18);
        ctx.quadraticCurveTo(54 + hw, -70, 40, -140);
        ctx.closePath(); ctx.fill();
      } else if (th.style === 'ponytail') {
        const pw = Math.sin(this.t * (isDance ? 7.5 : 2.3)) * (isDance ? 16 : 4);
        ctx.beginPath();
        ctx.moveTo(14, -184);
        ctx.quadraticCurveTo(64 + pw, -172, 56 + pw, -108);
        ctx.quadraticCurveTo(36 + pw * 0.5, -135, 24, -162);
        ctx.closePath(); ctx.fill();
      }

      // Arms (articulated upper + lower arm + hand!)
      const lArmAngle = isDance
        ? -1.25 + Math.sin(beat) * 0.65
        : (isTalk ? 0.55 - Math.sin(this.t * 4.2) * 0.22 : 1.15 + Math.sin(this.t * 1.8) * 0.04);
      const rArmAngle = isDance
        ? -1.85 + Math.cos(beat) * 0.65
        : (isTalk ? 2.45 + Math.sin(this.t * 4.8) * 0.28 : 1.98 - Math.sin(this.t * 1.8) * 0.04);

      const drawArm = (sx, sy, ang, isLeft) => {
        const ex = sx + Math.cos(ang) * 44;
        const ey = sy + Math.sin(ang) * 44;
        const foreAng = isDance
          ? ang + (isLeft ? -0.55 : 0.55) + Math.sin(beat * 1.5) * 0.35
          : (isTalk ? ang + (isLeft ? -0.75 : 0.75) : ang + (isLeft ? 0.15 : -0.15));
        const hx = ex + Math.cos(foreAng) * 42;
        const hy = ey + Math.sin(foreAng) * 42;
        this.drawLimb(ctx, sx, sy, ex, ey, 16, th.topShade);
        this.drawLimb(ctx, ex, ey, hx, hy, 14, th.top);
        ctx.fillStyle = th.skin;
        ctx.beginPath(); ctx.arc(hx, hy, 8.5, 0, Math.PI * 2); ctx.fill();
      };
      drawArm(-32, -82, lArmAngle, true);
      drawArm(32, -82, rArmAngle, false);

      // Torso (sweater / shirt)
      ctx.fillStyle = th.top;
      ctx.beginPath();
      ctx.moveTo(-34, -88); ctx.lineTo(34, -88);
      ctx.lineTo(28, 6); ctx.lineTo(-28, 6);
      ctx.closePath(); ctx.fill();

      // Collar detail
      ctx.fillStyle = th.collar;
      ctx.beginPath();
      ctx.moveTo(-14, -88); ctx.lineTo(0, -68); ctx.lineTo(14, -88);
      ctx.closePath(); ctx.fill();

      // Skirt or trouser waist
      ctx.fillStyle = th.bottom;
      if (th.bottomType === 'skirt') {
        const sk = isDance ? Math.sin(beat) * 6 : 0;
        ctx.beginPath();
        ctx.moveTo(-29, 2); ctx.lineTo(29, 2);
        ctx.lineTo(44 + sk, 58); ctx.lineTo(-44 + sk, 58);
        ctx.closePath(); ctx.fill();
      } else {
        ctx.fillRect(-28, 2, 56, 26);
      }

      // Neck
      ctx.fillStyle = th.skin;
      ctx.fillRect(-9, -108, 18, 24);

      // Head with natural nod/tilt
      const headTilt = isDance ? Math.sin(beat * 0.5) * 0.12 : (isTalk ? Math.sin(this.t * 3.4) * 0.05 : 0);
      ctx.save();
      ctx.translate(0, -146);
      ctx.rotate(headTilt);

      // Face oval
      ctx.fillStyle = th.skin;
      ctx.beginPath();
      ctx.ellipse(0, 0, 42, 46, 0, 0, Math.PI * 2);
      ctx.fill();

      // Cheeks blush
      ctx.fillStyle = th.blush;
      ctx.globalAlpha = 0.34;
      ctx.beginPath(); ctx.ellipse(-24, 11, 9, 5, 0, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.ellipse(24, 11, 9, 5, 0, 0, Math.PI * 2); ctx.fill();
      ctx.globalAlpha = 1;

      // Eyes (blinking or happy dancing ^ ^)
      const blinkScale = Math.max(0.08, 1 - Math.sin(this.blinkProgress));
      const drawEye = (ex) => {
        if (isDance && Math.sin(beat * 0.5) > 0.35) {
          ctx.strokeStyle = th.eye; ctx.lineWidth = 3.2; ctx.lineCap = 'round';
          ctx.beginPath(); ctx.arc(ex, 2, 8, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke();
          return;
        }
        ctx.save();
        ctx.translate(ex, 0);
        ctx.scale(1, blinkScale);
        ctx.fillStyle = '#ffffff';
        ctx.beginPath(); ctx.ellipse(0, 0, 9.5, 10.5, 0, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = th.eye;
        ctx.beginPath(); ctx.ellipse(0, 1, 6.2, 7.4, 0, 0, Math.PI * 2); ctx.fill();
        ctx.fillStyle = '#ffffff';
        ctx.beginPath(); ctx.arc(-2.5, -2.5, 2.5, 0, Math.PI * 2); ctx.fill();
        ctx.beginPath(); ctx.arc(2.4, 3.0, 1.3, 0, Math.PI * 2); ctx.fill();
        ctx.restore();
      };
      drawEye(-16);
      drawEye(16);

      // Eyebrows
      ctx.strokeStyle = th.hair; ctx.lineWidth = 2.4; ctx.lineCap = 'round';
      const browLift = isTalk ? -this.mouthLevel * 2.5 : (isDance ? -3 : 0);
      ctx.beginPath(); ctx.moveTo(-25, -15 + browLift); ctx.quadraticCurveTo(-16, -19 + browLift, -8, -15 + browLift); ctx.stroke();
      ctx.beginPath(); ctx.moveTo(8, -15 + browLift); ctx.quadraticCurveTo(16, -19 + browLift, 25, -15 + browLift); ctx.stroke();

      // Real-time animated lip-sync mouth!
      const mOpen = this.mouthLevel;
      if (mOpen > 0.08) {
        ctx.fillStyle = '#b9384f';
        ctx.beginPath();
        ctx.ellipse(0, 21, 7 + mOpen * 6, 3 + mOpen * 9, 0, 0, Math.PI * 2);
        ctx.fill();
        // Tongue highlight
        ctx.fillStyle = '#f47286';
        ctx.beginPath();
        ctx.ellipse(0, 24 + mOpen * 2, 4 + mOpen * 3.5, 2 + mOpen * 3, 0, 0, Math.PI * 2);
        ctx.fill();
        // Upper teeth line
        ctx.fillStyle = '#ffffff';
        ctx.fillRect(-5 - mOpen * 3, 18 - mOpen * 2, 10 + mOpen * 6, 2.5);
      } else {
        ctx.strokeStyle = '#c05664'; ctx.lineWidth = 2.6; ctx.lineCap = 'round';
        ctx.beginPath(); ctx.arc(0, 17, 8.5, 0.18 * Math.PI, 0.82 * Math.PI); ctx.stroke();
      }

      // Front hair & bangs
      ctx.fillStyle = th.hair;
      ctx.beginPath();
      ctx.arc(0, -10, 44, Math.PI * 0.96, Math.PI * 2.04);
      ctx.lineTo(44, -6);
      ctx.quadraticCurveTo(22, -22, 8, -14);
      ctx.quadraticCurveTo(-4, -26, -18, -14);
      ctx.quadraticCurveTo(-32, -22, -44, -6);
      ctx.closePath();
      ctx.fill();

      // Hair highlight sheen
      ctx.strokeStyle = th.hairHi; ctx.lineWidth = 3; ctx.globalAlpha = 0.45;
      ctx.beginPath(); ctx.arc(0, -18, 32, Math.PI * 1.18, Math.PI * 1.82); ctx.stroke();
      ctx.globalAlpha = 1;

      ctx.restore(); // head
      ctx.restore(); // torso

      // Floating music/sparkle notes in dance mode
      if (isDance) {
        ctx.font = 'bold 20px sans-serif';
        for (const n of this.notes) {
          ctx.fillStyle = n.col;
          ctx.fillText(n.sym, rootX + n.x + Math.sin(this.t * 3 + n.phase) * 14, footY + n.y);
        }
      }

      ctx.restore();
    }
  }

  global.ZhixuLiveAvatar = ZhixuLiveAvatar;
})(window);
