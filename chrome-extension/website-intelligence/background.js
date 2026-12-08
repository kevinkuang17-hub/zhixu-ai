const PORTAL="https://portal.aikstar.com";
let wsiCachedCsrf="";
function safeText(value,max=160){
  return String(value||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").slice(0,max);
}
function wsiNormalizeMatchUrl(raw){
  try{
    const u=new URL(raw);
    const cleanPath=u.pathname.length>1?u.pathname.replace(/\/+$/,""):u.pathname;
    const hash=(u.hash.startsWith("#/")||u.hash.startsWith("#!/"))?u.hash:"";
    return u.origin+cleanPath+hash;
  }catch(_){return String(raw||"");}
}
async function wsiGetPortalCsrf(forceRefresh=false){
  if(wsiCachedCsrf&&!forceRefresh)return wsiCachedCsrf;
  try{
    const resp=await fetch(PORTAL+"/admin/website-intelligence",{
      method:"GET",credentials:"include",headers:{"Accept":"text/html"}
    });
    if(resp&&resp.ok&&typeof resp.text==="function"){
      const html=await resp.text();
      const match=html.match(/const\s+csrf\s*=\s*("(?:\\.|[^"\\])*")\s*;/);
      if(match){
        wsiCachedCsrf=JSON.parse(match[1]);
        return wsiCachedCsrf;
      }
      throw new Error("请先在知序 AI 登录管理员账号，并打开网站智能采集中心");
    }
  }catch(err){
    if(typeof document!=="undefined"&&document&&document.documentElement){
      const html=String(document.documentElement.innerHTML||"");
      const match=html.match(/const\s+csrf\s*=\s*("(?:\\.|[^"\\])*")\s*;/);
      if(match){
        wsiCachedCsrf=JSON.parse(match[1]);
        return wsiCachedCsrf;
      }
    }
    throw err;
  }
  throw new Error("请先在知序 AI 登录管理员账号");
}
async function wsiPortalFetchJson(path,options={}){
  for(let attempt=0;attempt<2;attempt++){
    const csrf=await wsiGetPortalCsrf(attempt>0);
    const headers=Object.assign({"Accept":"application/json","X-CSRF-Token":csrf},options.headers||{});
    const result=await fetch(PORTAL+path,{
      method:options.method||"GET",
      credentials:"include",
      headers,
      body:options.body
    });
    let body={};try{body=await result.json();}catch(_){}
    if((result.status===400||result.status===403)&&attempt===0&&/csrf/i.test(String(body.error||""))){
      wsiCachedCsrf="";
      continue;
    }
    if(!result.ok||!body.ok)throw new Error(body.error||("HTTP "+result.status));
    return body;
  }
  throw new Error("知序 AI 后台请求失败");
}
async function portalPost(page,crawlOptions={}){
  return await wsiPortalFetchJson("/api/admin/website-intelligence/browser-captures",{
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify({
      page,demo_data_confirmed:true,authorization_confirmed:true,
      idempotency_key:crawlOptions.idempotency_key||null,
      task_key:crawlOptions.task_key||null
    })
  });
}
async function portalClaimBrowserTask(crawlGroup){
  const url=(!crawlGroup||crawlGroup==="auto")
    ? "/api/admin/website-intelligence/browser-capture-tasks/next?mode=auto"
    : "/api/admin/website-intelligence/browser-capture-tasks/next?crawl_group="+encodeURIComponent(crawlGroup);
  return await wsiPortalFetchJson(url,{method:"GET"});
}
async function portalRenewBrowserTask(task){
  return await wsiPortalFetchJson("/api/admin/website-intelligence/browser-capture-tasks/"+encodeURIComponent(task.job_key)+"/renew",{
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify({crawl_group:task.crawl_group})
  });
}
async function portalGetCaptureScope(origin){
  return await wsiPortalFetchJson("/api/admin/website-intelligence/browser-capture-scope?origin="+encodeURIComponent(origin),{method:"GET"});
}


function wsiSameRootDomain(aOrigin,bOrigin){
  try{
    const aHost=new URL(aOrigin).hostname.toLowerCase();
    const bHost=new URL(bOrigin).hostname.toLowerCase();
    if(aHost===bHost)return true;
    const aParts=aHost.split("."),bParts=bHost.split(".");
    if(aParts.length<2||bParts.length<2)return false;
    return aParts.slice(-2).join(".")===bParts.slice(-2).join(".");
  }catch(_){return false;}
}
async function wsiProbeSafeViews(tabId){
  const results=await chrome.scripting.executeScript({target:{tabId,allFrames:true},func:async()=>{
    const redact=s=>String(s||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").replace(/\b\d{6,}\b/g,"[redacted-number]").slice(0,160);
    const visible=e=>!!(e&&e.getClientRects&&e.getClientRects().length&&getComputedStyle(e).visibility!=="hidden"&&getComputedStyle(e).display!=="none");
    const label=e=>redact(e.getAttribute("aria-label")||e.getAttribute("title")||e.innerText||e.textContent||"").trim();
    const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
    const safeUrl=(raw,asset=false)=>{
      try{
        const u=new URL(raw,location.href);
        if(u.protocol!=="https:"||(!asset&&u.origin!==location.origin))return null;
        const sensitive=/password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$)/i;
        [...u.searchParams.keys()].forEach(k=>{if(sensitive.test(k))u.searchParams.delete(k)});
        u.hash="";
        return u.toString();
      }catch(_){return null;}
    };
    const DENY=/购买|下单|支付|兑换|提交|保存|发布|删除|移除|清空|退出|注销|登录|注册|授权|绑定|解绑|发送|上传|下载|导出|重置|修改密码|确认|确定|完成|撤回|撤销|PK|挑战|加分|扣分|点赞|收藏|关注|评论|发帖|邀请|批量|快速操作|刷新|锁定|全屏|分享|客服|buy|purchase|pay|redeem|submit|save|publish|delete|remove|logout|sign out|login|reset|confirm|send|upload|challenge|revoke/i;
    const ALLOW=/周边|图鉴|小卖部|商店|商城|排行|榜单|记录|档案|成长|花名册|规则|设置|概览|总览|详情|预览|介绍|说明|领养|装扮|房间|背包|任务|勋章|成就|学生|小组|座次|班干部|投票|周期|奖励|大屏|极速|tabs?|overview|ranking|leaderboard|archive|profile|gallery|shop|store|history|records?|rules?|roster/i;
    const closeVisibleModal=async()=>{
      const closeSel='[aria-label*="关闭"],[aria-label*="Close"],[aria-label*="close"],.ant-modal-close,.el-dialog__headerbtn,.modal .btn-close,button[class*="close"]';
      let closeBtns=[...document.querySelectorAll(closeSel)].filter(visible);
      if(!closeBtns.length){
        closeBtns=[...document.querySelectorAll('button,[role="button"]')].filter(visible).filter(b=>/^(关闭|关闭.{0,6}|取消|×|✕|Close)$/i.test(label(b)));
      }
      if(closeBtns.length){
        const btn=closeBtns[closeBtns.length-1];
        if(typeof btn.click==="function")btn.click();
        await delay(280);
        return;
      }
      document.dispatchEvent(new KeyboardEvent("keydown",{key:"Escape",code:"Escape",keyCode:27,bubbles:true}));
      await delay(220);
    };
    const snapshot=()=>{
      const headings=[...document.querySelectorAll("h1,h2,h3,h4,[role=heading]")].filter(visible).map(label).filter(Boolean);
      const controls=[...document.querySelectorAll("button,[role=button],[role=tab]")].filter(visible).map(label).filter(Boolean);
      const dialogs=[...document.querySelectorAll('[role="dialog"],[aria-modal="true"],.modal,[class*="modal"],[class*="drawer"],[class*="dialog"]')].filter(visible).map(d=>label(d.querySelector("h1,h2,h3,h4,[role=heading]")||d)).filter(Boolean);
      const links=[...document.querySelectorAll("a[href]")].filter(visible).map(a=>({href:safeUrl(a.getAttribute("href")),label:label(a),href_source:"probed_view"})).filter(x=>x.href);
      const assets=[...document.querySelectorAll("img")].filter(visible).map(img=>({kind:"img",asset_type:"image",url:safeUrl(img.currentSrc||img.src,true),alt:redact(img.getAttribute("alt")||""),intrinsic_width:Number(img.naturalWidth)||null,intrinsic_height:Number(img.naturalHeight)||null,source_attribute:"probed_view"})).filter(x=>x.url);
      return {headings:new Set(headings),controls:new Set(controls),dialogs:new Set(dialogs),links,assets};
    };
    const base=snapshot();
    const candidates=[...document.querySelectorAll('[role="tab"],[data-bs-toggle="tab"],[data-toggle="tab"],[aria-expanded="false"][aria-controls],details:not([open])>summary,button,[role="button"]')]
      .filter(visible)
      .filter(el=>{
        if(el.disabled||el.getAttribute("aria-disabled")==="true")return false;
        if((el.getAttribute("type")||"").toLowerCase()==="submit")return false;
        if(el.closest("form"))return false;
        const txt=label(el);
        if(!txt||txt.length>40||DENY.test(txt))return false;
        const role=el.getAttribute("role")||"";
        if(role==="tab"||el.hasAttribute("data-bs-toggle")||el.hasAttribute("aria-controls")||el.tagName==="SUMMARY")return true;
        return ALLOW.test(txt);
      });
    const seenLabels=new Set();
    const chosen=[];
    for(const el of candidates){
      const txt=label(el);
      if(seenLabels.has(txt))continue;
      seenLabels.add(txt);
      chosen.push({el,label:txt,role:el.getAttribute("role")||el.tagName.toLowerCase()});
      if(chosen.length>=14)break;
    }
    const states=[];
    const discoveredLinks=new Map();
    const discoveredAssets=new Map();
    for(const item of chosen){
      if(!document.contains(item.el)||!visible(item.el))continue;
      const beforeUrl=safeUrl(location.href)||"";
      try{
        if(typeof item.el.click==="function")item.el.click();
        await delay(650);
        const after=snapshot();
        const newHeadings=[...after.headings].filter(h=>!base.headings.has(h)).slice(0,25);
        const newControls=[...after.controls].filter(c=>!base.controls.has(c)).slice(0,40);
        const newDialogs=[...after.dialogs].filter(d=>!base.dialogs.has(d)).slice(0,12);
        const newLinks=[];
        after.links.forEach(l=>{if(!discoveredLinks.has(l.href)){discoveredLinks.set(l.href,l);newLinks.push(l);}});
        const newAssets=[];
        after.assets.forEach(a=>{if(!discoveredAssets.has(a.url)){discoveredAssets.set(a.url,a);newAssets.push(a);}});
        states.push({
          trigger_label:item.label,
          trigger_role:item.role,
          before_url:beforeUrl,
          after_url:safeUrl(location.href)||beforeUrl,
          new_headings:newHeadings,
          new_controls:newControls,
          new_dialogs:newDialogs,
          new_links_count:newLinks.length,
          new_assets_count:newAssets.length
        });
        if(newDialogs.length>0||newHeadings.length>0||newControls.length>0){
          await closeVisibleModal();
        }
      }catch(_){}
    }
    return {
      frame_origin:location.origin,
      states:states.slice(0,20),
      discovered_links:[...discoveredLinks.values()].slice(0,100),
      discovered_assets:[...discoveredAssets.values()].slice(0,150)
    };
  }});
  const list=Array.isArray(results)?results:[];
  const mainEntry=list.find(r=>r&&r.frameId===0)||list[0];
  const mainOrigin=mainEntry&&mainEntry.result&&mainEntry.result.frame_origin||"";
  const allStates=[];
  const linkMap=new Map();
  const assetMap=new Map();
  // Prioritize sub-frame (iframe) states first so embedded app modals aren't crowded out by outer shell buttons.
  // All sub-frames live inside the already-authorized tab (including cross-domain, srcdoc, or blob embedded apps).
  const ordered=list.filter(r=>r&&r.result&&Array.isArray(r.result.states))
    .sort((a,b)=>((a.frameId||0)===0?1:0)-((b.frameId||0)===0?1:0));
  ordered.forEach(entry=>{
    const res=entry.result;
    (res.states||[]).forEach(st=>{if(allStates.length<20)allStates.push(st);});
    (res.discovered_links||[]).forEach(l=>{if(l&&l.href&&!linkMap.has(l.href))linkMap.set(l.href,l);});
    (res.discovered_assets||[]).forEach(a=>{if(a&&a.url&&!assetMap.has(a.url))assetMap.set(a.url,a);});
  });
  return {
    states:allStates,
    discovered_links:[...linkMap.values()].slice(0,100),
    discovered_assets:[...assetMap.values()].slice(0,150)
  };
}
function wsiMergeProbedEvidence(page,probed){
  if(!page||!probed)return page;
  if(Array.isArray(probed.states)&&probed.states.length){
    page.interaction_states=probed.states.slice(0,20);
  }
  const existingLinks=new Set((page.links||[]).map(x=>x&&x.href).filter(Boolean));
  (probed.discovered_links||[]).forEach(l=>{
    if(l&&l.href&&!existingLinks.has(l.href)&&(page.links||[]).length<250){
      existingLinks.add(l.href);
      page.links.push(l);
    }
  });
  const existingAssets=new Set((page.asset_metadata||[]).map(x=>x&&x.url).filter(Boolean));
  (probed.discovered_assets||[]).forEach(a=>{
    if(a&&a.url&&!existingAssets.has(a.url)&&(page.asset_metadata||[]).length<500){
      existingAssets.add(a.url);
      page.asset_metadata.push({...a,source_page_url:page.source_url,reference_count:1,component_refs:[]});
    }
  });
  return page;
}


async function wsiReadPage(tabId){
  const results=await chrome.scripting.executeScript({target:{tabId,allFrames:true},func:async()=>{
    const redact=s=>String(s||"").replace(/[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}/gi,"[redacted-email]").replace(/(?<!\w)\+?\d[\d ()-]{7,}\d(?!\w)/g,"[redacted-phone]").replace(/\b\d{6,}\b/g,"[redacted-number]").slice(0,160);
    const safeUrl=(raw,asset=false,preserveSpaHash=true)=>{
      try{
        const u=new URL(raw,location.href);
        if(u.protocol!=="https:"||(!asset&&u.origin!==location.origin))return null;
        const sensitive=/password|token|secret|authorization|cookie|session|email|phone|student|parent|teacher|user|account|csrf|credential|(^id$|_id$)/i;
        [...u.searchParams.keys()].forEach(k=>{if(sensitive.test(k))u.searchParams.delete(k)});
        const normalizePath=path=>path.replace(/\/(?:\d{3,}|[0-9a-f]{8}-[0-9a-f-]{27,})(?=\/|$)/ig,"/{id}");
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
    const sections=[...document.querySelectorAll("main,header,nav,aside,section,article,[role=main],[role=region]")].filter(visible).slice(0,92).map(e=>({tag:e.tagName.toLowerCase(),role:e.getAttribute("role")||"",heading:label(e.querySelector("h1,h2,h3,[role=heading]")||e),class_hint:redact(typeof e.className==="string"?e.className:"",80)}));
    [...document.querySelectorAll("iframe")].filter(visible).slice(0,8).forEach(e=>{
      const src=safeUrl(e.getAttribute("src")||e.src||"",true,false);
      const hint=src||(e.hasAttribute("srcdoc")?"srcdoc":redact(e.getAttribute("src")||"",80));
      sections.push({tag:"iframe",role:"embedded_frame",heading:redact(e.getAttribute("title")||e.getAttribute("name")||hint||"iframe",80),class_hint:hint});
    });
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
    const visibleDomElements=[...document.querySelectorAll("body *")].filter(visible).slice(0,180);
    const visibleDomIndex=new Map(visibleDomElements.map((element,index)=>[element,index]));
    const dom_elements=visibleDomElements.map((e,index)=>{
      const style=getComputedStyle(e),rect=e.getBoundingClientRect();
      const role=e.getAttribute("role")||"";
      const interactive=["button","tab","menuitem","link"].includes(role)||
        e.hasAttribute("onclick")||e.hasAttribute("tabindex")||
        ["pointer","grab"].includes(style.cursor);
      const parent=visibleDomIndex.has(e.parentElement)?visibleDomIndex.get(e.parentElement):-1;
      return {
        node_index:index,parent_index:parent,
        tag:e.tagName.toLowerCase(),role,
        text:redact([...e.childNodes].filter(n=>n.nodeType===Node.TEXT_NODE).map(n=>n.nodeValue||"").join(" ")),
        label:redact(e.getAttribute("aria-label")||e.getAttribute("title")||""),
        class_hint:redact(typeof e.className==="string"?e.className:"",80),
        interactive,
        bounds:{x:Math.round(rect.x),y:Math.round(rect.y),width:Math.round(rect.width),height:Math.round(rect.height)},
        layout:{
          display:style.display,position:style.position,flex_direction:style.flexDirection,
          flex_wrap:style.flexWrap,grid_template_columns:style.gridTemplateColumns,
          grid_template_rows:style.gridTemplateRows,gap:style.gap,padding:style.padding,
          margin:style.margin,align_items:style.alignItems,
          justify_content:style.justifyContent,overflow:style.overflow
        },
        visual:{
          color:style.color,background_color:style.backgroundColor,
          font_family:style.fontFamily,font_size:style.fontSize,font_weight:style.fontWeight,
          line_height:style.lineHeight,border_radius:style.borderRadius,
          border:style.border,box_shadow:style.boxShadow
        }
      };
    });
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
    // Passively collect prefetched/preloaded same-origin document routes (e.g. Next.js SPA routes) without clicking.
    [...document.querySelectorAll('link[rel="prefetch"][href],link[rel="preload"][as="document"][href]')].slice(0,80).forEach(e=>{
      const href=safeUrl(e.getAttribute("href"));
      if(!href||linkMap.has(href))return;
      linkMap.set(href,{href,label:"",href_source:"link_prefetch"});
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
  const list=Array.isArray(results)?results:[];
  const mainEntry=list.find(r=>r&&r.frameId===0)||list[0];
  if(!mainEntry||!mainEntry.result||!mainEntry.result.source_url)throw new Error("页面结构读取失败");
  const mainPage=mainEntry.result;
  // Include all meaningful embedded sub-frames inside this authorized tab (cross-domain, srcdoc, or blob apps).
  const subPages=list
    .filter(r=>r&&r!==mainEntry&&r.result&&(
      (Array.isArray(r.result.controls)&&r.result.controls.length>0)||
      (Array.isArray(r.result.headings)&&r.result.headings.length>0)||
      (Array.isArray(r.result.dom_elements)&&r.result.dom_elements.length>8)||
      (Array.isArray(r.result.asset_metadata)&&r.result.asset_metadata.length>0)
    ))
    .map(r=>r.result);
  if(subPages.length){
    const mergeSubFirst=(mainItems,subItems,limit,keyFn)=>{
      const out=[];
      const seen=new Set();
      const addAll=arr=>(arr||[]).forEach(item=>{
        const k=keyFn(item);
        if(out.length<limit&&k&&!seen.has(k)){seen.add(k);out.push(item);}
      });
      addAll(subItems);
      addAll(mainItems);
      return out;
    };
    subPages.forEach(sub=>{
      mainPage.headings=mergeSubFirst(mainPage.headings,sub.headings,100,x=>String(x||""));
      mainPage.sections=mergeSubFirst(mainPage.sections,sub.sections,100,x=>JSON.stringify([x&&x.tag,x&&x.heading,x&&x.class_hint]));
      mainPage.navigation=mergeSubFirst(mainPage.navigation,sub.navigation,30,x=>String(x&&x.label||""));
      mainPage.controls=mergeSubFirst(mainPage.controls,sub.controls,150,x=>String((x&&x.tag)+"|"+(x&&x.label)));
      mainPage.dialogs=mergeSubFirst(mainPage.dialogs,sub.dialogs,100,x=>String((x&&x.role)+"|"+(x&&x.heading)));
      mainPage.tabs=mergeSubFirst(mainPage.tabs,sub.tabs,80,x=>String(x&&x.label||""));
      mainPage.tab_panels=mergeSubFirst(mainPage.tab_panels,sub.tab_panels,60,x=>String(x&&x.heading||""));
      mainPage.expanded=mergeSubFirst(mainPage.expanded,sub.expanded,80,x=>String(x&&x.label||""));
      mainPage.links=mergeSubFirst(mainPage.links,sub.links,250,x=>String(x&&x.href||""));
      mainPage.asset_metadata=mergeSubFirst(mainPage.asset_metadata,sub.asset_metadata,500,x=>String((x&&x.kind)+"|"+(x&&x.url)));
      if(Array.isArray(sub.dom_elements)&&sub.dom_elements.length>(mainPage.controls||[]).length){
        mainPage.dom_elements=sub.dom_elements.slice(0,180);
        if(sub.design_tokens)mainPage.design_tokens=sub.design_tokens;
      }
    });
  }
  return mainPage;
}



const WSI_CRAWL_STATE_KEY="zhixuWsiAuthenticatedCrawl";
const WSI_CRAWL_ALARM="zhixu-wsi-authenticated-crawl";
const WSI_AUTO_DISPATCH_KEY="zhixuWsiAutoDispatch";
const WSI_AUTO_DISPATCH_ALARM="zhixu-wsi-auto-dispatch";
let wsiCrawlProcessing=false;
let wsiAutoDispatchProcessing=false;

function wsiPathAllowed(path,prefixes){
  return (prefixes||[]).some(prefix=>prefix==="/"||path===prefix||path.startsWith(prefix.endsWith("/")?prefix:prefix+"/"));
}
function wsiUrlAllowed(raw,scope){
  try{
    const url=new URL(raw);
    return url.protocol==="https:"&&url.origin===scope.origin&&wsiPathAllowed(url.pathname,scope.path_prefixes);
  }catch(_){return false;}
}
function wsiWaitForTab(tabId,expectedUrl,timeoutMs=30000){
  return new Promise((resolve,reject)=>{
    let settled=false,lastUrl="",stableSince=0,pollTimer=null;
    const cleanup=()=>{
      clearTimeout(timeoutTimer);
      if(pollTimer!==null)clearTimeout(pollTimer);
      chrome.tabs.onUpdated.removeListener(listener);
    };
    const finish=error=>{
      if(settled)return;
      settled=true;
      cleanup();
      error?reject(error):resolve();
    };
    const timeoutTimer=setTimeout(
      ()=>finish(new Error("参考页面加载或 SPA 路由稳定超时："+safeText(expectedUrl,120))),
      timeoutMs
    );
    const normalizeTabUrl=raw=>{
      try{
        const u=new URL(raw);
        const cleanPath=u.pathname.length>1?u.pathname.replace(/\/+$/,""):u.pathname;
        const hash=(u.hash.startsWith("#/")||u.hash.startsWith("#!/"))?u.hash:"";
        return u.origin+cleanPath+hash;
      }catch(_){return String(raw||"");}
    };
    const expectedNormalized=normalizeTabUrl(expectedUrl);
    const inspect=()=>{
      if(settled)return;
      chrome.tabs.get(tabId).then(tab=>{
        if(settled)return;
        const currentUrl=normalizeTabUrl(tab.url||"");
        if(currentUrl!==expectedUrl&&currentUrl!==expectedNormalized){
          lastUrl=currentUrl;
          stableSince=0;
          pollTimer=setTimeout(inspect,120);
          return;
        }
        if(lastUrl!==currentUrl){
          lastUrl=currentUrl;
          stableSince=Date.now();
        }
        if(tab.status==="complete"&&stableSince&&Date.now()-stableSince>=1200){
          finish();
          return;
        }
        pollTimer=setTimeout(inspect,120);
      }).catch(error=>finish(error));
    };
    function listener(id,change){
      if(id!==tabId)return;
      if(change.url||change.status==="complete")inspect();
    }
    chrome.tabs.onUpdated.addListener(listener);
    inspect();
  });
}
async function wsiIdempotencyKey(sessionId,url){
  const bytes=new TextEncoder().encode(sessionId+"\n"+url);
  const digest=await crypto.subtle.digest("SHA-256",bytes);
  return [...new Uint8Array(digest)].slice(0,16).map(value=>value.toString(16).padStart(2,"0")).join("");
}
async function wsiSaveCrawl(state){
  await chrome.storage.local.set({[WSI_CRAWL_STATE_KEY]:state});
}
async function wsiFinishCrawl(state,status,error){
  state.status=status;
  state.running=false;
  state.error=error?safeText(error,240):"";
  state.finished_at=new Date().toISOString();
  await wsiSaveCrawl(state);
  await chrome.alarms.clear(WSI_CRAWL_ALARM);
  if(state.tab_id){try{await chrome.tabs.remove(state.tab_id);}catch(_){}}
}
async function wsiProcessNextCrawlPage(){
  if(wsiCrawlProcessing)return;
  wsiCrawlProcessing=true;
  try{
    const stored=await chrome.storage.local.get(WSI_CRAWL_STATE_KEY);
    const state=stored[WSI_CRAWL_STATE_KEY];
    if(!state||!state.running)return;
    const liveScope=await portalGetCaptureScope(state.scope.origin);
    if(!liveScope||liveScope.ok!==true||liveScope.origin!==state.scope.origin){
      await wsiFinishCrawl(state,"stopped","站点授权已撤销或过期，采集停止。");
      return;
    }
    const claimed=await portalClaimBrowserTask(state.session_id);
    if(!claimed.task){
      if(Number(claimed.pending_count||0)<=0){
        const failures=Number(claimed.failed_count||0);
        await wsiFinishCrawl(
          state,failures>0?"partial":"completed",
          failures>0?("有 "+failures+" 个页面任务未能完成，请在采集结果中查看错误记录。"):""
        );
        return;
      }
      await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.25});
      return;
    }
    const task=claimed.task;
    if(!wsiUrlAllowed(task.url,liveScope)){
      await wsiFinishCrawl(state,"stopped","后台任务超出授权路径范围，采集已停止。");
      return;
    }
    let tab;
    try{tab=await chrome.tabs.get(state.tab_id);}
    catch(_){await wsiFinishCrawl(state,"stopped","采集标签页已关闭，任务停止。");return;}
    await chrome.tabs.update(tab.id,{url:task.url,active:false});
    await wsiWaitForTab(tab.id,task.url);
    tab=await chrome.tabs.get(tab.id);
    await portalRenewBrowserTask(task);
    if(!tab.url||!wsiUrlAllowed(tab.url,liveScope)){
      await wsiFinishCrawl(state,"stopped","页面发生跨域或路径越权跳转，已停止采集。");
      return;
    }
    const page=await wsiReadPage(tab.id);
    if(!page||!page.source_url||!wsiUrlAllowed(page.source_url,liveScope)){
      await wsiFinishCrawl(state,"stopped","页面实际地址不在授权范围，已停止采集。");
      return;
    }
    if(state.probe_readonly===true){
      const probed=await wsiProbeSafeViews(tab.id);
      wsiMergeProbedEvidence(page,probed);
    }
    page.crawl_context={
      crawl_group:task.crawl_group,depth:task.depth,
      referrer_url:task.referrer_url||"",sequence:task.sequence,
      max_pages:task.max_pages,max_depth:task.max_depth
    };
    const key=await wsiIdempotencyKey(state.session_id,page.source_url);
    await portalPost(page,{idempotency_key:key,task_key:task.job_key});
    state.processed=(Number(state.processed)||0)+1;
    state.last_url=page.source_url;
    state.last_title=safeText(page.title,120);
    state.updated_at=new Date().toISOString();
    await wsiSaveCrawl(state);
    await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.1});
  }catch(error){
    const stored=await chrome.storage.local.get(WSI_CRAWL_STATE_KEY);
    const state=stored[WSI_CRAWL_STATE_KEY];
    if(state&&state.running){
      state.retry_count=(Number(state.retry_count)||0)+1;
      state.last_error=safeText(error&&error.message||error,200);
      state.updated_at=new Date().toISOString();
      await wsiSaveCrawl(state);
      await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.5});
    }
  }finally{wsiCrawlProcessing=false;}
}
async function wsiStopAuthenticatedCrawl(){
  const stored=await chrome.storage.local.get(WSI_CRAWL_STATE_KEY);
  const state=stored[WSI_CRAWL_STATE_KEY];
  if(!state||!state.running)return {ok:false,error:"当前没有正在运行的递归采集任务"};
  await wsiFinishCrawl(state,"stopped","管理员已在扩展中手动停止递归采集。");
  return {ok:true,status:"stopped",processed:state.processed||0};
}
async function wsiStartAuthenticatedCrawl(tabId,probeReadonly=false){
  const tab=await chrome.tabs.get(Number(tabId));
  if(!tab.url||new URL(tab.url).protocol!=="https:")throw new Error("仅支持 HTTPS 授权参考页面");
  const scope=await portalGetCaptureScope(new URL(tab.url).origin);
  if(!scope||scope.ok!==true||!wsiUrlAllowed(tab.url,scope))throw new Error("当前页面不在有效授权范围内");
  const startPage=await wsiReadPage(Number(tabId));
  const startUrl=startPage&&startPage.source_url;
  if(!startUrl||!wsiUrlAllowed(startUrl,scope))throw new Error("当前页面脱敏后的地址不在授权范围内");
  if(probeReadonly===true){
    const probed=await wsiProbeSafeViews(Number(tabId));
    wsiMergeProbedEvidence(startPage,probed);
  }
  const sessionId=crypto.randomUUID().replace(/-/g,"");
  const maxPages=Math.min(20,Math.max(1,Number(scope.max_pages)||20));
  const maxDepth=3;
  startPage.crawl_context={crawl_group:sessionId,depth:0,referrer_url:"",sequence:1,max_pages:maxPages,max_depth:maxDepth};
  await portalPost(startPage,{idempotency_key:await wsiIdempotencyKey(sessionId,startUrl)});
  const state={
    schema_version:2,session_id:sessionId,origin:scope.origin,
    scope:{origin:scope.origin,path_prefixes:scope.path_prefixes||[]},
    probe_readonly:probeReadonly===true,
    queue:[],visited:[startUrl],processed:1,max_pages:maxPages,max_depth:maxDepth,
    status:"running",running:true,inflight:null,retry_count:0,tab_id:null,started_at:new Date().toISOString(),
    updated_at:new Date().toISOString(),error:""
  };
  const crawlTab=await chrome.tabs.create({url:"about:blank",active:false});
  state.tab_id=crawlTab.id;
  await wsiSaveCrawl(state);
  await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.1,periodInMinutes:0.5});
  void wsiProcessNextCrawlPage();
  return {ok:true,status:"running",max_pages:state.max_pages,max_depth:state.max_depth};
}
async function wsiSaveAutoDispatch(state){
  await chrome.storage.local.set({[WSI_AUTO_DISPATCH_KEY]:state});
}
function wsiSetBadge(text,color){
  try{
    if(chrome.action&&typeof chrome.action.setBadgeText==="function"){
      chrome.action.setBadgeText({text:String(text||"")});
    }
    if(color&&chrome.action&&typeof chrome.action.setBadgeBackgroundColor==="function"){
      chrome.action.setBadgeBackgroundColor({color:String(color)});
    }
  }catch(_){}
}
async function wsiPollAutoDispatch(){
  if(wsiAutoDispatchProcessing||wsiCrawlProcessing)return;
  wsiAutoDispatchProcessing=true;
  let claimedTask=false;
  try{
    const stored=await chrome.storage.local.get(WSI_AUTO_DISPATCH_KEY);
    const state=stored[WSI_AUTO_DISPATCH_KEY];
    if(!state||!state.enabled||state.demo_data_confirmed!==true||state.authorization_confirmed!==true)return;
    state.phase="正在查询后台任务队列…";
    state.last_poll_at=new Date().toISOString();
    await wsiSaveAutoDispatch(state);
    const claimed=await portalClaimBrowserTask("auto");
    state.last_poll_at=new Date().toISOString();
    if(!claimed||!claimed.task){
      const pending=Number(claimed&&claimed.pending_count||0);
      const failed=Number(claimed&&claimed.failed_count||0);
      state.status="listening";
      state.phase=pending>0
        ? ("后台尚有 "+pending+" 个执行中任务，等待完成或租约自动释放…")
        : "后台待命监听中（当前无待处理任务）";
      state.current_url="";
      state.pending_count=pending;
      state.failed_count=failed;
      if(state.tab_id){
        try{await chrome.tabs.remove(state.tab_id);}catch(_){}
        state.tab_id=null;
      }
      await wsiSaveAutoDispatch(state);
      wsiSetBadge(state.last_error?"!":(pending>0?"...":"ON"),state.last_error?"#dc2626":"#0f766e");
      return;
    }
    claimedTask=true;
    const task=claimed.task;
    const liveScope=await portalGetCaptureScope(task.origin);
    if(!liveScope||liveScope.ok!==true||liveScope.origin!==task.origin||!wsiUrlAllowed(task.url,liveScope)){
      state.status="listening";
      state.phase="任务超出实时授权范围，已跳过";
      state.last_error="后台任务超出实时授权范围，已跳过："+safeText(task.url,120);
      state.updated_at=new Date().toISOString();
      await wsiSaveAutoDispatch(state);
      wsiSetBadge("!","#dc2626");
      return;
    }
    state.status="running";
    state.current_url=task.url;
    state.phase="正在定位或打开目标页面…";
    state.updated_at=new Date().toISOString();
    await wsiSaveAutoDispatch(state);
    wsiSetBadge("RUN","#2563eb");
    let tab=null;
    let reusedUserTab=false;
    if(chrome.tabs&&typeof chrome.tabs.query==="function"){
      try{
        const wanted=wsiNormalizeMatchUrl(task.url);
        const openTabs=await chrome.tabs.query({url:task.origin+"/*"});
        const matchTab=(openTabs||[]).find(t=>t&&t.id!==state.tab_id&&wsiNormalizeMatchUrl(t.url||"")===wanted);
        if(matchTab){
          tab=matchTab;
          reusedUserTab=true;
        }
      }catch(_){}
    }
    if(!reusedUserTab){
      if(state.tab_id){
        try{tab=await chrome.tabs.get(state.tab_id);}catch(_){tab=null;}
      }
      if(!tab){
        tab=await chrome.tabs.create({url:"about:blank",active:false});
        state.tab_id=tab.id;
        await wsiSaveAutoDispatch(state);
      }
      state.phase="正在打开目标页面并等待 SPA 渲染…";
      await wsiSaveAutoDispatch(state);
      await chrome.tabs.update(tab.id,{url:task.url,active:false});
      await wsiWaitForTab(tab.id,task.url);
      tab=await chrome.tabs.get(tab.id);
    }else{
      state.phase="已复用浏览器中已打开的目标页面，准备提取…";
      await wsiSaveAutoDispatch(state);
    }
    await portalRenewBrowserTask(task);
    if(!tab.url||!wsiUrlAllowed(tab.url,liveScope)){
      state.status="listening";
      state.phase="页面发生越权跳转，已跳过";
      state.last_error="页面发生跨域或路径越权跳转，已跳过。";
      state.updated_at=new Date().toISOString();
      await wsiSaveAutoDispatch(state);
      wsiSetBadge("!","#dc2626");
      return;
    }
    state.phase="正在滚动触发懒加载并提取页面结构与资源…";
    state.updated_at=new Date().toISOString();
    await wsiSaveAutoDispatch(state);
    const page=await wsiReadPage(tab.id);
    if(!page||!page.source_url||!wsiUrlAllowed(page.source_url,liveScope)){
      state.status="listening";
      state.phase="页面实际地址不在授权范围，已跳过";
      state.last_error="页面实际地址不在授权范围，已跳过。";
      state.updated_at=new Date().toISOString();
      await wsiSaveAutoDispatch(state);
      wsiSetBadge("!","#dc2626");
      return;
    }
    if(state.probe_readonly===true){
      state.phase="正在安全只读探测页面白名单弹窗/标签视图…";
      state.updated_at=new Date().toISOString();
      await wsiSaveAutoDispatch(state);
      const probed=await wsiProbeSafeViews(tab.id);
      wsiMergeProbedEvidence(page,probed);
    }
    page.crawl_context={
      crawl_group:task.crawl_group,depth:task.depth,
      referrer_url:task.referrer_url||"",sequence:task.sequence,
      max_pages:task.max_pages,max_depth:task.max_depth
    };
    state.phase="正在回传采集证据到知序 AI 后台…";
    state.updated_at=new Date().toISOString();
    await wsiSaveAutoDispatch(state);
    const key=await wsiIdempotencyKey(task.crawl_group,page.source_url);
    await portalPost(page,{idempotency_key:key,task_key:task.job_key});
    state.processed=(Number(state.processed)||0)+1;
    state.last_url=page.source_url;
    state.last_title=safeText(page.title,120);
    state.last_job_key=task.job_key;
    state.last_error="";
    state.phase="已回传 1 页，准备领取下一页面…";
    state.updated_at=new Date().toISOString();
    await wsiSaveAutoDispatch(state);
    wsiSetBadge(String(state.processed),"#2563eb");
    await chrome.alarms.create(WSI_AUTO_DISPATCH_ALARM,{delayInMinutes:0.08,periodInMinutes:0.5});
  }catch(error){
    const stored=await chrome.storage.local.get(WSI_AUTO_DISPATCH_KEY);
    const state=stored[WSI_AUTO_DISPATCH_KEY];
    if(state&&state.enabled){
      state.status="listening";
      state.phase="轮询出错，等待下次自动重试";
      state.retry_count=(Number(state.retry_count)||0)+1;
      state.last_error=safeText(error&&error.message||error,200);
      state.updated_at=new Date().toISOString();
      await wsiSaveAutoDispatch(state);
      wsiSetBadge("!","#dc2626");
    }
  }finally{
    wsiAutoDispatchProcessing=false;
    if(claimedTask){setTimeout(()=>{void wsiPollAutoDispatch();},400);}
  }
}
async function wsiEnableAutoDispatch(probeReadonly=false){
  const stored=await chrome.storage.local.get(WSI_AUTO_DISPATCH_KEY);
  const prev=stored[WSI_AUTO_DISPATCH_KEY]||{};
  const state={
    enabled:true,status:"listening",phase:"已开启自动接单，正在首次检查队列…",
    demo_data_confirmed:true,authorization_confirmed:true,
    probe_readonly:probeReadonly===true,
    processed:Number(prev.processed)||0,retry_count:0,
    pending_count:0,failed_count:0,current_url:"",
    last_url:prev.last_url||"",last_title:prev.last_title||"",
    last_job_key:prev.last_job_key||"",last_error:"",
    tab_id:prev.tab_id||null,
    started_at:new Date().toISOString(),updated_at:new Date().toISOString()
  };
  await wsiSaveAutoDispatch(state);
  wsiSetBadge("ON","#0f766e");
  await chrome.alarms.create(WSI_AUTO_DISPATCH_ALARM,{delayInMinutes:0.08,periodInMinutes:0.5});
  void wsiPollAutoDispatch();
  return {ok:true,status:"listening",processed:state.processed};
}
async function wsiDisableAutoDispatch(){
  const stored=await chrome.storage.local.get(WSI_AUTO_DISPATCH_KEY);
  const state=stored[WSI_AUTO_DISPATCH_KEY];
  if(state){
    state.enabled=false;
    state.status="stopped";
    state.phase="已手动关闭";
    state.current_url="";
    state.updated_at=new Date().toISOString();
    if(state.tab_id){
      try{await chrome.tabs.remove(state.tab_id);}catch(_){}
      state.tab_id=null;
    }
    await wsiSaveAutoDispatch(state);
  }
  await chrome.alarms.clear(WSI_AUTO_DISPATCH_ALARM);
  wsiSetBadge("","");
  return {ok:true,status:"stopped",processed:state?Number(state.processed)||0:0};
}
chrome.alarms.onAlarm.addListener(alarm=>{
  if(alarm&&alarm.name===WSI_CRAWL_ALARM)wsiProcessNextCrawlPage();
  if(alarm&&alarm.name===WSI_AUTO_DISPATCH_ALARM)wsiPollAutoDispatch();
});
async function wsiRestoreSchedules(){
  const stored=await chrome.storage.local.get([WSI_CRAWL_STATE_KEY,WSI_AUTO_DISPATCH_KEY]);
  const state=stored[WSI_CRAWL_STATE_KEY];
  if(state&&state.running){
    try{await chrome.tabs.get(state.tab_id);}
    catch(_){
      const tab=await chrome.tabs.create({url:"about:blank",active:false});
      state.tab_id=tab.id;
      await wsiSaveCrawl(state);
    }
    await chrome.alarms.create(WSI_CRAWL_ALARM,{delayInMinutes:0.5,periodInMinutes:0.5});
  }
  const autoState=stored[WSI_AUTO_DISPATCH_KEY];
  if(autoState&&autoState.enabled){
    autoState.tab_id=null;
    autoState.phase="扩展已就绪，正在检查后台任务队列…";
    await wsiSaveAutoDispatch(autoState);
    wsiSetBadge("ON","#0f766e");
    await chrome.alarms.create(WSI_AUTO_DISPATCH_ALARM,{delayInMinutes:0.08,periodInMinutes:0.5});
    void wsiPollAutoDispatch();
  }
}
chrome.runtime.onStartup.addListener(()=>{
  wsiRestoreSchedules().catch(()=>{});
});
if(chrome.runtime&&chrome.runtime.onInstalled){
  chrome.runtime.onInstalled.addListener(()=>{
    wsiRestoreSchedules().catch(()=>{});
  });
}


chrome.runtime.onMessage.addListener((message,sender,reply)=>{
  if(message&&message.type==="zhixu-wsi-scope"){
    portalGetCaptureScope(String(message.origin||"")).then(scope=>reply({ok:true,...scope}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-start-crawl"){
    (async()=>{
      if(message.demo_data_confirmed!==true||message.authorization_confirmed!==true)throw new Error("请先确认演示/测试数据范围与网站访问授权");
      return await wsiStartAuthenticatedCrawl(message.tab_id,message.probe_readonly===true);
    })().then(data=>reply(data),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-stop-crawl"){
    wsiStopAuthenticatedCrawl().then(data=>reply(data),error=>reply({ok:false,error:safeText(error&&error.message||error,200)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-crawl-status"){
    chrome.storage.local.get(WSI_CRAWL_STATE_KEY).then(stored=>{
      const state=stored[WSI_CRAWL_STATE_KEY];
      reply({ok:true,state:state?{
        status:state.status,processed:state.processed,max_pages:state.max_pages,
        queue_count:(state.queue||[]).length,last_url:state.last_url||"",
        retry_count:Number(state.retry_count)||0,last_error:state.last_error||"",
        error:state.error||"",origin:state.origin||""
      }:null});
    },error=>reply({ok:false,error:safeText(error&&error.message||error,160)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-auto-dispatch-start"){
    (async()=>{
      if(message.demo_data_confirmed!==true||message.authorization_confirmed!==true)throw new Error("请先确认演示/测试数据范围与网站访问授权");
      return await wsiEnableAutoDispatch(message.probe_readonly===true);
    })().then(data=>reply(data),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-auto-dispatch-stop"){
    wsiDisableAutoDispatch().then(data=>reply(data),error=>reply({ok:false,error:safeText(error&&error.message||error,200)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-auto-dispatch-status"){
    chrome.storage.local.get(WSI_AUTO_DISPATCH_KEY).then(stored=>{
      const state=stored[WSI_AUTO_DISPATCH_KEY];
      reply({ok:true,state:state?{
        enabled:!!state.enabled,status:state.status||"stopped",
        phase:state.phase||"",current_url:state.current_url||"",
        processed:Number(state.processed)||0,retry_count:Number(state.retry_count)||0,
        pending_count:Number(state.pending_count)||0,failed_count:Number(state.failed_count)||0,
        last_url:state.last_url||"",last_title:state.last_title||"",
        last_job_key:state.last_job_key||"",
        last_error:state.last_error||"",last_poll_at:state.last_poll_at||"",
        updated_at:state.updated_at||""
      }:null});
    },error=>reply({ok:false,error:safeText(error&&error.message||error,160)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-auto-dispatch-poll-now"){
    (async()=>{
      const stored=await chrome.storage.local.get(WSI_AUTO_DISPATCH_KEY);
      const state=stored[WSI_AUTO_DISPATCH_KEY];
      if(!state||!state.enabled)throw new Error("请先开启系统自动接单采集");
      if(typeof message.probe_readonly==="boolean"){
        state.probe_readonly=message.probe_readonly;
        await wsiSaveAutoDispatch(state);
      }
      void wsiPollAutoDispatch();
      return {ok:true,triggered:true};
    })().then(data=>reply(data),error=>reply({ok:false,error:safeText(error&&error.message||error,160)}));
    return true;
  }
  if(message&&message.type==="zhixu-wsi-capture-current"){
    (async()=>{
      if(message.demo_data_confirmed!==true||message.authorization_confirmed!==true)throw new Error("请先确认网站访问授权与演示数据范围");
      const tabId=Number(message.tab_id),tab=await chrome.tabs.get(tabId);
      if(!tab.url||new URL(tab.url).protocol!=="https:")throw new Error("仅支持 HTTPS 当前页面");
      const scope=await portalGetCaptureScope(new URL(tab.url).origin);
      const page=await wsiReadPage(tabId);
      if(!page||!page.source_url||new URL(page.source_url).origin!==new URL(tab.url).origin)throw new Error("页面实际地址发生变化，已停止采集");
      const path=new URL(page.source_url).pathname;
      const allowed=(scope.path_prefixes||[]).some(prefix=>prefix==="/"||path===prefix||path.startsWith(prefix.endsWith("/")?prefix:prefix+"/"));
      if(!allowed)throw new Error("页面不在后台登记的授权路径范围内");
      if(message.probe_readonly===true){
        const probed=await wsiProbeSafeViews(tabId);
        wsiMergeProbedEvidence(page,probed);
      }
      // The extension sends page evidence only. The backend owns task creation,
      // queueing, analysis, comparison and engineering follow-up.
      return await portalPost(page);
    })().then(data=>reply({ok:true,...data}),error=>reply({ok:false,error:safeText(error.message||error,240)}));
    return true;
  }
});
