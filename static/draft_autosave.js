/* 表单草稿自动保存 —— 新建订单 / 新建客户 / 新建询盘 三个页面共用。
 *
 * 这个函数**以前根本不存在**：三个模板里都写着 setupDraftAutosave(...)，
 * 但全项目没有任何一处定义它。后果不只是"草稿功能没有"，还连累了别的：
 * order_form.html 里那句调用是整个 <script> 块的第一行，一抛 ReferenceError，
 * 后面的顶层代码全部不执行 —— 新建订单页的
 *   · 选币种自动带汇率(loadCurrencyRate)
 *   · 选客户自动带客户信息与收款规则(loadPartnerInfo)
 *   · 改金额刷新收款规则预览
 * 三条联动一起哑掉。而且只在「新建」坏、「编辑」是好的（模板用 {% if not order %} 包着），
 * 所以很容易被当成偶发问题。
 *
 * 行为约定（几条是刻意这么定的）：
 *
 * ① 不静默回填。
 *    页面一打开就把上次的内容塞回去，会让人搞不清"这些字是我刚填的还是系统塞的"，
 *    尤其是接着又改了几个字段、最后提交的东西自己都没数。
 *    所以只在表单顶上摆一条提示：「发现未提交的草稿（X 之前）[恢复] [丢弃]」，
 *    点了才回填。
 *
 * ② 回填后要派发 input + change（bubbles）。
 *    这几个页面的联动都挂在这两个事件上（选客户带出收款规则、改金额刷新预览、
 *    还有全站可搜索下拉 static/search_select.js 的显示文字）。
 *    只写 value 不派发事件，回填完界面是"值对了但联动没跑"，比不回填还糟。
 *
 * ③ 只存看得见的输入。
 *    hidden 不存 —— 那里面多半是 id、token、由 JS 计算出来的值，
 *    隔一天再塞回去，指向的东西可能早变了。
 *    password / file 不存（存不了也不该存）。
 *    单个字段不想被存：加 data-nodraft。
 *
 * ④ 提交成功就清掉，7 天前的草稿自动作废。
 *    留着过期草稿只会让人误恢复一份早就不适用的内容。
 *
 * ⑤ localStorage 可能用不了（隐私模式/被策略禁掉），全程 try/catch，
 *    存不了就当没有这个功能，绝不能因此把页面其它 JS 带崩 —— 这正是原来那个坑。
 */
(function (global) {
  'use strict';

  var PREFIX = 'crm_draft:';
  var MAX_AGE_MS = 7 * 24 * 3600 * 1000;   // 7 天前的草稿不再提示恢复
  var DEBOUNCE_MS = 600;

  function lsGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function lsSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* 满了/禁用了：静默放弃 */ } }
  function lsDel(k) { try { localStorage.removeItem(k); } catch (e) { /* 同上 */ } }

  /** 这个控件要不要存 */
  function savable(el) {
    if (!el.name || el.disabled) return false;
    if (el.hasAttribute('data-nodraft')) return false;
    var t = (el.type || '').toLowerCase();
    if (t === 'hidden' || t === 'password' || t === 'file' ||
        t === 'submit' || t === 'button' || t === 'reset') return false;
    return true;
  }

  function collect(form) {
    var data = {};
    Array.prototype.forEach.call(form.elements, function (el) {
      if (!savable(el)) return;
      var t = (el.type || '').toLowerCase();
      if (t === 'checkbox') {
        // 同名多个 checkbox（多选）要存成数组，否则恢复时只剩最后一个
        if (form.querySelectorAll('[name="' + CSS.escape(el.name) + '"]').length > 1) {
          (data[el.name] = data[el.name] || []);
          if (el.checked) data[el.name].push(el.value);
        } else {
          data[el.name] = !!el.checked;
        }
      } else if (t === 'radio') {
        if (el.checked) data[el.name] = el.value;
      } else {
        data[el.name] = el.value;
      }
    });
    return data;
  }

  function isEmpty(data) {
    return !Object.keys(data).some(function (k) {
      var v = data[k];
      if (Array.isArray(v)) return v.length > 0;
      if (typeof v === 'boolean') return v;
      return String(v == null ? '' : v).trim() !== '';
    });
  }

  function fire(el) {
    // 联动全挂在这两个事件上；不派发就是"值回来了但界面没反应"
    el.dispatchEvent(new Event('input', { bubbles: true }));
    el.dispatchEvent(new Event('change', { bubbles: true }));
  }

  function apply(form, data) {
    Array.prototype.forEach.call(form.elements, function (el) {
      if (!savable(el) || !(el.name in data)) return;
      var t = (el.type || '').toLowerCase();
      var v = data[el.name];
      if (t === 'checkbox') {
        el.checked = Array.isArray(v) ? v.indexOf(el.value) !== -1 : !!v;
      } else if (t === 'radio') {
        if (el.value !== v) return;
        el.checked = true;
      } else {
        // select 的选项可能是后填的（还没填上时先跳过，别把 value 写成空）
        if (el.tagName === 'SELECT' && v !== '' &&
            !Array.prototype.some.call(el.options, function (o) { return o.value === v; })) return;
        el.value = v;
      }
      fire(el);
    });
  }

  function ago(ts) {
    var m = Math.floor((Date.now() - ts) / 60000);
    if (m < 1) return '刚刚';
    if (m < 60) return m + ' 分钟前';
    var h = Math.floor(m / 60);
    if (h < 24) return h + ' 小时前';
    return Math.floor(h / 24) + ' 天前';
  }

  function banner(form, saved, key, onGone) {
    var bar = document.createElement('div');
    bar.className = 'alert alert-warning py-2 px-3 d-flex align-items-center gap-2 flex-wrap draft-restore-bar';
    bar.innerHTML = '<i class="bi bi-clock-history"></i>' +
      '<span class="small">发现一份没提交的草稿（' + ago(saved.ts) + '保存）</span>';
    var yes = document.createElement('button');
    yes.type = 'button';                       // 不写 type 的话默认是 submit，点一下整张表单就提交了
    yes.className = 'btn btn-sm btn-warning ms-auto';
    yes.textContent = '恢复内容';
    var no = document.createElement('button');
    no.type = 'button';
    no.className = 'btn btn-sm btn-outline-secondary';
    no.textContent = '丢弃';
    bar.appendChild(yes); bar.appendChild(no);
    form.insertBefore(bar, form.firstChild);
    yes.addEventListener('click', function () {
      apply(form, saved.data);
      bar.remove();
      onGone();
    });
    no.addEventListener('click', function () {
      lsDel(key);
      bar.remove();
      onGone();
    });
  }

  /**
   * @param {HTMLFormElement} form 要保存的表单（传 null 会安静地什么都不做）
   * @param {string} name 草稿名，同一个表单固定用一个，如 'draft_order_new'
   */
  function setupDraftAutosave(form, name) {
    if (!form || !form.elements || !name) return;
    var key = PREFIX + name;

    // ---- 先看有没有旧草稿 ----
    var raw = lsGet(key);
    if (raw) {
      var saved = null;
      try { saved = JSON.parse(raw); } catch (e) { saved = null; }
      if (!saved || !saved.data || !saved.ts || (Date.now() - saved.ts) > MAX_AGE_MS) {
        lsDel(key);
      } else if (!isEmpty(saved.data)) {
        banner(form, saved, key, function () { /* 提示条收掉之后照常继续存 */ });
      } else {
        lsDel(key);
      }
    }

    // ---- 之后边填边存 ----
    var timer = null;
    function save() {
      var data = collect(form);
      if (isEmpty(data)) { lsDel(key); return; }   // 清空了就别留一份空草稿来烦人
      lsSet(key, JSON.stringify({ ts: Date.now(), data: data }));
    }
    function schedule() {
      clearTimeout(timer);
      timer = setTimeout(save, DEBOUNCE_MS);
    }
    form.addEventListener('input', schedule);
    form.addEventListener('change', schedule);

    // 提交了就不再是草稿。用 submit 事件而不是等跳转 ——
    // 服务端校验没过退回来时用户还能接着填，那时表单里本来就是他填的内容。
    form.addEventListener('submit', function () {
      clearTimeout(timer);
      lsDel(key);
    });
  }

  global.setupDraftAutosave = setupDraftAutosave;
})(window);
