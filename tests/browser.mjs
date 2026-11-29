// Trusted UI smoke test. A disposable Chromium profile renders a synthetic
// GitHub route. Only the native review downloads the real authorized public repo.
import assert from "node:assert/strict";
import {spawn, execFileSync} from "node:child_process";
import {once} from "node:events";
import {mkdtemp, mkdir, copyFile, rm} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {setTimeout as delay} from "node:timers/promises";

const live = process.argv.includes("--live-page");
const privateDir = await mkdtemp(join(tmpdir(), "quarantine-browser-"));
const bundle = join(privateDir, "extension");
execFileSync("/usr/bin/python3", ["-I", "browser/prepare.py", bundle]);
const profile = join(privateDir, ".config", "chromium");
const native = join(profile, "NativeMessagingHosts");
await mkdir(native, {recursive:true});
await copyFile(join(bundle,"chromium-host.json"), join(native,"io.quarantine.review.json"));
const extension = join(bundle,"chromium");
const proc = spawn("/usr/bin/chromium-browser", [
  "--headless=new", "--no-first-run", "--no-default-browser-check",
  "--disable-background-networking", "--disable-sync", "--disable-component-update",
  "--disable-gpu", "--password-store=basic", "--remote-debugging-pipe",
  ...(live ? [] : ["--host-resolver-rules=MAP * ~NOTFOUND"]), "--user-data-dir="+profile,
  "--load-extension="+extension, "--disable-extensions-except="+extension, "about:blank"
], {env:{HOME:privateDir, PATH:"/usr/bin:/bin", LANG:"C.UTF-8"}, stdio:["ignore","ignore","pipe","pipe","pipe"]});
const exited = once(proc, "exit");
let errors = "";
proc.stderr.on("data", data => { errors=(errors+data.toString()).slice(-1500); });
const pending = new Map();
let sequence = 0;
function send(method, params={}, sessionId) {
  return new Promise((done, fail) => {
    const id=++sequence;
    pending.set(id,{done,fail});
    proc.stdio[3].write(JSON.stringify({id,method,params,sessionId})+"\0");
  });
}
let buffer="";
proc.stdio[4].on("data", raw => {
  buffer += raw.toString();
  let at;
  while ((at=buffer.indexOf("\0")) >= 0) {
    const msg=JSON.parse(buffer.slice(0,at));
    buffer=buffer.slice(at+1);
    if (msg.id) {
      const waiter=pending.get(msg.id);
      if (waiter) {
        pending.delete(msg.id);
        if(msg.error) waiter.fail(new Error(msg.error.message));
        else waiter.done(msg.result);
      }
    }
    if (msg.method === "Fetch.requestPaused") {
      if (live) {
        const request=msg.params.request;
        const url=new URL(request.url);
        const allow=request.method==="GET" && url.protocol==="https:" &&
          (url.href==="https://github.com/Azure-Samples/python-docs-hello-world" ||
            url.hostname==="github.githubassets.com");
        const method=allow ? "Fetch.continueRequest" : "Fetch.failRequest";
        send(method, {requestId:msg.params.requestId,...(allow ? {} : {errorReason:"BlockedByClient"})},msg.sessionId).catch(()=>{});
        continue;
      }
      send("Fetch.fulfillRequest",{requestId:msg.params.requestId,responseCode:200,
        responseHeaders:[{name:"Content-Type",value:"text/html"}],
        body:Buffer.from("<!doctype html><title>GitHub route fixture</title><body>Repository</body>").toString("base64")
      },msg.sessionId).catch(()=>{});
    }
  }
});
async function waitFor(fn, message, seconds=12) {
  const end=Date.now()+seconds*1000;
  do {
    const value=await fn();
    if(value) return value;
    await delay(150);
  } while(Date.now()<end);
  throw new Error(message);
}
async function exercise() {
  const {targetId}=await send("Target.createTarget",{url:"about:blank"});
  const {sessionId}=await send("Target.attachToTarget",{targetId,flatten:true});
  const page=(method,params)=>send(method,params,sessionId);
  await page("Fetch.enable",{patterns:[{urlPattern:live ? "*" : "https://github.com/*"}]});
  await page("Page.navigate",{url:"https://github.com/Azure-Samples/python-docs-hello-world"});
  const bounds=await waitFor(async()=>{
    const {result}=await page("Runtime.evaluate",{
      expression:"Array.from(document.querySelectorAll('quarantine-local-review')).map(e=>e.getBoundingClientRect()).filter(r=>r.width>0).map(r=>({x:r.x+r.width/2,y:r.y+r.height/2}))[0]",returnByValue:true});
    return result.value;
  },"TRY LOCALLY did not appear");
  for(const type of ["mousePressed","mouseReleased"]) {
    await page("Input.dispatchMouseEvent",{type,...bounds,button:"left",clickCount:1});
  }
  const review=await waitFor(async()=>{
    const {targetInfos}=await send("Target.getTargets");
    return targetInfos.find(t=>t.url.startsWith("chrome-extension://") && t.url.includes("/review.html?"));
  },"Click did not open extension review");
  const attached=await send("Target.attachToTarget",{targetId:review.targetId,flatten:true});
  const text=await waitFor(async()=>{
    const {result}=await send("Runtime.evaluate",{expression:"document.body.innerText",returnByValue:true},attached.sessionId);
    if(result.value?.includes("Review unavailable")) throw new Error(result.value);
    return result.value?.includes("Ready for terminal approval") && result.value;
  },"Native plan unavailable",40);
  assert.match(text,/Azure-Samples\/python-docs-hello-world/);
  assert.match(text,/flask/i);
  assert.match(text,/none \/ none/);
  console.log((live ? "Live GitHub page: " : "Synthetic GitHub route: ")+"Chromium trusted click → extension-owned review → native public Flask plan verified");
}
let timer;
try {
  await Promise.race([exercise(),exited.then(()=>{throw new Error("Chromium exited: "+errors);}),
    new Promise((_,reject)=>{timer=setTimeout(()=>reject(new Error("Browser verification timed out: "+errors)),60000);})]);
} finally {
  clearTimeout(timer);
  proc.kill();
  await exited;
  await rm(privateDir,{recursive:true,force:true,maxRetries:3});
}
