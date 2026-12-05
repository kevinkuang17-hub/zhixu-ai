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
  $("capture").disabled=true;$("status").textContent="正在读取页面结构…";
  try{
    const result=await chrome.scripting.executeScript({
      target:{tabId:activeTab.id},
      func:()=>{
        const redact=s=>String(s||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").replace(/\b\d{6,}\b/g,"[redacted-number]").slice(0,160);
        const cleanUrl=(raw)=>{
          try{
            const u=new URL(raw,location.href);
            if(u.origin!==location.origin||u.protocol!=="https:")return null;
            [...u.searchParams.keys()].forEach(k=>{if(/password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$)/i.test(k))u.searchParams.delete(k)});
            u.hash="";
            u.pathname=u.pathname.replace(/\/(?:\d{3,}|[0-9a-f]{8}-[0-9a-f-]{27,})(?=\/|$)/ig,"/{id}");
            return u.toString();
          }catch(_){return null}
        };
        const safeAssetUrl=(raw)=>{
          try{
            const u=new URL(raw,location.href);
            if(u.protocol!=="https:")return null;
            [...u.searchParams.keys()].forEach(k=>{if(/password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$)/i.test(k))u.searchParams.delete(k)});
            u.hash="";
            u.pathname=u.pathname.replace(/\/(?:\d{3,}|[0-9a-f]{8}-[0-9a-f-]{27,})(?=\/|$)/ig,"/{id}");
            return u.toString();
          }catch(_){return null}
        };
        const visible=e=>!!(e.getClientRects().length&&getComputedStyle(e).visibility!=="hidden"&&getComputedStyle(e).display!=="none");
        const label=e=>e?redact(e.getAttribute("aria-label")||e.getAttribute("title")||e.innerText||e.textContent||""):"";
        const headings=[...document.querySelectorAll("h1,h2,h3,[role=heading]")].filter(visible).slice(0,100).map(label).filter(Boolean);
        const sections=[...document.querySelectorAll("main,header,nav,aside,section,article,[role=main],[role=region]")].filter(visible).slice(0,100).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",heading:label(e.querySelector("h1,h2,h3,[role=heading]"))}));
        const controls=[...document.querySelectorAll("button,[role=button],[role=tab],[aria-haspopup],[aria-controls],[aria-expanded]")].filter(visible).slice(0,150).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",label:label(e),type:e.getAttribute("type")||"",disabled:!!e.disabled,inside_form:!!e.closest("form"),has_popup:!!e.getAttribute("aria-haspopup"),controls:e.getAttribute("aria-controls")||"",expanded:e.getAttribute("aria-expanded")}));
        const links=[...document.querySelectorAll("a[href]")].filter(visible).slice(0,150).map(e=>({href:cleanUrl(e.href),label:label(e)})).filter(e=>e.href);
        const assets=[...document.querySelectorAll("img,video,source")].filter(visible).slice(0,200).map(e=>{const raw=e.currentSrc||e.src||e.getAttribute("src")||"";let u=null;try{const x=new URL(raw,location.href);if(x.protocol==="https:")u=safeAssetUrl(x.href)}catch(_){}return {kind:e.tagName.toLowerCase(),url:u,origin:u?new URL(u).origin:"",width:e.naturalWidth||e.videoWidth||e.width||0,height:e.naturalHeight||e.videoHeight||e.height||0,alt:redact(e.getAttribute("alt")||"")}}).filter(x=>x.url);
        const style=getComputedStyle(document.body);
        return {
          source_url:cleanUrl(location.href),title:redact(document.title),
          headings,sections,controls,links,asset_metadata:assets,
          viewport:{width:innerWidth,height:innerHeight,device_scale_factor:devicePixelRatio},
          document_height:document.documentElement.scrollHeight,
          design_tokens:{body_font_family:style.fontFamily,body_font_size:style.fontSize,body_background_color:style.backgroundColor,body_text_color:style.color},
          capture_scope:"visible_semantic_metadata_only"
        };
      }
    });
    const page=result&&result[0]&&result[0].result;
    if(!page||!page.source_url)throw new Error("页面读取失败或页面路径不在安全范围内");
    $("status").textContent="页面结构已读取，正在安全提交到知序 AI…";
    const autoCrawl=$("autoCrawl").checked;
    if(autoCrawl&&$("sessionCrawl").checked)throw new Error("请选择一种自动采集方式，不要同时启用登录态后台采集和公开页面 Worker。");
    const maxPages=Number($("maxPages").value);
    const maxDepth=Number($("maxDepth").value);
    if(autoCrawl&&(!Number.isInteger(maxPages)||maxPages<1||maxPages>100||!Number.isInteger(maxDepth)||maxDepth<0||maxDepth>5)){
      throw new Error("自动采集页数须为 1–100，发现深度须为 0–5。");
    }
    if($("sessionCrawl").checked){
      if(maxPages>20||maxDepth>3)throw new Error("后台持续采集限制为 1–20 页、0–3 层。");
      $("status").textContent="正在启动可断点续传的后台采集…";
      const saved=await chrome.runtime.sendMessage({type:"zhixu-wsi-crawl-start",tab_id:activeTab.id,max_pages:maxPages,max_depth:maxDepth});
      if(!saved||!saved.ok)throw new Error(saved&&saved.error||"后台采集启动失败");
      $("status").textContent="后台采集已启动。关闭弹窗不会停止任务；浏览器会按授权范围逐页采集。";
      await refreshCrawlStatus();
    }}else{
      const saved=await chrome.runtime.sendMessage({
        type:"zhixu-wsi-upload",page,auto_crawl:autoCrawl,max_pages:maxPages,max_depth:maxDepth
      });
      if(!saved||!saved.ok)throw new Error(saved&&saved.error||"提交失败");
      $("status").textContent="当前页面已保存：\n"+saved.job_key+
        (saved.crawl_job_key?"\n公开页面 Worker 已排队："+saved.crawl_job_key+"\n页数上限："+(saved.crawl_job_max_pages||maxPages)+"，发现深度："+(saved.crawl_job_max_depth??maxDepth):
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
  const result=await chrome.runtime.sendMessage({type:"zhixu-wsi-crawl-resume",tab_id:activeTab&&activeTab.id});
  if(!result||!result.ok)$("status").textContent="继续采集失败："+(result&&result.error||"未知错误");else await refreshCrawlStatus();
});
setInterval(refreshCrawlStatus,2000);

init().catch(e=>{$("page").textContent="无法读取当前页面";$("status").textContent=String(e)});
