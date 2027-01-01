// SoundMondo Bridge | collection UI | source signature: smbridge-collection-v3
(() => {
  if (!isLocal) return;
  const entries = [], collection = $('collection'), notice = $('library-status');
  const mergeFrame = $('merge-frame'), limit = 32, maxBytes = 5_000_000;
  let busy = false, nextId = 0, prepared = null;
  let designer = null, designerBusy = false;
  function action(label, run) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.onclick = run;
    return button;
  }
  const midiActions = new Set();
  const locked = () => busy || designerBusy || !!window.bridgeMidiBusy?.();
  let updateDesigner;
  function midiAction(label, run) {
    const button = action(label, () => {
      if (!locked()) return run();
    });
    button.disabled = locked();
    midiActions.add(button);
    return button;
  }
  window.bridgeUpdateMidiActions = () => {
    for (const button of midiActions) {
      if (button.isConnected === false) midiActions.delete(button);
      else button.disabled = locked();
    }
    $('clear-library').disabled = locked() || !entries.length;
    updateDesigner?.();
  };
  // Each row owns its status and a revocable download receipt. Keep that
  // state with the entry across library reorder/render, never with its index.
  function syncControls(li, entry, run) {
    const state = entry.syncState ??= {};
    const note = document.createElement('small');
    note.className = 'sync-result';
    note.setAttribute('role','status');
    const settings = action('Open MIDI settings',()=>window.bridgeOpenMidiSettings());
    const receipt = document.createElement('div');
    const view = {
      current: () => li.isConnected !== false,
      paint() {
        note.textContent = state.message || '';
        note.hidden = !state.message;
        settings.hidden = !state.settings;
        receipt.hidden = !state.save;
        receipt.replaceChildren();
        if (state.save) {
          const save = state.save;
          const download = midiAction('Download readback #' + state.id + ' .syx',save);
          receipt.append(download);
        }
      }
    };
    state.view = view;
    view.paint();
    const check = midiAction('Check & Sync',()=>{
      if (!view.current() || state.view !== view) return;
      const row = {
        current: () => state.view.current(),
        show(message, openSettings) {
          state.message = message;
          state.settings = openSettings;
          state.view.paint();
        },
        ready(id, save) {
          state.id = id;
          state.save = save;
        },
        expire(id) {
          if (state.id !== id) return;
          state.save = null;
          state.view.paint();
        }
      };
      // A new result never borrows the last receipt, even on the same row.
      state.save = null;
      row.show('Checking…',false);
      return run(row);
    });
    li.append(check, note, settings, receipt);
  }
  function publicSync(li, entry) {
    const {sound,uid} = entry;
    const getBytes = ()=>fetchSound(entry);
    if (window.bridgeCanStageM6?.(sound,uid)) {
      syncControls(li,entry,row=>window.bridgeSyncM6(sound,uid,getBytes,row));
    } else if (window.bridgeCanTrialRuben?.(sound,uid) || window.bridgeCanCheckAwm2?.(sound)) {
      syncControls(li,entry,row=>window.bridgeTrialRuben(sound,uid,getBytes,
        original=>designerForge(original,({'75228':'*CJ WorShip Pad*','131049':'Ruben Salsa','93680':'String Creator~1'})[String(sound.id)]||sound.name),
        null,row));
    }
  }
  function libraryName() {
    return $('collection-name').value.trim().replace(/\.y2l$/i,'') || 'SoundMondo Collection';
  }
  function updateExportButton() {
    if (prepared && (prepared.name !== libraryName() || prepared.order.length !== entries.length ||
        prepared.order.some((entry,index) => entry !== entries[index]))) prepared = null;
    $('export-library').textContent = prepared ? 'Save combined .Y2L' : 'Export combined .Y2L';
  }
  // Read-only summaries of inspect_capture(), keyed by the import digest.
  // These have no role in Sync eligibility. The private fixture test checks parity.
  const controllerSummaries = {
    "067a60915d776cd079cb02c7926bd3c1aabb1b40adef44fb5b1940e9f8e90791": {"revision": "original", "start": 1023, "depth": -64, "warnings": ["stale-insert-a-16", "stale-organ-label", "maximum-negative-volume"]},
    "f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa": {"revision": "player-edit", "start": 512, "depth": -64, "warnings": ["stale-insert-a-16", "stale-organ-label"]},
    "c4113ae89ef609a7d6a1bb2357d7a59eb95b64f316f27e86353fa9dab6704974": {"revision": "grid-clean", "start": 512, "depth": -64, "warnings": []}
  };

  function controllerDetails(li, entry) {
    const details = document.createElement('details');
    details.className = 'controller-report';
    const summary = document.createElement('summary');
    const report = entry.bytes.byteLength === 82025 && controllerSummaries[entry.key.slice(6)];
    summary.textContent = 'Controller Preflight · ' + (report ?
      (report.warnings.length ? report.warnings.length + ' warnings' : 'No listed warnings · review required') :
      'Unverified');
    details.append(summary);
    li.append(details);
    function line(text) {
      const p = document.createElement('p');
      p.textContent = text;
      details.append(p);
    }
    if (!report) {
      line('No exact match. Only the original M6 Velvet Grand, Jose Edit and Grid Clean have reviewed Part 7 reports. Other files and edits are unverified.');
      return;
    }
    const names = {'original':'Original','player-edit':'Jose Edit','grid-clean':'Grid Clean'};
    line('JC FM Velvet Grand · ' + names[report.revision] + ' · Exact file match · Read only');
    line('Part 7 · Assignable Knob 1 starts at ' + report.start + '/1023 with Volume depth ' +
      report.depth + '. It also controls Insert A Parameter 10.');
    if (report.warnings.includes('maximum-negative-volume')) {
      line('Level risk · The player heard the silent FM EP return after lowering this knob on the original M6. The contribution of Volume alone is unknown.');
    }
    if (report.warnings.includes('stale-insert-a-16')) {
      line('Common Ribbon Grid · The old organ target points to Part 7 Insert A Parameter 16, undefined for G Chorus. Audible impact is unknown.');
    } else {
      line('Common Ribbon Grid · Matches the continuous reference pattern.');
    }
    if (report.warnings.includes('stale-organ-label')) {
      line('Common Knob 7 · The Organ label remains despite two disabled links. A label alone does not establish a live route.');
    } else {
      line('Common Knob 7 · The label reads Assign 7.');
    }
    line('Separate Part 7 Ribbon → Filter Cutoff remains enabled. Intent, other routes and current audibility are unverified. Solo the layer and check the blend. This limited report never approves Sync or changes the file.');
  }

  function setupInspector() {
    const select = $('inspect-source');
    if (!select?.options) return () => {};
    const run = $('inspect-run'), status = $('inspect-status'), result = $('inspect-result');
    $('inspect-controls').hidden = false;
    const layouts = new Map([[17522,1],[29171,2],[79975,8],[82025,8]]);
    // Editor-only exact identities. The factory and draft have the same stored title.
    const exact = new Map([
      ['4fed25b9643a690a49b51a1e22e57a2f6a35a6a8d22c209f8cb60f23089d6a9a',
        {id:'factory', label:'Factory source for Velvet Relay', level:80, send:12}],
      ['c3b4a81dc1d275df2e27409762a496b6fc9ee1f3e977519abcae5dc9ecebff12',
        {id:'relay', label:'Velvet Relay EP draft', level:72, send:21}],
      ['5547e454c3ae686d1de0c7ff65cf5ea8669cb024d08cad7a5d38b4755b2741f4',
        {id:'dusk', label:'Dusk Glass EP draft', level:64, send:54}]
    ]);
    const exactSizes = new Map([[15942,1],[25541,2]]);
    function pinned(size,hash) {
      const spec=exact.get(hash);
      return spec && size===(spec.id==='dusk'?25541:15942) ? spec : null;
    }
    function details(fm) {
      return 'Algorithm '+fm.algorithm+' · OP'+fm.operator+' level '+fm.level;
    }
    let selected, pending;
    const origin=$('home-origin'), mix=$('home-mix'), slots=$('home-slots');
    const age=$('home-age'), clear=$('home-clear');
    $('home-snapshot').hidden=false;
    let home, clock;
    function forget(message='Snapshot view cleared.') {
      home?.job?.abort();
      home=null;
      clearInterval(clock);
      clear.disabled=true;
      mix.hidden=true;
      slots.replaceChildren();
      $('home-common').textContent=age.textContent='';
      origin.textContent=message;
    }
    clear.onclick=()=>forget();
    window.bridgeForgetHomeCapture=()=>{
      if (home?.paired) forget('Capture no longer available. Inspect a fresh snapshot.');
    };
    function display(report, label, hash, at, paired) {
      const common=report.common;
      const spec=exact.get(hash);
      origin.textContent=label+(spec?' · '+spec.label:'')+' · SHA-256 prefix '+hash.slice(0,12);
      const tick=()=>{
        const seconds=Math.floor((Date.now()-at)/1000);
        age.textContent=(paired?'Captured ':'Inspected ')+new Date(at).toLocaleString()+
          (seconds<0?' · Age unknown':' · '+(seconds<60?seconds+'s':Math.floor(seconds/60)+' min')+' ago')+
          (paired?' · Settings may have changed. Check the capture receipt in Settings.':
            ' · File capture time unknown. Unlinked to MIDI ports.');
      };
      tick();
      clock=setInterval(tick,5000);
      $('home-common').textContent=common.name+' · Common volume '+common.volume+
        ' · Raw pan '+common.pan_raw+' · '+report.parts.length+' of 16 slots decoded';
      for (let i=0;i<16;i++) {
        const part=report.parts[i], box=document.createElement('article');
        function line(text,tag='p') {
          const el=document.createElement(tag);
          el.textContent=text;
          box.append(el);
        }
        line('Part '+(i+1)+' · '+(part?part.name:'Unknown'),'h3');
        if (part) {
          box.dataset.present='';
          line(part.engine_family+' · '+(part.mute?'Muted':'Unmuted')+
            ' · Keyboard '+(part.keyboard_control?'on':'off'));
          if (spec && part.fm) line(details(part.fm));
          line('Volume '+part.volume+' · Raw pan '+part.pan_raw);
          line('Reverb '+part.reverb_send+' · Variation '+part.variation_send+' · Dry '+part.dry_level);
        }
        slots.append(box);
      }
      mix.hidden=false;
    }
    async function inspect(bytes, hash, signal) {
      const spec=pinned(bytes.byteLength,hash);
      if (exactSizes.has(bytes.byteLength) && !spec) return null;
      const response=await fetch(location.origin+'/api/editor-inspect',{
        method:'POST',body:bytes.slice(0),headers:{'Content-Type':'application/octet-stream'},
        signal,redirect:'error',mode:'same-origin',cache:'no-store',credentials:'omit'
      });
      if (response.status===400) return null;
      if (!response.ok) throw Error();
      const data=await response.json();
      if (signal.aborted || data.sha256!==hash) throw Error();
      const report=data.report;
      if (spec) {
        const dusk=spec.id==='dusk', first=report.parts[0], fm=report.parts.at(-1).fm;
        if (report.evidence.source_sha256!==hash || report.evidence.profile!==spec.id ||
            report.evidence.packets!==(dusk?379:241) ||
            report.common.name!==(dusk?'Dusk Glass EP':"Classic 80's DX7 EP") ||
            first.reverb_send!==spec.send || report.parts.at(-1).engine_family!=='FM-X' ||
            fm.algorithm!==(dusk?67:13) || fm.operator!==(dusk?1:7) || fm.level!==spec.level ||
            (dusk && (first.engine_family!=='AWM2' || 'fm' in first || first.volume!==36 ||
              first.variation_send!==0 || report.parts.some(p=>p.mute || !p.keyboard_control)))) throw Error();
      } else if (report.evidence.profile!==undefined || report.parts.some(p=>'fm' in p)) throw Error();
      return {report,fragment:cards(report,layouts.get(bytes.byteLength)??exactSizes.get(bytes.byteLength),spec)};
    }
    const unsupported='Unsupported or malformed snapshot. No settings shown.';
    const failed='Inspection unavailable or response mismatch. No settings shown.';
    window.bridgeInspectHome=async(blob,label,at,current)=>{
      forget('Inspecting paired capture…');
      if (!layouts.has(blob.size) && !exactSizes.has(blob.size)) {origin.textContent=unsupported;return;}
      const job=new AbortController(), token=home={paired:true,job};
      clear.disabled=false;
      const timer=setTimeout(()=>job.abort(),8000);
      try {
        const bytes=await blob.arrayBuffer(), hash=await digestHex(bytes);
        if (home!==token) return;
        if (!current()) throw Error();
        const data=await inspect(bytes,hash,job.signal);
        if (home!==token) return;
        if (!current() || job.signal.aborted) throw Error();
        if (!data) return forget(unsupported);
        display(data.report,label,hash,at,true);
      } catch {
        if (home===token) forget(failed);
      } finally {clearTimeout(timer);}
    };
    function reset() {
      if (home && !home.paired) forget('Editor source changed. Inspect a snapshot to show its settings.');
      pending?.abort();
      pending = null;
      result.replaceChildren();
      selected = entries.find(e=>e.bytes && e.key === select.value);
      const size=selected?.bytes.byteLength;
      run.disabled = !selected || !(layouts.has(size) || pinned(size,selected.key.slice(6)));
      status.textContent = !selected ? 'Import a native .syx in Library, then choose a snapshot here.' :
        run.disabled && exactSizes.has(size) ? 'Unrecognized revision. Matching size or title alone cannot identify a reviewed snapshot. No settings shown.' :
        run.disabled ? 'Unsupported size. Missing or unrecognized Parts cannot be classified as empty.' :
        'Inspect sends this snapshot only to the local Bridge for read-only analysis.';
    }
    select.onchange = reset;

    function cards(report, count, spec) {
      const level = n=>Number.isInteger(n) && n>=0 && n<=127;
      function card(parent, row, part) {
        const ids = row.enabled_controller_rows;
        if (typeof row.name !== 'string' || !row.name.trim() || row.name.length>20 ||
            !level(row.volume) || !level(row.pan_raw) || row.pan_raw===0 ||
            !Array.isArray(ids) || ids.length>32 ||
            !ids.every((n,i)=>Number.isInteger(n) && n>(ids[i-1]||0) && n<=32) ||
            (part && (row.part !== part || !['AWM2','FM-X'].includes(row.engine_family) ||
              typeof row.keyboard_control !== 'boolean' || typeof row.mute !== 'boolean' ||
              ![row.reverb_send,row.variation_send,row.dry_level].every(level)))) throw Error();
        const box = document.createElement('article');
        const line = (value,tag='p')=>{
          const el=document.createElement(tag);
          el.textContent=value;
          box.append(el);
        };
        line((part ? 'Part '+part+' · '+row.engine_family : 'Common')+' · '+row.name,'h3');
        if (spec && part && row.fm) line(details(row.fm));
        if (part) line('Keyboard Control '+(row.keyboard_control?'on':'off')+' · Mute '+(row.mute?'on':'off'));
        line('Volume '+row.volume+' · Raw pan '+row.pan_raw);
        if (part) line('Reverb send '+row.reverb_send+' · Variation send '+row.variation_send+' · Dry '+row.dry_level);
        line('Enabled controller rows · '+(ids.join(', ') || 'None'));
        parent.append(box);
      }
      if (report?.schema!=='performance-inspection/1' || report.model!=='MONTAGE M' ||
          report.evidence?.bulk_version!=='1.2.0' || report.evidence.kind!=='stored-fields' ||
          report.sync_authorized!==false || !Array.isArray(report.parts) ||
          report.parts.length!==count) throw Error();
      const fragment=document.createDocumentFragment(), grid=document.createElement('div');
      grid.className='part-grid';
      if (spec) {
        const heading=document.createElement('p');
        heading.textContent=spec.label+' · Exact snapshot · '+report.evidence.packets+
          ' checked packets. Unreported slots are unknown. Operator level does not establish loudness.';
        fragment.append(heading);
      }
      card(fragment,report.common,0);
      report.parts.forEach((part,i)=>card(grid,part,i+1));
      const limits=document.createElement('p');
      limits.textContent='Bulk version 1.2.0 · Device firmware, controller intent, effective routing, audibility and all other payload values remain unverified.';
      fragment.append(grid,limits);
      return fragment;
    }

    run.onclick = async ()=>{
      if (run.disabled || !selected || selected.key!==select.value) return;
      const entry=selected, job=pending=new AbortController();
      const timer=setTimeout(()=>job.abort(),8000);
      run.disabled=true;
      result.replaceChildren();
      status.textContent='Inspecting local snapshot…';
      forget('Inspecting Editor selection…');
      const token=home={paired:false};
      clear.disabled=false;
      try {
        const hash=entry.key.slice(6);
        const data=await inspect(entry.bytes,hash,job.signal);
        if (pending!==job || selected!==entry || select.value!==entry.key) return;
        if (!data) {
          status.textContent=unsupported;
          if (home===token) forget(unsupported);
          return;
        }
        result.replaceChildren(data.fragment);
        if (home===token) display(data.report,'Library file · '+entry.name,hash,Date.now(),false);
        status.textContent='Stored settings · MONTAGE M · '+data.report.parts.length+
          (data.report.parts.length===1?' Part':' Parts')+' · No Sync approval';
      } catch {
        if (pending===job) status.textContent=failed;
        if (home===token) forget(failed);
      } finally {
        clearTimeout(timer);
        if (pending===job) {pending=null; run.disabled=false;}
      }
    };
    return ()=>{
      const local=entries.filter(entry=>entry.bytes instanceof ArrayBuffer);
      select.replaceChildren(new Option('Choose a snapshot',''),
        ...local.map(entry=>new Option(entry.name+' · '+entry.key.slice(6,14),entry.key)));
      if (local.includes(selected)) select.value=selected.key;
      else reset();
    };
  }
  const refreshInspector = setupInspector();

  function render(message) {
    refreshInspector();
    updateExportButton();
    collection.replaceChildren();
    window.bridgeUpdateMidiActions();
    entries.forEach((entry, index) => {
      const li = document.createElement('li'), label = document.createElement('span');
      label.textContent = entry.name;
      const up = action('↑', () => move(index, -1)), down = action('↓', () => move(index, 1));
      up.setAttribute('aria-label', 'Move ' + entry.name + ' up');
      down.setAttribute('aria-label', 'Move ' + entry.name + ' down');
      up.disabled = busy || index === 0;
      down.disabled = busy || index === entries.length - 1;
      const remove = midiAction('Remove', () => { entries.splice(index, 1); render(); });
      li.append(label, up, down, remove);
      if (entry.sound) {
        publicSync(li,entry);
      } else if (window.bridgeCanStageLocalM6?.(entry.bytes)) {
        syncControls(li,entry,row=>window.bridgeSyncLocalM6(entry.bytes,row));
      } else if (entry.bytes instanceof ArrayBuffer && Number.isInteger((entry.bytes.byteLength-8682)/4791) &&
          entry.bytes.byteLength>=8682 && entry.bytes.byteLength<=8682+4791*7) {
        const name=entry.name.replace(/\.syx$/i,'');
        syncControls(li,entry,row=>window.bridgeTrialRuben({name,model:'MODX'},null,
          ()=>entry.bytes.slice(0),original=>designerForge(original,name),null,row));
        li.append(midiAction('Sound Designer',()=>openDesigner(entry)));
      } else {
        const reason = document.createElement('small');
        reason.textContent = 'Sync unavailable: file size matches neither a reviewed native capture nor a supported local MODX layout.';
        label.append(reason);
      }
      if (!entry.sound && entry.bytes instanceof ArrayBuffer) controllerDetails(li,entry);
      collection.append(li);
    });
    $('export-library').disabled = busy || !entries.length;
    $('local-syx').disabled = busy;
    notice.textContent = message || entries.length + ' performance' + (entries.length !== 1 ? 's' : '');
  }
  function move(i, direction) {
    if (busy || !entries[i + direction]) return;
    [entries[i], entries[i+direction]] = [entries[i+direction], entries[i]];
    render();
    collection.children[i+direction].querySelectorAll('button')[direction < 0 ? 0 : 1].focus();
  }
  function add(entry) {
    if (busy || entries.length >= limit || entries.some(other => other.key === entry.key)) return false;
    entries.push(entry);
    return true;
  }
  function callFrame(target, type, reply, payload, transfer) {
    return new Promise((resolve, reject) => {
      const id = 'library-' + ++nextId;
      function cleanup() { clearTimeout(timer); window.removeEventListener('message', receive); }
      function receive(e) {
        if (e.source !== target.contentWindow || e.data?.type !== reply || e.data.id !== id) return;
        cleanup();
        if (e.data.bytes instanceof ArrayBuffer) resolve(e.data);
        else reject(Error(e.data.error || 'Converter failed.'));
      }
      const timer = setTimeout(() => { cleanup(); reject(Error('The conversion tool did not respond.')); }, 20000);
      window.addEventListener('message', receive);
      try { target.contentWindow.postMessage({type,id,...payload}, '*', transfer); }
      catch (err) { cleanup(); reject(err); }
    });
  }
  // Draft-only mixer; all data remains local and the original is never edited.
  async function designerRequest(mode,records) {
    const header=new ArrayBuffer(16), view=new DataView(header);
    records.forEach((record,i)=>view.setUint32(4*i,record.byteLength));
    const res=await fetch('/api/designer-'+mode,{method:'POST',cache:'no-store',
      headers:{'Content-Type':'application/octet-stream'},body:new Blob([header,...records])});
    if(!res.ok){const e=await res.json().catch(()=>null);throw Error(e?.error||'Sound Designer request failed.');}
    return mode==='draft'?res.arrayBuffer():res.json();
  }
  const empty=()=>new ArrayBuffer(0);
  async function digestHex(bytes) {
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),n=>n.toString(16).padStart(2,'0')).join('');
  }
  async function designerForge(bytes,name) {
    const copy=bytes.slice(0);
    return (await callFrame(frame,'legacy-dpfm','legacy-dpfm-result',{name,bytes:copy},[copy])).bytes;
  }
  async function openDesigner(entry) {
    if(busy || designerBusy)return;
    designerBusy=true;designer=null;render();
    $('designer-panel').hidden=false;$('designer-content').replaceChildren();
    const note=$('designer-status');note.textContent='Checking the original sound and its Part settings…';
    try{
      const original=entry.bytes.slice(0), name=entry.name.replace(/\.syx$/i,'');
      const forge=await designerForge(original,name);
      const meta=await designerRequest('inspect',[original,forge,empty(),empty()]);
      if(meta.source_sha256!==await digestHex(original) || !Array.isArray(meta.parts) ||
          !meta.parts.length || meta.parts.length>8 ||
          meta.parts.some((p,i)=>p.part!==i+1||typeof p.name!=='string'||!Number.isInteger(p.volume)||p.volume<0||p.volume>127))
        throw Error('Unexpected original sound inspection result.');
      designer={original,forge,meta,levels:meta.parts.map(p=>p.volume),review:null};
      note.textContent='Ready. Change a layer’s volume, then verify the mix.';
    }catch(e){note.textContent=e.message+' Original unchanged. No MIDI sent.';}
    finally{designerBusy=false;render();paintDesigner();$('designer-panel').scrollIntoView({block:'nearest'});}
  }
  function paintDesigner() {
    const content=$('designer-content'),note=$('designer-status');
    updateDesigner = null;
    content.replaceChildren();
    if(!designer){const close=action('Close Sound Designer',()=>{$('designer-panel').hidden=true;});content.append(close);return;}
    const d=designer, title=document.createElement('strong');title.textContent=d.meta.title;
    const grid=document.createElement('div');grid.className='designer-grid';
    const controls=[];
    const buttons=document.createElement('div');buttons.className='library-actions';
    const verify=action('Verify mix',async()=>verifyMix(d));
    const reset=action('Reset original levels',()=>{d.levels=d.meta.parts.map(p=>p.volume);d.review=null;note.textContent='Original levels restored. No MIDI sent.';paintDesigner();});
    const download=action('Download draft .syx',()=>{if(d.review&&!designerBusy)exportFile(d.review.bytes,d.meta.title+' - Mix','.syx');});
    const sync=action('Check & Sync draft',async()=>auditionMix(d));
    const close=action('Close Sound Designer',()=>{if(!designerBusy){designer=null;updateDesigner=null;$('designer-panel').hidden=true;content.replaceChildren();}});
    updateDesigner = update;
    function update() {
      const changed=d.levels.some((v,i)=>v!==d.meta.parts[i].volume);
      verify.disabled=locked()||!changed;reset.disabled=locked()||!changed;
      download.disabled=sync.disabled=locked()||!d.review;
      close.disabled=locked();
      for(const inp of controls)inp.disabled=locked();
    }
    d.meta.parts.forEach((part,i)=>{
      const strip=document.createElement('div');strip.className='designer-strip';
      const label=document.createElement('label'),output=document.createElement('output'),slider=document.createElement('input'),original=document.createElement('small');
      label.textContent='Part '+part.part+' · '+part.name;
      label.htmlFor='designer-volume-'+part.part;slider.id=label.htmlFor;slider.type='range';
      slider.min='0';slider.max='127';slider.step='1';slider.value=String(d.levels[i]);
      output.textContent=String(d.levels[i]);output.setAttribute('for',slider.id);
      original.textContent='Original: '+part.volume;
      slider.oninput=()=>{if(locked())return;d.levels[i]=Number(slider.value);output.textContent=slider.value;d.review=null;note.textContent='Draft changed. Verify the mix before sending or downloading.';update();};
      controls.push(slider);strip.append(label,output,slider,original);grid.append(strip);
    });
    buttons.append(verify,reset,download,sync,close);content.append(title,grid,buttons);update();
  }
  async function verifyMix(d) {
    if(locked()||designer!==d)return;
    const note=$('designer-status');designerBusy=true;d.review=null;paintDesigner();render();
    try{
      const levels=Uint8Array.from(d.levels);
      note.textContent='Building and independently checking the draft…';
      const bytes=await designerRequest('draft',[d.original,d.forge,empty(),levels]);
      const draftForge=await designerForge(bytes,d.meta.title);
      const verified=await designerRequest('verify',[d.original,d.forge,draftForge,levels]);
      if(verified.source_sha256!==d.meta.source_sha256||verified.draft_sha256!==await digestHex(bytes)||
          !/^[0-9a-f]{64}$/.test(verified.candidate_sha256||'')||
          !Array.isArray(verified.changes)||!verified.changes.length)
        throw Error('Unexpected draft verification result.');
      const expected=d.meta.parts.filter((p,i)=>p.volume!==levels[i]).map(p=>({part:p.part,from:p.volume,to:levels[p.part-1]}));
      if(JSON.stringify(expected)!==JSON.stringify(verified.changes))throw Error('Reviewed volume changes differ.');
      d.review={bytes,sha:verified.candidate_sha256};
      note.textContent='Verified: '+verified.changes.map(c=>'Part '+c.part+' '+c.from+' → '+c.to).join(' · ')+'. All other converted parameters unchanged. No MIDI sent.';
    }catch(e){note.textContent=e.message+' No MIDI sent.';}
    finally{designerBusy=false;paintDesigner();render();}
  }
  async function auditionMix(d) {
    if(locked()||designer!==d||!d.review||!window.bridgeTrialRuben)return;
    const note=$('designer-status');designerBusy=true;paintDesigner();render();
    try{
      const review=d.review;
      note.textContent='Checking the reviewed mix before confirmation…';
      const result=await window.bridgeTrialRuben({name:d.meta.title+' (mix draft)',model:'MODX'},null,
        ()=>Promise.resolve(review.bytes.slice(0)),original=>designerForge(original,d.meta.title),review.sha,
        {current:()=>designer===d, show:message=>{note.textContent=message}});
      note.textContent=result;
    }catch(e){note.textContent=e.message;}
    finally{designerBusy=false;paintDesigner();render();}
  }
  async function fetchSound(entry) {
    const query = new URLSearchParams({user:entry.uid,sound:entry.sid,page:entry.page});
    return (await request('/api/sysex?' + query)).arrayBuffer();
  }
  window.addBridgeActions = (row,sound,uid,page) => {
    const entry = {sound,name:sound.name,uid,sid:sound.id,page,key:'sound:' + sound.id};
    const addButton = action('Add to Library', () => {
      if (busy) return;
      if (!add({...entry, syncState:null})) {
        render(entry.name + ' is already queued, or the ' + limit + '-item limit was reached.');
        return;
      }
      render(entry.name + ' added · ' + entries.length + ' in library');
      addButton.textContent = '✓ Added +1';
      if (!window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
        addButton.animate?.([{opacity:0.55,transform:'scale(.96)'},{opacity:1,transform:'scale(1)'}],
          {duration:180,easing:'ease-out'});
      }
      setTimeout(() => { addButton.textContent = 'Add to Library'; }, 1100);
    });
    const syx = action('Download SYX', async () => {
      syx.disabled = true;
      try {
        const bytes = await fetchSound(entry);
        const model = String(sound.model).replace(/[^A-Z0-9]/gi, '');
        const name = sound.name.trim().replace(/\s+/g,'_');
        exportFile(bytes, model + '-' + String(sound.id).padStart(8,'0') + '-' + name, '.syx');
      } catch (err) { status.textContent = err.message; }
      finally { syx.disabled = false; }
    });
    row.append(addButton, syx);
    publicSync(row,entry);
  };
  const bulkButton = action('Add all to Library', async () => {
    if (busy) return;
    const uid = $('user-id').value.trim();
    if (!/^[1-9][0-9]{0,11}$/.test(uid)) {
      status.textContent = 'Enter a numeric SoundMondo user ID first.';
      $('user-id').focus();
      return;
    }
    if (entries.length >= limit) {
      status.textContent = 'The library is full (' + limit + ' sounds). Remove a sound to make room.';
      return;
    }
    busy = bulkButton.disabled = true;
    render('Checking public sounds for user ' + uid + '…');
    status.textContent = 'Finding sounds to add…';
    const pending = [], seen = new Set(entries.map(entry => entry.key));
    let duplicates = 0, unsupported = 0, capped = false;
    try {
      for (let page = 1; ; page++) {
        const query = new URLSearchParams({user:uid,page});
        const {sounds,more} = await (await request('/api/sounds?' + query)).json();
        for (const sound of sounds) {
          if (!sound.supported) { unsupported++; continue; }
          const key = 'sound:' + sound.id;
          if (seen.has(key)) { duplicates++; continue; }
          if (entries.length + pending.length >= limit) { capped = true; break; }
          seen.add(key);
          pending.push({key,sound,name:sound.name,uid,sid:sound.id,page});
        }
        if (capped || !more) break;
        if (page >= 100) throw Error('Could not finish checking every page.');
      }
      entries.push(...pending);
      const detail = [];
      if (duplicates) detail.push(duplicates + ' duplicate(s) skipped');
      if (unsupported) detail.push(unsupported + ' unsupported sound(s) skipped');
      if (capped) detail.push('library limit of ' + limit + ' reached; more sounds were not added');
      status.textContent = 'Added ' + pending.length + ' to Library' +
        (detail.length ? ' · ' + detail.join(' · ') : '.');
      notice.textContent = entries.length + ' in library · ' + status.textContent;
    } catch (error) {
      status.textContent = error.message + ' No sounds added.';
      notice.textContent = status.textContent;
    } finally {
      busy = bulkButton.disabled = false;
      render(notice.textContent);
    }
  });
  bulkButton.title = 'Add compatible public sounds from all pages for this user ID, up to the library limit.';
  $('search').append(bulkButton);
  $('local-syx').onchange = async e => {
    if (busy) return;
    const files = Array.from(e.target.files); e.target.value = '';
    busy = true;
    render('Reading local files…');
    const skipped = [];
    try {
      for (const file of files) {
        if (!/\.syx$/i.test(file.name)) { skipped.push('expected .syx'); continue; }
        if (file.size < 3 || file.size > maxBytes) { skipped.push('outside 3–5,000,000 byte limit'); continue; }
        if (entries.length >= limit) { skipped.push('collection full'); continue; }
        const bytes = await file.arrayBuffer();
        const digest = await crypto.subtle.digest('SHA-256', bytes);
        const key = 'local:' + Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2,'0')).join('');
        if (entries.some(entry => entry.key === key)) { skipped.push('duplicate'); continue; }
        entries.push({key, name:file.name, bytes});
      }
      render(skipped.length ? entries.length + ' queued. Skipped ' + skipped.length + ' (' + [...new Set(skipped)].join(', ') + ').' : undefined);
    } catch (err) { notice.textContent = err.message; }
    finally { busy = false; render(notice.textContent); }
  };
  $('clear-library').onclick = () => {
    if (!locked() && confirm('Clear this collection? Original files and keyboard data will not change.')) {
      entries.length = 0; render();
    }
  };
  async function loadMerger() {
    // Fetch first so an unavailable or checksum-rejected upstream produces a useful error.
    await request('/forge-merge');
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => { mergeFrame.onload = null; reject(Error('Library Builder did not load.')); }, 10000);
      mergeFrame.onload = () => { clearTimeout(timer); mergeFrame.onload = null; resolve(); };
      mergeFrame.src = '/forge-merge';
    });
  }
  function skippedWaveforms(names) {
    return names.length ? ' Skipped (external waveforms required): ' + names.join(', ') + '.' : '';
  }
  async function savePrepared(result) {
    busy = true;
    render('Choose where to save your library…');
    const {name} = result;
    try {
      let destination = null;
      if (typeof window.showSaveFilePicker === 'function') {
        // Open the picker before awaiting conversion so the browser still recognizes the click.
        const safe = name.replace(/[^A-Za-z0-9_ -]/g,'').trim().slice(0,60) || 'SoundMondo Collection';
        try {
          destination = await window.showSaveFilePicker({
            suggestedName:safe + '.Y2L',
            types:[{description:'Yamaha MONTAGE M Library',accept:{'application/octet-stream':['.Y2L']}}],
          });
        } catch (err) {
          if (err.name === 'AbortError') { notice.textContent = 'Save cancelled.'; return; }
          if (err.name !== 'SecurityError') throw err;
        }
      }
      if (destination) {
        const writable = await destination.createWritable();
        try {
          await writable.write(result.bytes);
          await writable.close();
        } catch (error) {
          try { await writable.abort(); } catch {}
          throw error;
        }
      } else {
        exportFile(result.bytes,name);
      }
      notice.textContent = (destination ? 'Saved ' + destination.name : 'Started the browser download') +
        ' · ' + result.names.length + ' performance(s) · ' + result.bytes.byteLength.toLocaleString() + ' bytes.' + skippedWaveforms(result.skipped);
    } catch (err) {
      notice.textContent = err.message + ' The library was not saved.';
    } finally {
      busy = false;
      render(notice.textContent);
    }
  }
  $('collection-name').oninput = updateExportButton;
  $('export-library').onclick = async () => {
    if (busy || !entries.length) return;
    updateExportButton();
    if (prepared) { await savePrepared(prepared); return; }
    busy = true;
    const name = libraryName(), order = entries.slice();
    render('Preparing collection…');
    let current = '';
    try {
      const inputs = [], seen = new Set(), skipped = [];
      let duplicates = 0;
      for (const [index, entry] of entries.entries()) {
        current = entry.name;
        notice.textContent = 'Converting ' + (index+1) + ' / ' + entries.length + ': ' + current;
        const bytes = entry.bytes ? entry.bytes.slice(0) : await fetchSound(entry);
        const digest = await crypto.subtle.digest('SHA-256', bytes);
        const key = Array.from(new Uint8Array(digest)).join(',');
        if (seen.has(key)) { duplicates++; continue; }
        seen.add(key);
        try {
          const converted = await callFrame(frame,'convert','converted',{name:entry.name,bytes},[bytes]);
          inputs.push({bytes:converted.bytes});
        } catch (error) {
          // Match Forge's dependency diagnostic only; transport and unrelated failures must still stop.
          if (!/\bexternal waveform (?:references?|dependenc(?:y|ies))\b/i.test(error.message)) throw error;
          skipped.push(entry.name);
        }
      }
      current = '';
      if (!inputs.length) {
        notice.textContent = 'No playable sounds to export. No file was created.' + skippedWaveforms(skipped);
        return;
      }
      notice.textContent = 'Building one library…';
      await loadMerger();
      const result = await callFrame(mergeFrame,'merge','merged',{inputs},inputs.map(x => x.bytes));
      const header = new Uint8Array(result.bytes,0,Math.min(11,result.bytes.byteLength));
      if (String.fromCharCode(...header) !== 'YAMAHA-YSFC' ||
          result.bytes.byteLength < 32 || !Array.isArray(result.names) || result.names.length !== inputs.length ||
          !result.names.length || result.names.some(name => typeof name !== 'string')) {
        throw Error('The converter returned an empty or invalid library.');
      }
      prepared = {bytes:result.bytes,names:result.names,name,order,skipped};
      notice.textContent = 'Ready: ' + result.names.length + ' performance(s) · ' +
        result.bytes.byteLength.toLocaleString() + ' bytes. Click Save combined .Y2L.' +
        (duplicates ? ' Duplicate SysEx skipped.' : '') + skippedWaveforms(skipped);
    } catch (err) {
      notice.textContent = (current ? current + ': ' : '') + err.message + ' No file was created.';
    } finally {
      busy = false;
      mergeFrame.src = 'about:blank';
      render(notice.textContent);
    }
  };
  $('library-builder').hidden = false;
  render();
})();
