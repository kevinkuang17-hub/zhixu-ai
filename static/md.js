/* 轻量 Markdown 渲染器（全站共用）
 *
 * 支持：标题 # ~ ####、表格（含对齐）、有序/无序列表、引用 >、分隔线、
 *       加粗 **x**、行内代码 `x`、链接 [文字](地址)。
 *
 * 安全做法：**先把整段文本做 HTML 转义，再套格式**。
 * 这样模型产出里哪怕带了 <script>，到这一步也已经变成实体字符，不可能被执行。
 * 顺序反过来（先套格式再转义）就会把自己生成的标签也转义掉，或者留下 XSS 口子。
 *
 * 历史坑：这个函数原来只写在 ai_assistant.html 里，但 ai_quote / ai_selection /
 * ai_product_qa 三个页面也在调它 —— 那三页实际上会抛 ReferenceError、结果区一片空白。
 * 提到公共文件后，全站一份实现，不会再出现这种"调了个不存在的函数"。
 */
(function (global) {
  'use strict';

  function esc(t) {
    var d = document.createElement('div');
    d.textContent = (t == null ? '' : String(t));
    return d.innerHTML;
  }

  function inline(t) {
    return t
      .replace(/\*\*([^*]+)\*\*/g, '<b>$1</b>')
      .replace(/`([^`]+)`/g, '<code class="md-code">$1</code>')
      // 图片：![说明](地址)。必须排在链接规则**前面** —— 两者只差一个前导 !，
      // 反过来的话 ![x](y) 会先被链接规则吃掉，只剩一个字面的 ! 加一个链接。
      // 地址只放行站内相对路径(/开头)和 http(s)：站内截图走 /static/...，
      // 而 javascript: data: 这类伪协议一律不认 —— 手册正文是能被管理员编辑的，
      // 放开伪协议等于给了一个存储型 XSS 的口子。
      .replace(/!\[([^\]]*)\]\((\/[^)\s]+|https?:\/\/[^)\s]+)\)/g,
               '<img src="$2" alt="$1" class="md-img" loading="lazy">')
      // 链接：只放行 http/https，避免 javascript: 之类的伪协议
      .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g,
               '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  }

  function isSep(l) {
    return /^\s*\|?[\s:\-|]+\|[\s:\-|]*$/.test(l) && l.indexOf('-') >= 0;
  }

  function cells(l) {
    var t = l.trim().replace(/^\|/, '').replace(/\|$/, '');
    return t.split('|').map(function (x) { return x.trim(); });
  }

  function mdToHtml(raw) {
    var lines = esc(raw).split('\n');
    var out = [], i = 0;

    while (i < lines.length) {
      var line = lines[i];
      var s = line.trim();

      // —— 表格：当前行含 | 且下一行是分隔行 ——
      if (line.indexOf('|') >= 0 && i + 1 < lines.length && isSep(lines[i + 1])) {
        var head = cells(line);
        var align = cells(lines[i + 1]).map(function (a) {
          if (/^:.*:$/.test(a)) return 'center';
          if (/:$/.test(a)) return 'right';
          return 'left';
        });
        i += 2;
        var body = [];
        while (i < lines.length && lines[i].indexOf('|') >= 0 && lines[i].trim()) {
          if (!isSep(lines[i])) body.push(cells(lines[i]));
          i++;
        }
        out.push(
          '<div class="md-table-wrap' + (head.length <= 3 ? ' md-narrow' : '') +
          '"><table class="md-table"><thead><tr>' +
          head.map(function (c, k) {
            return '<th style="text-align:' + (align[k] || 'left') + '">' + inline(c) + '</th>';
          }).join('') +
          '</tr></thead><tbody>' +
          body.map(function (r) {
            return '<tr>' + r.map(function (c, k) {
              return '<td style="text-align:' + (align[k] || 'left') + '">' + inline(c) + '</td>';
            }).join('') + '</tr>';
          }).join('') +
          '</tbody></table></div>');
        continue;
      }

      // —— 标题 ——
      var h = /^(#{1,4})\s+(.*)$/.exec(s);
      if (h) {
        var lv = h[1].length;
        out.push('<div class="md-h md-h' + lv + '">' + inline(h[2]) + '</div>');
        i++;
        continue;
      }

      // —— 分隔线 ——
      if (/^(-{3,}|\*{3,}|_{3,})$/.test(s)) {
        out.push('<hr class="md-hr">');
        i++;
        continue;
      }

      // —— 引用 ——
      if (/^&gt;\s?/.test(s)) {
        out.push('<div class="md-quote">' + inline(s.replace(/^&gt;\s?/, '')) + '</div>');
        i++;
        continue;
      }

      // —— 列表（连续行合并成一个 ul/ol）——
      if (/^([-*•]\s+|\d{1,2}[.)]\s+)/.test(s)) {
        var ordered = /^\d/.test(s);
        var items = [];
        while (i < lines.length) {
          var t = lines[i].trim();
          if (!/^([-*•]\s+|\d{1,2}[.)]\s+)/.test(t)) break;
          // 类型切换（无序 → 有序，或反过来）要另起一个列表，
          // 否则「- 建议…」后面紧跟「1. 第一步」会被吞进同一个 ul，编号全丢
          if (/^\d/.test(t) !== ordered) break;
          items.push('<li>' + inline(t.replace(/^([-*•]\s+|\d{1,2}[.)]\s+)/, '')) + '</li>');
          i++;
        }
        out.push('<' + (ordered ? 'ol' : 'ul') + ' class="md-list">' + items.join('') +
                 '</' + (ordered ? 'ol' : 'ul') + '>');
        continue;
      }

      out.push('<div>' + (inline(line) || '&nbsp;') + '</div>');
      i++;
    }
    return out.join('');
  }

  global.mdToHtml = mdToHtml;
  global.mdEscape = esc;

  // 页面上任何 [data-md] 元素，加载完自动把里面的 Markdown 原文渲染成 HTML。
  // 这样服务端渲染的内容（比如数字员工的执行产出）不用每个页面写一遍 JS。
  function renderAll(root) {
    var nodes = (root || document).querySelectorAll('[data-md]:not([data-md-done])');
    Array.prototype.forEach.call(nodes, function (el) {
      el.innerHTML = mdToHtml(el.textContent);
      el.setAttribute('data-md-done', '1');
    });
  }
  global.mdRenderAll = renderAll;

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { renderAll(); });
  } else {
    renderAll();
  }
})(window);
