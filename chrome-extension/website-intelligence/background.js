const PORTAL="https://portal.aikstar.com";
function safeText(value,max=160){
  return String(value||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").slice(0,max);
}
async function portalPost(page){
  const tab=await chrome.tabs.create({url:PORTAL+"/admin/website-intelligence",active:false});
  try{
    if(tab.status!=="complete"){
      await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>{chrome.tabs.onUpdated.removeListener(listener);reject(new Error("知序 AI 登录页面加载超时"))},20000);
        function listener(id,info){if(id===tab.id&&info.status==="complete"){clearTimeout(timer);chrome.tabs.onUpdated.removeListener(listener);resolve()}}
        chrome.tabs.onUpdated.addListener(listener);
        chrome.tabs.get(tab.id).then(current=>{
          if(current.status==="complete"){
            clearTimeout(timer);
            chrome.tabs.onUpdated.removeListener(listener);
            resolve();
          }
        }).catch(()=>{});
      });
    }
    const [response]=await chrome.scripting.executeScript({
      target:{tabId:tab.id},
      args:[page],
      func:async(payload)=>{
        const html=document.documentElement.innerHTML;
        const match=html.match(/const\s+csrf\s*=\s*("(?:\\.|[^"\\])*")\s*;/);
        if(!match)throw new Error("请先在知序 AI 登录管理员账号，并打开网站智能采集中心");
        const csrf=JSON.parse(match[1]);
        const result=await fetch("/api/admin/website-intelligence/browser-captures",{
          method:"POST",credentials:"same-origin",
          headers:{"Content-Type":"application/json","Accept":"application/json","X-CSRF-Token":csrf},
          body:JSON.stringify({page:payload,demo_data_confirmed:true,authorization_confirmed:true})
        });
        let body={};try{body=await result.json()}catch(_){}
        if(!result.ok||!body.ok)throw new Error(body.error||("HTTP "+result.status));
        return body;
      }
    });
    return response.result;
  }finally{
    try{await chrome.tabs.remove(tab.id)}catch(_){}
  }
}
async function portalGetCaptureScope(origin){
  const tab=await chrome.tabs.create({url:PORTAL+"/admin/website-intelligence",active:false});
  try{
    if(tab.status!=="complete"){
      await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>{chrome.tabs.onUpdated.removeListener(listener);reject(new Error("知序 AI 登录页面加载超时"))},20000);
        function listener(id,info){if(id===tab.id&&info.status==="complete"){clearTimeout(timer);chrome.tabs.onUpdated.removeListener(listener);resolve()}}
        chrome.tabs.onUpdated.addListener(listener);
        chrome.tabs.get(tab.id).then(current=>{
          if(current.status==="complete"){clearTimeout(timer);chrome.tabs.onUpdated.removeListener(listener);resolve()}
        }).catch(()=>{});
      });
    }
    const [response]=await chrome.scripting.executeScript({
      target:{tabId:tab.id},args:[origin],
      func:async(requestedOrigin)=>{
        const html=document.documentElement.innerHTML;
        const match=html.match(/const\s+csrf\s*=\s*("(?:\\.|[^"\\])*")\s*;/);
        if(!match)throw new Error("请先在知序 AI 登录管理员账号");
        const csrf=JSON.parse(match[1]);
        const url="/api/admin/website-intelligence/browser-capture-scope?origin="+encodeURIComponent(requestedOrigin);
        const result=await fetch(url,{method:"GET",credentials:"same-origin",headers:{"Accept":"application/json","X-CSRF-Token":csrf}});
        let body={};try{body=await result.json()}catch(_){}
        if(!result.ok||!body.ok)throw new Error(body.error||("HTTP "+result.status));
        return body;
      }
    });
    return response.result;
  }finally{
    try{await chrome.tabs.remove(tab.id)}catch(_){}
  }
}
chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  if(message&&message.type==="zhixu-wsi-upload"){
    portalPost(message.page).then(data=>reply({ok:true,...data}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-scope"){
    portalGetCaptureScope(message.origin).then(data=>reply({ok:true,...data}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
});


const WSI_CRAWL_KEY="zhixuWsiCrawlV1";
const WSI_CRAWL_ALARM="zhixuWsiCrawlResume";
const WSI_MAX_PAGES=20;
const WSI_SENSITIVE_KEY=/(password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$))/i;
function wsiNormalizeUrl(raw,origin){
  try{
    const u=new URL(raw,origin);
    if(u.protocol!=="https:"||u.origin!==origin||u.username||u.password)return null;
    if(u.pathname.split("/").some(part=>/^\d{3,}$/.test(part)||/^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(part)))return null;
    [...u.searchParams.keys()].forEach(key=>{if(WSI_SENSITIVE_KEY.test(key))u.searchParams.delete(key)});
    u.hash="";
    return u.toString();
  }catch(_){return null}
}
function wsiInScope(url,origin,prefixes){
  try{
    const u=new URL(url);if(u.origin!==origin)return false;
    return (prefixes||[]).some(prefix=>{const p=String(prefix||"/");return p==="/"||u.pathname===p||u.pathname.startsWith(p.endsWith("/")?p:p+"/")});
  }catch(_){return false}
}
async function wsiReadPage(tabId){
  const [result]=await chrome.scripting.executeScript({target:{tabId},func:()=>{
    const redact=s=>String(s||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").replace(/\b\d{6,}\b/g,"[redacted-number]").slice(0,160);
    const safeUrl=(raw,asset=false)=>{try{const u=new URL(raw,location.href);if(u.protocol!=="https:"||(!asset&&u.origin!==location.origin))return null;[...u.searchParams.keys()].forEach(k=>{if(/password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$)/i.test(k))u.searchParams.delete(k)});u.hash="";return u.toString()}catch(_){return null}};
    const visible=e=>!!(e.getClientRects().length&&getComputedStyle(e).visibility!=="hidden"&&getComputedStyle(e).display!=="none");
    const label=e=>redact(e.getAttribute("aria-label")||e.getAttribute("title")||e.innerText||e.textContent||"");
    const headings=[...document.querySelectorAll("h1,h2,h3,[role=heading]")].filter(visible).slice(0,100).map(label).filter(Boolean);
    const sections=[...document.querySelectorAll("main,header,nav,aside,section,article,[role=main],[role=region]")].filter(visible).slice(0,100).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",heading:label(e.querySelector("h1,h2,h3,[role=heading]")||e)}));
    const controls=[...document.querySelectorAll("button,[role=button],[role=tab],[aria-haspopup],[aria-controls],[aria-expanded]")].filter(visible).slice(0,150).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",label:label(e),type:e.getAttribute("type")||"",disabled:!!e.disabled,inside_form:!!e.closest("form"),has_popup:!!e.getAttribute("aria-haspopup"),controls:e.getAttribute("aria-controls")||"",expanded:e.getAttribute("aria-expanded")}));
    const dialogs=[...document.querySelectorAll('[role="dialog"],[aria-modal="true"],.modal.show,[data-radix-dialog-content],[data-state="open"][role="menu"]')].filter(visible).slice(0,40).map(e=>({role:e.getAttribute("role")||"",label:redact(e.getAttribute("aria-label")||e.getAttribute("aria-labelledby")||""),heading:label(e.querySelector("h1,h2,h3,h4,[role=heading]")||e),modal:e.getAttribute("aria-modal")==="true",visible:true,controls:[...e.querySelectorAll("button,[role=button]")].filter(visible).slice(0,30).map(label)}));
    const tabs=[...document.querySelectorAll('[role="tab"],[data-bs-toggle="tab"],[data-toggle="tab"]')].filter(visible).slice(0,80).map(e=>({label:label(e),role:e.getAttribute("role")||"",selected:e.getAttribute("aria-selected")==="true",controls:e.getAttribute("aria-controls")||e.getAttribute("data-bs-target")||e.getAttribute("href")||""}));
    const tab_panels=[...document.querySelectorAll('[role="tabpanel"],.tab-pane.active,[data-state="active"][role="tabpanel"]')].filter(visible).slice(0,60).map(e=>({label:redact(e.getAttribute("aria-label")||""),labelled_by:e.getAttribute("aria-labelledby")||"",heading:label(e.querySelector("h1,h2,h3,h4,[role=heading]")||e),child_count:e.children.length,text_length:(e.innerText||"").trim().length}));
    const expanded=[...document.querySelectorAll('[aria-expanded="true"]')].filter(visible).slice(0,80).map(e=>({label:label(e),controls:e.getAttribute("aria-controls")||"",role:e.getAttribute("role")||""}));
    const links=[...document.querySelectorAll("a[href],[data-href]")].filter(visible).slice(0,250).map(e=>({href:safeUrl(e.href||e.getAttribute("data-href")||""),label:label(e)})).filter(x=>x.href);
    const assetMap=new Map();
    const addAsset=(kind,raw,meta={})=>{const url=safeUrl(raw,true);if(!url)return;const key=kind+"|"+url;if(!assetMap.has(key))assetMap.set(key,{kind,url,source_page_url:safeUrl(location.href),...meta})};
    [...document.querySelectorAll("img,picture source,video,video source,audio,audio source,source")].filter(visible).slice(0,500).forEach(e=>{
      const tag=e.tagName.toLowerCase();addAsset(tag,e.currentSrc||e.src||e.getAttribute("src")||"",{alt:redact(e.getAttribute("alt")||""),poster:safeUrl(e.poster||e.getAttribute("poster")||"",true),srcset:redact(e.getAttribute("srcset")||"",160)});
      const srcset=e.getAttribute("srcset")||"";srcset.split(",").slice(0,12).forEach(item=>addAsset("srcset",item.trim().split(/\\s+/)[0]||""));
      if(e.poster)addAsset("video_poster",e.poster);
    });
    [...document.querySelectorAll("svg image[href],svg image[xlink\\:href],link[rel~='icon'],link[rel='preload'],link[rel='stylesheet']")].slice(0,300).forEach(e=>addAsset(e.tagName.toLowerCase(),e.href||e.getAttribute("href")||e.getAttribute("xlink:href")||""));
    [...document.querySelectorAll("body *")].filter(visible).slice(0,250).forEach(e=>{
      const bg=getComputedStyle(e).backgroundImage||"";
      for(const match of bg.matchAll(/url\\(["']?(.*?)["']?\\)/g))addAsset("css_background",match[1],{element:e.tagName.toLowerCase(),selector_hint:redact(e.id||e.className||"",80)});
    });
    const asset_metadata=[...assetMap.values()].slice(0,500);
    const style=getComputedStyle(document.body);
    return {source_url:safeUrl(location.href),title:redact(document.title),headings,sections,controls,dialogs,tabs,tab_panels,expanded,links,asset_metadata,viewport:{width:innerWidth,height:innerHeight,device_scale_factor:devicePixelRatio},document_height:document.documentElement.scrollHeight,design_tokens:{body_font_family:style.fontFamily,body_font_size:style.fontSize,body_background_color:style.backgroundColor,body_text_color:style.color},capture_scope:"visible_semantic_metadata_only"};
  }});
  if(!result||!result.result||!result.result.source_url)throw new Error("页面结构读取失败");
  return result.result;
}
async function wsiSaveState(state){await chrome.storage.local.set({[WSI_CRAWL_KEY]:state})}
async function wsiGetState(){const data=await chrome.storage.local.get(WSI_CRAWL_KEY);return data[WSI_CRAWL_KEY]||null}
async function wsiSetStatus(status,error){
  const state=await wsiGetState();if(!state)return;
  state.status=status;if(error)state.error=safeText(error,240);
  state.updated_at=Date.now();await wsiSaveState(state);
}
async function wsiProcessNext(){
  let state=await wsiGetState();
  if(!state||!["queued","running"].includes(state.status))return;
  if(state.visited.length>=state.max_pages||!state.queue.length){
    state.status="completed";state.completed_at=Date.now();await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);return;
  }
  state.status="running";
  let next=null;
  while(state.queue.length&&!next){
    const candidate=state.queue.shift();
    if(!state.visited.includes(candidate)&&wsiInScope(candidate,state.origin,state.path_prefixes))next=candidate;
  }
  if(!next){state.status="completed";state.completed_at=Date.now();await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);return}
  state.current_url=next;state.updated_at=Date.now();await wsiSaveState(state);
  try{
    const tab=await chrome.tabs.get(state.tab_id);
    if(!tab||!tab.url||new URL(tab.url).origin!==state.origin)throw new Error("原浏览器标签已关闭或离开授权网站");
    if(wsiNormalizeUrl(tab.url,state.origin)!==next){
      await new Promise((resolve,reject)=>{
        const timer=setTimeout(()=>{chrome.tabs.onUpdated.removeListener(listener);reject(new Error("页面导航超时"))},25000);
        const listener=(id,info)=>{if(id===state.tab_id&&info.status==="complete"){clearTimeout(timer);chrome.tabs.onUpdated.removeListener(listener);resolve()}};
        chrome.tabs.onUpdated.addListener(listener);
        chrome.tabs.update(state.tab_id,{url:next,active:false}).catch(error=>{clearTimeout(timer);chrome.tabs.onUpdated.removeListener(listener);reject(error)});
      });
    }
    const page=await wsiReadPage(state.tab_id);
    if(!wsiInScope(page.source_url,state.origin,state.path_prefixes))throw new Error("页面实际地址超出授权范围");
    const saved=await portalPost(page);
    state=await wsiGetState();if(!state||state.status==="stopped")return;
    state.visited.push(next);state.saved_job_keys=[...(state.saved_job_keys||[]),saved.job_key].filter(Boolean);
    for(const link of page.links||[]){
      const url=wsiNormalizeUrl(link.href,state.origin);
      if(url&&wsiInScope(url,state.origin,state.path_prefixes)&&!state.visited.includes(url)&&!state.queue.includes(url)&&state.queue.length<WSI_MAX_PAGES*10)state.queue.push(url);
    }
    state.current_url=null;state.error=null;state.updated_at=Date.now();
    if(state.visited.length>=state.max_pages||!state.queue.length){state.status="completed";state.completed_at=Date.now();await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);return}
    state.status="queued";await wsiSaveState(state);
    await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.5});
  }catch(error){
    state=await wsiGetState();if(!state)return;
    state.status="paused";state.error=safeText(error.message||error,240);state.updated_at=Date.now();await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);
  }
}
chrome.alarms.onAlarm.addListener(alarm=>{if(alarm.name===WSI_CRAWL_ALARM)wsiProcessNext()});
chrome.runtime.onStartup.addListener(async()=>{const s=await wsiGetState();if(s&&["queued","running"].includes(s.status)){s.status="queued";await wsiSaveState(s);await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.1})}});
chrome.runtime.onInstalled.addListener(async()=>{const s=await wsiGetState();if(s&&["queued","running"].includes(s.status)){s.status="queued";await wsiSaveState(s);await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.1})}});

async function wsiStartCrawl(tabId,maxPages){
  const tab=await chrome.tabs.get(tabId);
  const parsed=new URL(tab.url);
  if(parsed.protocol!=="https:")throw new Error("仅支持 HTTPS 网站");
  const origin=parsed.origin;
  const scope=await portalGetCaptureScope(origin);
  const start=wsiNormalizeUrl(tab.url,origin);
  if(!start||!wsiInScope(start,origin,scope.path_prefixes||[]))throw new Error("当前入口不在已登记的授权路径范围内");
  const old=await wsiGetState();
  if(old&&["queued","running"].includes(old.status))throw new Error("已有采集任务正在运行");
  const state={status:"queued",origin,path_prefixes:scope.path_prefixes||[],tab_id:tabId,original_url:tab.url,queue:[start],visited:[],saved_job_keys:[],max_pages:Math.max(1,Math.min(WSI_MAX_PAGES,Number(maxPages)||10)),created_at:Date.now(),updated_at:Date.now()};
  await wsiSaveState(state);
  await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.1});
  await wsiProcessNext();
  return await wsiGetState();
}
chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  if(message&&message.type==="zhixu-wsi-crawl-start"){
    wsiStartCrawl(message.tab_id,message.max_pages).then(state=>reply({ok:true,state}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-crawl-status"){
    wsiGetState().then(state=>reply({ok:true,state}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-crawl-stop"){
    (async()=>{const state=await wsiGetState();if(state){state.status="stopped";state.updated_at=Date.now();await wsiSaveState(state)}await chrome.alarms.clear(WSI_CRAWL_ALARM);return {ok:true,state}})().then(reply,error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
});
