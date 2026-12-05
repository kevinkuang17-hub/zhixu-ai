const $=id=>document.getElementById(id);
let activeTab=null;
const MAX_PAGES=20;
const sensitiveKey=/(password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$))/i;
function normalizedNavigationUrl(raw,origin){
  try{
    const u=new URL(raw,origin);
    if(u.protocol!=="https:"||u.origin!==origin)return null;
    if(u.username||u.password)return null;
    if(u.pathname.split("/").some(part=>/^\d{3,}$/.test(part)||/^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(part)))return null;
    [...u.searchParams.keys()].forEach(key=>{if(sensitiveKey.test(key))u.searchParams.delete(key)});
    u.hash="";
    return u.toString();
  }catch(_){return null}
}
function inAuthorizedScope(url,origin,prefixes){
  try{
    const u=new URL(url);
    if(u.origin!==origin)return false;
    const path=u.pathname;
    return (prefixes||[]).some(prefix=>{
      const p=String(prefix||"/");
      return p==="/"||path===p||path.startsWith(p.endsWith("/")?p:p+"/");
    });
  }catch(_){return false}
}
function waitForTabComplete(tabId,timeoutMs=25000){
  return new Promise((resolve,reject)=>{
    let settled=false;
    const finish=(error)=>{if(settled)return;settled=true;clearTimeout(timer);chrome.tabs.onUpdated.removeListener(listener);error?reject(error):resolve()};
    const timer=setTimeout(()=>finish(new Error("页面加载超时")),timeoutMs);
    function listener(id,info){if(id===tabId&&info.status==="complete")finish()}
    chrome.tabs.onUpdated.addListener(listener);
    chrome.tabs.get(tabId).then(tab=>{if(tab.status==="complete")finish()}).catch(()=>{});
  });
}
async function navigateTab(url){
  const pending=waitForTabComplete(activeTab.id);
  await chrome.tabs.update(activeTab.id,{url,active:false});
  await pending;
}
async function captureCurrentPage(){
  const result=await chrome.scripting.executeScript({
    target:{tabId:activeTab.id},
    func:()=>{
      const redact=s=>String(s||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").replace(/\b\d{6,}\b/g,"[redacted-number]").slice(0,160);
      const cleanUrl=raw=>{
        try{
          const u=new URL(raw,location.href);
          if(u.origin!==location.origin||u.protocol!=="https:")return null;
          if(u.pathname.split("/").some(part=>/^\d{3,}$/.test(part)||/^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(part)))return null;
          [...u.searchParams.keys()].forEach(k=>{if(/password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$)/i.test(k))u.searchParams.delete(k)});
          u.hash="";
          return u.toString();
        }catch(_){return null}
      };
      const safeAssetUrl=raw=>{
        try{
          const u=new URL(raw,location.href);
          if(u.protocol!=="https:")return null;
          [...u.searchParams.keys()].forEach(k=>{if(/password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$)/i.test(k))u.searchParams.delete(k)});
          u.hash="";
          return u.toString();
        }catch(_){return null}
      };
      const visible=e=>!!(e.getClientRects().length&&getComputedStyle(e).visibility!=="hidden"&&getComputedStyle(e).display!=="none");
      const label=e=>e?redact(e.getAttribute("aria-label")||e.getAttribute("title")||e.innerText||e.textContent||""):"";
      const headings=[...document.querySelectorAll("h1,h2,h3,[role=heading]")].filter(visible).slice(0,100).map(label).filter(Boolean);
      const sections=[...document.querySelectorAll("main,header,nav,aside,section,article,[role=main],[role=region]")].filter(visible).slice(0,100).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",heading:label(e.querySelector("h1,h2,h3,[role=heading]"))}));
      const controls=[...document.querySelectorAll("button,[role=button],[role=tab],[aria-haspopup],[aria-controls],[aria-expanded]")].filter(visible).slice(0,150).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",label:label(e),type:e.getAttribute("type")||"",disabled:!!e.disabled,inside_form:!!e.closest("form"),has_popup:!!e.getAttribute("aria-haspopup"),controls:e.getAttribute("aria-controls")||"",expanded:e.getAttribute("aria-expanded")}));
      const links=[...document.querySelectorAll("a[href],[role=link][href],[role=link][data-href],[data-href]")].filter(visible).slice(0,250).map(e=>({href:cleanUrl(e.href||e.getAttribute("data-href")||""),label:label(e)})).filter(e=>e.href);
      const assets=[...document.querySelectorAll("img,video,source")].filter(visible).slice(0,200).map(e=>{const raw=e.currentSrc||e.src||e.getAttribute("src")||"";const url=safeAssetUrl(raw);return {kind:e.tagName.toLowerCase(),url,origin:url?new URL(url).origin:"",width:e.naturalWidth||e.videoWidth||e.width||0,height:e.naturalHeight||e.videoHeight||e.height||0,alt:redact(e.getAttribute("alt")||"")}}).filter(x=>x.url);
      const style=getComputedStyle(document.body);
      return {source_url:cleanUrl(location.href),title:redact(document.title),headings,sections,controls,links,asset_metadata:assets,viewport:{width:innerWidth,height:innerHeight,device_scale_factor:devicePixelRatio},document_height:document.documentElement.scrollHeight,design_tokens:{body_font_family:style.fontFamily,body_font_size:style.fontSize,body_background_color:style.backgroundColor,body_text_color:style.color},capture_scope:"visible_semantic_metadata_only"};
    }
  });
  const page=result&&result[0]&&result[0].result;
  if(!page||!page.source_url)throw new Error("页面读取失败或页面路径不在安全范围内");
  return page;
}
async function init(){
  const [tab]=await chrome.tabs.query({active:true,currentWindow:true});
  activeTab=tab;
  const u=new URL(tab.url||"about:blank");
  $("page").textContent=u.protocol==="https:"?u.origin+u.pathname:"当前页面不支持采集";
  $("capture").disabled=!/^https:$/.test(u.protocol);
}
$("capture").addEventListener("click",async()=>{
  if(!$("demo").checked||!$("authorize").checked){$("status").textContent="请先确认演示数据和访问授权。";return;}
  $("capture").disabled=true;
  const originalUrl=activeTab.url;
  let restored=false;
  try{
    const start=new URL(originalUrl);
    const origin=start.origin;
    $("status").textContent="正在向知序 AI 核验该网站的授权路径…";
    const scope=await chrome.runtime.sendMessage({type:"zhixu-wsi-scope",origin});
    if(!scope||!scope.ok)throw new Error(scope&&scope.error||"无法读取已登记的网站授权范围");
    const prefixes=scope.path_prefixes||[];
    const startUrl=normalizedNavigationUrl(originalUrl,origin);
    if(!startUrl||!inAuthorizedScope(startUrl,origin,prefixes))throw new Error("当前入口 URL 不在已登记的授权路径范围内");
    const requested=Math.max(1,Math.min(MAX_PAGES,Number($("maxPages").value)||5));
    const queue=[startUrl],queued=new Set(queue),visited=new Set();
    const savedJobs=[];
    while(queue.length&&visited.size<requested){
      const url=queue.shift();
      if(visited.has(url)||!inAuthorizedScope(url,origin,prefixes))continue;
      $("status").textContent="正在采集 "+(visited.size+1)+"/"+requested+"：\n"+url;
      const current=new URL(activeTab.url||"about:blank").href;
      if(normalizedNavigationUrl(current,origin)!==url)await navigateTab(url);
      const page=await captureCurrentPage();
      const saved=await chrome.runtime.sendMessage({type:"zhixu-wsi-upload",page});
      if(!saved||!saved.ok)throw new Error(saved&&saved.error||"页面提交失败："+url);
      visited.add(url);
      savedJobs.push(saved.job_key);
      for(const link of page.links||[]){
        const next=normalizedNavigationUrl(link.href,origin);
        if(next&&inAuthorizedScope(next,origin,prefixes)&&!queued.has(next)&&!visited.has(next)&&queued.size<MAX_PAGES*10){
          queued.add(next);queue.push(next);
        }
      }
    }
    $("status").textContent="多页面采集完成！\n已保存 "+visited.size+" 个页面。\n任务："+savedJobs.join("、")+"\n尚有 "+queue.length+" 个页面在本次页数上限外，未继续访问。";
  }catch(e){
    $("status").textContent="采集停止："+(e&&e.message||String(e));
  }finally{
    try{
      if(originalUrl&&activeTab&&activeTab.id!==undefined){
        const current=await chrome.tabs.get(activeTab.id);
        if(current.url!==originalUrl){await navigateTab(originalUrl);restored=true;}
      }
    }catch(_){}
    $("capture").disabled=false;
    if(restored)$("status").textContent+="\n已恢复原始浏览页面。";
  }
});
init().catch(e=>{$("page").textContent="无法读取当前页面";$("status").textContent=String(e)});
