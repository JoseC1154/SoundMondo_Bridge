// FILE: esp_balance.js
// Local Designer only. No path input, device access or Library mutation.
(() => {
  if (!isLocal) return;
  const ui=id=>$('esp-'+id), scope=$('plan-scope'), panel=ui('panel');
  const source=ui('source'), consent=ui('consent'), ack=ui('ack'), status=ui('status');
  const rows=ui('rows'), findings=ui('findings'), result=ui('result'), download=ui('download');
  const roles=['lead-keys','support-pad','strings','accent','bass','texture','secondary-keys','lead'];
  const method=ui('method'), brief=ui('brief'), confirmRoles=ui('confirm');
  const example=ui('example'), sample='Lower parts 2 and 4 by four volume steps';
  const manualNext=ui('next').textContent;
  const encode=s=>new TextEncoder().encode(s);
  const equal=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
  const hex=s=>typeof s==='string' && /^[a-f0-9]{64}$/.test(s);
  const check=(ok,msg='Evidence mismatch. Inspect the original again.')=>{if(!ok) throw Error(msg);};
  const digest=async b=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',b)),
    x=>x.toString(16).padStart(2,'0')).join('');
  // AO uses sorted, compact JSON with ASCII report values.
  function canonical(v) {
    if(Array.isArray(v)) return v.map(canonical);
    return v && typeof v==='object' ? Object.fromEntries(Object.keys(v).sort().map(k=>[k,canonical(v[k])])) : v;
  }
  function add(parent,tag,text) {
    const node=document.createElement(tag);
    if(text!==undefined) node.textContent=text;
    parent.append(node);
    return node;
  }
  let pending, original, fields, approved;
  function busy(value) {
    ui('inspect').disabled=ui('review').disabled=value;
    example.disabled=value;
    download.disabled=value || !approved || !ack.checked;
  }
  function clear() {
    pending?.abort();
    pending=approved=null;
    ui('export').hidden=true;
    ack.checked=false;
    result.replaceChildren();
    status.textContent='';
    busy(false);
  }
  function exampleFits() {
    if(method.value!=='request' || !original || fields.length<4 ||
       fields.some(f=>!roles.includes(f.role.value))) return false;
    const targets=[2,4];
    const selected=targets.map(n=>fields[n-1].role.value);
    return targets.every(n=>!original.reference_only_parts.includes(n) && original.parts[n-1].original>4) &&
      fields.every((f,i)=>targets.includes(i+1) || !selected.includes(f.role.value));
  }
  example.onclick=e=>{
    if(!e.isTrusted || pending || !exampleFits()) return;
    brief.value=sample;
    configure();
    brief.focus();
    status.textContent='Example inserted. Check the Part numbers, confirm the roles and choose Review requested changes.';
  };
  function configure() {
    clear();
    confirmRoles.checked=false;
    const describe=method.value==='request';
    ui('language').hidden=!describe;
    example.hidden=!exampleFits();
    ui('next').textContent=describe?
      'Keep at least one role unchanged. Enter your request below, confirm the roles and choose Review requested changes.':manualNext;
    ui('review').textContent=describe?'Review requested changes':'Review ESP balance';
    for(const {trim} of fields || []) trim.parentElement.hidden=describe;
  }
  function reset() {
    original=fields=null;
    method.value='manual';
    brief.value='';
    configure();
    rows.replaceChildren();
    findings.replaceChildren();
    ui('controls').hidden=true;
    panel.hidden=scope.value!=='modify';
    if(panel.hidden) source.value='';
  }
  function revoke() { consent.checked=false; reset(); }
  for(const event of ['input','change']) {
    source.addEventListener(event,revoke);
    rows.addEventListener(event,configure);
    method.addEventListener(event,configure);
    brief.addEventListener(event,configure);
    confirmRoles.addEventListener(event,clear);
    $('plan-model').addEventListener(event,revoke);
    scope.addEventListener(event,revoke);
  }
  const view=$('view-designer');
  new MutationObserver(()=>{if(view.hidden) revoke();}).observe(view,{attributes:true,attributeFilter:['hidden']});
  consent.onchange=reset;
  ack.onchange=()=>{if(pending) clear(); else busy(false);};
  window.addEventListener('pagehide',revoke);
  reset();

  // Whole phrases only. No inference from names and no expansion of numbered targets.
  function reductions() {
    if(method.value==='manual') return fields.map(f=>f.trim.valueAsNumber);
    check(method.value==='request' && confirmRoles.checked,'Confirm your Part roles for this request.');
    const hint='Use digits for Part numbers and join them with “and”. Start with “Lower parts” for multiple Parts. '+
      (exampleFits()?'Choose Insert example for Parts 2 and 4, then confirm the roles again.':'Use the wording above without quotes or extra instructions.');
    check(brief.value.length<=160 && /^[ -~]+$/.test(brief.value),hint);
    const text=brief.value.trim().toLowerCase().replace(/ +/g,' ').replace(/\.$/,'');
    const pads=/^make the supporting pads a little quieter(, keep the piano as it is)?$/.exec(text);
    if(pads) {
      const has=r=>fields.some(f=>f.role.value===r);
      check(has('support-pad'),'Assign the support pad role or specify Part numbers.');
      check(!pads[1] || has('lead-keys'),'Identify the piano as lead keys or omit the piano clause.');
      return fields.map(f=>f.role.value==='support-pad'?4:0);
    }
    const match=/^lower (part [1-8]|parts [1-8](?: and [1-8]){1,7}) by ([a-z]+|[1-9]|1[0-6]) volume (steps?)$/.exec(text);
    check(match,hint);
    const words='one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen'.split(' ');
    const amount=Number(match[2]) || words.indexOf(match[2])+1;
    check(amount>0 && match[3]===(amount===1?'step':'steps'),hint);
    const ids=match[1].match(/[1-8]/g).map(Number);
    check(new Set(ids).size===ids.length && ids.every(n=>n<=fields.length),
      'List each existing Part once. This Performance has '+fields.length+' Parts.');
    return fields.map((_,i)=>ids.includes(i+1)?amount:0);
  }
  function intent() {
    const values=reductions();
    const groups=new Map();
    const lockedRoles=new Set(original.reference_only_parts.map(n=>fields[n-1].role.value));
    fields.forEach(({role},i)=>{
      const value=values[i];
      check(roles.includes(role.value),'Choose a role for Part '+(i+1)+'.');
      check(Number.isInteger(value) && value>=0 && value<=16 && value<original.parts[i].original,
        'Part '+(i+1)+' must stay above zero with at most 16 steps of reduction.');
      check(!lockedRoles.has(role.value) || value===0,
        'A role shared with a reference-only Part must stay at 0. Choose another role to reduce.');
      if(!groups.has(role.value)) groups.set(role.value,{role:role.value,parts:[],reduce:value});
      const group=groups.get(role.value);
      check(group.reduce===value,'Use the same reduction for the same role. Include every Part in the role or choose distinct roles.');
      group.parts.push(i+1);
    });
    const list=Array.from(groups.values());
    check(list.some(g=>g.reduce===0) && list.some(g=>g.reduce>0),'Keep one role unchanged and reduce another.');
    return {schema:'role-blend/2',authorized_playable_sha256:original.original,
      current_sha256:original.original,groups:list};
  }
  function show(r,raw,sha) {
    const view=new DataView(raw), start=view.getUint32(92)+20;
    check(r.schema==='esp-balance/1' && !r.written && r.original===sha && hex(r.record) &&
      Array.isArray(r.parts) && r.parts.length>=2 && r.parts.length<=8 &&
      r.parts.length===view.getUint8(start+6695) && Array.isArray(r.routes) &&
      Array.isArray(r.blockers) && Array.isArray(r.warnings) && r.warnings.length>=4 &&
      [...r.blockers,...r.warnings].every(t=>typeof t==='string' && t.length) &&
      r.parts.every((p,i)=>p.part===i+1 && typeof p.name==='string' && p.offset===start+6701+5765*i+130 &&
        p.original===view.getUint16(p.offset,true) && p.original>0 && p.original<=127));
    const refs=r.reference_only_parts;
    check(Array.isArray(refs) && equal(refs,r.parts.map(p=>p.part).filter(n=>refs.includes(n))) &&
      r.arp_master===view.getUint8(start+38) && r.motion_master===view.getUint8(start+39) &&
      Object.entries({variation:116,insertion_a:124,insertion_b:126,master:128}).every(([key,offset])=>{
        const word=view.getUint16(start+offset,true);
        return r.common_sidechains[key]===word && (word===127 || r.blockers.length);
      }));
    add(findings,'h4',r.parts.length+' AWM2 Parts · '+source.files[0].name);
    for(const b of r.blockers) add(add(findings,'p'),'strong','Blocked · '+b);
    for(const p of r.parts) {
      const enabled=Object.keys(p.receive).filter(k=>p.receive[k]===1);
      add(findings,'p','Part '+p.part+' · '+p.name+' · Volume '+p.original+' · Receive switches: '+
        (enabled.join(', ').replaceAll('_','/') || 'none in checked set'));
    }
    add(findings,'h4','Controller assignments · '+r.routes.length);
    for(const route of r.routes) add(findings,'p',(route.scope?'Part '+route.scope:'Common')+
      ' · Slot '+route.slot+' · '+route.source+' → '+route.destination+' (ID '+route.destination_id+
      ') · Raw ratio '+route.ratio_raw);
    for(const w of r.warnings) add(findings,'p',w);
    if(r.blockers.length) {
      status.textContent='Review blocked. Keep this library unchanged.';
      return;
    }
    fields=r.parts.map(p=>{
      const row=add(rows,'div');
      row.className='balance-row';
      const locked=refs.includes(p.part);
      add(row,'strong','Part '+p.part+' · '+p.name+' · Volume '+p.original+
        (locked?' · Reference only · unchanged (reduction locked at 0)':''));
      const role=add(add(row,'label','Role '),'select');
      role.setAttribute('aria-label','Role for Part '+p.part+(locked?' (reference only, unchanged)':''));
      role.add(new Option('Choose role',''));
      for(const v of roles) role.add(new Option(v.replaceAll('-',' '),v));
      const trim=add(add(row,'label','Reduce by '),'input');
      trim.setAttribute('aria-label','Reduce Part '+p.part+' by raw volume steps');
      Object.assign(trim,{type:'number',min:'0',max:locked?'0':'16',step:'1',value:'0',disabled:locked});
      return {role,trim};
    });
    original=r;
    ui('controls').hidden=false;
    status.textContent='Choose a balance method and a musical role for each Part.';
  }
  async function run(action) {
    if(pending || panel.hidden) return;
    const save=action==='download', ticket=approved, file=source.files[0];
    if(action==='inspect') reset(); else if(!save) clear();
    const job=pending=new AbortController(), timer=setTimeout(()=>job.abort(),30000);
    busy(true);
    status.textContent='Checking locally…';
    const wording=method.value==='request'?brief.value:null;
    let request;
    function guard() {
      job.signal.throwIfAborted();
      check(wording===(method.value==='request'?brief.value:null) && (!save || ticket?.wording===wording));
      check(job===pending && file===source.files[0] && consent.checked && scope.value==='modify' &&
        panel.getClientRects().length && (!request?.intent || equal(request.intent,intent())));
      if(save) check(ticket && approved===ticket && ack.checked && !ui('export').hidden &&
        ticket.visible===findings.textContent+result.textContent && equal(ticket.intent,intent()));
    }
    try {
      check(file && /\.y2l$/i.test(file.name) && file.size>112 && file.size<=96900,
        'Choose a single Forge 5.1.2 .Y2L with 2–8 AWM2 Parts.');
      check(consent.checked,'Listen to this original in ESP first. If you have permission and it is not a previous draft, check the box above Inspect library.');
      guard();
      const raw=await file.arrayBuffer(), sha=await digest(raw);
      guard();
      request={action,source:sha};
      if(action!=='inspect') {
        check(original?.original===sha);
        request.intent=intent();
      }
      if(save) Object.assign(request,{ticket:ticket.id,acknowledge:ticket.risk});
      const info=encode(JSON.stringify(request)), header=new DataView(new ArrayBuffer(4));
      header.setUint32(0,info.length);
      const response=await fetch('/api/esp-balance',{method:'POST',mode:'same-origin',redirect:'error',
        cache:'no-store',signal:job.signal,headers:{'Content-Type':'application/octet-stream'},
        body:new Blob([header.buffer,info,raw])});
      guard();
      const type=response.headers.get('Content-Type'), length=Number(response.headers.get('Content-Length'));
      check(length>0 && length<=100000);
      if(!response.ok) {
        const e=type==='application/json' && (await response.json()).error;
        throw Error(typeof e==='string'?e:'Bridge unavailable.');
      }
      if(save) {
        check(type==='application/octet-stream' && length===raw.byteLength);
        const bytes=await response.arrayBuffer();
        check(await digest(bytes)===ticket.draft && await digest(await file.arrayBuffer())===sha);
        guard();
        exportFile(bytes,'ESP balance trial '+ticket.draft.slice(0,12),'.Y2L');
        clear();
        status.textContent='Download requested. Review again for another copy.';
        return;
      }
      check(type==='application/json');
      const data=await response.json();
      guard();
      if(action==='inspect') return show(data,raw,sha);
      const {review_sha256:risk,...review}=data.report;
      check(hex(data.ticket) && hex(risk) && await digest(encode(JSON.stringify(canonical(review))))===risk);
      guard();
      const expected=raw.slice(0), edits=[];
      const values=reductions();
      const parts=original.parts.map((p,i)=>{
        const reduce=values[i], proposed=p.original-reduce;
        if(reduce) {
          new Uint8Array(expected)[p.offset]=proposed;
          edits.push({offset:p.offset,old:p.original,new:proposed});
        }
        return {...p,role:fields[i].role.value,reduce,proposed};
      });
      check(equal(review.parts,parts) && equal(review.intent,request.intent) && equal(review.edits,edits) &&
        equal(review.reference_only_parts,original.reference_only_parts) &&
        equal(review.common_sidechains,original.common_sidechains) &&
        review.arp_master===original.arp_master && review.motion_master===original.motion_master &&
        equal(review.routes,original.routes) && equal(review.blockers,[]) && review.original===sha &&
        review.record===original.record && equal(review.warnings.slice(0,original.warnings.length),original.warnings) &&
        review.draft===await digest(expected));
      guard();
      if(wording!==null) {
        add(result,'h4','Proposed Part Volume changes · '+file.name);
        add(result,'p',wording);
        add(result,'p','Original → proposed · raw steps only. All other bytes unchanged. Audition the separate draft in ESP.');
      }
      for(const p of parts) add(result,'p','Part '+p.part+' · '+p.role+' · '+p.original+' → '+p.proposed+
        (original.reference_only_parts.includes(p.part)?' · Reference only · unchanged':
          p.reduce?' · −'+p.reduce+(p.reduce===1?' raw step':' raw steps'):' · unchanged'));
      for(const w of review.warnings) add(add(result,'p'),'strong',w);
      const evidence=add(result,'details');
      add(evidence,'summary','Review digest and exact changes');
      add(evidence,'pre',JSON.stringify(data.report,null,2));
      approved={wording,intent:request.intent,id:data.ticket,risk,draft:review.draft,visible:findings.textContent+result.textContent};
      ui('export').hidden=false;
      status.textContent='Structural review complete. One download within five minutes.';
    } catch(error) {
      if(job===pending) {
        const timedOut=job.signal.aborted;
        if(save) clear();
        status.textContent=timedOut?'Timed out. Inspect again.':'Unavailable. '+error.message;
      }
    } finally {
      clearTimeout(timer);
      if(job===pending) {pending=null;busy(false);}
    }
  }
  for(const action of ['inspect','review','download']) ui(action).onclick=e=>{if(e.isTrusted) run(action);};
})();
