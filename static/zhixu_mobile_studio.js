/* ============================================================================
 * 知序 AI · 大厂级移动端「一屏一核心 + 分段抽屉」排版引擎 (zhixu_mobile_studio.js)
 * 参考 Duolingo / Toca Boca / Incredibox / Pixel Art / Cooking Fever 移动端交互范式：
 *   1. 拒绝长页面：首屏直接展示核心互动舞台/画布/闯关地图，不再把桌面端长侧栏堆在上面
 *   2. 紧凑顶栏：自动收起冗长副标题与桌面专属按钮（返回门户、全屏沉浸等）
 *   3. 分段切换（Segmented Tabs）：拼豆（选色/模板/工具）、梦想小镇（营业/装修）、多邻国（横向胶囊菜单 + 战绩折叠）
 *   4. 零重叠防裁切：所有 8 大应用在安卓与苹果手机上均原生单屏顺滑操作
 * ============================================================================ */
(function () {
  if (window.__zxMobileStudioInit) return;
  window.__zxMobileStudioInit = true;

  function isMobile() {
    return window.innerWidth <= 900 || /iPhone|iPad|iPod|Android|Mobile/i.test(navigator.userAgent || '');
  }

  function injectStudioCss() {
    if (document.getElementById('zxMobileStudioCss')) return;
    var st = document.createElement('style');
    st.id = 'zxMobileStudioCss';
    st.textContent = [
      '@media (max-width: 900px) {',
      '  /* 通用紧凑大厂风格：全尺寸手机流式字号与防溢出自适应 */',
      '  html, body { max-width: 100vw !important; overflow-x: clip !important; }',
      '  .zx-ms-hide-mobile { display: none !important; }',
      '  @media (max-width: 375px) { body { font-size: 13.5px !important; } h4, .h4 { font-size: 16px !important; } }',
      '  .zx-ms-seg-bar {',
      '    display: flex; align-items: center; gap: 6px; padding: 4px; margin: 6px 0 10px;',
      '    background: rgba(226,232,240,.65); border-radius: 14px; width: 100%;',
      '  }',
      '  .zx-ms-seg-btn {',
      '    flex: 1; border: 0; border-radius: 11px; padding: 8px 6px; font-size: 12.5px; font-weight: 800;',
      '    background: transparent; color: #475569; cursor: pointer; transition: all .15s ease; white-space: nowrap;',
      '  }',
      '  .zx-ms-seg-btn.active {',
      '    background: #fff; color: #4f46e5; box-shadow: 0 3px 10px rgba(15,23,42,.10);',
      '  }',
      '  .zx-ms-panel-hidden { display: none !important; }',

      '  /* 1. 知序多邻国：左侧导航吸顶单行横向胶囊条，打卡日历/年级切换/战绩默认收纳到顶部紧凑工具条，直达闯关与各Tab内容 */',
      '  .duo-layout { display: flex !important; flex-direction: column !important; gap: 6px !important; }',
      '  #zxDuoMobileQuickStrip {',
      '    order: -2 !important; display: flex !important; align-items: center !important; gap: 6px !important;',
      '    overflow-x: auto !important; flex-wrap: nowrap !important; padding: 2px 2px 4px !important;',
      '    -webkit-overflow-scrolling: touch; scrollbar-width: none;',
      '  }',
      '  #zxDuoMobileQuickStrip::-webkit-scrollbar { display: none; }',
      '  .zx-duo-mq-btn {',
      '    flex-shrink: 0; border: 1.5px solid #e2e8f0; background: #fff; color: #334155;',
      '    border-radius: 999px; padding: 4px 10px; font-size: 11.5px; font-weight: 800;',
      '    display: inline-flex; align-items: center; gap: 4px; cursor: pointer; white-space: nowrap;',
      '    box-shadow: 0 2px 6px rgba(15,23,42,.04);',
      '  }',
      '  .zx-duo-mq-btn.open { border-color: #22c55e; background: #f0fdf4; color: #15803d; }',
      '  .duo-left {',
      '    order: -1 !important; position: sticky !important; top: 0 !important; z-index: 30 !important;',
      '    background: rgba(255,255,255,.96) !important; backdrop-filter: blur(8px);',
      '    padding: 7px 8px !important; border-radius: 16px !important;',
      '    box-shadow: 0 4px 14px rgba(15,23,42,.07) !important;',
      '    display: flex !important; flex-direction: row !important; align-items: center !important;',
      '    gap: 6px !important; overflow-x: auto !important; flex-wrap: nowrap !important;',
      '    -webkit-overflow-scrolling: touch; scrollbar-width: none;',
      '  }',
      '  .duo-left::-webkit-scrollbar { display: none; }',
      '  .duo-left > div:first-child, .duo-left .duo-nav-sec, .duo-left hr { display: none !important; }',
      '  .duo-left button, .duo-left a {',
      '    flex-shrink: 0 !important; width: auto !important; padding: 6px 12px !important;',
      '    margin: 0 !important; font-size: 12px !important; border-radius: 999px !important; white-space: nowrap !important;',
      '  }',
      '  .duo-center { order: 1 !important; padding: 0 !important; }',
      '  .duo-center-scroll { scroll-margin-top: 58px; }',
      '  .duo-right { order: 2 !important; }',
      '  .duo-match-grid { display: grid !important; grid-template-columns: 1fr 1fr !important; gap: 10px !important; }',

      '  /* 2. 3D 立体拼豆：棋盘永远第一屏置顶，模板/选色盘通过分段切换，拒绝 3 屏长滚动 */',
      '  .pb-shell { padding: 6px 4px !important; }',
      '  .pb-grid-layout { display: flex !important; flex-direction: column !important; gap: 8px !important; }',
      '  .pb-board-stage { order: -1 !important; padding: 8px !important; }',
      '  .pb-board { width: min(92vw, 356px) !important; margin: 0 auto !important; }',
      '  .pb-swatch-grid { grid-template-columns: repeat(8, 1fr) !important; max-height: 175px !important; }',

      '  /* 3. 萌宠节奏盒子：一屏内同时展示 3x2 萌宠舞台 + 4x3 音效小帽 */',
      '  .bb-shell { padding: 6px 4px !important; }',
      '  .bb-stage { padding: 10px 8px !important; border-radius: 18px !important; }',
      '  .bb-pets { grid-template-columns: repeat(3, 1fr) !important; gap: 8px !important; margin-bottom: 10px !important; }',
      '  .bb-hats-grid { grid-template-columns: repeat(4, 1fr) !important; gap: 6px !important; margin-top: 6px !important; }',

      '  /* 4. 咕卡捏捏：咕卡盘等比适配手机屏宽，工具条单行横滑，捏捏乐紧凑 2 列 */',
      '  .gk-shell { padding: 4px 4px 24px !important; }',
      '  .gk-nav { padding: 10px 12px !important; border-radius: 18px !important; margin-bottom: 10px !important; gap: 8px !important; }',
      '  .gk-grid { display: flex !important; flex-direction: column !important; gap: 10px !important; }',
      '  .gk-stage { order: -1 !important; min-height: 360px !important; padding: 10px 8px 14px !important; border-radius: 20px !important; }',
      '  .gk-stage > .d-flex:first-child { flex-wrap: nowrap !important; overflow-x: auto !important; justify-content: flex-start !important; width: 100%; padding-bottom: 4px; scrollbar-width: none; }',
      '  .gk-stage > .d-flex:first-child::-webkit-scrollbar { display: none; }',
      '  .gk-stage > .d-flex:first-child > button { flex-shrink: 0 !important; font-size: 11.5px !important; padding: 4px 10px !important; }',
      '  .gk-disk { width: min(82vw, 290px) !important; height: min(82vw, 290px) !important; }',
      '  .sq-grid { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; gap: 10px !important; }',
      '  .sq-card { padding: 14px 8px !important; border-radius: 20px !important; }',
      '  .sq-pouch { width: 126px !important; height: 120px !important; }',
      '  .sq-toy { width: 96px !important; height: 92px !important; font-size: 50px !important; }',

      '  /* 5. 科学实验 / 3D 电子百拼 / 冰壶：分类与实验条单行横滑，画布自适应16:9，零遮挡 */',
      '  .sl-shell { padding: 4px 4px 24px !important; }',
      '  .sl-nav { padding: 10px 12px !important; border-radius: 18px !important; margin-bottom: 8px !important; }',
      '  .sl-cats, .sl-tabs { flex-wrap: nowrap !important; overflow-x: auto !important; scrollbar-width: none; padding-bottom: 4px !important; }',
      '  .sl-cats::-webkit-scrollbar, .sl-tabs::-webkit-scrollbar { display: none; }',
      '  .sl-cat-btn, .sl-tab { flex-shrink: 0 !important; font-size: 11.5px !important; padding: 5px 11px !important; }',
      '  .sl-main, .sc-grid, .sc-grid-wrap { display: flex !important; flex-direction: column !important; gap: 10px !important; }',
      '  #scBoardStage, .sl-stage { order: -1 !important; padding: 10px !important; border-radius: 20px !important; }',
      '  .sl-canvas { height: auto !important; aspect-ratio: 16 / 9 !important; }',
      '  #scPartsTray { max-height: 210px !important; }',

      '  /* 6. 梦想小镇：实景门头+托盘置顶，菜单3列紧凑，人民币找零按钮齐整不溢出 */',
      '  .dt-shell { padding: 4px 4px 24px !important; }',
      '  .dt-nav { padding: 10px 12px !important; border-radius: 18px !important; margin-bottom: 10px !important; }',
      '  .dt-shop { padding: 12px 10px !important; border-radius: 20px !important; }',
      '  .dt-grid { display: flex !important; flex-direction: column !important; gap: 10px !important; }',
      '  .dt-menu { grid-template-columns: repeat(3, minmax(0, 1fr)) !important; gap: 7px !important; }',
      '  .dt-item-btn { padding: 8px 4px !important; border-radius: 14px !important; }',
      '  .dt-rmb-bill { padding: 6px 10px !important; font-size: 12.5px !important; }',

      '  /* 7. 魔法绘本：精装动态插画置顶 + 大字正文 + 紧凑工具栏 */',
      '  .sb-shell { padding: 4px 4px 24px !important; }',
      '  .sb-nav { padding: 10px 12px !important; border-radius: 18px !important; margin-bottom: 10px !important; }',
      '  .sb-book-card { padding: 12px 10px !important; border-width: 4px !important; border-radius: 20px !important; }',
      '  .sb-illus-canvas { height: 200px !important; }',
      '  .sb-page-right { padding: 12px !important; }',

      '  /* 8. 3D 安静书：书架紧凑 2 列，打开后舞台置顶、贴纸区紧凑横向 */',
      '  .qb-hero { gap: 10px !important; margin-bottom: 12px !important; }',
      '  .qb-book-grid { grid-template-columns: repeat(2, minmax(0, 1fr)) !important; gap: 10px !important; }',
      '}'
    ].join('\n');
    (document.head || document.documentElement).appendChild(st);
  }

  function makeSegmentedTabs(container, items, insertBeforeEl) {
    if (!container || container.querySelector('.zx-ms-seg-bar') || items.length < 2) return;
    var bar = document.createElement('div');
    bar.className = 'zx-ms-seg-bar';
    items.forEach(function (it, idx) {
      var btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'zx-ms-seg-btn' + (idx === 0 ? ' active' : '');
      btn.textContent = it.label;
      btn.addEventListener('click', function () {
        bar.querySelectorAll('.zx-ms-seg-btn').forEach(function (b, bi) {
          b.classList.toggle('active', bi === idx);
        });
        items.forEach(function (x, xi) {
          if (x.el) x.el.classList.toggle('zx-ms-panel-hidden', xi !== idx);
        });
      });
      bar.appendChild(btn);
      if (it.el && idx !== 0) it.el.classList.add('zx-ms-panel-hidden');
    });
    if (insertBeforeEl && insertBeforeEl.parentNode === container) {
      container.insertBefore(bar, insertBeforeEl);
    } else {
      container.insertBefore(bar, container.firstChild);
    }
  }

  function hideDesktopOnlyButtons() {
    // 手机内嵌 App 模式下隐藏冗余的「返回门户 / 全屏沉浸」按钮（外层 App 已有原生返回与全屏）
    if (window.self === window.top && !/[?&]embed=(1|true)/i.test(location.search || '')) return;
    document.querySelectorAll('a,button').forEach(function (el) {
      var t = (el.textContent || '').trim();
      if (/^(←\s*门户|←\s*返回门户|全屏沉浸|退出全屏)$/.test(t)) {
        el.classList.add('zx-ms-hide-mobile');
      }
    });
  }

  function enhanceAppsForMobile() {
    if (!isMobile()) return;
    injectStudioCss();
    hideDesktopOnlyButtons();

    var path = location.pathname || '';

    // 1. 3D 立体拼豆：把左列(300模板)和右列(420色盘)做成棋盘下方的 2-Tab 分段切换！
    if (path.indexOf('/perler-beads') >= 0) {
      var pbGrid = document.querySelector('.pb-grid-layout');
      if (pbGrid && pbGrid.children.length >= 3) {
        var leftCol = pbGrid.children[0];
        var centerCol = pbGrid.children[1];
        var rightCol = pbGrid.children[2];
        centerCol.style.order = '-2';
        var tabWrap = document.createElement('div');
        tabWrap.style.order = '-1';
        pbGrid.insertBefore(tabWrap, pbGrid.firstChild);
        makeSegmentedTabs(tabWrap, [
          { label: '🎨 选色与工具', el: rightCol },
          { label: '📋 300 模板库', el: leftCol }
        ]);
      }
    }

    // 2. 梦想小镇：把「接单营业」和「装修与账本」做成顶部 2-Tab 分段切换！
    if (path.indexOf('/dream-town') >= 0) {
      var dtGrid = document.querySelector('.dt-grid');
      if (dtGrid && dtGrid.children.length >= 2) {
        makeSegmentedTabs(dtGrid, [
          { label: '🏪 接单营业', el: dtGrid.children[0] },
          { label: '✨ 装修与账本', el: dtGrid.children[1] }
        ], dtGrid.firstChild);
      }
    }

    // 3. 知序多邻国：手机端把「打卡日历/换装」「7大学段切换」「战绩排行」默认折叠到顶部 1 行紧凑工具条，
    //    避免挡住闯关地图与各导航 Tab 的实际内容！点击胶囊按需展开，切 Tab 自动收起并精准定位内容。
    if (path.indexOf('/duolingo') >= 0) {
      var dRight = document.querySelector('.duo-right');
      var dGrade = document.querySelector('.duo-grade-bar');
      var dLayout = document.querySelector('.duo-layout');
      if (dLayout && !document.getElementById('zxDuoMobileQuickStrip')) {
        if (dRight) dRight.classList.add('zx-ms-panel-hidden');
        if (dGrade) dGrade.classList.add('zx-ms-panel-hidden');

        var strip = document.createElement('div');
        strip.id = 'zxDuoMobileQuickStrip';

        var activeGradeBtn = document.querySelector('#duoGradeBar .duo-g-pill.active');
        var initGradeTxt = activeGradeBtn ? activeGradeBtn.textContent.trim().replace(/^🔒\s*/, '') : '当前年级';

        var btnDress = document.createElement('button');
        btnDress.type = 'button';
        btnDress.id = 'zxDuoMqDress';
        btnDress.className = 'zx-duo-mq-btn';
        btnDress.style.cssText = 'border-color:#d8b4fe;background:linear-gradient(135deg,#faf5ff,#f3e8ff);color:#6d28d9;padding:3px 10px 3px 5px';
        btnDress.innerHTML = '<span class="zx-duo-mini-ava" style="display:inline-flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:7px;overflow:hidden">💜</span><span>拽姐换装</span>';
        btnDress.onclick = function () {
          if (window.ZXDuoCast && ZXDuoCast.openDressUpModal) ZXDuoCast.openDressUpModal();
        };

        var btnAva = document.createElement('button');
        btnAva.type = 'button';
        btnAva.id = 'zxDuoMqVivid';
        btnAva.className = 'zx-duo-mq-btn';
        btnAva.style.cssText = 'border-color:#bbf7d0;background:#f0fdf4;color:#15803d';
        btnAva.innerHTML = '<span>🔥 打卡·任务 ▾</span>';

        var btnGrade = document.createElement('button');
        btnGrade.type = 'button';
        btnGrade.id = 'zxDuoMqGrade';
        btnGrade.className = 'zx-duo-mq-btn';
        btnGrade.style.cssText = 'border-color:#bae6fd;background:#f0f9ff;color:#0369a1';
        btnGrade.textContent = initGradeTxt + ' ▾';

        var btnRight = document.createElement('button');
        btnRight.type = 'button';
        btnRight.id = 'zxDuoMqRight';
        btnRight.className = 'zx-duo-mq-btn';
        btnRight.style.cssText = 'border-color:#dbeafe;background:#eff6ff;color:#2563eb';
        btnRight.textContent = '🏆 战绩 ▾';

        function syncOpenState() {
          var vBar = document.getElementById('zxDuoVividBar');
          btnAva.classList.toggle('open', !!(vBar && !vBar.classList.contains('zx-ms-panel-hidden')));
          btnGrade.classList.toggle('open', !!(dGrade && !dGrade.classList.contains('zx-ms-panel-hidden')));
          btnRight.classList.toggle('open', !!(dRight && !dRight.classList.contains('zx-ms-panel-hidden')));
        }

        function collapseAllDrawers(except) {
          var vBar = document.getElementById('zxDuoVividBar');
          if (vBar && except !== 'vivid') vBar.classList.add('zx-ms-panel-hidden');
          if (dGrade && except !== 'grade') dGrade.classList.add('zx-ms-panel-hidden');
          if (dRight && except !== 'right') dRight.classList.add('zx-ms-panel-hidden');
          syncOpenState();
        }

        btnAva.onclick = function () {
          var vBar = document.getElementById('zxDuoVividBar');
          if (!vBar) return;
          var willShow = vBar.classList.contains('zx-ms-panel-hidden');
          collapseAllDrawers(willShow ? 'vivid' : '');
          vBar.classList.toggle('zx-ms-panel-hidden', !willShow);
          syncOpenState();
          if (willShow) vBar.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        };

        btnGrade.onclick = function () {
          if (!dGrade) return;
          var willShow = dGrade.classList.contains('zx-ms-panel-hidden');
          collapseAllDrawers(willShow ? 'grade' : '');
          dGrade.classList.toggle('zx-ms-panel-hidden', !willShow);
          syncOpenState();
          if (willShow) dGrade.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        };

        btnRight.onclick = function () {
          if (!dRight) return;
          var willShow = dRight.classList.contains('zx-ms-panel-hidden');
          collapseAllDrawers(willShow ? 'right' : '');
          dRight.classList.toggle('zx-ms-panel-hidden', !willShow);
          syncOpenState();
          if (willShow) dRight.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        };

        strip.appendChild(btnDress);
        strip.appendChild(btnAva);
        strip.appendChild(btnGrade);
        strip.appendChild(btnRight);
        dLayout.insertBefore(strip, dLayout.firstChild);

        window.__zxDuoCollapseMobileDrawers = function () { collapseAllDrawers(''); };
        window.__zxDuoUpdateMobileGradePill = function (lbl) {
          if (lbl && btnGrade) btnGrade.textContent = String(lbl).replace(/^🔒\s*/, '') + ' ▾';
        };

        // 兜底等待异步挂载的 #zxDuoVividBar，并在手机端默认折叠
        var foldTries = 0;
        var foldTimer = setInterval(function () {
          foldTries++;
          var vBar = document.getElementById('zxDuoVividBar');
          if (vBar) {
            if (!vBar.dataset.zxMobInit) {
              vBar.dataset.zxMobInit = '1';
              vBar.classList.add('zx-ms-panel-hidden');
              syncOpenState();
              if (window.ZXDuoCast && window.ZXDuoCast.refreshTopAvatar) window.ZXDuoCast.refreshTopAvatar();
            }
            clearInterval(foldTimer);
          } else if (foldTries > 25) {
            clearInterval(foldTimer);
          }
        }, 120);
      }
    }
    // 4. 3D 安静书：手机端在工作台顶栏加入「✨ 机关互动」开关（默认收起悬浮机关，彻底释放贴纸画面）
    if (path.indexOf('/quiet-book') >= 0) {
      var qbBar = document.querySelector('.qb-studio-bar');
      if (qbBar && !document.getElementById('zxQbGadgetToggle')) {
        var gb = document.createElement('button');
        gb.type = 'button';
        gb.id = 'zxQbGadgetToggle';
        gb.className = 'qb-btn-soft';
        gb.textContent = '✨ 机关互动：收起';
        gb.onclick = function () {
          var pg = document.querySelector('.qb-page');
          if (!pg) return;
          var on = pg.classList.toggle('qb-show-gadgets');
          gb.textContent = on ? '✨ 机关互动：展开' : '✨ 机关互动：收起';
        };
        qbBar.appendChild(gb);
      }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', enhanceAppsForMobile);
  } else {
    enhanceAppsForMobile();
  }
})();
