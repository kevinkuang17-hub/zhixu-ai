const PORTAL="https://portal.aikstar.com";
function safeText(value,max=160){
  return String(value||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").slice(0,max);
}
async function portalPost(page,crawlOptions={}){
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
      args:[page,crawlOptions],
      func:async(payload,options)=>{
        const html=document.documentElement.innerHTML;
        const match=html.match(/const\s+csrf\s*=\s*("(?:\\.|[^"\\])*")\s*;/);
        if(!match)throw new Error("请先在知序 AI 登录管理员账号，并打开网站智能采集中心");
        const csrf=JSON.parse(match[1]);
        const result=await fetch("/api/admin/website-intelligence/browser-captures",{
          method:"POST",credentials:"same-origin",
          headers:{"Content-Type":"application/json","Accept":"application/json","X-CSRF-Token":csrf},
          body:JSON.stringify({page:payload,demo_data_confirmed:true,authorization_confirmed:true,auto_crawl:options.auto_crawl===true,max_pages:options.max_pages,max_depth:options.max_depth,idempotency_key:options.idempotency_key||null})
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


async function wsiReadPage(tabId){
  const [result]=await chrome.scripting.executeScript({target:{tabId},func:async()=>{
    const redact=s=>String(s||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").replace(/\b\d{6,}\b/g,"[redacted-number]").slice(0,160);
    const safeUrl=(raw,asset=false,preserveSpaHash=true)=>{
      try{
        const u=new URL(raw,location.href);
        if(u.protocol!=="https:"||(!asset&&u.origin!==location.origin))return null;
        const sensitive=/password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$)/i;
        [...u.searchParams.keys()].forEach(k=>{if(sensitive.test(k))u.searchParams.delete(k)});
        const normalizePath=path=>path.replace(/\\/(?:\\d{3,}|[0-9a-f]{8}-[0-9a-f-]{27,})(?=\\/|$)/ig,"/{id}");
        if(preserveSpaHash){
          const fragment=u.hash.slice(1);
          const hashbang=fragment.startsWith("!/");
          const route=hashbang?fragment.slice(1):fragment;
          if(route.startsWith("/")&&!route.startsWith("//")){
            const routeUrl=new URL(route,u.origin);
            if(routeUrl.origin!==u.origin||routeUrl.username||routeUrl.password)return null;
            [...routeUrl.searchParams.keys()].forEach(k=>{if(sensitive.test(k))routeUrl.searchParams.delete(k)});
            u.hash=(hashbang?"#!":"#")+normalizePath(routeUrl.pathname)+routeUrl.search;
          }else{
            // Ordinary in-page anchors are not independent SPA route identities.
            u.hash="";
          }
        }else{
          u.hash="";
        }
        u.pathname=normalizePath(u.pathname);
        return u.toString();
      }catch(_){return null}
    };
    const visible=e=>!!(e.getClientRects().length&&getComputedStyle(e).visibility!=="hidden"&&getComputedStyle(e).display!=="none");
    const label=e=>redact(e.getAttribute("aria-label")||e.getAttribute("title")||e.innerText||e.textContent||"");
    const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
    const originalScrollX=window.scrollX,originalScrollY=window.scrollY;
    const root=document.documentElement;
    const originalScrollBehavior=root.style.scrollBehavior;
    const initialHeight=Math.max(root.scrollHeight,document.body?document.body.scrollHeight:0);
    const viewportHeight=Math.max(320,window.innerHeight||768);
    const maxScrollSteps=8;
    const scrollPositions=[];
    let maxScrollY=0,observedHeight=initialHeight;
    try{
      root.style.scrollBehavior="auto";
      window.scrollTo(0,0);
      await delay(160);
      scrollPositions.push(Math.round(window.scrollY));
      for(let step=1;step<=maxScrollSteps;step++){
        observedHeight=Math.max(observedHeight,root.scrollHeight,document.body?document.body.scrollHeight:0);
        const stepSize=Math.max(320,Math.floor(viewportHeight*0.82));
        const targetY=Math.min(12000,Math.max(0,observedHeight-viewportHeight),step*stepSize);
        if(targetY<=maxScrollY)break;
        window.scrollTo(0,targetY);
        await delay(180);
        maxScrollY=Math.max(maxScrollY,Math.round(window.scrollY));
        scrollPositions.push(maxScrollY);
      }
      observedHeight=Math.max(observedHeight,root.scrollHeight,document.body?document.body.scrollHeight:0);
    }finally{
      window.scrollTo(originalScrollX,originalScrollY);
      root.style.scrollBehavior=originalScrollBehavior;
      await delay(80);
    }

    const headings=[...document.querySelectorAll("h1,h2,h3,[role=heading]")].filter(visible).slice(0,100).map(label).filter(Boolean);
    const sections=[...document.querySelectorAll("main,header,nav,aside,section,article,[role=main],[role=region]")].filter(visible).slice(0,100).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",heading:label(e.querySelector("h1,h2,h3,[role=heading]")||e),class_hint:redact(typeof e.className==="string"?e.className:"",80)}));
    const navigation=[...document.querySelectorAll("nav,[role=navigation],header nav,aside nav")].filter(visible).slice(0,30).map(e=>({
      label:label(e.querySelector("h1,h2,h3,[role=heading]")||e),
      links:[...e.querySelectorAll('a[href],[role="link"][href],[role="link"][data-href],[data-href],button[data-route],[role="button"][data-route],[data-to],router-link[to],[routerlink]')]
        .filter(visible).slice(0,60).map(link=>{
          const attributes=["href","data-href","data-route","data-to","routerlink","to"];
          const hrefSource=attributes.find(name=>link.getAttribute(name));
          const href=hrefSource?safeUrl(link.getAttribute(hrefSource)):"";
          return {label:label(link),href,href_source:hrefSource||"unknown"};
        }).filter(item=>item.label||item.href)
    }));
    const dom_elements=[...document.querySelectorAll("form,table,[role=grid],article,[role=article]")].filter(visible).slice(0,120).map(e=>({
      tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",
      class_hint:redact(typeof e.className==="string"?e.className:"",80)
    }));
    const controls=[...document.querySelectorAll("button,[role=button],[role=tab],[aria-haspopup],[aria-controls],[aria-expanded]")].filter(visible).slice(0,150).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",label:label(e),type:e.getAttribute("type")||"",disabled:!!e.disabled,inside_form:!!e.closest("form"),has_popup:!!e.getAttribute("aria-haspopup"),controls:e.getAttribute("aria-controls")||"",expanded:e.getAttribute("aria-expanded")}));
    const dialogCandidates=[...document.querySelectorAll('[role="dialog"],[aria-modal="true"],.modal,[data-radix-dialog-content],[data-state][role="menu"],details')].slice(0,100);
    const dialogs=dialogCandidates.map(e=>{
      const style=getComputedStyle(e),isVisible=visible(e),isDetails=e.tagName.toLowerCase()==="details";
      const state=e.getAttribute("data-state")||e.getAttribute("aria-hidden")||"";
      return {role:e.getAttribute("role")||(isDetails?"disclosure":""),label:redact(e.getAttribute("aria-label")||e.getAttribute("aria-labelledby")||""),heading:label(e.querySelector("h1,h2,h3,h4,[role=heading],summary")||e),modal:e.getAttribute("aria-modal")==="true",visible:isVisible,hidden_attribute:e.hidden||e.getAttribute("aria-hidden")==="true",display_none:style.display==="none",state,expanded:e.getAttribute("aria-expanded")||"",open:isDetails?e.open:null,control_count:e.querySelectorAll("button,[role=button],a[href]").length};
    });
    const tabs=[...document.querySelectorAll('[role="tab"],[data-bs-toggle="tab"],[data-toggle="tab"]')].filter(visible).slice(0,80).map(e=>({label:label(e),role:e.getAttribute("role")||"",selected:e.getAttribute("aria-selected")==="true",controls:e.getAttribute("aria-controls")||e.getAttribute("data-bs-target")||e.getAttribute("href")||""}));
    const tab_panels=[...document.querySelectorAll('[role="tabpanel"],.tab-pane.active,[data-state="active"][role="tabpanel"]')].filter(visible).slice(0,60).map(e=>({label:redact(e.getAttribute("aria-label")||""),labelled_by:e.getAttribute("aria-labelledby")||"",heading:label(e.querySelector("h1,h2,h3,h4,[role=heading]")||e),child_count:e.children.length,text_length:(e.innerText||"").trim().length}));
    const expanded=[...document.querySelectorAll('[aria-expanded="true"]')].filter(visible).slice(0,80).map(e=>({label:label(e),controls:e.getAttribute("aria-controls")||"",role:e.getAttribute("role")||""}));
    // Discover ordinary anchors plus common SPA router attributes without clicking controls.
    // Only normalized same-origin HTTPS destinations are retained by safeUrl().
    const linkSelector='a[href],[role="link"][href],[role="link"][data-href],[data-href],button[data-route],[role="button"][data-route],[data-to],router-link[to],[routerlink]';
    const linkCandidates=[...document.querySelectorAll(linkSelector)].filter(visible).slice(0,400);
    const linkMap=new Map();
    linkCandidates.forEach(e=>{
      const attributes=["href","data-href","data-route","data-to","routerlink","to"];
      const hrefSource=attributes.find(name=>e.getAttribute(name));
      if(!hrefSource)return;
      const href=safeUrl(e.getAttribute(hrefSource));
      if(!href)return;
      if(!linkMap.has(href))linkMap.set(href,{href,label:label(e),href_source:hrefSource});
    });
    const links=[...linkMap.values()].slice(0,250);

    const assetMap=new Map();
    const addAsset=(kind,raw,meta={})=>{
      const url=safeUrl(raw,true,false);if(!url)return;
      const key=kind+"|"+url;
      const assetType=meta.asset_type||(kind==="img"||kind==="srcset_candidate"||kind==="video_poster"||kind==="css_background"?"image":kind==="video"?"video":kind==="audio"?"audio":"resource");
      const componentRef=meta.component_ref||null;
      const existing=assetMap.get(key);
      if(existing){
        existing.reference_count=(existing.reference_count||1)+1;
        if(componentRef&&componentRef.component_id){
          const prior=existing.component_refs.find(item=>item.component_id===componentRef.component_id);
          if(prior)prior.reference_count+=1;
          else if(existing.component_refs.length<12)existing.component_refs.push({...componentRef,reference_count:1});
        }
        return;
      }
      assetMap.set(key,{kind,asset_type:assetType,url,source_page_url:safeUrl(location.href),
        reference_count:1,component_refs:componentRef&&componentRef.component_id?[{...componentRef,reference_count:1}]:[],...meta});
    };
    const srcsetCandidates=raw=>String(raw||"").split(",").slice(0,12).map(item=>item.trim().split(/\s+/)[0]).filter(Boolean);
    const assetElementPath=e=>{
      const parts=[];let node=e;
      while(node&&node.nodeType===1&&node!==document.documentElement&&parts.length<6){
        const tag=node.tagName.toLowerCase();
        let index=1,prev=node.previousElementSibling;
        while(prev){if(prev.tagName===node.tagName)index++;prev=prev.previousElementSibling}
        parts.unshift(tag+":nth-of-type("+index+")");
        node=node.parentElement;
      }
      return parts.join(" > ").slice(0,240);
    };
    const assetContext=e=>{
      const scope=e.closest("figure,section,article,main,header,footer,nav,aside,[role='region'],[role='main'],[role='complementary'],[role='tabpanel'],[role='list'],[role='group'],li")||e.parentElement;
      const heading=scope&&scope.querySelector("h1,h2,h3,h4,h5,h6,[role='heading']");
      const role=scope&&scope.getAttribute("role")||"";
      const componentId=scope?"component-"+assetElementPath(scope):"";
      const componentType=scope?(role||scope.tagName.toLowerCase()):"unknown";
      const componentLabel=redact((scope&&scope.getAttribute("aria-label"))||(heading?label(heading):"")).slice(0,120);
      return {
        element_path:assetElementPath(e),
        parent_tag:scope?scope.tagName.toLowerCase():"",
        parent_role:redact(role),
        parent_heading:redact(heading?label(heading):"").slice(0,120),
        component_ref:componentId?{
          component_id:componentId.slice(0,120),
          component_type:redact(componentType).slice(0,40),
          component_label:componentLabel,
          component_heading:redact(heading?label(heading):"").slice(0,120)
        }:null
      };
    };
    const assetNodes=[...document.querySelectorAll("img,picture source,video,video source,audio,audio source,source")].slice(0,1000);
    let lazyCandidateCount=0;
    assetNodes.forEach(e=>{
      const tag=e.tagName.toLowerCase();
      const lazyAttrs=["data-src","data-original","data-lazy-src","data-srcset"];
      if(lazyAttrs.some(name=>!!e.getAttribute(name)))lazyCandidateCount++;
      const rawCandidates=[e.currentSrc,e.src,e.getAttribute("src"),e.getAttribute("data-src"),e.getAttribute("data-original"),e.getAttribute("data-lazy-src")];
      const parentPicture=!!e.closest("picture"),parentVideo=!!e.closest("video"),parentAudio=!!e.closest("audio");
      const assetType=tag==="img"||parentPicture?"image":tag==="video"||parentVideo?"video":tag==="audio"||parentAudio?"audio":"resource";
      rawCandidates.filter(Boolean).slice(0,6).forEach((raw,index)=>addAsset(tag,raw,{
        asset_type:assetType,
        alt:redact(e.getAttribute("alt")||""),
        source_attribute:index===0?"currentSrc":index===1?"src":(["src","data-src","data-original","data-lazy-src"][Math.max(0,index-2)]||"src"),
        load_status:(tag==="img"?(e.complete?(e.naturalWidth>0?"loaded":"failed"):"pending"):(e.readyState>=2?"loaded":"unknown")),
        visibility_status:visible(e)?"visible":"offscreen_or_hidden",
        in_viewport:(()=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&r.bottom>0&&r.right>0&&r.top<innerHeight&&r.left<innerWidth})(),
        declared_width:Number(e.getAttribute("width"))||null,
        declared_height:Number(e.getAttribute("height"))||null,
        intrinsic_width:Number(e.naturalWidth||e.videoWidth)||null,
        intrinsic_height:Number(e.naturalHeight||e.videoHeight)||null,
        loading_hint:e.getAttribute("loading")||"",
        decoding_hint:e.getAttribute("decoding")||"",
        media_type_hint:e.getAttribute("type")||"",
        ...assetContext(e)
      }));
      const srcset=e.getAttribute("srcset")||e.getAttribute("data-srcset")||"";
      if(srcset){
        srcsetCandidates(srcset).forEach(candidate=>addAsset("srcset_candidate",candidate,{asset_type:assetType==="image"?"image":"resource",srcset:redact(srcset,160),source_attribute:e.hasAttribute("data-srcset")?"data-srcset":"srcset",...assetContext(e)}));
      }
      const poster=e.poster||e.getAttribute("poster")||"";
      if(poster)addAsset("video_poster",poster,{asset_type:"image",source_attribute:"poster",...assetContext(e)});
    });
    [...document.querySelectorAll("svg image[href],svg image[xlink\\:href],link[rel~='icon'],link[rel='preload'],link[rel='stylesheet']")].slice(0,300).forEach(e=>{
      addAsset(e.tagName.toLowerCase(),e.href||e.getAttribute("href")||e.getAttribute("xlink:href")||"",{source_attribute:"href",...assetContext(e)});
    });
    [...document.querySelectorAll("body *")].slice(0,1200).forEach(e=>{
      const bg=getComputedStyle(e).backgroundImage||"";
      for(const match of bg.matchAll(/url\(\s*["']?([^"')]+)["']?\s*\)/g)){
        addAsset("css_background",match[1],{asset_type:"image",element:e.tagName.toLowerCase(),selector_hint:redact(e.id||e.className||"",80),source_attribute:"background-image",...assetContext(e)});
      }
    });
    const asset_metadata=[...assetMap.values()].slice(0,500);
    const style=getComputedStyle(document.body||root);
    const finalHeight=Math.max(root.scrollHeight,document.body?document.body.scrollHeight:0);
    const maxAllowedScroll=Math.min(12000,Math.max(0,observedHeight-viewportHeight));
    return {
      source_url:safeUrl(location.href),title:redact(document.title),
      headings,sections,navigation,dom_elements,controls,dialogs,tabs,tab_panels,expanded,links,asset_metadata,
      viewport:{width:innerWidth,height:innerHeight,device_scale_factor:devicePixelRatio},
      document_height:finalHeight,
      scroll_capture:{
        strategy:"bounded_window_scroll_lazy_load",
        steps:scrollPositions.length,
        positions:scrollPositions.slice(0,9),
        viewport_height:viewportHeight,
        initial_document_height:initialHeight,
        observed_document_height:observedHeight,
        max_scroll_y:maxScrollY,
        restored_scroll_y:Math.round(originalScrollY),
        lazy_candidate_count:lazyCandidateCount,
        asset_count:asset_metadata.length,
        limit_reached:maxScrollY<maxAllowedScroll
      },
      design_tokens:{body_font_family:style.fontFamily,body_font_size:style.fontSize,body_background_color:style.backgroundColor,body_text_color:style.color},
      capture_scope:"visible_semantic_metadata_and_bounded_lazy_load_scroll"
    };
  }});
  if(!result||!result.result||!result.result.source_url)throw new Error("页面结构读取失败");
  return result.result;
}


const WSI_CRAWL_KEY="zhixuWsiCrawlV1";
const WSI_CRAWL_ALARM="zhixuWsiCrawlResume";
const WSI_MAX_PAGES=20;
const WSI_MAX_DEPTH=3;
const WSI_SENSITIVE_KEY=/(password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$))/i;
function wsiHasRecordIdPath(pathname){
  return String(pathname||"/").split("/").some(part=>{
    let decoded="";
    try{decoded=decodeURIComponent(part)}catch(_){return true}
    return /^\d{3,}$/.test(decoded)||/^[0-9a-f]{8}-[0-9a-f-]{27,}$/i.test(decoded);
  });
}
function wsiNormalizeUrl(raw,origin){
  try{
    const u=new URL(raw,origin);
    if(u.protocol!=="https:"||u.origin!==origin||u.username||u.password)return null;
    if(wsiHasRecordIdPath(u.pathname))return null;
    [...u.searchParams.keys()].forEach(key=>{if(WSI_SENSITIVE_KEY.test(key))u.searchParams.delete(key)});
    const fragment=u.hash.slice(1);
    const hashbang=fragment.startsWith("!/");
    const route=hashbang?fragment.slice(1):fragment;
    if(route.startsWith("/")&&!route.startsWith("//")){
      const routeUrl=new URL(route,u.origin);
      if(routeUrl.origin!==origin||routeUrl.username||routeUrl.password||wsiHasRecordIdPath(routeUrl.pathname))return null;
      [...routeUrl.searchParams.keys()].forEach(key=>{if(WSI_SENSITIVE_KEY.test(key))routeUrl.searchParams.delete(key)});
      u.hash=(hashbang?"#!":"#")+routeUrl.pathname+routeUrl.search;
    }else{
      // Ordinary in-page anchors are not separate crawl identities.
      u.hash="";
    }
    return u.toString();
  }catch(_){return null}
}
function wsiInScope(url,origin,prefixes){
  try{const u=new URL(url);if(u.origin!==origin)return false;return (prefixes||[]).some(prefix=>{const p=String(prefix||"/");return p==="/"||u.pathname===p||u.pathname.startsWith(p.endsWith("/")?p:p+"/")})}catch(_){return false}
}
async function wsiSaveState(state){await chrome.storage.local.set({[WSI_CRAWL_KEY]:state})}
async function wsiGetState(){const data=await chrome.storage.local.get(WSI_CRAWL_KEY);return data[WSI_CRAWL_KEY]||null}
function wsiNewCaptureKey(){if(crypto.randomUUID)return crypto.randomUUID().replace(/-/g,"").toUpperCase();const bytes=new Uint8Array(16);crypto.getRandomValues(bytes);return Array.from(bytes,b=>b.toString(16).padStart(2,"0")).join("").toUpperCase()}
function wsiWaitForTabComplete(tabId,timeoutMs=25000){
  return new Promise((resolve,reject)=>{
    let settled=false;const finish=error=>{if(settled)return;settled=true;clearTimeout(timer);chrome.tabs.onUpdated.removeListener(listener);error?reject(error):resolve()};
    const timer=setTimeout(()=>finish(new Error("页面加载超时")),timeoutMs);
    const listener=(id,info)=>{if(id===tabId&&info.status==="complete")finish()};
    chrome.tabs.onUpdated.addListener(listener);chrome.tabs.get(tabId).then(tab=>{if(tab.status==="complete")finish()}).catch(()=>{});
  });
}
async function wsiWaitForTabUrl(tabId,expectedUrl,origin,timeoutMs=30000){
  const deadline=Date.now()+timeoutMs;
  let matchedSince=0;
  while(Date.now()<deadline){
    const tab=await chrome.tabs.get(tabId);
    const matches=tab.status==="complete"&&tab.url&&wsiNormalizeUrl(tab.url,origin)===expectedUrl;
    if(matches){
      if(!matchedSince)matchedSince=Date.now();
      // Same-document SPA/hash navigation does not reliably emit a new "complete" event.
      // Require the expected route to remain active briefly so the client router can render it.
      if(Date.now()-matchedSince>=1200)return;
    }else{
      matchedSince=0;
    }
    await new Promise(resolve=>setTimeout(resolve,250));
  }
  throw new Error("页面路由切换或客户端渲染等待超时");
}
async function wsiRestoreOriginalTab(state){
  try{
    const tab=await chrome.tabs.get(state.tab_id);
    if(tab.url!==state.original_url){
      await chrome.tabs.update(state.tab_id,{url:state.original_url,active:false});
      const expected=wsiNormalizeUrl(state.original_url,state.origin);
      if(expected)await wsiWaitForTabUrl(state.tab_id,expected,state.origin);
      else await wsiWaitForTabComplete(state.tab_id);
    }
  }catch(_){}
}
async function wsiScheduleResume(){await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.5,periodInMinutes:0.5})}
async function wsiProcessNext(){
  let state=await wsiGetState();if(!state||!["queued","running"].includes(state.status))return;
  if(state.demo_data_confirmed!==true||state.authorization_confirmed!==true){state.status="paused";state.processing_until=0;state.error="继续采集前需要重新确认授权与演示数据范围。";await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);return;}
  if(Number(state.processing_until||0)>Date.now())return;
  state.processing_until=Date.now()+180000;state.status="running";
  let next=null;
  while(state.queue.length&&!next){
    const item=state.queue.shift(),candidate=typeof item==="string"?{url:item,depth:0}:item;
    if(candidate&&candidate.url&&!state.visited.includes(candidate.url)&&wsiInScope(candidate.url,state.origin,state.path_prefixes))next=candidate;
  }
  if(!next){state.status="completed";state.completed_at=Date.now();state.current_url=null;state.processing_until=0;await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);await wsiRestoreOriginalTab(state);return}
  state.current_url=next.url;state.current_depth=next.depth;state.updated_at=Date.now();
  if(!state.current_capture_key)state.current_capture_key=wsiNewCaptureKey();
  await wsiSaveState(state);
  try{
    const tab=await chrome.tabs.get(state.tab_id);
    if(!tab||!tab.url||new URL(tab.url).origin!==state.origin)throw new Error("原浏览器标签已关闭或离开授权网站");
    if(wsiNormalizeUrl(tab.url,state.origin)!==next.url){await chrome.tabs.update(state.tab_id,{url:next.url,active:false});await wsiWaitForTabUrl(state.tab_id,next.url,state.origin)}
    const page=await wsiReadPage(state.tab_id);
    if(!wsiInScope(page.source_url,state.origin,state.path_prefixes))throw new Error("页面实际地址超出授权范围");
    const saved=await portalPost(page,{idempotency_key:state.current_capture_key});
    state=await wsiGetState();if(!state||state.status==="stopped")return;
    state.visited.push(next.url);state.saved_job_keys=[...(state.saved_job_keys||[]),saved.job_key].filter(Boolean);
    const navigationRoutes=(page.navigation||[]).flatMap(item=>Array.isArray(item&&item.links)?item.links:[]);
    const discovered=[...(Array.isArray(saved.next_urls)?saved.next_urls:[]),...(page.links||[]),...navigationRoutes]
      .map(link=>link&&typeof link==="object"?link.href:link).filter(Boolean);
    for(const raw of discovered){
      const url=wsiNormalizeUrl(typeof raw==="string"?raw:raw&&raw.href,state.origin),depth=Number(next.depth||0)+1;
      if(url&&depth<=state.max_depth&&wsiInScope(url,state.origin,state.path_prefixes)&&!state.visited.includes(url)&&!state.queue.some(item=>(typeof item==="string"?item:item.url)===url)&&state.queue.length<WSI_MAX_PAGES*10)state.queue.push({url,depth});
    }
    state.current_url=null;state.current_depth=null;state.current_capture_key=null;state.processing_until=0;state.error=null;state.updated_at=Date.now();
    if(state.visited.length>=state.max_pages||!state.queue.length){state.status="completed";state.completed_at=Date.now();await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);await wsiRestoreOriginalTab(state);return}
    state.status="queued";await wsiSaveState(state);
  }catch(error){
    state=await wsiGetState();if(!state||state.status==="stopped")return;
    state.status="paused";state.error=safeText(error.message||error,240);state.processing_until=0;state.updated_at=Date.now();await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);
  }
}
async function wsiStartCrawl(tabId,maxPages,maxDepth,consent){
  if(!consent||consent.demo_data_confirmed!==true||consent.authorization_confirmed!==true)throw new Error("请先确认网站访问授权与演示数据范围");
  const tab=await chrome.tabs.get(tabId),parsed=new URL(tab.url);
  if(parsed.protocol!=="https:")throw new Error("仅支持 HTTPS 网站");
  const origin=parsed.origin,scope=await portalGetCaptureScope(origin),start=wsiNormalizeUrl(tab.url,origin);
  if(!start||!wsiInScope(start,origin,scope.path_prefixes||[]))throw new Error("当前入口不在已登记的授权路径范围内");
  const old=await wsiGetState();if(old&&["queued","running"].includes(old.status))throw new Error("已有采集任务正在运行");
  const pages=Math.max(1,Math.min(WSI_MAX_PAGES,Number(maxPages)||10)),depth=Math.max(0,Math.min(WSI_MAX_DEPTH,Number(maxDepth)||0));
  const state={status:"queued",origin,path_prefixes:scope.path_prefixes||[],demo_data_confirmed:true,authorization_confirmed:true,consent_at:Date.now(),tab_id:tabId,original_url:tab.url,queue:[{url:start,depth:0}],visited:[],saved_job_keys:[],max_pages:pages,max_depth:depth,current_url:null,current_depth:null,current_capture_key:null,processing_until:0,created_at:Date.now(),updated_at:Date.now()};
  await wsiSaveState(state);await wsiScheduleResume();await wsiProcessNext();return await wsiGetState();
}
async function wsiResumeCrawl(tabId,consent){
  if(!consent||consent.demo_data_confirmed!==true||consent.authorization_confirmed!==true)throw new Error("继续前请重新确认网站访问授权与演示数据范围");
  let state=await wsiGetState();if(!state||!["paused","queued","running"].includes(state.status))throw new Error("没有可继续的后台采集任务");
  const tab=await chrome.tabs.get(tabId),activeUrl=tab.url&&wsiNormalizeUrl(tab.url,state.origin);if(!activeUrl||!wsiInScope(activeUrl,state.origin,state.path_prefixes))throw new Error("请先打开原授权网站的已授权路径页面，再继续采集");
  if(state.current_url&&!state.visited.includes(state.current_url)&&!state.queue.some(item=>(typeof item==="string"?item:item.url)===state.current_url))state.queue.unshift({url:state.current_url,depth:Number(state.current_depth||0)});
  state.tab_id=tabId;state.status="queued";state.demo_data_confirmed=true;state.authorization_confirmed=true;state.consent_at=Date.now();state.processing_until=0;state.error=null;state.updated_at=Date.now();
  await wsiSaveState(state);await wsiScheduleResume();await wsiProcessNext();return await wsiGetState();
}
async function wsiRecoverAfterLifecycle(){
  let state=await wsiGetState();if(!state||!["queued","running"].includes(state.status))return;
  const tabs=await chrome.tabs.query({}),exact=tabs.find(tab=>tab.url&&(tab.url===state.current_url||tab.url===state.original_url)),candidates=tabs.filter(tab=>{const url=tab.url&&wsiNormalizeUrl(tab.url,state.origin);return url&&wsiInScope(url,state.origin,state.path_prefixes)}),match=exact||(candidates.length===1?candidates[0]:null);
  if(!match){state.status="paused";state.processing_until=0;state.error="浏览器恢复后未找到原采集标签页。请打开原授权网站页面，再点击继续采集。";state.updated_at=Date.now();await wsiSaveState(state);await chrome.alarms.clear(WSI_CRAWL_ALARM);return}
  state.tab_id=match.id;state.status="queued";state.processing_until=0;state.updated_at=Date.now();
  if(state.current_url&&!state.visited.includes(state.current_url)&&!state.queue.some(item=>(typeof item==="string"?item:item.url)===state.current_url))state.queue.unshift({url:state.current_url,depth:Number(state.current_depth||0)});
  await wsiSaveState(state);await wsiScheduleResume();
}
chrome.alarms.onAlarm.addListener(alarm=>{if(alarm.name===WSI_CRAWL_ALARM)wsiProcessNext()});
chrome.runtime.onStartup.addListener(()=>wsiRecoverAfterLifecycle());
chrome.runtime.onInstalled.addListener(()=>wsiRecoverAfterLifecycle());
chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  if(message&&message.type==="zhixu-wsi-capture-current"){
    (async()=>{
      if(message.demo_data_confirmed!==true||message.authorization_confirmed!==true)throw new Error("请先确认网站访问授权与演示数据范围");
      const tabId=Number(message.tab_id),tab=await chrome.tabs.get(tabId);
      if(!tab.url||new URL(tab.url).protocol!=="https:")throw new Error("仅支持 HTTPS 当前页面");
      const page=await wsiReadPage(tabId);
      if(!page||!page.source_url||new URL(page.source_url).origin!==new URL(tab.url).origin)throw new Error("页面实际地址发生变化，已停止采集");
      const autoCrawl=message.auto_crawl===true;
      const maxPages=Number(message.max_pages),maxDepth=Number(message.max_depth);
      if(autoCrawl&&(!Number.isInteger(maxPages)||maxPages<1||maxPages>100||!Number.isInteger(maxDepth)||maxDepth<0||maxDepth>5))throw new Error("公开页面 Worker 限制为 1–100 页、0–5 层");
      return await portalPost(page,{auto_crawl:autoCrawl,max_pages:maxPages,max_depth:maxDepth});
    })().then(data=>reply({ok:true,...data}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-crawl-start"){wsiStartCrawl(Number(message.tab_id),message.max_pages,message.max_depth,{demo_data_confirmed:message.demo_data_confirmed,authorization_confirmed:message.authorization_confirmed}).then(state=>reply({ok:true,state}),error=>reply({ok:false,error:safeText(error.message||error,240)}));return true}
  if(message&&message.type==="zhixu-wsi-crawl-status"){wsiGetState().then(state=>reply({ok:true,state}),error=>reply({ok:false,error:safeText(error.message||error,240)}));return true}
  if(message&&message.type==="zhixu-wsi-crawl-stop"){(async()=>{const state=await wsiGetState();if(state){state.status="stopped";state.processing_until=0;state.updated_at=Date.now();await wsiSaveState(state)}await chrome.alarms.clear(WSI_CRAWL_ALARM);return {ok:true,state}})().then(reply,error=>reply({ok:false,error:safeText(error.message||error,240)}));return true}
  if(message&&message.type==="zhixu-wsi-crawl-resume"){wsiResumeCrawl(Number(message.tab_id),{demo_data_confirmed:message.demo_data_confirmed,authorization_confirmed:message.authorization_confirmed}).then(state=>reply({ok:true,state}),error=>reply({ok:false,error:safeText(error.message||error,240)}));return true}
});

chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  if(message&&message.type==="zhixu-wsi-scope"){
    portalGetCaptureScope(String(message.origin||"")).then(scope=>reply({ok:true,...scope}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
});
