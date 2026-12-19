// Phase 3E. Pure functions shared by the live view, replay and CSV export.
// Shift is signed MHz. Drop and its spread are percentage points.
const RFGap = (() => {
  const gaps = [1, 2, 3, 5, 10];
  const schema = "prism-rf-gap-v1";
  const finite = Number.isFinite;
  const sameAir = (a,b) => Math.abs(a.air-b.air) <= .5 &&
    Math.max(a.band,b.band) <= 1.15*Math.min(a.band,b.band);

  function reading(frames, end) {
    if (end < 4 || end >= frames.length) return null;
    const window = frames.slice(end-4, end+1);
    if (!window.every((r,j) => r.gap_features && r.i === end-4+j &&
        ["HAND LIKELY","QUIET","DRIFT"].includes(r.state) &&
        (!r.stage || r.stage === "test") &&
        (!j || r.t === null || (r.t > window[j-1].t && r.t-window[j-1].t <= .35)))) return null;
    const sample = window.map(r => r.gap_features);
    const {air,band,floorMHz,floorPct} = sample[0];
    const shifts = sample.map(v => v.shift).sort((a,b)=>a-b);
    const drops = sample.map(v => v.drop).sort((a,b)=>a-b);
    const shift = shifts[2], drop = drops[2];
    const ds = Math.max(shift-shifts[0], shifts[4]-shift);
    const dd = Math.max(drop-drops[0], drops[4]-drop);
    if (![air,band,shift,drop,ds,dd,floorMHz,floorPct].every(finite) ||
        ds > .35 || dd > 6 || ds >= -shift || dd >= drop ||
        !(shifts[4] < -floorMHz && drops[0] > floorPct)) return null;
    return {air, band, shift, drop, ds: Math.max(ds,floorMHz), dd: Math.max(dd,floorPct)};
  }

  function validate(raw, sim) {
    if (raw?.schema !== schema || raw.sim !== sim || !Array.isArray(raw.points) ||
        raw.points.length > gaps.length) throw Error("profile");
    const seen = new Set();
    return raw.points.map(p => {
      const {cm, air, band, shift, drop, ds, dd} = p;
      if (!gaps.includes(cm) || seen.has(cm) ||
          ![air,band,shift,drop,ds,dd].every(finite) ||
          air < 15 || air > 30 || band <= 0 || shift >= 0 || air+shift < 15 ||
          drop <= 0 || drop > 100 || ds < .05 || ds >= -shift || dd < 2 || dd >= drop)
        throw Error("reference");
      seen.add(cm);
      return {cm,air,band,shift,drop,ds,dd};
    }).sort((a,b)=>a.cm-b.cm);
  }

  function issue(points) {
    for (let k=0; k<points.length; k++) {
      const b = points[k], a = points[k-1];
      if (points.some(p => !sameAir(p,b))) return "air";
      if (a && (b.shift <= a.shift || b.drop >= a.drop ||
          (b.shift-a.shift <= a.ds+b.ds && a.drop-b.drop <= a.dd+b.dd)))
        return "overlap";
    }
    return points.length === gaps.length ? null : "incomplete";
  }

  function estimate(points, v) {
    const problem = issue(points);
    if (problem) return {reason:problem};
    if (!v) return {reason:"unstable"};
    if (!points.every(p=>sameAir(p,v))) return {reason:"air"};
    const first=points[0], last=points[4];
    // Match within observed endpoint scatter, never extend the curve.
    if (v.shift < first.shift-first.ds || v.shift > last.shift+last.ds ||
        v.drop > first.drop+first.dd || v.drop < last.drop-last.dd)
      return {reason:"outside"};
    const sx=last.shift-first.shift, sy=first.drop-last.drop;
    // Project onto each adjacent pair in dimensionless feature space.
    let best=null;
    for (let k=1; k<points.length; k++) {
      const a=points[k-1], b=points[k];
      const dx=(b.shift-a.shift)/sx, dy=(b.drop-a.drop)/sy;
      const x=(v.shift-a.shift)/sx, y=(v.drop-a.drop)/sy;
      const u=Math.max(0,Math.min(1,(dx*x+dy*y)/(dx*dx+dy*dy)));
      const error=Math.hypot(x-u*dx,y-u*dy);
      if (!best || error<best.error) best={error,cm:a.cm+u*(b.cm-a.cm)};
    }
    return best.error <= .10 ? {cm:best.cm,reason:"ok"} : {reason:"mismatch"};
  }

  return {gaps,schema,reading,validate,issue,estimate};
})();

function installRFGap(){
  const {gaps,schema,reading,validate,issue,estimate}=RFGap;
  const dialog=$("rfDialog");
  const demo=sim && Array.isArray(D.demoAnchors);
  let refs=demo?validate({schema,sim,points:D.demoAnchors.map(([cm,end])=>
    ({cm,...reading(F,end)}))},sim):[];
  const current=()=>offline||D.status.startsWith("Stopped")?null:reading(F,i);
  const result=end=>estimate(refs,reading(F,end));
  const message=reason=>({
    incomplete:T("Record all five reference gaps.","เก็บจุดอ้างอิงให้ครบทั้ง 5 ระยะ"),
    unstable:T("Hold still for five clear frames above air noise.","รอ 5 เฟรมที่นิ่งและแยกจากสัญญาณพื้นหลังได้"),
    air:T("Air references differ. Check the setup and repeat.","ค่าฐานต่างกันเกินเกณฑ์ ตรวจชุดทดลองแล้ววัดซ้ำ"),
    overlap:T("Responses overlap or reverse. Repeat the marked gaps.","สัญญาณทับกันหรือเรียงกลับทาง วัดระยะที่ทำเครื่องหมายซ้ำ"),
    outside:T("Outside the calibrated response.","อยู่นอกช่วงที่สอบเทียบ"),
    mismatch:T("Shift and drop disagree with the profile.","การเลื่อนและการลดลงไม่สอดคล้องกับโปรไฟล์"),
    stale:T("Stream stopped. No current estimate.","สตรีมหยุดแล้ว ไม่มีค่าระยะปัจจุบัน"),
    ok:sim?T("Simulation only · illustrative gap","ระยะสมมติจากข้อมูลจำลองเท่านั้น"):
      T("Profile match only. Keep the same hand and pose.","ประมาณจากโปรไฟล์ ใช้มือและท่าเดิมเท่านั้น")
  })[reason];

  function trend(){
    const [c,w,h]=ctx("rfTrend");
    const x=k=>26+(w-34)*k/(total()-1), y=cm=>9+(h-18)*(10-cm)/9;
    for(const cm of [1,5,10]){
      segment(c,26,y(cm),w-8,y(cm));
      label(c,String(cm),18,y(cm)+3,muted,"right",10);
    }
    const values=F.map((_,k)=>result(k).cm);
    series(c,values,x,y,green);
    segment(c,x(i),4,x(i),h-4,muted,[3,3]);
    values.forEach((cm,k)=>{
      if(cm===undefined)return;
      c.fillStyle=k===i?gold:green;
      c.beginPath(); c.arc(x(k),y(cm),k===i?3.5:1.2,0,2*Math.PI); c.fill();
    });
  }

  function refresh(){
    const stale=offline||D.status.startsWith("Stopped");
    const out=stale?{reason:"stale"}:result(i);
    $("rfTrend").hidden=stale||!!issue(refs)||!F.length;
    if(!$("rfTrend").hidden)trend();
    text("rfDistance",out.cm===undefined?"—":"≈ "+norm(out.cm,1));
    text("rfReason",message(out.reason));
    text("rfCount",(sim?T("SIM · ","จำลอง · "):"")+refs.length+" / 5");
    if (dialog.open) {
      const v=current();
      text("rfReading",v?"F "+(i+1)+"   /   "+norm(v.shift,3)+" MHz   /   "+norm(v.drop,1)+"%":message(stale?"stale":"unstable"));
      $("rfAdd").disabled=!v;
    }
    for(const cm of gaps){
      const el=$("mark"+cm);
      el.classList.toggle("recorded",refs.some(p=>p.cm===cm));
      el.classList.toggle("matched",out.cm!==undefined && Math.abs(out.cm-cm)<.05);
    }
  }

  function table(){
    const body=$("rfTable");
    body.replaceChildren();
    for(const cm of gaps){
      const point=refs.find(p=>p.cm===cm);
      const conflict=point && refs.some(p=>p!==point &&
        ["overlap","air"].includes(issue([p,point].sort((a,b)=>a.cm-b.cm))));
      const tr=body.insertRow();
      tr.insertCell().textContent=cm+(conflict?" ⚠":"");
      tr.insertCell().textContent=point?norm(point.shift,2)+" ± "+norm(point.ds,2):"—";
      tr.insertCell().textContent=point?norm(point.drop,1)+" ± "+norm(point.dd,1):"—";
      const cell=tr.insertCell();
      if(point){
        const remove=document.createElement("button");
        remove.textContent="×";
        remove.setAttribute("aria-label",T("Remove ","ลบ ")+cm+" cm");
        remove.onclick=()=>{refs=refs.filter(p=>p.cm!==cm);text("rfMsg","");table()};
        cell.appendChild(remove);
      }
    }
    const problem=issue(refs);
    text("rfFit",problem?message(problem):T("Ready. Check a separate gap before relying on estimates.",
      "พร้อมประมาณระยะ ตรวจซ้ำที่ระยะอื่นก่อนใช้งาน"));
    $("rfSave").disabled=!refs.length;
    $("rfSelect").value=String(gaps.find(cm=>!refs.some(p=>p.cm===cm))||1);
    refresh();
  }

  $("rfCal").onclick=$("rfCalTop").onclick=()=>{
    if(F.length)playing=false;
    dialog.showModal();
    text("rfMsg",sim?T("Demo profile only. Incompatible with board data.","โปรไฟล์จำลอง ใช้กับบอร์ดจริงไม่ได้"):
      T("Save a partial profile after each run and load it in the next one.","บันทึกโปรไฟล์หลังแต่ละรอบ แล้วโหลดเพิ่มจุดในรอบต่อไป"));
    table();draw();
  };
  $("rfAdd").onclick=()=>{
    const v=current(),cm=Number($("rfSelect").value);
    if(!v||!gaps.includes(cm))return;
    refs=validate({schema,sim,points:[...refs.filter(p=>p.cm!==cm),{cm,...v}]},sim);
    text("rfMsg",T("Updated reference at ","บันทึกจุดที่ ")+cm+" cm");
    table();
  };
  $("rfClear").onclick=()=>{refs=[];text("rfMsg","");table()};
  $("rfSave").onclick=()=>save("prism-rf-gap-"+(sim?"sim":"board")+".json",
    JSON.stringify({schema,sim,points:refs},null,2),"application/json");
  $("rfLoad").onclick=()=>$("rfFile").click();
  $("rfFile").onchange=async e=>{
    try{
      const file=e.target.files[0];
      if(!file||file.size>16000)throw Error("size");
      refs=validate(JSON.parse(await file.text()),sim);
      text("rfMsg",T("Profile loaded. Check hand, drive and wiring.","โหลดแล้ว ตรวจมือ ระดับส่ง และการต่อสาย"));
      table();
    }catch{
      text("rfMsg",T("Invalid profile or wrong data source.","ไฟล์ไม่ถูกต้องหรือแหล่งข้อมูลไม่ตรงกัน"));
    }
    e.target.value="";
  };
  if(demo){
    $("rfJump").hidden=false;
    for(const [cm,end] of [...D.demoAnchors,[4,D.checkFrame]]){
      const jump=$("jump"+cm);
      jump.onclick=()=>seek(end);
    }
  }
  return {refresh,result};
}
