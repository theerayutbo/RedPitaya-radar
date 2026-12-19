// Run with Node 18+ from the repository root. Only execute our own demo template.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const {execFileSync} = require("node:child_process");
const page = execFileSync(process.env.PYTHON || "python3", ["-c",
  "from tools.prism_scope import html, offline; print(html(offline()))"
], {encoding:"utf8", maxBuffer:2**21});
const script = page.split("<script>")[1].split("</script>")[0];

const rfScript = execFileSync(process.env.PYTHON || "python3", ["-c",
  "from tools.prism_scope import html, offline; print(html(offline(count=56,radio=True)))"
], {encoding:"utf8", maxBuffer:2**21}).split("<script>")[1].split("</script>")[0];

function viewer(width, streaming, radio=false) {
  const elements = {}, labels = [], translated = [], packets = [];
  const ctx = new Proxy({fillText: s => labels.push(s)}, {get: (obj,k)=>obj[k] || (()=>{})});
  function element(id) {
    return {
      dataset:{}, children:[], style:{}, classList:{add(){},toggle(){}},
      hasAttribute(name){return name in this}, getAttribute(name){return this[name]},
      setAttribute(name,value){this[name]=value},
      clientWidth:width, clientHeight:id==="timeline"?(radio?205:124):id==="response"?225:316,
      getContext:()=>ctx, value:id==="zoom"?"256":"",
      showModal(){this.open=true}, checkValidity:()=>true,
      replaceChildren(){}, insertRow:()=>({insertCell:()=>({appendChild(){}})})
    };
  }
  for(const [,id] of page.matchAll(/\bid="([^"]+)"/g)) elements[id]=element(id);
  for(const [,tag,attrs,th,content] of page.matchAll(/<(\w+)([^<>]*?) data-th="([^"]+)">([^<]*)<\//g)){
    const id=attrs.match(/\bid="([^"]+)"/)?.[1];
    const el=id?elements[id]:element(tag);
    el.textContent=content; el.dataset.th=th;
    translated.push(el);
  }
  assert.ok(translated.length>=30);
  const document={body:element("body"),documentElement:{}, getElementById:id=>elements[id],
    querySelectorAll:()=>translated, createElement:element};
  const sandbox={document,navigator:{language:"en"},performance,devicePixelRatio:1,
    setTimeout(){},clearTimeout(){},requestAnimationFrame(){},addEventListener(){},
    AbortController,fetch:async url=>{
      const p=packets.shift();
      assert.equal(url,"frames/"+p.start);
      return {ok:true,json:async()=>p};
    }};
  vm.createContext(sandbox);
  const run=expr=>vm.runInContext(expr,sandbox);
  // Drive polling explicitly in the mock event loop.
  run((radio?rfScript:script).replace("if(live)poll();","").replace("const $=id=>",streaming?
    'globalThis.samples=D.frames; Object.assign(D,{source:"BOARD DMA",streaming:true,frames:[],count:samples.length,status:"Waiting for terminal"}); const $=id=>':
    "const $=id=>"));
  return {run,el:elements,labels,packets,document};
}

async function check() {
  for(const width of [340,810]){
    const {run,el,labels,document}=viewer(width,false);
    assert.equal(el.source.textContent,"SIMULATION");
    for(const [i,state] of [[0,"AIR CAL"],[73,"MOVING"],[105,"OFFSET"],[155,"QUIET"]]){
      run("seek("+i+")");
      assert.equal(el.flag.textContent,"● "+state);
      assert.equal(el.dist.textContent,i===105?"≈ 2.5":"—");
      const before=run("JSON.stringify([i,points,playing])");
      el.th.onclick();
      assert.equal(document.documentElement.lang,"th");
      assert.match(el.cal.textContent,/สอบเทียบ/);
      assert.match(el.heading.textContent,/[ก-ฮ]/);
      assert.ok(labels.includes("ขดลวดรับ"));
      assert.equal(run("JSON.stringify([i,points,playing])"),before);
      el.en.onclick();
      assert.match(el.cal.textContent,/Calibrate/);
    }
    el.mode.onclick({target:{dataset:{m:"fft"}}});
    assert.equal(el.zoom.hidden,true);
    run("seek(105)");el.cal.onclick();
    assert.equal(el.add.disabled,false);
    el.reset.onclick();el.gap.value="3";el.add.onclick();
    assert.equal(run("points.length"),1);
    assert.equal(el.dist.textContent,"—");
    assert.equal(run("validProfile([[1,5,1],[2,4,1],[3,1,0]])"),false);
    run("points=[[1,3,0],[2,2,0],[3,1,0]];draw()");
    assert.equal(el.dist.textContent,"—");
  }
  for(const width of [340,810]){
    const {run,el,labels,packets}=viewer(width,true,true);
    packets.push({start:0,status:"Receiving",frames:run("samples.slice(0,33)")});
    await run("poll()");
    assert.equal(el.heading.textContent,"Possible hand");
    assert.ok(+el.shift.textContent < -2.4);
    assert.ok(+el.drop.textContent > 50);
    assert.ok(labels.includes("MHz"));
    assert.equal(el.dist.textContent,undefined);
    el.th.onclick();
    assert.match(el.heading.textContent,/มือ/);
    assert.equal(el.halfWave.textContent,"0–2.05 µs");
    run("seek(5)");
    assert.match(el.heading.textContent,/ฐาน/);
    el.en.onclick();el.play.onclick();
    packets.push({start:33,status:"Complete",frames:run("samples.slice(33)")});
    await run("poll()");
    assert.equal(el.heading.textContent,"Near baseline");
    run("offline=true;draw()");
    assert.equal(el.shift.textContent,"—");
  }
  const {run,el,packets}=viewer(810,true);
  assert.equal(el.play.disabled,true);
  async function receive(start,end,status="Receiving"){
    packets.push({start,status,frames:run("samples.slice("+start+","+end+")")});
    await run("poll()");
    assert.equal(run("F.length"),end);
  }
  await receive(0,74);
  assert.equal(el.heading.textContent,"Possible motion");
  el.play.onclick();el.th.onclick();
  await receive(74,106);
  assert.equal(run("i"),73);
  el.play.onclick();
  assert.equal(run("i"),105);
  assert.equal(el.dist.textContent,"—");
  await el.file.onchange({target:{files:[{size:50,text:async()=>JSON.stringify({
    schema:"prism-gap-v1",sim:true,preset:true,points:[]
  })}]}});
  assert.match(el.prompts.textContent,/ไม่ตรง/);
  run("offline=true;draw()");
  assert.equal(el.dist.textContent,"—");
  assert.match(el.flag.textContent,/ข้อมูลเก่า/);
  await receive(106,180,"Complete");
  assert.equal(run("playing"),false);
  assert.equal(el.liveNote.hidden,true);
  console.log("Scope UI checks passed (mock DOM and canvas).");
}
check().catch(err=>{console.error(err);process.exitCode=1});
