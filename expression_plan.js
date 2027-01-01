// FILE: expression_plan.js
// Read-only companion to experiments/expression_designer/{pressure,handoff}.py.
(() => {
  'use strict';
  const el = id => document.getElementById('gesture-'+id);
  const lab = id => document.getElementById('lab-'+id);
  const SKETCH='pressure-sketch/1', GF='pressure-handoff/1';
  const reference='https://data.yamaha.com/files/download/other_assets/7/2172427/MONTAGE-M_data_list_En_H0.pdf';
  // H0 [ordinary id, page, key-specific id]. Cross-checked against DX in tests.
  const shared={volume:[55,199,null],reverb_send:[50,199,null],variation_send:[51,199,null]};
  const engines={
    AWM2:{element_level:[60,199,2],element_pan:[61,199,3],element_cutoff:[85,200,9],element_resonance:[86,200,10]},
    'FM-X':{operator_output:[106,200,26],filter_cutoff:[102,200,17],filter_resonance:[103,200,18],feedback:[104,200,19]},
    'AN-X':{oscillator_output:[136,200,39],filter_cutoff:[142,201,42],filter_resonance:[145,201,45]}
  };
  const labels={external_channel:'external channel',external_poly:'external per note',m6_channel:'M6 channel'};
  const suggestion={direction:'increase',curve:'linear',depth:'subtle'};
  const guard = ok => { if (!ok) throw Error('Invalid plan'); };
  const own = (obj,k) => typeof k==='string' && Object.hasOwn(obj,k);
  const bounded = (n,max) => Number.isInteger(n) && n>=1 && n<=max;
  const fields = (x,keys) => guard(x && typeof x==='object' && !Array.isArray(x) &&
    Object.keys(x).sort().join(' ')===keys && Object.keys(x).length===keys.split(' ').length &&
    keys.split(' ').every(k=>own(x,k)));
  // Match GF's sorted compact ASCII wire format. Exact bytes also reject duplicate keys.
  function canonical(x) {
    if (Array.isArray(x)) return '['+x.map(canonical).join(',')+']';
    if (x && typeof x==='object') return '{'+Object.keys(x).sort().map(k=>JSON.stringify(k)+':'+canonical(x[k])).join(',')+'}';
    return JSON.stringify(x).replace(/[^\x00-\x7e]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0'));
  }
  function profile() {
    const instrument=el('alias').value, part=Number(el('part').value), engine=lab('engine').value;
    guard(/^[A-Za-z0-9_-]{1,32}$/.test(instrument) && bounded(part,16) && own(engines,engine));
    return {instrument,part,engine};
  }
  function shape(s) {
    fields(s,'curve depth direction');
    guard(['increase','decrease'].includes(s.direction) && ['linear','early','late'].includes(s.curve)
      && ['subtle','moderate','strong'].includes(s.depth));
    return s;
  }
  function describe(r,profile,enabled,keep) {
    fields(r,'override slot source suggestion target');
    const {part,engine}=profile, {source,target,slot}=r;
    const allowed={...shared,...engines[engine]};
    guard(own(labels,source) && own(allowed,target) && bounded(slot,4));
    const [ordinary,pageNo,key]=allowed[target], poly=source==='external_poly';
    const id=poly?key:ordinary, table=poly?'key_specific':'ordinary', mode=poly?'PAT':'CAT';
    const occupancy=!poly && enabled.includes(slot)?'enabled':'unknown';
    const field=poly?'key_slots':'part_slots', reasons=[], conflicts=[];
    if (occupancy==='enabled') reasons.push('inspector_enabled');
    if (keep[field].includes(slot)) reasons.push('declared_preserve');
    if (reasons.length) conflicts.push({field,value:slot,reasons});
    if (keep.targets.includes(target)) conflicts.push({field:'targets',value:target,reasons:['declared_preserve']});
    const status=id===null?'unavailable':conflicts.length?'blocked_conflict':'blocked_incomplete';
    const initial=shape(r.suggestion), effective=r.override===null?initial:shape(r.override);
    let summary='Part '+part+' ('+engine+') · '+labels[source]+' '+mode+' · '+(poly?'key set ':'row ')+slot+
      ' · '+effective.direction+' '+target.replaceAll('_',' ')+' ('+effective.depth+', '+effective.curve+') · '+
      (r.override?'manual':'suggested')+' · '+status.replaceAll('_',' ');
    if (occupancy==='enabled') summary+=' · existing Part assignment enabled';
    if (conflicts.some(c=>c.reasons.includes('declared_preserve'))) summary+=keep===reservation?' · reserved in example':' · reserved by player';
    if (id===null) summary+=' · no direct per-note destination listed';
    return {engine,target,table,id,page:poly?207:pageNo,evidence:id===null?'unavailable':'documented',
      part,source,slot,mode,occupancy,effective,conflicts,status,summary};
  }
  const reservation={part_slots:[1],key_slots:[],targets:[]};
  function sketch(p,route) {
    const row=describe(route,p,[],reservation);
    guard(canonical(route.suggestion)===canonical(suggestion));
    return {schema:SKETCH,model:'MONTAGE M6',...p,route,table:row.table,id:row.id,status:row.status,
      scope:'Research example only. Row 1 reserved. No slot verified. No assignment or response tested.'};
  }
  function caption(r,row) {
    const s=r.suggestion;
    const details=row.id===null?'':' · H0 '+(row.mode==='PAT'?'key':'ordinary')+' ID '+row.id+
      (row.occupancy==='enabled'?' · reported enabled':' · occupancy unknown');
    return row.summary+details+(r.override?' · original idea '+s.direction+', '+s.depth+', '+s.curve:'');
  }
  function list(a,max,test,ordered=false) {
    guard(Array.isArray(a) && a.length<=max && new Set(a).size===a.length &&
      a.every((v,i)=>test(v) && (!ordered || !i || v>a[i-1])));
  }
  async function inspect(bytes,p,hash) {
    guard(bytes.byteLength<=32768);
    const raw=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(bytes);
    const packet=JSON.parse(raw);
    const exact = obj => guard(raw===canonical(obj) || raw===canonical(obj)+'\n');
    const title='Untrusted · read only · M6 '+p.instrument+' · ';
    if (packet.schema===SKETCH) {
      const expected=sketch(p,packet.route);
      exact(expected);
      return title+expected.scope+'\n'+caption(packet.route,describe(packet.route,p,[],reservation));
    }
    const req=packet.body.request, inv=req.inventory, keep=req.preserve;
    fields(req,'instrument inventory model preserve routes schema');
    fields(inv,'common_enabled engine part part_enabled sha256');
    guard(req.schema===GF && req.model==='MONTAGE M6' && req.instrument===p.instrument &&
      p.engine!=='AN-X' && inv.engine===p.engine && inv.part===p.part && p.part<=8 &&
      /^[0-9a-f]{64}$/.test(hash) && inv.sha256===hash && canonical(req).length<=8192);
    for (const a of [inv.common_enabled,inv.part_enabled]) list(a,32,v=>bounded(v,32),true);
    fields(keep,'common_knobs common_slots key_slots part_knobs part_slots targets');
    const allowed={...shared,...engines[p.engine]};
    list(keep.targets,Object.keys(allowed).length,v=>own(allowed,v));
    for (const [k,n] of Object.entries({common_knobs:8,part_knobs:8,common_slots:32,part_slots:32,key_slots:4}))
      list(keep[k],n,v=>bounded(v,n));
    guard(Array.isArray(req.routes) && bounded(req.routes.length,8));
    const review=req.routes.map(r=>describe(r,p,inv.part_enabled,keep));
    for (const keys of [review.map(r=>r.target),review.map(r=>r.table+r.slot)]) guard(new Set(keys).size===review.length);
    const scope='Planning only. No assignment or response verified.';
    const body={request:req,review,matrix:'dx-pressure/1',revision:'H0',reference,scope,
      physical_identity:'unknown',key_inventory:'unknown',response:'untested',assignment_proven:false,
      midi_authorized:false,write_authorized:false,sync_authorized:false,gain_authorized:false,receipt:null};
    const digest=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(canonical(body)));
    const sha256=Array.from(new Uint8Array(digest),x=>x.toString(16).padStart(2,'0')).join('');
    exact({schema:GF,body,sha256});
    return title+'Snapshot hash matches your entry only. Inventory and intent unverified. '+scope+'\n'+
      review.map((row,i)=>caption(req.routes[i],row)).join('\n');
  }

  let manual=false, epoch=0, opened='';
  function save(name,text,type='text/plain;charset=utf-8') {
    const a=document.createElement('a');
    a.download=name;
    a.href=URL.createObjectURL(new Blob([text],{type}));
    try { a.click(); } finally { setTimeout(()=>URL.revokeObjectURL(a.href),1000); }
  }
  function current() {
    const p=profile(), source=lab('source').value, slot=Number(lab('slot').value);
    const target=lab('target').value.toLowerCase().replaceAll(' ','_').replace(/^part_volume$/,'volume');
    const custom=Object.fromEntries(Object.keys(suggestion).map(k=>[k,el(k).value]));
    const route={source,target,slot,suggestion,override:manual?custom:null};
    return {packet:sketch(p,route),text:caption(route,describe(route,p,[],reservation))};
  }
  function close() {
    epoch++;
    opened='';
    el('copy').disabled=true;
    el('view').textContent='';
    el('file').value='';
    el('status').textContent='No file open. Your choices stay separate.';
  }
  function refresh() {
    try {
      el('preview').textContent=current().text+' · No assignment or response verified.';
      el('print').disabled=el('save').disabled=false;
    } catch {
      el('preview').textContent='Choose a listed gesture and an alias using letters, digits, - or _.';
      el('print').disabled=el('save').disabled=true;
    }
  }
  for (const k of Object.keys(suggestion)) el(k).onchange=()=>{manual=true; refresh();};
  for (const k of ['source','target','slot']) lab(k).addEventListener('change',refresh);
  lab('engine').addEventListener('change',()=>{close(); refresh();});
  el('alias').oninput=el('part').onchange=()=>{close(); refresh();};
  el('hash').oninput=el('clear').onclick=close;
  el('reset').onclick=()=>{
    manual=false;
    for (const [k,v] of Object.entries(suggestion)) el(k).value=v;
    refresh();
  };
  el('save').onclick=el('print').onclick=event=>{
    try {
      const {packet,text}=current();
      if (event.currentTarget===el('print')) {
        save('Expression-sketch.txt',['SynthKitchen · M6 sketch · '+packet.instrument,packet.scope,text].join('\n'));
      } else save('Expression-sketch.json',canonical(packet),'application/json');
    } catch { el('preview').textContent='Could not save. Check the gesture and alias.'; }
  };
  el('copy').onclick=()=>{
    if (!opened) return;
    try { save('Expression-review.txt','SynthKitchen · imported plan\n'+opened); }
    catch { el('status').textContent='Could not save. Previous review retained.'; }
  };
  el('file').onchange=async()=>{
    const file=el('file').files?.[0];
    if (!file) return;
    const token=++epoch;
    el('file').value='';
    el('copy').disabled=true;
    el('status').textContent='Reading locally…';
    try {
      const p=profile(), hash=el('hash').value;
      guard(bounded(file.size,32768));
      const bytes=await file.arrayBuffer();
      guard(bytes.byteLength===file.size);
      const text=await inspect(bytes,p,hash);
      if (token!==epoch) return;
      guard(canonical(profile())===canonical(p) && el('hash').value===hash);
      opened=text;
      el('copy').disabled=false;
      el('view').textContent=text;
      el('status').textContent='Opened for review only. Your choices are unchanged.';
    } catch {
      if (token===epoch) el('copy').disabled=!opened;
      if (token===epoch) el('status').textContent='Could not open. Check the original JSON, alias, Part, engine and snapshot hash. '+
        (el('view').textContent?'Previous review retained.':'No file open.');
    }
  };
  refresh();
})();
