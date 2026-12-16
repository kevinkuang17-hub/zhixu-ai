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
      '  /* 通用紧凑大厂风格：隐藏桌面冗余返回门户/全屏按钮与超长副标题 */',
      '  .zx-ms-hide-mobile { display: none !important; }',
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

      '  /* 1. 知序多邻国：左侧导航转为顶部单行横向胶囊条，闯关主区置顶，右侧战绩折叠到按钮 */',
      '  .duo-layout { display: flex !important; flex-direction: column !important; gap: 8px !important; }',
      '  .duo-left {',
      '    order: 0 !important; padding: 8px !important; border-radius: 16px !important;',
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

      '  /* 4. 咕卡捏捏：画布第一屏置顶，配色与贴纸横向紧凑排布 */',
      '  .gk-shell { padding: 6px 4px !important; }',
      '  .gk-grid { display: flex !important; flex-direction: column !important; gap: 10px !important; }',
      '  .gk-stage { order: -1 !important; padding: 10px !important; }',

      '  /* 5. 科学实验 / 3D 电子百拼 / 冰壶：实验台/电路板第一屏置顶，零件盒紧凑可滑 */',
      '  .sl-shell { padding: 6px 4px !important; }',
      '  .sl-main, .sc-grid { display: flex !important; flex-direction: column !important; gap: 10px !important; }',
      '  #scBoardStage, .sl-stage { order: -1 !important; }',
      '  #scPartsTray { max-height: 210px !important; }',

      '  /* 6. 梦想小镇：接单台 + 3x2 菜单一屏搞定，装修账本切 Tab 查看 */',
      '  .dt-shell { padding: 6px 4px !important; }',
      '  .dt-grid { display: flex !important; flex-direction: column !important; gap: 10px !important; }',
      '  .dt-menu { grid-template-columns: repeat(3, 1fr) !important; gap: 8px !important; }',

      '  /* 7. 魔法绘本：故事画面与语音控制第一屏直达 */',
      '  .sb-shell { padding: 6px 4px !important; }',

      '  /* 8. 3D 安静书：书架紧凑 2 列，打开后舞台置顶、贴纸区紧凑横向 */',
      '  .qb-hero { gap: 10px !important; margin-bottom: 12px !important; }',
      '  .qb-book-grid { grid-template-columns: repeat(2, 1fr) !important; gap: 10px !important; }',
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

    // 3. 知序多邻国：把右侧战绩栏默认折叠，顶部给一个「🏆 战绩/排行」切换按钮，不拉长主闯关页！
    if (path.indexOf('/duolingo') >= 0) {
      var dRight = document.querySelector('.duo-right');
      var dLayout = document.querySelector('.duo-layout');
      if (dRight && dLayout && !document.getElementById('zxDuoToggleRight')) {
        dRight.classList.add('zx-ms-panel-hidden');
        var bar = document.createElement('div');
        bar.id = 'zxDuoToggleRight';
        bar.style.cssText = 'display:flex;justify-content:flex-end;margin:-2px 0 4px';
        bar.innerHTML = '<button type="button" style="border:1px solid #dbeafe;background:#eff6ff;color:#2563eb;border-radius:999px;padding:4px 12px;font-size:12px;font-weight:800;cursor:pointer">🏆 展开我的战绩与排行</button>';
        bar.firstChild.onclick = function () {
          var hidden = dRight.classList.toggle('zx-ms-panel-hidden');
          this.textContent = hidden ? '🏆 展开我的战绩与排行' : '收起战绩与排行';
        };
        dLayout.insertBefore(bar, dLayout.firstChild);
      }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', enhanceAppsForMobile);
  } else {
    enhanceAppsForMobile();
  }
})();
