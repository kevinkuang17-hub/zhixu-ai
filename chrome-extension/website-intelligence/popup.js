const $=id=>document.getElementById(id);
let activeTab=null;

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
  const u=new URL(tab.url||"about:blank");
  $("page").textContent=u.protocol==="https:"?u.origin+u.pathname:"当前页面不支持采集";
  $("capture").disabled=!/^https:$/.test(u.protocol);
  await refreshCrawlStatus();
}
$("capture").addEventListener("click",async()=>{
  if(!$("demo").checked||!$("authorize").checked){$("status").textContent="请先确认演示数据和访问授权。";return;}
  $("capture").disabled=true;
  try{
    const autoCrawl=$("autoCrawl").checked;
    const sessionCrawl=$("sessionCrawl").checked;
    if(autoCrawl&&sessionCrawl)throw new Error("请选择一种自动采集方式，不要同时启用登录态后台采集和公开页面 Worker。");
    const maxPages=Number($("maxPages").value),maxDepth=Number($("maxDepth").value);
    if((autoCrawl||sessionCrawl)&&(!Number.isInteger(maxPages)||maxPages<1||maxPages>(sessionCrawl?20:100)||!Number.isInteger(maxDepth)||maxDepth<0||maxDepth>(sessionCrawl?3:5))){
      throw new Error(sessionCrawl?"登录态后台采集限制为 1–20 页、0–3 层。":"公开页面 Worker 限制为 1–100 页、0–5 层。");
    }
    if(sessionCrawl){
      $("status").textContent="正在启动可断点续传的后台采集…";
      const saved=await chrome.runtime.sendMessage({
        type:"zhixu-wsi-crawl-start",tab_id:activeTab.id,max_pages:maxPages,max_depth:maxDepth,
        demo_data_confirmed:true,authorization_confirmed:true
      });
      if(!saved||!saved.ok)throw new Error(saved&&saved.error||"后台采集启动失败");
      $("status").textContent="后台采集已启动。关闭弹窗不会停止任务；系统会在授权范围内滚动加载页面、提取资源并逐页保存。";
      await refreshCrawlStatus();
    }else{
      $("status").textContent="正在对当前页面执行限量滚动、懒加载资源盘点和结构采集…";
      const saved=await chrome.runtime.sendMessage({
        type:"zhixu-wsi-capture-current",tab_id:activeTab.id,
        demo_data_confirmed:true,authorization_confirmed:true,
        auto_crawl:autoCrawl,max_pages:maxPages,max_depth:maxDepth
      });
      if(!saved||!saved.ok)throw new Error(saved&&saved.error||"页面采集失败");
      $("status").textContent="当前页面已保存："+saved.job_key+
        (saved.crawl_job_key?"\n公开页面 Worker 已排队："+saved.crawl_job_key+
          "\n页数上限："+(saved.crawl_job_max_pages||maxPages)+"，发现深度："+(saved.crawl_job_max_depth??maxDepth):
          "\n未启动公开页面 Worker 递归采集。");
    }
  }catch(e){$("status").textContent="采集失败："+(e&&e.message||String(e));}
  finally{$("capture").disabled=false;}
});

$("stop").addEventListener("click",async()=>{
  const result=await chrome.runtime.sendMessage({type:"zhixu-wsi-crawl-stop"});
  if(!result||!result.ok)$("status").textContent="停止后台任务失败";else await refreshCrawlStatus();
});
$("resume").addEventListener("click",async()=>{
  if(!$("demo").checked||!$("authorize").checked){$("status").textContent="继续前请重新确认演示数据与网站访问授权。";return;}
  const result=await chrome.runtime.sendMessage({type:"zhixu-wsi-crawl-resume",tab_id:activeTab&&activeTab.id,demo_data_confirmed:true,authorization_confirmed:true});
  if(!result||!result.ok)$("status").textContent="继续采集失败："+(result&&result.error||"未知错误");else await refreshCrawlStatus();
});
setInterval(refreshCrawlStatus,2000);

init().catch(e=>{$("page").textContent="无法读取当前页面";$("status").textContent=String(e)});
