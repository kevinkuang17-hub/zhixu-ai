const $=id=>document.getElementById(id);
let activeTab=null,activeScope=null,activeOrigin=null;
const SYSTEM_MAX_PAGES=20,SYSTEM_MAX_DEPTH=3;
function pathInScope(path,prefixes){
  return (prefixes||[]).some(prefix=>prefix==="/"||path===prefix||path.startsWith(prefix.endsWith("/")?prefix:prefix+"/"));
}
async function refreshCrawlStatus(){
  try{
    const response=await chrome.runtime.sendMessage({type:"zhixu-wsi-crawl-status"});
    const state=response&&response.ok?response.state:null;if(!state)return;
    const label=state.status==="completed"?"后台采集完成":state.status==="paused"?"后台采集已暂停":state.status==="stopped"?"后台采集已停止":state.status==="running"?"后台正在采集":"后台采集排队中";
    $("status").textContent=label+"\n已完成："+(state.visited||[]).length+"/"+state.max_pages+" 页\n待采集："+(state.queue||[]).length+" 页"+(state.current_url?"\n当前："+state.current_url:"")+(state.error?"\n原因："+state.error:"");
    $("stop").hidden=!["queued","running"].includes(state.status);$("resume").hidden=state.status!=="paused";
  }catch(_){}
}
async function init(){
  const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  activeTab=tab;
  let u;try{u=new URL(tab.url||"about:blank")}catch(_){u=new URL("about:blank")}
  $("page").textContent=u.protocol==="https:"?u.origin+u.pathname:"当前页面不支持采集";
  if(u.protocol!=="https:"){
    $("scope").textContent="当前页面不是 HTTPS，请打开系统已登记的授权网站。";
    $("capture").disabled=true;return;
  }
  activeOrigin=u.origin;
  const scope=await chrome.runtime.sendMessage({type:"zhixu-wsi-scope",origin:activeOrigin});
  if(!scope||!scope.ok){
    $("scope").textContent="此网站尚未由管理员登记授权，或授权已失效。请联系系统管理员。";
    $("capture").disabled=true;return;
  }
  activeScope=scope;
  const prefixes=scope.path_prefixes||[];
  const allowed=pathInScope(u.pathname,prefixes);
  $("scope").textContent="系统授权站点："+scope.origin+"\n授权路径："+(prefixes.join("、")||"无")+
    "\n当前页面："+(allowed?"在授权范围内":"不在授权路径范围内");
  $("capture").disabled=!allowed;
  if(!allowed)$("status").textContent="当前页面不在系统授权路径内。请从知序 AI 管理端配置的授权入口进入。";
  await refreshCrawlStatus();
}
$("capture").addEventListener("click",async()=>{
  if(!$("demo").checked||!$("authorize").checked){$("status").textContent="请明确确认演示/测试数据及网站访问授权后再开始。";return;}
  if(!activeTab||!activeScope){$("status").textContent="未取得系统授权范围，已阻止采集。";return;}
  $("capture").disabled=true;
  try{
    $("status").textContent="正在启动系统默认的登录态递归采集…";
    const saved=await chrome.runtime.sendMessage({
      type:"zhixu-wsi-crawl-start",tab_id:activeTab.id,
      max_pages:SYSTEM_MAX_PAGES,max_depth:SYSTEM_MAX_DEPTH,
      demo_data_confirmed:true,authorization_confirmed:true
    });
    if(!saved||!saved.ok)throw new Error(saved&&saved.error||"后台采集启动失败");
    $("status").textContent="系统默认采集已启动。\n页面上限："+SYSTEM_MAX_PAGES+" 页；发现深度："+SYSTEM_MAX_DEPTH+" 层。\n只采集管理员登记的授权路径。";
    await refreshCrawlStatus();
  }catch(e){$("status").textContent="采集失败："+(e&&e.message||String(e));}
  finally{$("capture").disabled=false;}
});
$("stop").addEventListener("click",async()=>{
  const result=await chrome.runtime.sendMessage({type:"zhixu-wsi-crawl-stop"});
  if(!result||!result.ok)$("status").textContent="停止后台任务失败";else await refreshCrawlStatus();
});
$("resume").addEventListener("click",async()=>{
  if(!$("demo").checked||!$("authorize").checked){$("status").textContent="继续前请重新明确确认演示数据与网站访问授权。";return;}
  const result=await chrome.runtime.sendMessage({type:"zhixu-wsi-crawl-resume",tab_id:activeTab&&activeTab.id,demo_data_confirmed:true,authorization_confirmed:true});
  if(!result||!result.ok)$("status").textContent="继续采集失败："+(result&&result.error||"未知错误");else await refreshCrawlStatus();
});
setInterval(refreshCrawlStatus,2000);
init().catch(e=>{$("page").textContent="无法读取当前页面";$("status").textContent=String(e)});
