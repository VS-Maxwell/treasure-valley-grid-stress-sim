// Check the 3D terrain, camera controls and optional habitat layers in an isolated Chrome tab.
// node check.mjs http://127.0.0.1:PORT /path/to/preview.png
import {writeFile} from "node:fs/promises";
const [debugEndpoint, output]=process.argv.slice(2);
const pages=await (await fetch(new URL("/json/list",debugEndpoint))).json();
const tab=pages.find(item=>item.type==="page" && (item.url.includes("ecosystem")||item.url.endsWith("index.html")));
if(!tab)throw Error("Open the corridor in an isolated Chrome instance");
const ws=new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((resolve,reject)=>{ws.onopen=resolve;ws.onerror=reject;});
let order=0;
function call(method,params={}){
  const id=++order;
  return new Promise((resolve,reject)=>{
    function accept(e){const response=JSON.parse(e.data);if(response.id!==id)return; ws.removeEventListener("message",accept);response.error?reject(Error(response.error.message)):resolve(response.result);}
    ws.addEventListener("message",accept);ws.send(JSON.stringify({id,method,params}));
  });
}
async function evaluate(expression){
  const r=await call("Runtime.evaluate",{expression,returnByValue:true,awaitPromise:true});
  if(r.exceptionDetails)throw Error(r.exceptionDetails.exception?.description||r.exceptionDetails.text);
  return r.result.value;
}
const wait=ms=>new Promise(resolve=>setTimeout(resolve,ms));
try {
  await call("Emulation.setDeviceMetricsOverride",{width:1366,height:768,deviceScaleFactor:1,mobile:false});
  if (process.env.CORRIDOR_FILE_URL) {
    const local = new URL(process.env.CORRIDOR_FILE_URL);
    if(local.protocol!=="file:")throw Error("Offline check requires a local file");
    await call("Network.enable");
    await call("Network.emulateNetworkConditions",{offline:true,latency:0,downloadThroughput:0,uploadThroughput:0});
    const nav=await call("Page.navigate",{url:local.href});
    if(nav.errorText)throw Error(nav.errorText);
  } else {
    await call("Page.reload",{ignoreCache:true});
  }
  let state;
  for(let i=0;i<90;i++){
    state=await evaluate('JSON.stringify(document.querySelector("#scene")?.dataset||{})');
    state=JSON.parse(state);
    if(state.ready||state.error)break;
    await wait(300);
  }
  if(state.ready!=="true"||state.triangles!=="180000")throw Error(JSON.stringify(state));
  async function change(selector){await evaluate(`document.querySelector(${JSON.stringify(selector)}).click()`);await wait(450);}
  const homeLink=await evaluate('new URL(document.querySelector("header a").href).pathname');
  if(!homeLink.endsWith("/preview/index.html")&&!homeLink.endsWith("/index.html"))throw Error("Missing basin return link");
  const initial=state.eye;
  await change('[data-view="low"]');
  if(await evaluate('scene.dataset.eye')===initial)throw Error("Low-pass camera did not move");
  await change('#mode');
  await evaluate('window.dispatchEvent(new KeyboardEvent("keydown",{key:"w"}))');
  const eye=await evaluate('scene.dataset.eye');
  await wait(900);
  await evaluate('window.dispatchEvent(new KeyboardEvent("keyup",{key:"w"}))');
  if(eye===await evaluate('scene.dataset.eye'))throw Error("Flight did not move");
  await change('[data-view="plan"]');
  await change('[data-view="river"]');
  for(const id of ["trees","water"]){
    if(await evaluate(`!!document.querySelector("#${id}:not([hidden])")`)){
      await change("#"+id);
      if(await evaluate(`document.querySelector("#${id}").getAttribute("aria-pressed")`)!=="false")throw Error("Layer toggle failed");
      await change("#"+id);
    }
  }
  await evaluate("document.activeElement.blur()");
  await wait(450);
  const shot=await call("Page.captureScreenshot",{format:"png",fromSurface:true});
  await writeFile(output,Buffer.from(shot.data,"base64"));
  console.log(JSON.stringify({triangles:state.triangles,controls:"passed",screenshot:output,
    renderer:await evaluate('scene.getContext("webgl2").getParameter(scene.getContext("webgl2").VERSION)')}));
}finally{ws.close();}
