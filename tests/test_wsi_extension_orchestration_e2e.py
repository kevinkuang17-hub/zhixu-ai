"""Service-worker orchestration integration test for the authenticated WSI adapter.

Runs the actual extension background.js in a Node VM with deterministic Chrome API
and portal HTTP adapters. It verifies the complete backend-owned claim/navigate/
renew/read/submit/claim-next sequence without contacting external sites.
"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("node"), "Node.js is required for the extension orchestration harness")
class WsiExtensionOrchestrationE2ETests(unittest.TestCase):
    def test_backend_dispatched_extension_flow_claims_navigates_renews_and_submits_next_task(self):
        script = r"""
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");
const source = fs.readFileSync(process.argv[1], "utf8");
const origin = "https://reference.example.test";
const tabs = new Map([[1, {id:1, url:origin+"/", status:"complete"}]]);
const storage = {};
const calls = [];
const navigations = [];
const posts = [];
const renewals = [];
const tasks = [
  {job_key:"X0123456789ABCDEF0123456789ABCDEF-0001",url:origin+"/pets/",depth:1,max_pages:3,max_depth:2,crawl_group:"0123456789ABCDEF0123456789ABCDEF",referrer_url:origin+"/",sequence:2},
  {job_key:"X0123456789ABCDEF0123456789ABCDEF-0002",url:origin+"/archive/",depth:1,max_pages:3,max_depth:2,crawl_group:"0123456789ABCDEF0123456789ABCDEF",referrer_url:origin+"/",sequence:3}
];
let nextIndex = 0;
let nextTabId = 10;
const listeners = {updated:[]};
const response = body => ({ok:true,status:200,json:async()=>body});
const context = {
  console, URL, Date, Promise, TextEncoder, Uint8Array, ArrayBuffer,
  setTimeout, clearTimeout,
  crypto:{
    randomUUID:()=> "01234567-89ab-cdef-0123-456789abcdef",
    subtle:{digest:async()=>new Uint8Array(32).buffer}
  },
  document:{documentElement:{innerHTML:'<script>const csrf = "csrf-test";</script>'}},
  fetch:async(url,options={})=>{
    const path=String(url);
    const method=String(options.method||"GET").toUpperCase();
    calls.push({path,method});
    if(path.includes("/browser-capture-scope")){
      return response({ok:true,origin,path_prefixes:["/"],max_pages:3});
    }
    if(path.endsWith("/browser-captures")&&method==="POST"){
      const body=JSON.parse(options.body);
      posts.push(body);
      return response({ok:true,page_id:posts.length});
    }
    if(path.includes("/browser-capture-tasks/next")){
      if(nextIndex<tasks.length)return response({ok:true,task:tasks[nextIndex++],pending_count:1,failed_count:0});
      return response({ok:true,task:null,pending_count:0,failed_count:0});
    }
    if(path.includes("/browser-capture-tasks/")&&path.endsWith("/renew")&&method==="POST"){
      renewals.push({path,body:JSON.parse(options.body)});
      return response({ok:true});
    }
    throw new Error("Unexpected portal request: "+method+" "+path);
  },
  chrome:{
    tabs:{
      create:async({url})=>{const tab={id:nextTabId++,url,status:"complete"};tabs.set(tab.id,tab);return tab;},
      get:async(id)=>{if(!tabs.has(id))throw new Error("tab missing");return {...tabs.get(id)};},
      update:async(id,changes)=>{const tab=tabs.get(id);Object.assign(tab,changes,{status:"complete"});navigations.push(tab.url);return {...tab};},
      remove:async(id)=>{tabs.delete(id);},
      onUpdated:{addListener:fn=>listeners.updated.push(fn),removeListener:fn=>{listeners.updated=listeners.updated.filter(x=>x!==fn);}}
    },
    scripting:{
      executeScript:async({target,args=[],func})=>{
        return [{result:await func(...args)}];
      }
    },
    storage:{local:{
      get:async(key)=>({[key]:storage[key]}),
      set:async(value)=>Object.assign(storage,value)
    }},
    alarms:{create:async()=>{},clear:async()=>true,onAlarm:{addListener:()=>{}}},
    runtime:{onStartup:{addListener:()=>{}},onMessage:{addListener:()=>{}}}
  }
};
vm.createContext(context);
vm.runInContext(source,context,{filename:"background.js"});
context.wsiWaitForTab=async()=>{};
context.wsiReadPage=async(tabId)=>{
  const tab=tabs.get(tabId);
  return {
    source_url:tab.url,title:"Synthetic page "+new URL(tab.url).pathname,
    headings:["Synthetic page"],sections:[{tag:"main"}],links:[],asset_metadata:[],
    controls:[],dialogs:[],tabs:[],tab_panels:[],expanded:[]
  };
};
(async()=>{
  await context.wsiStartAuthenticatedCrawl(1);
  const waitIdle=async()=>{
    for(let i=0;i<200;i++){
      if(!vm.runInContext("wsiCrawlProcessing",context))return;
      await new Promise(resolve=>setTimeout(resolve,0));
    }
    throw new Error("extension processing did not become idle");
  };
  await waitIdle();
  let state=storage.zhixuWsiAuthenticatedCrawl;
  assert.strictEqual(state.processed,2,"start page and first backend task should be submitted");
  await context.wsiProcessNextCrawlPage();
  await waitIdle();
  state=storage.zhixuWsiAuthenticatedCrawl;
  assert.strictEqual(state.processed,3,"second backend task should be submitted");
  await context.wsiProcessNextCrawlPage();
  await waitIdle();
  state=storage.zhixuWsiAuthenticatedCrawl;
  assert.strictEqual(state.status,"completed");
  assert.deepStrictEqual(posts.map(x=>x.page.source_url),[
    origin+"/",origin+"/pets/",origin+"/archive/"
  ]);
  assert.strictEqual(posts[1].task_key,tasks[0].job_key);
  assert.strictEqual(posts[2].task_key,tasks[1].job_key);
  assert.strictEqual(renewals.length,2,"each claimed page task must renew its lease");
  assert.deepStrictEqual(navigations,[origin+"/pets/",origin+"/archive/"]);
  assert.strictEqual(calls.filter(x=>x.path.includes("/browser-capture-tasks/next")).length,3,
    "the extension must claim again after submitting the second page");
  const pageTaskSequence=calls.filter(x=>
    x.path.includes("/browser-capture-tasks/next")||
    x.path.endsWith("/browser-captures")||
    (x.path.includes("/browser-capture-tasks/")&&x.path.endsWith("/renew"))
  );
  assert(pageTaskSequence.findIndex(x=>x.path.includes("/next"))<
    pageTaskSequence.findIndex(x=>x.path.endsWith("/renew")));
  console.log(JSON.stringify({status:state.status,submitted:posts.length,renewed:renewals.length,navigated:navigations.length,claims:3}));
})().catch(error=>{console.error(error.stack||error);process.exit(1);});
"""
        result = subprocess.run(
            ["node", "-e", script, str(ROOT / "chrome-extension" / "website-intelligence" / "background.js")],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)
        self.assertIn('"status":"completed"', result.stdout)
        self.assertIn('"submitted":3', result.stdout)


if __name__ == "__main__":
    unittest.main()
