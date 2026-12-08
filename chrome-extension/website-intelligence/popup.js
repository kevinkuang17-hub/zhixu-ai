const $=id=>document.getElementById(id);
const PREFS_KEY="zhixuWsiPopupPrefs";
let activeTab=null,activeScope=null,activeOriginKey="";
function pathInScope(path,prefixes){
  return (prefixes||[]).some(prefix=>prefix==="/"||path===prefix||path.startsWith(prefix.endsWith("/")?prefix:prefix+"/"));
}
async function loadCheckboxPrefs(originKey){
  try{
    const stored=await chrome.storage.local.get(PREFS_KEY);
    const all=(stored&&stored[PREFS_KEY])||{};
    const pref=(originKey&&all[originKey])||all._default||null;
    if(pref){
      if($("demo"))$("demo").checked=!!pref.demo;
      if($("authorize"))$("authorize").checked=!!pref.authorize;
      if($("probeReadonly"))$("probeReadonly").checked=!!pref.probeReadonly;
    }
  }catch(_){}
}
async function saveCheckboxPrefs(){
  try{
    const stored=await chrome.storage.local.get(PREFS_KEY);
    const all=(stored&&stored[PREFS_KEY])||{};
    const pref={
      demo:!!($("demo")&&$("demo").checked),
      authorize:!!($("authorize")&&$("authorize").checked),
      probeReadonly:!!($("probeReadonly")&&$("probeReadonly").checked)
    };
    if(activeOriginKey)all[activeOriginKey]=pref;
    all._default=pref;
    await chrome.storage.local.set({[PREFS_KEY]:all});
  }catch(_){}
}
["demo","authorize","probeReadonly"].forEach(id=>{
  const el=$(id);
  if(el)el.addEventListener("change",()=>{void saveCheckboxPrefs();});
});
async function init(){
  const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  activeTab=tab;
  let u;try{u=new URL(tab.url||"about:blank")}catch(_){u=new URL("about:blank")}
  activeOriginKey=u.protocol==="https:"?u.origin:"";
  await loadCheckboxPrefs(activeOriginKey);
  $("page").textContent=u.protocol==="https:"?u.origin+u.pathname:"当前页面不支持采集";
  if(u.protocol!=="https:"){
    $("scope").textContent="当前页面不是 HTTPS，请打开系统已登记的授权网站。";
    $("capture").disabled=true;$("crawl").disabled=true;return;
  }
  const scope=await chrome.runtime.sendMessage({type:"zhixu-wsi-scope",origin:u.origin});
  if(!scope||!scope.ok){
    $("scope").textContent="此网站尚未由管理员登记授权，或授权已失效。请联系系统管理员。";
    $("capture").disabled=true;$("crawl").disabled=true;return;
  }
  activeScope=scope;
  const prefixes=scope.path_prefixes||[];
  const allowed=pathInScope(u.pathname,prefixes);
  $("scope").textContent="系统授权站点："+scope.origin+"\n授权路径："+(prefixes.join("、")||"无")+
    "\n当前页面："+(allowed?"在授权范围内":"不在授权路径范围内");
  $("capture").disabled=!allowed;
  $("crawl").disabled=!allowed;
  if(!allowed)$("status").textContent="当前页面不在系统授权路径内，已阻止采集。";
}
$("capture").addEventListener("click",async()=>{
  if(!$("demo").checked||!$("authorize").checked){$("status").textContent="请明确确认演示/测试数据及网站访问授权后再开始。";return;}
  if(!activeTab||!activeScope){$("status").textContent="未取得系统授权范围，已阻止采集。";return;}
  $("capture").disabled=true;
  try{
    $("status").textContent="正在读取当前页面的结构和资源元数据…";
    const result=await chrome.runtime.sendMessage({
      type:"zhixu-wsi-capture-current",tab_id:activeTab.id,
      demo_data_confirmed:true,authorization_confirmed:true,
      probe_readonly:!!($("probeReadonly")&&$("probeReadonly").checked)
    });
    if(!result||!result.ok)throw new Error(result&&result.error||"页面采集失败");
    $("status").textContent="页面数据已提交后台。\n采集记录："+(result.job_key||"已创建")+
      (result.engineering_task_key?"\n后台研发待办："+result.engineering_task_key:"")+
      "\n任务已由知序 AI 后台自动登记。";
  }catch(e){$("status").textContent="采集失败："+(e&&e.message||String(e));}
  finally{$("capture").disabled=false;}
});
init().catch(e=>{$("page").textContent="无法读取当前页面";$("status").textContent=String(e)});

$("crawl").addEventListener("click",async()=>{
  if(!$("demo").checked||!$("authorize").checked){$("status").textContent="请明确确认演示/测试数据及网站访问授权后再开始。";return;}
  if(!activeTab||!activeScope){$("status").textContent="未取得系统授权范围，已阻止采集。";return;}
  $("crawl").disabled=true;
  $("status").textContent="正在确认当前授权网站的临时浏览权限…";
  try{
    const granted=await chrome.permissions.request({origins:[activeScope.origin+"/*"]});
    if(!granted)throw new Error("未授予该站点的临时访问权限，递归采集未启动");
    $("status").textContent="正在启动后台派发采集会话…";
    const result=await chrome.runtime.sendMessage({
      type:"zhixu-wsi-start-crawl",tab_id:activeTab.id,
      demo_data_confirmed:true,authorization_confirmed:true,
      probe_readonly:!!($("probeReadonly")&&$("probeReadonly").checked)
    });
    if(!result||!result.ok)throw new Error(result&&result.error||"无法启动后台采集");
    $("status").textContent="已启动后台派发采集。后台将决定下一页面任务；扩展只访问任务指定 URL 并回传数据。";
    $("crawlStatus").textContent="状态：运行中；上限 "+result.max_pages+" 页，深度 "+result.max_depth;
    $("stop").disabled=false;
  }catch(e){
    $("status").textContent="启动失败："+(e&&e.message||String(e));
  }finally{$("crawl").disabled=false;}
});
chrome.runtime.sendMessage({type:"zhixu-wsi-crawl-status"}).then(result=>{
  const state=result&&result.state;
  if(!state){$("crawlStatus").textContent="暂无后台派发任务";$("stop").disabled=true;return;}
  $("crawlStatus").textContent="后台派发状态："+state.status+"；已处理 "+state.processed+"/"+state.max_pages+
    " 页；页面队列由后台 MySQL 管理；自动重试 "+(state.retry_count||0)+" 次"+
    (state.last_error?"；最近错误："+state.last_error:"")+(state.error?"；"+state.error:"");
  $("stop").disabled=state.status!=="running";
}).catch(()=>{$("crawlStatus").textContent="暂时无法读取递归任务状态";$("stop").disabled=true;});

$("stop").addEventListener("click",async()=>{
  $("stop").disabled=true;
  try{
    const result=await chrome.runtime.sendMessage({type:"zhixu-wsi-stop-crawl"});
    if(!result||!result.ok)throw new Error(result&&result.error||"停止采集失败");
    $("crawlStatus").textContent="任务已停止；已提交 "+result.processed+" 页。";
    $("status").textContent="后台采集会话已停止，不再领取后续页面任务。";
  }catch(e){
    $("status").textContent="停止失败："+(e&&e.message||String(e));
    $("stop").disabled=false;
  }
});
function fmtTime(iso){
  if(!iso)return "尚未轮询";
  try{return new Date(iso).toLocaleTimeString("zh-CN",{hour12:false});}catch(_){return String(iso).slice(11,19)||"";}
}
function renderAutoStatus(state){
  if(!state||!state.enabled){
    $("autoStatus").textContent="⚪ 系统自动接单：未开启"+(state&&state.processed?"（累计已完成 "+state.processed+" 页）":"");
    $("autoStart").disabled=false;
    $("autoPollNow").disabled=true;
    $("autoStop").disabled=true;
    return;
  }
  const badge=state.status==="running"?"🔵 正在自动采集中":"🟢 后台待命监听中";
  const lines=[
    badge,
    "当前动作："+(state.phase||"等待后台派发任务"),
    "累计已完成："+(state.processed||0)+" 页 · 上次轮询："+fmtTime(state.last_poll_at)
  ];
  if(state.current_url)lines.push("正在采集："+state.current_url);
  else if(state.last_url)lines.push("最近完成："+(state.last_title?state.last_title+" · ":"")+state.last_url);
  if(state.last_error)lines.push("最近提示："+state.last_error);
  $("autoStatus").textContent=lines.join("\n");
  $("autoStatus").style.whiteSpace="pre-wrap";
  $("autoStart").disabled=true;
  $("autoPollNow").disabled=false;
  $("autoStop").disabled=false;
}
function refreshAutoStatus(){
  chrome.runtime.sendMessage({type:"zhixu-wsi-auto-dispatch-status"}).then(result=>{
    renderAutoStatus(result&&result.state);
  }).catch(()=>{$("autoStatus").textContent="系统自动接单：状态读取失败";});
}
refreshAutoStatus();
setInterval(refreshAutoStatus,2000);
$("autoPollNow").addEventListener("click",async()=>{
  $("autoPollNow").disabled=true;
  try{
    const result=await chrome.runtime.sendMessage({
      type:"zhixu-wsi-auto-dispatch-poll-now",
      probe_readonly:!!($("probeReadonly")&&$("probeReadonly").checked)
    });
    if(!result||!result.ok)throw new Error(result&&result.error||"检查失败");
    $("status").textContent="已触发立即检查后台队列，状态每 2 秒自动刷新。";
    setTimeout(refreshAutoStatus,400);
  }catch(e){
    $("status").textContent="检查失败："+(e&&e.message||String(e));
  }finally{$("autoPollNow").disabled=false;}
});
$("autoStart").addEventListener("click",async()=>{
  if(!$("demo").checked||!$("authorize").checked){$("status").textContent="请明确确认演示/测试数据及网站访问授权后再开启自动接单。";return;}
  $("autoStart").disabled=true;
  $("status").textContent="正在确认授权 HTTPS 站点访问权限…";
  try{
    const granted=await chrome.permissions.request({origins:["https://*/*"]});
    if(!granted)throw new Error("未授予授权站点访问权限，系统自动接单未开启");
    const result=await chrome.runtime.sendMessage({
      type:"zhixu-wsi-auto-dispatch-start",
      demo_data_confirmed:true,authorization_confirmed:true,
      probe_readonly:!!($("probeReadonly")&&$("probeReadonly").checked)
    });
    if(!result||!result.ok)throw new Error(result&&result.error||"无法开启系统自动接单");
    renderAutoStatus({enabled:true,status:result.status,processed:result.processed||0});
    $("status").textContent="已开启系统自动接单：此后在知序 AI 后台下发登录态采集任务时，扩展将自动在后台隐藏标签页中领取、逐页采集并回传。";
  }catch(e){
    $("status").textContent="开启失败："+(e&&e.message||String(e));
    $("autoStart").disabled=false;
  }
});
$("autoStop").addEventListener("click",async()=>{
  $("autoStop").disabled=true;
  try{
    const result=await chrome.runtime.sendMessage({type:"zhixu-wsi-auto-dispatch-stop"});
    if(!result||!result.ok)throw new Error(result&&result.error||"关闭自动接单失败");
    renderAutoStatus({enabled:false,processed:result.processed||0});
    $("status").textContent="已关闭系统自动接单，不再轮询后台任务。";
  }catch(e){
    $("status").textContent="关闭失败："+(e&&e.message||String(e));
    $("autoStop").disabled=false;
  }
});
