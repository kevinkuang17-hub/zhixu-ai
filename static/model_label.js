/* 货物上的型号标签（装柜方案详情 / 自动算柜 / 手动布局 / 物料档案预览共用）
 *
 * 顶面 + 四个侧面都贴，只有底面不贴：俯视时看货顶，平视时看侧面，
 * 只贴顶面的话，一排货挡在前面就什么都认不出来了。
 * 为什么不截断型号：型号像 HPM3300-300-F-50 这种，截成「HPM3300-300-…」在现场就分不清
 * 同系列的两个规格了。所以宁可自动缩字号（竖长的面还会把字竖过来写），也不省略后半截。
 *
 * 显示的内容优先取「规格型号」——那才是现场对货的依据；没有型号才退回料号、再退回名称。
 */
window.cargoModelText = function (it) {
  if (!it) return '';
  return String((it.spec || '').trim() || (it.kstar_code || '').trim() || (it.name || '').trim());
};

window._cargoModelTexCache = window._cargoModelTexCache || {};

/* 按面的长宽比生成贴图。
   为什么要分长宽比：一张 2:1 的贴图糊到 972×2083 的竖长侧面上，字会被拉成面条。
   按 0.25 的粒度归档长宽比，既贴合又不会把缓存撑爆（整柜几十件也就几张图）。 */
window.cargoModelTexture = function (text, colorInt, aspect) {
  var t = String(text || '');
  var a = Math.max(0.2, Math.min(6, aspect || 2));
  a = Math.round(a * 4) / 4;
  var key = t + '|' + colorInt + '|' + a;
  if (window._cargoModelTexCache[key]) return window._cargoModelTexCache[key];

  var W = 512, H = Math.max(96, Math.min(1024, Math.round(512 / a)));
  var cv = document.createElement('canvas');
  cv.width = W; cv.height = H;
  var c = cv.getContext('2d');
  c.fillStyle = '#' + ('000000' + colorInt.toString(16)).slice(-6);
  c.fillRect(0, 0, W, H);

  // 竖长的面把字竖过来写，否则一行字横在细长面上只能缩到看不见
  var vertical = (a < 0.6);
  var boxW = vertical ? H : W, boxH = vertical ? W : H;

  c.save();
  c.translate(W / 2, H / 2);
  if (vertical) c.rotate(-Math.PI / 2);

  var fs = Math.min(boxH * 0.5, 88);
  function setFont() { c.font = 'bold ' + fs + 'px "Microsoft YaHei","PingFang SC",sans-serif'; }
  setFont();
  while (c.measureText(t).width > boxW * 0.9 && fs > 12) { fs -= 3; setFont(); }

  c.textAlign = 'center'; c.textBaseline = 'middle';
  c.lineWidth = Math.max(3, fs * 0.12);
  c.strokeStyle = 'rgba(0,0,0,0.55)';     // 描边：浅色货上白字才看得清
  c.strokeText(t, 0, 0);
  c.fillStyle = '#ffffff';
  c.fillText(t, 0, 0);
  c.restore();

  var tex = new THREE.CanvasTexture(cv);
  tex.anisotropy = 4;
  window._cargoModelTexCache[key] = tex;
  return tex;
};

/* BoxGeometry 的材质顺序是 +x,-x,+y,-y,+z,-z。
   顶面 + 四个侧面都贴型号，只有底面不贴（贴了也看不见）——
   现场不一定能俯视，侧面也得能认出型号。

   dims = {dx, dy, dz}（dx=长, dy=宽, dz=高，与 addBox/装柜3D 的坐标口径一致）。
   几何体是 BoxGeometry(dx, dz, dy)，所以：
     ±x 面 = dy × dz，±z 面 = dx × dz，顶面 = dx × dy。
   不传 dims 就按 2:1 处理（老调用方不会因此报错）。 */
window.cargoBoxMaterials = function (colorInt, text, opacity, dims) {
  var op = (opacity === undefined ? 1 : opacity);
  // 关键：opacity 满了就**不要**打 transparent 标记。
  // three.js 把带 transparent 的物体全部丢进透明队列，按物体中心到相机的距离
  // 从远到近排序后再画，而且默认仍然写深度。柜里几百个同尺寸箱子中心距离咬得很近，
  // 排序一旦不准，先画的近箱把后画的远箱深度挡掉 —— 那一片货就整体消失，
  // 转个角度排序翻过来，换另一边消失。这就是「转左边左边透明、转右边右边透明」。
  // 货本来就该是实心的；柜壳是半透明的，透过壳一样看得见里面。
  var isT = op < 1;
  var plain = new THREE.MeshLambertMaterial({
    color: colorInt, transparent: isT, opacity: op, depthWrite: true });
  if (!text) return plain;
  var d = dims || {};
  var topOp = Math.min(op + 0.1, 1);
  function face(aspect) {
    return new THREE.MeshLambertMaterial({
      map: window.cargoModelTexture(text, colorInt, aspect),
      transparent: topOp < 1, opacity: topOp, depthWrite: true
    });
  }
  var sideX = face(d.dy && d.dz ? d.dy / d.dz : 2);
  var sideZ = face(d.dx && d.dz ? d.dx / d.dz : 2);
  var top   = face(d.dx && d.dy ? d.dx / d.dy : 2);
  return [sideX, sideX, top, plain, sideZ, sideZ];
};

/* 选中/取消选中时给网格上色。材质可能是数组（顶面贴了型号），
   只认单个材质的写法在这里会静默失效 —— 点了没反应，最难查。 */
window.paintCargoMesh = function (mesh, on, highlight) {
  if (!mesh || !mesh.material) return;
  var mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  mats.forEach(function (m, i) {
    if (!m.color) return;
    if (on) {
      if (m.userData._origColor === undefined) m.userData._origColor = m.color.getHex();
      m.color.setHex(highlight === undefined ? 0xffffff : highlight);
    } else if (m.userData._origColor !== undefined) {
      m.color.setHex(m.userData._origColor);
      m.userData._origColor = undefined;
    }
  });
};

/* 「按型号高亮」时把其余货物变成半透明的幽灵。
   只染色不透明是不够的：找一件货最常见的情形恰恰是它被前面几垛整整挡住 ——
   染成暗灰的挡板和染成金色的目标，从外面看还是只看得到挡板。
   透明化必须配 depthWrite:false：带 transparent 又写深度的话，
   three.js 按物体中心排序画透明队列，柜里几百个同尺寸箱子中心咬得很近，
   排序一翻，先画的近箱就把后画的远箱整片抹掉（"转左边左边消失"那个老毛病）。
   目标货保持不透明，仍走实体队列，永远画得出来。
   原始 transparent/opacity/depthWrite 一并记下，取消高亮时逐项还原 ——
   只还原 opacity 会留下一堆 transparent 材质，老毛病就又回来了。 */
window.ghostCargoMesh = function (mesh, on, opacity) {
  if (!mesh || !mesh.material) return;
  var mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
  mats.forEach(function (m) {
    if (on) {
      if (m.userData._origOpacity === undefined) {
        m.userData._origOpacity = m.opacity;
        m.userData._origTransparent = m.transparent;
        m.userData._origDepthWrite = m.depthWrite;
      }
      m.transparent = true;
      m.opacity = (opacity === undefined ? 0.14 : opacity);
      m.depthWrite = false;
      m.needsUpdate = true;
    } else if (m.userData._origOpacity !== undefined) {
      m.opacity = m.userData._origOpacity;
      m.transparent = m.userData._origTransparent;
      m.depthWrite = m.userData._origDepthWrite;
      m.userData._origOpacity = undefined;
      m.userData._origTransparent = undefined;
      m.userData._origDepthWrite = undefined;
      m.needsUpdate = true;
    }
  });
};
