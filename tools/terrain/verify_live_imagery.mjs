// Exercise the actual preview in a dedicated headless Chromium tab. No raster is saved.
import assert from "node:assert/strict";
const address = process.argv[2] || "http://127.0.0.1:9223";
const tabs = await (await fetch(address + "/json/list")).json();
const tab = tabs.find(t => /^http:\/\/(127\.0\.0\.1|localhost):(5173|8001)\//.test(t.url));
assert(tab, "Open the Snake basin preview on loopback port 5173 or 8001");
const socket = new WebSocket(tab.webSocketDebuggerUrl);
await new Promise((resolve, reject) => { socket.onopen = resolve; socket.onerror = reject });
const evaluate = expression => new Promise((resolve, reject) => {
  socket.onmessage = ({data}) => {
    const m = JSON.parse(data);
    if(m.id !== 1) return;
    if(m.error || m.result.exceptionDetails) reject(new Error("Failed browser evaluation"));
    else resolve(m.result.result.value);
  };
  socket.send(JSON.stringify({id:1, method:"Runtime.evaluate",
    params:{expression, awaitPromise:true, returnByValue:true}}));
});
try {
  const r = await evaluate(`(async()=>{
    const check=document.querySelector('#esri'),credit=document.querySelector('#esri-credit');
    if(check.checked)throw Error('Start this check with imagery off');
    const samples=()=>{
      let pixels=[];
      for(const ll of [[-117,44],[-115,43.75],[-113,43.25],[-116,46.5],[-112,41.75]]){
        const [x,y]=proj(...ll).map(v=>Math.floor(v*devicePixelRatio));
        pixels.push(Array.from(ctx.getImageData(x,y,1,1).data));
      }
      return pixels;
    };
    const before=samples();check.click();
    for(let i=0;i<140 && !esriBitmap && check.checked;i++)await new Promise(r=>setTimeout(r,250));
    const after=samples(), loaded=!!esriBitmap, credit_visible=!credit.hidden,
          size=loaded?[esriBitmap.width,esriBitmap.height]:null;
    if(check.checked)check.click();
    return {loaded, credit_visible, size, changed:before.map((p,i)=>p.join()!==after[i].join()),
      original_pixels_restored:JSON.stringify(before)===JSON.stringify(samples()),released:!esriBitmap&&credit.hidden};
  })()`);
  assert.equal(r.loaded,true);
  assert.equal(r.credit_visible,true);
  assert.deepEqual(r.size,[1600,800]);
  assert.deepEqual(r.changed,[true,true,true,false,false]);
  assert.equal(r.original_pixels_restored,true);
  assert.equal(r.released,true);
  console.log(JSON.stringify({checked_utc:new Date().toISOString(),...r,
    checks:"Three pixels inside the Esri footprint and two outside; toggled the live layer off again."},null,2));
} finally { socket.close() }
