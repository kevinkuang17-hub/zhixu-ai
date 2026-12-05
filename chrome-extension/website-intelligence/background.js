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
          body:JSON.stringify({page:payload,demo_data_confirmed:true,authorization_confirmed:true,auto_crawl:options.auto_crawl===true,max_pages:options.max_pages,max_depth:options.max_depth})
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
async function captureTabPage(tabId){
  const [response]=await chrome.scripting.executeScript({
    target:{tabId},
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
  const page=response&&response.result;
  if(!page||!page.source_url)throw new Error("页面读取失败");
  return page;
}
function waitForTabComplete(tabId, timeoutMs=18000){
  return new Promise((resolve,reject)=>{
    let settled=false;
    const finish=(error)=>{
      if(settled)return;
      settled=true;
      clearTimeout(timer);
      chrome.tabs.onUpdated.removeListener(listener);
      if(error)reject(error);else resolve();
    };
    const timer=setTimeout(()=>finish(new Error("参考页面加载超时")),timeoutMs);
    const listener=(id,info)=>{if(id===tabId&&info.status==="complete")finish()};
    chrome.tabs.onUpdated.addListener(listener);
  });
}
async function crawlLoggedInSession(tabId, initialPage, maxPages, maxDepth){
  const originalTab=await chrome.tabs.get(tabId);
  const originalUrl=originalTab.url;
  const originalOrigin=new URL(initialPage.source_url).origin;
  if(!originalUrl||new URL(originalUrl).origin!==originalOrigin){
    throw new Error("当前标签页已离开原授权网站，已停止采集");
  }
  const queue=[{page:initialPage,depth:0}];
  const queued=new Set([originalUrl]);
  const visited=new Set();
  const jobKeys=[];
  let savedCount=0;
  try{
    while(queue.length&&savedCount<maxPages){
      const current=queue.shift();
      let page=current.page;
      if(!page){
        const wait=waitForTabComplete(tabId);
        await chrome.tabs.update(tabId,{url:current.url});
        await wait;
        page=await captureTabPage(tabId);
      }
      let pageUrl;
      try{pageUrl=new URL(page.source_url)}catch(_){continue}
      if(pageUrl.protocol!=="https:"||pageUrl.origin!==originalOrigin||visited.has(page.source_url))continue;
      visited.add(page.source_url);
      const saved=await portalPost(page,{auto_crawl:false});
      if(!saved||!saved.job_key)throw new Error("页面保存失败："+safeText(page.source_url,120));
      jobKeys.push(saved.job_key);
      savedCount++;
      if(current.depth>=maxDepth||savedCount>=maxPages)continue;
      for(const raw of (Array.isArray(saved.next_urls)?saved.next_urls:[])){
        let next;
        try{next=new URL(raw);next.hash=""}catch(_){continue}
        const normalized=next.toString();
        if(next.protocol!=="https:"||next.origin!==originalOrigin||visited.has(normalized)||queued.has(normalized))continue;
        if(queued.size>=maxPages*4)break;
        queued.add(normalized);
        queue.push({url:normalized,depth:current.depth+1});
      }
    }
  }finally{
    try{
      const current=await chrome.tabs.get(tabId);
      if(current.url!==originalUrl){
        const wait=waitForTabComplete(tabId);
        await chrome.tabs.update(tabId,{url:originalUrl});
        await wait;
      }
    }catch(_){}
  }
  return {page_count:savedCount,job_keys:jobKeys,remaining_discovered:queue.length};
}
chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  if(message&&message.type==="zhixu-wsi-session-crawl"){
    const maxPages=Number(message.max_pages), maxDepth=Number(message.max_depth);
    if(!Number.isInteger(maxPages)||maxPages<1||maxPages>20||!Number.isInteger(maxDepth)||maxDepth<0||maxDepth>3){
      reply({ok:false,error:"登录态采集限制为 1–20 页、0–3 层"});
      return false;
    }
    crawlLoggedInSession(Number(message.tab_id),message.page,maxPages,maxDepth)
      .then(result=>reply({ok:true,...result}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-upload"){
    portalPost(message.page,{auto_crawl:message.auto_crawl,max_pages:message.max_pages,max_depth:message.max_depth}).then(data=>reply({ok:true,...data}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
});