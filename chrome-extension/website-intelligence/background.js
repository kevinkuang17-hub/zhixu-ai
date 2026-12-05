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
        const match=html.match(/const\\s+csrf\\s*=\\s*("(?:\\\\.|[^"\\\\])*")\\s*;/);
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
