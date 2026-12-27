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
    updateDesigner?.();
  };
  function libraryName() {
    return $('collection-name').value.trim().replace(/\.y2l$/i,'') || 'SoundMondo Collection';
  }
  function updateExportButton() {
    if (prepared && (prepared.name !== libraryName() || prepared.order.length !== entries.length ||
        prepared.order.some((entry,index) => entry !== entries[index]))) prepared = null;
    $('export-library').textContent = prepared ? 'Save combined .Y2L' : 'Export combined .Y2L';
  }
  function render(message) {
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
      const remove = action('Remove', () => { entries.splice(index, 1); render(); });
      remove.disabled = busy;
      li.append(label, up, down, remove);
      // Local MODX parameter dumps can go through the same compatibility
      // gate; selection alone never starts a MIDI operation.
      if(entry.bytes instanceof ArrayBuffer && Number.isInteger((entry.bytes.byteLength-8682)/4791) && entry.bytes.byteLength>=8682 && entry.bytes.byteLength<=8682+4791*7) {
        const check=midiAction('Check & Sync (experimental)',()=>{
          const name=entry.name.replace(/\.syx$/i,'');
          return window.bridgeTrialRuben({name,model:'MODX'},null,()=>Promise.resolve(entry.bytes.slice(0)),
            async original=>(await callFrame(frame,'legacy-dpfm','legacy-dpfm-result',{name,bytes:original},[original])).bytes);
        });
        check.title='Check a local MODX AWM2 file before temporary audition.';
        const mix=midiAction('Sound Designer',()=>openDesigner(entry));
        mix.title='Open a separate draft mixer for this eligible local AWM2 sound.';
        li.append(check,mix);
      }
      if(window.bridgeCanStageLocalM6?.(entry.bytes)){
        const audition=midiAction('Check native capture',()=>window.bridgeStageLocalM6(entry.bytes));
        audition.title='Verify an exact reviewed native MONTAGE M capture, then audition in the MIDI panel.';
        li.append(audition);
      }
      collection.append(li);
    });
    $('clear-library').disabled = $('export-library').disabled = busy || !entries.length;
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
      note.textContent='Use the MIDI panel to review and confirm temporary audition.';
      const result=await window.bridgeTrialRuben({name:d.meta.title+' (mix draft)',model:'MODX'},null,
        ()=>Promise.resolve(review.bytes.slice(0)),original=>designerForge(original,d.meta.title),review.sha);
      note.textContent=result;
    }catch(e){note.textContent=e.message;}
    finally{designerBusy=false;paintDesigner();render();}
  }
  async function fetchSound(entry) {
    const query = new URLSearchParams({user:entry.uid,sound:entry.sid,page:entry.page});
    return (await request('/api/sysex?' + query)).arrayBuffer();
  }
  window.addBridgeActions = (row,sound,uid,page) => {
    const entry = {name:sound.name,uid,sid:sound.id,page,key:'sound:' + sound.id};
    const addButton = action('Add to Library', () => {
      if (busy) return;
      if (!add(entry)) {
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
    if (window.bridgeCanStageM6?.(sound,uid)) {
      const sync = midiAction('Sync', () => window.bridgeSyncM6(sound,uid,()=>fetchSound(entry)));
      row.append(sync);
    } else if (window.bridgeCanTrialRuben?.(sound,uid) || window.bridgeCanCheckAwm2?.(sound)) {
      const pinned=window.bridgeCanTrialRuben?.(sound,uid);
      const trial = midiAction(pinned?'Sync (experimental)':'Check & Sync (experimental)',() =>
        window.bridgeTrialRuben(sound,uid,()=>fetchSound(entry),
            async original => (await callFrame(frame,'legacy-dpfm','legacy-dpfm-result',
              {name:({'75228':'*CJ WorShip Pad*','131049':'Ruben Salsa','93680':'String Creator~1'})[String(sound.id)]||sound.name,bytes:original},[original])).bytes));
      trial.title = pinned?'Previously verified guarded legacy trial.':'Check AWM2 compatibility (Parts 1–8) before any MIDI write. Unsupported sounds are not sent.';
      row.append(trial);
    }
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
          pending.push({key,name:sound.name,uid,sid:sound.id,page});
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
    let skipped = 0;
    try {
      for (const file of files) {
        if (!/\.syx$/i.test(file.name) || file.size < 3 || file.size > maxBytes || entries.length >= limit) {
          skipped++; continue;
        }
        const bytes = await file.arrayBuffer();
        const digest = await crypto.subtle.digest('SHA-256', bytes);
        const key = 'local:' + Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2,'0')).join('');
        if (entries.some(entry => entry.key === key)) { skipped++; continue; }
        entries.push({key, name:file.name, bytes});
      }
      render(skipped ? entries.length + ' queued. Skipped ' + skipped + ' duplicate, oversized, or unsupported file(s).' : undefined);
    } catch (err) { notice.textContent = err.message; }
    finally { busy = false; render(notice.textContent); }
  };
  $('clear-library').onclick = () => {
    if (!busy && confirm('Clear this collection? Original files and keyboard data will not change.')) {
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
