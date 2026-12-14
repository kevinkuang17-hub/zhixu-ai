// 1. 全功能触屏软键盘（支持：拼音中文 + 英语大小写 + 数字与符号，自动跟随任意输入框）
(function initVkb(){
  let vkbMode = 'py'; // 'py' | 'en' | 'num'
  let vkbShift = false;
  let pyBuf = '';
  let lastTarget = null;
  document.addEventListener('focusin', (e) => {
    const t = e.target;
    if (t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA') && !t.readOnly && !t.disabled) {
      lastTarget = t;
    }
  }, true);

  const PY_DICT = {
    a:'阿啊爱安按暗', ai:'爱矮艾哀挨', an:'安按暗岸案', ang:'昂', ao:'奥傲凹熬',
    ba:'爸八把吧巴拔霸', bai:'白百摆败拜', ban:'班半办板搬版', bang:'帮棒榜绑傍', bao:'宝包报保抱饱暴',
    bei:'北被备背倍杯贝', ben:'本奔笨苯', beng:'蹦崩', bi:'比笔必闭毕鼻碧壁', bian:'边变便编遍辩',
    biao:'表标飙', bie:'别憋', bin:'宾滨斌彬', bing:'冰兵病并饼柄', bo:'波博伯播脖薄', bu:'不步部布补捕',
    ca:'擦', cai:'才采彩菜财猜', can:'参餐残灿', cang:'藏仓苍', cao:'草操曹', ce:'测册策侧', ceng:'曾层',
    cha:'查茶差插察', chai:'拆柴', chan:'产蝉搀', chang:'长常场唱厂昌畅', chao:'超朝吵炒潮', che:'车彻撤',
    chen:'陈晨沉尘称辰', cheng:'成城程承称诚乘橙', chi:'吃池迟持尺齿赤', chong:'冲虫重充宠', chou:'抽愁丑臭',
    chu:'出初除处楚触厨', chuan:'穿传船川串', chuang:'窗床创闯', chui:'吹垂锤', chun:'春纯唇', ci:'次词此瓷刺慈',
    cong:'从聪葱', cu:'粗促醋', cuan:'窜', cui:'翠脆催', cun:'村存寸', cuo:'错措搓',
    da:'大打达答搭', dai:'带代袋待戴呆', dan:'但单蛋淡担丹弹', dang:'当党挡荡', dao:'到道导倒岛刀稻',
    de:'的得德', deng:'等灯登邓', di:'地第低底弟帝敌递', dian:'点电店典垫碘', diao:'掉钓雕调', die:'跌叠蝶爹',
    ding:'定顶丁订钉鼎', diu:'丢', dong:'东动懂冬洞董懂', dou:'都斗豆抖兜', du:'读度独都毒肚堵杜',
    duan:'段短断端', dui:'对队堆兑', dun:'顿盾蹲吨', duo:'多朵躲夺',
    e:'鹅饿额恶俄', en:'恩嗯', er:'二儿耳而尔',
    fa:'发法罚乏', fan:'反饭翻范凡繁烦', fang:'方放房防访仿芳', fei:'飞非费肥废菲', fen:'分份粉奋芬纷',
    feng:'风丰封峰凤锋蜂', fo:'佛', fou:'否', fu:'父复福服夫富付副负符',
    ga:'嘎', gai:'改该盖概钙', gan:'干感敢赶甘肝杆', gang:'刚钢港纲岗', gao:'高告搞稿糕膏',
    ge:'个各哥歌格割隔鸽', gei:'给', gen:'跟根', geng:'更耕耿', gong:'工公功共供宫弓红',
    gou:'够狗构购沟勾', gu:'古故固顾骨鼓谷姑孤', gua:'瓜挂刮寡', guai:'怪乖拐', guan:'关管观官馆冠惯',
    guang:'光广逛', gui:'贵归规鬼桂轨龟', gun:'滚棍', guo:'国过果锅郭裹',
    ha:'哈', hai:'海还孩害亥', han:'汉寒含汗喊韩涵', hang:'行航杭', hao:'好号浩豪毫昊皓',
    he:'和河合何喝核荷贺赫', hei:'黑嘿', hen:'很狠恨痕', heng:'横恒衡', hong:'红宏洪鸿虹轰',
    hou:'后候厚猴喉', hu:'湖护虎胡户互呼乎', hua:'花化画话华划滑', huai:'坏怀淮', huan:'欢换环还缓幻',
    huang:'黄皇荒慌晃', hui:'回会绘辉惠汇灰慧毁', hun:'混魂婚昏', huo:'火活或货获伙豁',
    ji:'几机记级计及极集际己季吉技鸡基激积', jia:'家加假架价甲佳嘉佳', jian:'见间件建简坚检剪剑健尖',
    jiang:'将讲江奖降姜蒋', jiao:'教叫交角脚较觉焦娇骄', jie:'接节解结界姐借街杰洁', jin:'进今金近紧尽斤锦津',
    jing:'经精京景静敬境镜竞晶', jiong:'炯', jiu:'就九久救旧究酒舅', ju:'句举局具距剧居聚菊橘',
    juan:'卷捐圈', jue:'觉决绝掘爵', jun:'军均君俊峻',
    ka:'卡咖咔', kai:'开凯慨楷', kan:'看刊砍堪勘', kang:'康抗扛慷', kao:'考靠烤', ke:'可课科克客刻颗棵渴',
    ken:'肯垦恳', keng:'坑', kong:'空控孔恐', kou:'口扣叩', ku:'苦库哭酷裤', kua:'夸跨垮', kuai:'快块筷会',
    kuan:'宽款', kuang:'况矿框狂旷', kui:'亏愧葵', kun:'困昆坤', kuo:'扩阔括',
    la:'拉啦辣蜡落', lai:'来赖莱', lan:'蓝兰篮懒览栏拦', lang:'浪朗狼廊', lao:'老劳牢捞姥',
    le:'了乐勒', lei:'类累雷泪蕾垒', leng:'冷愣', li:'里力理立离利历丽李礼例励粒璃', lian:'连练联脸莲恋链',
    liang:'两亮量良凉粮梁', liao:'了料聊疗辽', lie:'列烈裂猎', lin:'林临邻琳霖淋', ling:'领令灵零铃凌玲龄',
    liu:'六流留刘柳溜', long:'龙隆笼拢', lou:'楼漏露', lu:'路录陆露鲁卢鹿炉', lv:'绿律旅铝驴履',
    luan:'乱卵', lue:'略掠', lun:'论轮伦', luo:'落罗洛螺逻',
    ma:'妈马吗码骂玛', mai:'买卖麦迈埋脉', man:'满慢漫曼蛮', mang:'忙盲芒茫', mao:'猫毛帽茂冒贸矛',
    me:'么', mei:'没美每梅妹眉煤枚', men:'们门闷', meng:'梦萌蒙猛盟孟', mi:'米密秘迷蜜觅谜',
    mian:'面免棉眠绵勉', miao:'秒妙苗描庙', mie:'灭蔑', min:'民敏敏悯', ming:'明名命鸣铭茗',
    mo:'模磨末莫默墨膜魔', mou:'某谋', mu:'木目母牧幕慕穆',
    na:'那拿哪纳钠', nai:'奶耐奈乃', nan:'南难男楠', nang:'囊', nao:'脑闹恼挠', ne:'呢', nei:'内',
    nen:'嫩', neng:'能', ni:'你泥拟逆妮尼', nian:'年念粘碾', niang:'娘酿', niao:'鸟尿', nie:'捏聂',
    nin:'您', ning:'宁凝柠', niu:'牛扭纽', nong:'农浓弄', nu:'努怒奴', nv:'女', nuan:'暖', nue:'虐', nuo:'诺挪',
    o:'哦', ou:'欧偶鸥',
    pa:'怕爬帕趴', pai:'拍排派牌', pan:'盘判盼攀潘', pang:'旁胖庞', pao:'跑炮泡抛袍', pei:'配培陪佩赔',
    pen:'盆喷', peng:'朋碰彭棚捧', pi:'皮批匹疲啤脾', pian:'片篇偏骗便', piao:'票飘漂瓢', pie:'撇',
    pin:'品拼贫频聘', ping:'平评屏瓶苹坪', po:'破坡迫泼颇', pou:'剖', pu:'普铺扑朴葡谱',
    qi:'起其期七气奇齐器企启旗棋琪琦', qia:'恰卡', qian:'前千钱浅签铅潜谦迁', qiang:'强墙抢枪腔',
    qiao:'桥巧敲悄乔翘', qie:'切且茄窃', qin:'亲勤琴芹侵秦', qing:'请青清轻情晴庆倾', qiong:'穷琼',
    qiu:'求球秋丘', qu:'去区取趣曲驱渠', quan:'全权泉劝圈拳', que:'确缺却雀', qun:'群裙',
    ran:'然燃染', rang:'让壤嚷', rao:'绕扰饶', re:'热惹', ren:'人认任忍仁韧', reng:'仍扔', ri:'日',
    rong:'容荣融溶绒蓉', rou:'肉柔揉', ru:'如入乳儒汝', ruan:'软阮', rui:'瑞锐蕊', run:'润闰', ruo:'若弱',
    sa:'撒洒萨', sai:'赛塞腮', san:'三散伞', sang:'桑嗓', sao:'扫嫂骚', se:'色涩瑟', sen:'森',
    sha:'沙杀纱傻厦', shai:'晒筛', shan:'山善闪衫扇删陕', shang:'上商伤尚赏晌', shao:'少烧绍稍哨勺',
    she:'设社射舍蛇舌涉', shei:'谁', shen:'身深神什申伸审慎沈', sheng:'生声升胜省圣盛剩',
    shi:'是时十事市实使世师始识石式试视室示诗食史适', shou:'手受收首守售瘦兽',
    shu:'书数树属术述熟舒暑鼠叔蔬', shua:'刷耍', shuai:'帅摔甩', shuan:'栓', shuang:'双爽霜',
    shui:'水谁睡税', shun:'顺瞬', shuo:'说硕烁', si:'四思司死丝私似斯寺', song:'送松宋诵耸',
    sou:'搜艘', su:'素速苏诉塑宿肃', suan:'算酸蒜', sui:'岁随碎虽穗遂', sun:'孙损笋', suo:'所缩锁索',
    ta:'他她它塔踏塌', tai:'太台态泰抬胎', tan:'谈探弹叹炭坛毯谭', tang:'堂糖汤躺唐烫塘',
    tao:'套讨桃逃陶淘涛', te:'特', teng:'疼腾藤', ti:'体提题替梯踢啼', tian:'天田甜添填',
    tiao:'条跳调挑', tie:'铁贴帖', ting:'听停厅庭挺亭', tong:'同通统童痛铜桶桐彤', tou:'头投透偷',
    tu:'图土突徒涂兔吐', tuan:'团湍', tui:'推退腿', tun:'吞屯', tuo:'托脱拖妥拓',
    wa:'挖瓦娃哇蛙', wai:'外歪', wan:'万完晚玩碗弯湾顽丸', wang:'王望网往忘旺汪',
    wei:'为位未委维伟卫围微危味唯尾喂魏', wen:'文问温闻稳纹吻', weng:'翁嗡', wo:'我握窝卧蜗',
    wu:'五无物务武午舞误屋吴乌雾悟',
    xi:'西习系喜细戏吸洗息希惜稀溪熙曦', xia:'下夏峡吓虾霞狭', xian:'先现线限显鲜县献闲险贤仙',
    xiang:'想向象像响项香乡相享箱翔祥', xiao:'小校笑消效晓销肖萧霄', xie:'写些谢协鞋斜携泄',
    xin:'新心信辛欣薪芯馨', xing:'行形星兴性姓醒幸型杏', xiong:'雄兄胸熊', xiu:'修秀休袖绣羞',
    xu:'需许续序须徐虚蓄绪', xuan:'选宣旋悬轩萱', xue:'学雪血削穴', xun:'训寻巡迅讯勋',
    ya:'压亚牙芽雅鸭呀押', yan:'言研严演眼验延烟盐沿岩颜燕艳彦', yang:'样阳养洋扬羊央杨氧仰',
    yao:'要药摇遥腰邀咬耀姚', ye:'也业夜叶爷野页液耶', yi:'一以已意议义易医艺益亿移依仪遗衣宜椅翼译忆怡',
    yin:'因音引印银阴饮隐尹', ying:'应影英迎营硬赢映樱莹颖', yong:'用永勇拥泳咏涌',
    you:'有又由友优游右油邮幼犹尤悠', yu:'于与语育余玉雨鱼遇预宇羽域欲御喻愉宇轩',
    yuan:'元原远院员园愿源圆援缘袁', yue:'月越约乐跃阅岳悦', yun:'云运允韵匀蕴',
    za:'杂砸扎', zai:'在再载灾栽仔', zan:'赞暂咱', zang:'藏脏葬', zao:'早造遭糟枣澡灶',
    ze:'则责泽择', zei:'贼', zen:'怎', zeng:'增赠曾', zha:'扎炸查闸眨', zhai:'摘窄宅债',
    zhan:'展战站占粘盏斩', zhang:'长张章掌账丈涨障', zhao:'找照招召朝赵兆罩', zhe:'这着者折哲遮蔗',
    zhen:'真阵振镇针珍震诊', zheng:'正政证整争征症郑挣', zhi:'之只知制直治指至志值质支织职纸止枝智致置执',
    zhong:'中重种众终钟忠仲', zhou:'周洲州舟轴昼骤', zhu:'主住注助著筑珠柱猪竹逐祝朱',
    zhua:'抓爪', zhuan:'转专传砖赚撰', zhuang:'装状壮撞庄桩', zhui:'追坠缀', zhun:'准纯', zhuo:'桌捉着卓琢',
    zi:'子自字资紫仔姿滋梓', zong:'总宗纵综棕踪', zou:'走奏邹', zu:'组族足祖阻租卒',
    zuan:'钻', zui:'最嘴罪醉', zun:'尊遵', zuo:'作做座左坐昨佐'
  };

  function getTargetInput(){
    if (lastTarget && document.body.contains(lastTarget) && !lastTarget.disabled && !lastTarget.readOnly) return lastTarget;
    const ae = document.activeElement;
    if (ae && (ae.tagName === 'INPUT' || ae.tagName === 'TEXTAREA')) return ae;
    const pin = document.getElementById('zxHubPinInp');
    if (pin && pin.offsetParent !== null) return pin;
    const childName = document.getElementById('zxHubChildName');
    if (childName && childName.offsetParent !== null) return childName;
    const p2 = document.getElementById('pinInp');
    if (p2 && p2.offsetParent !== null) return p2;
    return document.querySelector('input:not([type=hidden]):not([type=checkbox]):not([type=radio]), textarea');
  }

  function insertText(txt){
    const inp = getTargetInput();
    if (!inp) return;
    const s = inp.selectionStart ?? inp.value.length;
    const e = inp.selectionEnd ?? inp.value.length;
    inp.value = inp.value.slice(0, s) + txt + inp.value.slice(e);
    const pos = s + txt.length;
    try { inp.setSelectionRange(pos, pos); } catch (_) {}
    inp.focus();
    inp.dispatchEvent(new Event('input', { bubbles: true }));
  }

  function backspaceInput(){
    const inp = getTargetInput();
    if (!inp) return;
    const s = inp.selectionStart ?? inp.value.length;
    const e = inp.selectionEnd ?? inp.value.length;
    if (s !== e) {
      inp.value = inp.value.slice(0, s) + inp.value.slice(e);
      try { inp.setSelectionRange(s, s); } catch (_) {}
    } else if (s > 0) {
      inp.value = inp.value.slice(0, s - 1) + inp.value.slice(s);
      try { inp.setSelectionRange(s - 1, s - 1); } catch (_) {}
    }
    inp.focus();
    inp.dispatchEvent(new Event('input', { bubbles: true }));
  }

  function clearInput(){
    pyBuf = '';
    renderPyBar();
    const inp = getTargetInput();
    if (!inp) return;
    inp.value = '';
    inp.focus();
    inp.dispatchEvent(new Event('input', { bubbles: true }));
  }

  function lookupPyCands(buf){
    if (!buf) return [];
    let chars = PY_DICT[buf] || '';
    if (!chars) {
      // 前缀匹配补全候选字
      const keys = Object.keys(PY_DICT).filter(k => k.startsWith(buf)).slice(0, 6);
      chars = keys.map(k => PY_DICT[k].slice(0, 3)).join('');
    }
    return Array.from(new Set(chars.split(''))).slice(0, 14);
  }

  function renderPyBar(){
    const bar = document.getElementById('zxVkbPyBar');
    const bufEl = document.getElementById('zxVkbPyBuf');
    const candsEl = document.getElementById('zxVkbPyCands');
    if (!bar || !bufEl || !candsEl) return;
    if (vkbMode !== 'py') { bar.style.display = 'none'; return; }
    bar.style.display = 'flex';
    bufEl.textContent = pyBuf ? pyBuf : '拼音';
    candsEl.innerHTML = '';
    const cands = lookupPyCands(pyBuf);
    if (!pyBuf) {
      const tip = document.createElement('span');
      tip.style.cssText = 'font-size:12px;color:#94a3b8';
      tip.textContent = '点击下方字母拼写中文（如 xiao → 小，ming → 明），空格选首字';
      candsEl.appendChild(tip);
      return;
    }
    if (!cands.length) {
      const rawBtn = document.createElement('button');
      rawBtn.type = 'button'; rawBtn.textContent = '直接输入 "' + pyBuf + '"';
      rawBtn.onmousedown = (e) => e.preventDefault();
      rawBtn.style.cssText = 'width:auto;margin:0;padding:4px 10px;border-radius:8px;background:#334155;color:#e2e8f0;font-size:12px';
      rawBtn.onclick = () => { insertText(pyBuf); pyBuf = ''; renderPyBar(); };
      candsEl.appendChild(rawBtn);
      return;
    }
    cands.forEach((ch, idx) => {
      const b = document.createElement('button');
      b.type = 'button';
      b.textContent = (idx + 1) + '.' + ch;
      b.onmousedown = (e) => e.preventDefault();
      b.style.cssText = 'width:auto;margin:0;padding:4px 10px;border-radius:8px;background:' + (idx === 0 ? '#2563eb' : '#334155') + ';color:#fff;font-size:14px;font-weight:800;white-space:nowrap';
      b.onclick = () => { insertText(ch); pyBuf = ''; renderPyBar(); };
      candsEl.appendChild(b);
    });
  }

  function renderKeys(){
    const box = document.getElementById('zxVkbKeys');
    if (!box) return;
    box.innerHTML = '';
    const mPy = document.getElementById('zxVkbModePy');
    const mEn = document.getElementById('zxVkbModeEn');
    const mNum = document.getElementById('zxVkbModeNum');
    [ [mPy,'py'], [mEn,'en'], [mNum,'num'] ].forEach(([el, id]) => {
      if (!el) return;
      el.style.background = (vkbMode === id) ? '#2563eb' : '#334155';
      el.style.color = '#fff';
    });
    renderPyBar();

    let rows = [];
    if (vkbMode === 'num') {
      rows = [
        ['1','2','3','4','5','6','7','8','9','0'],
        ['+','-','×','÷','=','.','，','？','！','/'],
        ['(',')','@','_','#',':','清空','⌫']
      ];
    } else {
      const up = (vkbMode === 'en' && vkbShift);
      const r1 = 'qwertyuiop'.split('').map(c => up ? c.toUpperCase() : c);
      const r2 = 'asdfghjkl'.split('').map(c => up ? c.toUpperCase() : c);
      const r3 = 'zxcvbnm'.split('').map(c => up ? c.toUpperCase() : c);
      rows = [
        ['1','2','3','4','5','6','7','8','9','0'],
        r1,
        r2,
        [vkbMode === 'en' ? (vkbShift ? '⇧ 大写' : '⇧ 小写') : '中/英', ...r3, '⌫'],
        ['123', '空格', '清空', '确认']
      ];
    }

    rows.forEach((row) => {
      const rDiv = document.createElement('div');
      rDiv.style.cssText = 'display:flex;gap:5px;justify-content:center';
      row.forEach((k) => {
        const b = document.createElement('button');
        b.type = 'button';
        b.textContent = k;
        b.onmousedown = (e) => e.preventDefault();
        const isWide = (k === '空格' || k === '确认' || k.startsWith('⇧') || k === '中/英' || k === '清空' || k === '⌫');
        const bg = (k === '确认') ? '#10b981' : (k === '⌫' || k === '清空') ? '#475569' : (k.startsWith('⇧') && vkbShift) ? '#f59e0b' : '#1e293b';
        b.style.cssText = 'margin:0;padding:10px 6px;border-radius:10px;background:' + bg + ';color:#fff;font-size:' + (k.length > 2 ? '12.5px' : '15px') + ';font-weight:800;flex:' + (k === '空格' ? '3' : isWide ? '1.5' : '1') + ';min-width:34px;border:1px solid rgba(148,163,184,.2)';
        b.onclick = () => {
          if (k === '⌫') {
            if (vkbMode === 'py' && pyBuf) { pyBuf = pyBuf.slice(0, -1); renderPyBar(); }
            else backspaceInput();
            return;
          }
          if (k === '清空') { clearInput(); return; }
          if (k === '确认') {
            if (vkbMode === 'py' && pyBuf) {
              const cs = lookupPyCands(pyBuf);
              insertText(cs.length ? cs[0] : pyBuf);
              pyBuf = ''; renderPyBar();
              return;
            }
            const inp = getTargetInput();
            if (inp) inp.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
            return;
          }
          if (k === '空格') {
            if (vkbMode === 'py' && pyBuf) {
              const cs = lookupPyCands(pyBuf);
              insertText(cs.length ? cs[0] : pyBuf);
              pyBuf = ''; renderPyBar();
            } else {
              insertText(' ');
            }
            return;
          }
          if (k.startsWith('⇧')) { vkbShift = !vkbShift; renderKeys(); return; }
          if (k === '中/英') { pyBuf = ''; vkbMode = (vkbMode === 'py') ? 'en' : 'py'; renderKeys(); return; }
          if (k === '123') { pyBuf = ''; vkbMode = 'num'; renderKeys(); return; }
          if (vkbMode === 'py' && /^[a-z]$/.test(k)) {
            pyBuf += k;
            renderPyBar();
            return;
          }
          insertText(k);
        };
        rDiv.appendChild(b);
      });
      box.appendChild(rDiv);
    });
  }

  window.__vkbSetMode = (m) => { pyBuf = ''; vkbMode = m; renderKeys(); };
  renderKeys();
})();
window.__toggleVkb=(force)=>{
  const el=document.getElementById('zxVkb'); if(!el)return;
  el.style.display=(force===true||(force===undefined&&el.style.display==='none'))?'block':'none';
};
