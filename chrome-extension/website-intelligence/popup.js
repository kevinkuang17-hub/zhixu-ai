const $=id=>document.getElementById(id);
let activeTab=null,activeScope=null;
function pathInScope(path,prefixes){
  return (prefixes||[]).some(prefix=>prefix==="/"||path===prefix||path.startsWith(prefix.endsWith("/")?prefix:prefix+"/"));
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
  const scope=await chrome.runtime.sendMessage({type:"zhixu-wsi-scope",origin:u.origin});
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
      demo_data_confirmed:true,authorization_confirmed:true
    });
    if(!result||!result.ok)throw new Error(result&&result.error||"页面采集失败");
    $("status").textContent="页面数据已提交后台。\n采集记录："+(result.job_key||"已创建")+
      (result.engineering_task_key?"\n后台研发待办："+result.engineering_task_key:"")+
      "\n任务已由知序 AI 后台自动登记。";
  }catch(e){$("status").textContent="采集失败："+(e&&e.message||String(e));}
  finally{$("capture").disabled=false;}
});
init().catch(e=>{$("page").textContent="无法读取当前页面";$("status").textContent=String(e)});
