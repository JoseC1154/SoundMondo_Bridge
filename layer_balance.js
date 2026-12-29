// FILE: layer_balance.js
// Local Designer only. No mixer state, Library entry, automatic downloads or device access.
(() => {
  if (!isLocal) return;
  const el = id => $('balance-'+id);
  const panel=el('panel'), rows=el('rows'), result=el('result'), status=el('status');
  const load=el('load'), review=el('review'), controls=el('controls'), consent=el('consent');
  const roles=['lead-keys','support-pad','strings','accent','bass','texture','secondary-keys','lead'];
  const scope=$('plan-scope'), files=()=>[el('original').files[0],el('current').files[0]];
  const empty=new ArrayBuffer(0);
  const recordSize=n=>14969+8273*(n-1);
  const exports=el('export'), exportStatus=el('export-status');
  let snapshot, pending, approved;
  function add(parent,tag,text) {
    const node=document.createElement(tag);
    if (text!==undefined) node.textContent=text;
    parent.append(node);
    return node;
  }
  function clear() {
    pending?.abort();
    pending=null;
    approved=null;
    exports.hidden=true;
    exportStatus.textContent='';
    load.disabled=review.disabled=false;
    result.replaceChildren();
    status.textContent='';
  }
  function reset() {
    clear();
    snapshot=null;
    controls.hidden=true;
    rows.replaceChildren();
    panel.hidden=scope.value!=='modify';
    if (panel.hidden) el('original').value=el('current').value='';
  }
  function deselect() { consent.checked=false; reset(); }
  for (const field of [el('original'),el('current')]) {
    field.addEventListener('input',deselect);
    field.addEventListener('change',deselect);
  }
  consent.addEventListener('change',reset);
  scope.addEventListener('change',deselect);
  $('plan-model').addEventListener('change',reset);
  rows.addEventListener('input',clear);
  rows.addEventListener('change',clear);
  window.addEventListener('pagehide',deselect);
  reset();

  async function hash(bytes) {
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
                      n=>n.toString(16).padStart(2,'0')).join('');
  }
  function forge(bytes,n,signal,library=false) {
    const type=library?'attack-library':'legacy-dpfm';
    signal.throwIfAborted();
    const id=crypto.randomUUID(), copy=bytes.slice(0);
    return new Promise((resolve,reject)=>{
      const timer=setTimeout(fail,20000);
      function cleanup() {
        clearTimeout(timer);
        window.removeEventListener('message',receive);
        signal.removeEventListener('abort',fail);
      }
      function fail() {
        cleanup();
        reject(Error('Forge could not convert this source. Check the local converter and MODX AWM2 format.'));
      }
      function receive(e) {
        if(e.source!==frame.contentWindow || e.data?.id!==id || e.data.type!==type+'-result') return;
        if(!(e.data.bytes instanceof ArrayBuffer) || e.data.bytes.byteLength!==recordSize(n)) return fail();
        cleanup();
        const record=e.data.bytes.slice(0);
        if(!library) return resolve(record);
        const lib=e.data.library;
        if(!(lib instanceof ArrayBuffer) || lib.byteLength>recordSize(n)+24020) return fail();
        resolve({record,library:lib.slice(0)});
      }
      signal.addEventListener('abort',fail);
      window.addEventListener('message',receive);
      try { frame.contentWindow.postMessage({type,id,name:'Blend',bytes:copy},'*',[copy]); }
      catch { fail(); }
    });
  }
  async function post(path,records,signal,binarySize=0) {
    signal.throwIfAborted();
    const header=new ArrayBuffer(records.length*4), view=new DataView(header);
    records.forEach((r,i)=>view.setUint32(4*i,r.byteLength));
    const res=await fetch('/api/'+path,{method:'POST',mode:'same-origin',redirect:'error',
      cache:'no-store',signal,headers:{'Content-Type':'application/octet-stream'},body:new Blob([header,...records])});
    const size=Number(res.headers.get('Content-Length')), type=res.headers.get('Content-Type');
    if(!Number.isInteger(size) || size<1 || size>50000) throw Error('Unexpected Bridge response.');
    if(!res.ok) {
      const error=type==='application/json' && (await res.json()).error;
      throw Error(typeof error==='string' ? error : 'Local review unavailable. Check the Bridge version.');
    }
    if(binarySize && size===binarySize && type==='application/octet-stream') return res.arrayBuffer();
    if(!binarySize && type==='application/json') return res.json();
    throw Error('Unexpected review format.');
  }
  function fields(data) {
    return data.base.meta.parts.map((part,i)=>{
      const row=add(rows,'div');
      row.className='balance-row';
      const current=data.now.meta.parts[i].volume;
      add(row,'strong','Part '+part.part+' · '+part.name+' · Original '+part.volume+' / Current '+current);
      const role=add(add(row,'label','Role '),'select');
      role.add(new Option('Choose role',''));
      for(const value of roles) role.add(new Option(value.replaceAll('-',' '),value));
      const trim=add(add(row,'label','Reduce by '),'input');
      Object.assign(trim,{type:'number',min:'0',max:'16',step:'1',value:'0'});
      return {role,trim,current,original:part.volume};
    });
  }
  function selection(data) {
    const groups=new Map(), levels=[];
    data.fields.forEach(({role,trim,current,original},i)=>{
      const name=role.value, amount=trim.valueAsNumber;
      if(!roles.includes(name)) throw Error('Choose a musical role for Part '+(i+1)+'.');
      if(!Number.isInteger(amount) || amount<0 || amount>16 || current<=amount || original-current+amount>16)
        throw Error('Part '+(i+1)+' must stay above zero and within 16 steps of its original.');
      if(!groups.has(name)) groups.set(name,{role:name,parts:[],reduce:amount});
      if(groups.get(name).reduce!==amount) throw Error('Use the same reduction for Parts sharing a role.');
      groups.get(name).parts.push(i+1);
      levels.push(current-amount);
    });
    const list=Array.from(groups.values());
    if(!list.some(g=>g.reduce===0) || !list.some(g=>g.reduce>0))
      throw Error('Keep one role unchanged and reduce another.');
    return {levels:new Uint8Array(levels),intent:{schema:'role-blend/2',groups:list,
      authorized_playable_sha256:data.base.digest,current_sha256:data.now.digest}};
  }
  function exactDelta(entries,source,target) {
    const a=new Uint8Array(source), b=new Uint8Array(target);
    let count=0;
    for(let i=0;i<a.length;i++) {
      if(a[i]===b[i]) continue;
      const entry=entries[count++];
      if(entry?.offset!==i || entry.old!==a[i] || entry.new!==b[i]) return false;
    }
    return a.length===b.length && count===entries.length;
  }
  function display(r,data,intent,levels,digest,draft,recordHash) {
    const validHash=s=>typeof s==='string' && /^[0-9a-f]{64}$/.test(s);
    const changes=Array.from(levels,(to,i)=>({part:i+1,from:data.fields[i].current,to})).filter(c=>c.from!==c.to);
    if(r.schema!=='role-blend-report/2' || r.listening_required!==true || r.controller_response!=='unverified' || r.audible_balance!=='unverified' ||
       r.midi_authorized!==false || r.export_enabled!==false || !Array.isArray(r.warnings) || !r.warnings.length ||
       !r.warnings.every(w=>typeof w==='string' && w.length>0) ||
       !r.warnings[0].startsWith('Listening required.') ||
       !levels.every((v,i)=>v>16 || r.warnings.some(w=>w.startsWith('LOW RAW VOLUME: Part '+(i+1)+' ') &&
         w.includes(' → '+v+'.'))) || r.balance.length!==levels.length ||
       JSON.stringify(r.intent)!==JSON.stringify(intent) || r.lineage.original_sha256!==data.base.digest ||
       r.lineage.current_sha256!==data.now.digest || r.lineage.draft_sha256!==digest ||
       r.lineage.cumulative_limit!==16 || r.lineage.original_forge_sha256!==data.base.recordHash ||
       r.original_candidate_sha256!==data.base.meta.candidate_sha256 ||
       !exactDelta(r.lineage.prior_legacy_delta,data.base.raw,data.now.raw) ||
       !exactDelta(r.legacy_delta,data.now.raw,draft) ||
       r.forge_sha256[0]!==data.now.recordHash || r.forge_sha256[1]!==recordHash ||
       r.receipt.source_sha256!==data.now.digest || r.receipt.draft_sha256!==digest ||
       r.receipt.packets!==261+138*(levels.length-1) || !validHash(r.receipt.candidate_sha256) ||
       JSON.stringify(r.receipt.changes)!==JSON.stringify(changes) || r.legacy_delta.length!==changes.length*2 ||
       !r.balance.every((b,i)=>b.part===i+1 && b.role===data.fields[i].role.value &&
         b.original===data.fields[i].original && b.current===data.fields[i].current &&
         b.reduce===b.current-levels[i] && b.prior_reduction===b.original-b.current &&
         b.proposed===levels[i] && b.cumulative_reduction===b.original-b.proposed))
      throw Error('Review does not match these files and roles. Check layers again.');
    const box=document.createDocumentFragment();
    for(const warning of r.warnings) add(add(box,'p'),'strong',warning);
    for(const b of r.balance) add(box,'p','Part '+b.part+' · '+b.role.replaceAll('-',' ')+
      ' · Original '+b.original+' → Current '+b.current+' → Proposed '+b.proposed+
      ' · Total reduction '+b.cumulative_reduction);
    add(box,'p',r.receipt.packets+' native payloads checked · '+changes.length+
        ' Part volumes changed in memory · '+r.legacy_delta.length+' legacy bytes including checksums.');
    const details=add(box,'details');
    add(details,'summary','Structural evidence, revision hashes and exact byte changes');
    add(details,'pre',JSON.stringify(r,null,2));
    result.replaceChildren(box);
  }
  async function run(check) {
    if(pending || panel.hidden) return;
    if(check) reset(); else clear();
    const chosen=files(), [original,revision]=chosen;
    const controller=pending=new AbortController(), signal=controller.signal;
    const timer=setTimeout(()=>controller.abort(),65000);
    const guard=()=>{
      signal.throwIfAborted();
      if(controller!==pending || scope.value!=='modify' || !consent.checked ||
         files().some((f,i)=>f!==chosen[i])) throw Error('Files changed. Check layers again.');
    };
    load.disabled=review.disabled=true;
    status.textContent=check?'Checking local files…':'Checking the proposed balance in memory…';
    try {
      const n=1+(original?.size-8682)/4791;
      if(!Number.isInteger(n) || n<2 || n>8 || chosen.some(f=>f && (!/\.syx$/i.test(f.name) || f.size!==original.size)))
        throw Error('Select a 2–8 Part MODX AWM2 .syx and an optional revision of the same size.');
      if(!consent.checked) throw Error('Confirm file authorization and the original baseline.');
      async function read(file) {
        const raw=await file.arrayBuffer(), digest=await hash(raw);
        guard();
        if(raw.byteLength!==original.size) throw Error('File size changed.');
        return {raw,digest};
      }
      const base=await read(original), now=revision ? await read(revision) : base;
      if(revision && now.digest===base.digest) throw Error('Omit the revision when it matches the original.');
      if(check) {
        for(const item of new Set([base,now])) {
          item.record=await forge(item.raw,n,signal);
          guard();
          item.recordHash=await hash(item.record);
          guard();
          item.meta=await post('designer-inspect',[item.raw,item.record,empty,empty],signal);
          guard();
          if(item.meta.source_sha256!==item.digest || item.meta.parts.length!==n ||
             !item.meta.parts.every((p,i)=>p.part===i+1 && typeof p.name==='string' &&
               Number.isInteger(p.volume) && p.volume>0 && p.volume<=127))
            throw Error('Check the source revision and nonzero Part volumes.');
        }
        snapshot={base,now,chosen};
        snapshot.fields=fields(snapshot);
        controls.hidden=false;
        status.textContent='Part levels read. The full structural check runs on review.';
      } else {
        const data=snapshot;
        if(!data || data.chosen.some((f,i)=>f!==chosen[i]) || base.digest!==data.base.digest || now.digest!==data.now.digest)
          throw Error('Source changed. Check layers again.');
        const {intent,levels}=selection(data);
        const draft=await post('designer-draft',[now.raw,data.now.record,empty,levels],signal,now.raw.byteLength);
        guard();
        const digest=await hash(draft);
        guard();
        const after=await forge(draft,n,signal);
        guard();
        const report=await post('layer-balance',[new TextEncoder().encode(JSON.stringify(intent)),base.raw,
          revision?now.raw:empty,data.base.record,revision?data.now.record:empty,after],signal);
        guard();
        const recordHash=await hash(after);
        guard();
        display(report,data,intent,levels,digest,draft,recordHash);
        approved={data,draft,digest,recordHash,intent:JSON.stringify(intent),
          report:JSON.stringify(report),visible:result.textContent};
        exports.hidden=false;
        status.textContent='Structural review complete. Listening required.';
      }
    } catch(error) {
      if(controller===pending) status.textContent=signal.aborted?'Review timed out. Check layers again.':
        'Review unavailable. '+error.message;
    } finally {
      clearTimeout(timer);
      if(controller===pending) {pending=null; load.disabled=review.disabled=false;}
    }
  }
  async function save(extension) {
    if(pending || !approved || exports.hidden) return;
    const ticket=approved, {data,draft,digest,recordHash,intent}=ticket;
    const controller=pending=new AbortController(), signal=controller.signal;
    const timer=setTimeout(()=>controller.abort(),60000);
    function guard() {
      signal.throwIfAborted();
      if(pending!==controller || ticket!==approved || snapshot!==data || scope.value!=='modify' ||
         !panel.getClientRects().length || !result.getClientRects().length || !consent.checked ||
         files().some((f,i)=>f!==data.chosen[i]) || JSON.stringify(selection(data).intent)!==intent ||
         result.textContent!==ticket.visible) throw Error();
    }
    async function recheck() {
      guard();
      for(const [i,file] of data.chosen.entries()) {
        if(file && await hash(await file.arrayBuffer())!==(i?data.now:data.base).digest) throw Error();
        guard();
      }
    }
    try {
      exportStatus.textContent='Rechecking the selected files and indexed library…';
      await recheck();
      const {record,library}=await forge(draft,data.fields.length,signal,true);
      if(await hash(record)!==recordHash || await hash(draft)!==digest) throw Error();
      guard();
      const revision=data.base!==data.now;
      const receipt=await post('layer-balance-export',[new TextEncoder().encode(intent),
        data.base.raw,revision?data.now.raw:empty,data.base.record,revision?data.now.record:empty,
        record,library],signal);
      if(receipt.schema!=='balance-export/1' || JSON.stringify(receipt.review)!==ticket.report ||
         receipt.library_sha256!==await hash(library)) throw Error();
      await recheck();
      guard();
      exportFile(extension==='.syx'?draft:library,'Layer balance draft '+digest.slice(0,12),extension);
      exportStatus.textContent='Download requested · '+extension+' · SHA-256 '+
        (extension==='.syx'?digest:receipt.library_sha256);
    } catch {
      if(pending===controller) {
        clear();
        status.textContent='Export blocked. Check the sources and converter, then review again.';
      }
    } finally {
      clearTimeout(timer);
      if(pending===controller) pending=null;
    }
  }
  el('syx').onclick=event=>event.isTrusted && save('.syx');
  el('y2l').onclick=event=>event.isTrusted && save('.Y2L');
  load.onclick=()=>run(true);
  review.onclick=()=>run(false);
})();
