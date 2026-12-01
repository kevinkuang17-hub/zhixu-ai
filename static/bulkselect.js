/* 表格全选 + 序号 —— 三个资产页面共用（第113次）。
   写成公共脚本而不是各页复制一份：三份代码迟早改歪两份，
   而"全选"这种东西最怕的就是各页行为不一致。 */
(function () {
  window.initBulkTable = function (opts) {
    var table = document.getElementById(opts.table);
    if (!table) return;
    var head = table.querySelector('thead tr');
    var rows = table.querySelectorAll('tbody tr');
    if (!head) return;

    // ① 表头插「全选」和「#」两列
    var thAll = document.createElement('th');
    thAll.style.width = '34px';
    thAll.innerHTML = '<input type="checkbox" class="form-check-input" id="' +
                      opts.table + '_all" title="全选/全不选">';
    var thNo = document.createElement('th');
    thNo.style.width = '46px';
    thNo.className = 'text-end';
    thNo.textContent = '#';
    head.insertBefore(thNo, head.firstChild);
    head.insertBefore(thAll, head.firstChild);

    // ② 每行插复选框和序号。跳过展开明细行和"暂无数据"那一行 ——
    //    给它们编号只会让序号跳着走。
    var n = 0;
    rows.forEach(function (tr) {
      if (tr.classList.contains(opts.detailClass || '__none__')) {
        var td0 = tr.querySelector('td[colspan]');
        if (td0) td0.colSpan = (parseInt(td0.colSpan, 10) || 1) + 2;
        return;
      }
      var only = tr.querySelector('td[colspan]');
      if (only && rows.length && !tr.dataset.id) {
        only.colSpan = (parseInt(only.colSpan, 10) || 1) + 2;
        return;
      }
      n += 1;
      var tdC = document.createElement('td');
      tdC.innerHTML = '<input type="checkbox" class="form-check-input ' +
                      opts.table + '_row" value="' + (tr.dataset.id || '') + '">';
      var tdN = document.createElement('td');
      tdN.className = 'text-end small text-secondary';
      tdN.textContent = n;
      tr.insertBefore(tdN, tr.firstChild);
      tr.insertBefore(tdC, tr.firstChild);
    });

    // ③ 全选联动 + 计数
    var all = document.getElementById(opts.table + '_all');
    var boxes = function () {
      return table.querySelectorAll('.' + opts.table + '_row');
    };
    function refresh() {
      var list = boxes(), c = 0;
      list.forEach(function (b) { if (b.checked) c += 1; });
      var lbl = document.getElementById(opts.table + '_count');
      if (lbl) lbl.textContent = c ? ('已选 ' + c + ' 条') : '';
      var btn = document.getElementById(opts.table + '_del');
      if (btn) btn.disabled = !c;
      if (all) {
        all.checked = c > 0 && c === list.length;
        // 部分选中时显示半选状态 —— 否则勾了三条里的两条，
        // 表头框还是空的，看着像什么都没选
        all.indeterminate = c > 0 && c < list.length;
      }
    }
    if (all) {
      all.addEventListener('change', function () {
        boxes().forEach(function (b) { b.checked = all.checked; });
        refresh();
      });
    }
    table.addEventListener('change', function (e) {
      if (e.target.classList.contains(opts.table + '_row')) refresh();
    });

    // ④ 提交时把选中的 id 塞进表单
    var form = document.getElementById(opts.table + '_form');
    if (form) {
      form.addEventListener('submit', function (e) {
        form.querySelectorAll('input[name="ids"]').forEach(function (x) { x.remove(); });
        var picked = [];
        boxes().forEach(function (b) { if (b.checked) picked.push(b.value); });
        if (!picked.length) { e.preventDefault(); return; }
        if (!confirm('确认删除选中的 ' + picked.length + ' 条记录？')) {
          e.preventDefault();
          return;
        }
        picked.forEach(function (v) {
          var i = document.createElement('input');
          i.type = 'hidden'; i.name = 'ids'; i.value = v;
          form.appendChild(i);
        });
      });
    }
    refresh();
  };
})();
