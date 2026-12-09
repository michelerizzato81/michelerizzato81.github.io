import fs from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import {pathToFileURL} from "node:url";
import {spawn} from "node:child_process";
import assert from "node:assert/strict";
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
async function until(fn,timeout=20000){const t=Date.now();while(Date.now()-t<timeout){try{const x=await fn();if(x)return x}catch{}await sleep(100)}throw Error("Readiness timeout")}
const profile=await fs.mkdtemp(path.join(os.tmpdir(),"midas-reviewer-overview-"));
const chrome=spawn(process.env.CHROME_BIN||"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",["--headless","--disable-gpu","--disable-background-networking","--no-first-run","--no-default-browser-check","--remote-debugging-port=0","--user-data-dir="+profile,"about:blank"],{stdio:"ignore"});
let ws;
try{
 const portInfo=await until(async()=>await fs.readFile(path.join(profile,"DevToolsActivePort"),"utf8"));
 const dbg=Number(portInfo.split("\n")[0]);
 const page=await until(async()=>{const l=await(await fetch("http://127.0.0.1:"+dbg+"/json/list")).json();return l.find(x=>x.type==="page"&&x.webSocketDebuggerUrl)});
 ws=new WebSocket(page.webSocketDebuggerUrl);
 await new Promise((resolve,reject)=>{ws.addEventListener("open",resolve,{once:true});ws.addEventListener("error",reject,{once:true})});
 let seq=0;const pending=new Map(),network=[];
 ws.addEventListener("message",e=>{const m=JSON.parse(e.data);if(m.id&&pending.has(m.id)){const p=pending.get(m.id);pending.delete(m.id);m.error?p.reject(Error(m.error.message)):p.resolve(m.result)}else if(m.method==="Network.requestWillBeSent"&&/^https?:/.test(m.params.request.url))network.push(m.params.request.url)});
 const cdp=(method,params={})=>new Promise((resolve,reject)=>{const id=++seq;pending.set(id,{resolve,reject});ws.send(JSON.stringify({id,method,params}))});
 const js=async(expression)=>{const r=await cdp("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});if(r.exceptionDetails)throw Error("Page JS failed: "+JSON.stringify(r.exceptionDetails));return r.result.value};
 await cdp("Page.enable");await cdp("Network.enable");
 const results=[];
 const root=path.resolve(process.argv[2]||".");
 for(const [label,width,height,mobile] of [["desktop",1440,1000,false],["mobile",390,844,true]]){
  await cdp("Emulation.setDeviceMetricsOverride",{width,height,deviceScaleFactor:1,mobile,screenWidth:width,screenHeight:height});
  await cdp("Page.navigate",{url:pathToFileURL(path.join(root,"index.html")).href});
  await until(async()=>await js('document.querySelectorAll(".project").length===5'));
  const r=await js(`(()=>{
   const fail=[];let checks=0;const check=(n,ok)=>{checks++;if(!ok)fail.push(n)};
   const cards=[...document.querySelectorAll(".project")];
   const noOverflow=()=>document.documentElement.scrollWidth<=document.documentElement.clientWidth+1;
   check("five primary actions",document.querySelectorAll(".project .primary").length===5);
   check("five navigation anchors",document.querySelectorAll(".nav a[href^='#']").length===5);
   check("all evidence initially collapsed",cards.every(c=>!c.querySelector("details").open));
   check("initial no overflow",noOverflow());
   for(const c of cards){
     const n=c.id,d=c.querySelector("details");
     check(n+" primary readable",c.querySelector(".primary").getBoundingClientRect().width>0);
     check(n+" video",!!c.querySelector(".video").href);
     check(n+" task",c.querySelector(".task").innerText.includes("Try this")&&c.querySelector(".task").innerText.includes("What to look for"));
     check(n+" archive link",c.querySelector(".detail-body a[href^='evidence-']").getAttribute("href")==="evidence-20261209.html#archive-"+n);
     check(n+" heading",document.getElementById(c.getAttribute("aria-labelledby"))!==null);
     document.querySelector(".nav a[href='#"+n+"']").click();
     check(n+" navigation",location.hash==="#"+n);
     d.querySelector("summary").click();
     check(n+" evidence open",d.open);
     check(n+" no overflow",noOverflow());
     d.querySelector("summary").click();check(n+" evidence closes",!d.open);
   }
   for(const d of document.querySelectorAll(".project details"))d.open=true;
   check("all expanded no overflow",noOverflow());
   for(const d of document.querySelectorAll(".project details"))d.open=false;
   window.scrollTo(0,0);
   return {checks,fail,viewport:[innerWidth,innerHeight],projects:cards.length};
  })()`);
  assert.equal(r.viewport[0],width);assert.deepEqual(r.fail,[]);delete r.fail;
  const shot=await cdp("Page.captureScreenshot",{format:"png",fromSurface:true,captureBeyondViewport:false});
  await fs.writeFile("overview-"+label+".png",Buffer.from(shot.data,"base64"));
  await cdp("Page.navigate",{url:pathToFileURL(path.join(root,"evidence-20261209.html")).href+"#archive-pocket"});
  await until(async()=>await js('document.getElementById("archive-pocket")!==null'));
  const archive=await js(`({targets:["observatory","treasury","receipt","range","pocket"].filter(x=>document.getElementById("archive-"+x)).length,links:document.querySelectorAll("a[href]").length,viewport:[innerWidth,innerHeight],no_overflow:document.documentElement.scrollWidth<=document.documentElement.clientWidth+1})`);
  assert.equal(archive.targets,5);assert.equal(archive.links,68);assert.equal(archive.viewport[0],width);assert.equal(archive.no_overflow,true);
  results.push({label,...r,archive});console.log(JSON.stringify(results.at(-1)));
 }
 assert.deepEqual(network,[]);
 await fs.writeFile("REVIEWER_BROWSER_AUDIT.json",JSON.stringify({scope:"local reviewer overview and archive; isolated Chrome",results,overview_checks_passed:results.reduce((a,x)=>a+x.checks,0),external_http_requests:network.length,all_passed:true},null,2)+"\n");
 console.log("Browser verification passed; external HTTP requests: "+network.length);
}finally{
 if(ws)ws.close();chrome.kill("SIGTERM");await sleep(500);
 await fs.rm(profile,{recursive:true,force:true}).catch(()=>{});
}
