// SoundMondo Bridge | MIDI port preview | source signature: smbridge-midi-preview-v7
(() => {
  if (!isLocal) return;
  const status = $('midi-status'), connect = $('midi-connect'), disconnect = $('midi-disconnect');
  const input = $('midi-in'), output = $('midi-out');
  const storageKey = 'smbridge.midiPorts.v1';
  let access, preferred = {}, autoEnabled = true, connecting = false, manualChoice = false;
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (saved?.version === 1) {
      autoEnabled = saved.enabled === true;
      for (const key of ['input','output']) {
        const p = saved[key];
        if (p === null || (p && ['id','name','manufacturer'].every(k=>typeof p[k]==='string'))) preferred[key] = p;
      }
    }
  } catch { /* MIDI detection still works when storage is disabled. */ }
  function remember() {
    try {
      localStorage.setItem(storageKey, JSON.stringify({version:1,enabled:autoEnabled,
        input:preferred.input,output:preferred.output}));
    } catch { /* Optional local storage. */ }
  }
  const portKey = port => ({id:port.id,name:port.name || '',manufacturer:port.manufacturer || ''});
  function findRemembered(list, want) {
    if (!want) return null;
    const matching = list.filter(p=>(p.name || '')===want.name && (p.manufacturer || '')===want.manufacturer);
    return matching.find(p=>p.id===want.id) || (want.name && matching.length===1 ? matching[0] : null);
  }

  const panel = $('midi-panel');
  const captureStatus = document.createElement('p');
  captureStatus.setAttribute('role', 'status');
  const capture = document.createElement('button'), download = document.createElement('button');
  const readCurrent = document.createElement('button');
  readCurrent.type = 'button';
  readCurrent.textContent = 'Read current sound';
  readCurrent.title = 'Request the current Performance over MONTAGE M Port 1 (MIDI Device Number 1). Does not load or save a sound.';
  capture.type = download.type = 'button';
  capture.textContent = 'Start capture';
  download.textContent = 'Download capture .syx';
  const captureHelp = document.createElement('small');
  captureHelp.textContent = 'Capture is local and read-only. Experimental Sync writes only after confirmation. Save any unsaved edits first.';
  panel.append(captureHelp, captureStatus, capture, readCurrent, download);
  let active = null, messages = [], bytes = 0;
  function montagePortOne(port) {
    return port?.state === 'connected' && /\bMONTAGE[ -]?M(?:6|7|8x)?(?:\s+(?:MIDI\s+)?Port\s+|[- ])1\s*$/i.test(port.name || '');
  }
  function selectedPair() {
    const source = access?.inputs.get(input.value), target = access?.outputs.get(output.value);
    return montagePortOne(source) && montagePortOne(target) ? {source,target} : null;
  }

  // First hardware audition: only the exact verified factory Performance dump.
  const verifiedFactoryHash = 'e51069af3e959f5c4997ecefb1e242f4e890412d92b91ef75bb3f12cc1e76524';
  const replayLabel = document.createElement('label'), replayFile = document.createElement('input');
  const replayButton = document.createElement('button'), replayStatus = document.createElement('p');
  replayFile.type = 'file';
  replayFile.accept = '.syx';
  replayLabel.textContent = 'Verified capture for audition ';
  replayLabel.append(replayFile);
  replayButton.type = 'button';
  replayButton.textContent = 'Audition captured sound';
  replayStatus.setAttribute('role','status');
  panel.append(replayLabel,replayButton,replayStatus);
  let replayFrames = null, replaying = false, replayEpoch = 0, trialBusy = false;
  function paintReplay() {
    replayFile.disabled = replaying || trialBusy || !!active;
    cleanFile.disabled = cleanClear.disabled = replaying || trialBusy || !!active;
    replayButton.disabled = replaying || trialBusy || !!active || !replayFrames || !selectedPair();
    replayButton.textContent = replayTitle ? 'Audition ' + replayTitle : 'Audition captured sound';
  }
  const localExample = {bytes:29171,count:429,sha:verifiedFactoryHash,title:'CFX + FM EP'};
  // Exact reviewed user-owned native Performance draft. No sound bytes are bundled.
  const nativeRomance = {bytes:79975,count:1163,sha:'1c22ef7eee818d63899891f6f76f12660af01e1eda1bc20774f49a6eb03eda1b',title:'JC FM Romance',nativeDraft:true};
  const localExamples=[localExample,nativeRomance];
  const publicExample = {id:'150280',owner:'44854',bytes:15419,count:235,
    sha:'8a0d3a7cfaf5dc92d4f964ab887ad85d9415d8dfefe67489b4f5dac12d20adf7',title:'NL2 Voice'};
  let replayTitle = '', replayNativeDraft = false;
  async function stageExample(meta, getBytes) {
    if (replaying || trialBusy || active) return false;
    const seq = ++replayEpoch;
    replayFrames = null;
    replayTitle = '';
    replayNativeDraft = false;
    paintReplay();
    replayStatus.textContent = 'Checking the exact native MONTAGE M file…';
    try {
      const data = new Uint8Array(await getBytes());
      if (data.length !== meta.bytes) throw Error('This sound differs from the verified preview.');
      const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),
        n=>n.toString(16).padStart(2,'0')).join('');
      if (seq !== replayEpoch) return false;
      if (hash !== meta.sha) throw Error('This sound differs from the verified preview.');
      const frames = [];
      for (let start=0,end;start<data.length;start=end+1) {
        end = data.indexOf(0xf7,start);
        if (end<0 || data[start]!==0xf0) throw Error('Invalid MIDI framing.');
        frames.push(data.slice(start,end+1));
      }
      if (frames.length!==meta.count) throw Error('Unexpected packet count.');
      if(meta.nativeDraft){
        const addresses=new Set();
        for(const f of frames){
          if(f.length<14||f[1]!==0x43||f[2]!==0||f[3]!==0x7f||f[4]!==0x1c||f[7]!==13||
             f[5]*128+f[6]!==f.length-9||f.slice(1,-1).some(v=>v>127)||
             f.slice(7,-1).reduce((a,v)=>a+v,0)%128!==0||f[11]!==0)
            throw Error('Unexpected native bulk packet.');
          const key=Array.from(f.slice(8,12)).join(',');
          if(addresses.has(key)||![0,4,5,6,16,17,18,19,20,21,22,23,33,36,37,38,39,48,50,51].includes(f[8]))
            throw Error('Unexpected native edit-buffer address.');
          addresses.add(key);
        }
        if(Array.from(frames[0].slice(8,12)).join(',')!=='4,4,0,0'||
            Array.from(frames[frames.length-1].slice(8,12)).join(',')!=='5,4,0,0')
          throw Error('Unexpected native edit-buffer boundaries.');
      }
      replayFrames = frames;
      replayTitle = meta.title;
      replayNativeDraft = !!meta.nativeDraft;
      replayStatus.textContent = 'Verified ' + replayTitle + '. Choose a different preset with no unsaved edits before auditioning.';
      paintReplay();
      return true;
    } catch (error) {
      if (seq === replayEpoch) replayStatus.textContent = error.message + ' No sound sent.';
      paintReplay();
      return false;
    }
  }
  replayFile.onchange = async () => {
    const file = replayFile.files[0];
    if (!file) return;
    const meta=localExamples.find(m=>m.bytes===file.size)||localExample;
    await stageExample(meta,()=>file.arrayBuffer());
  };
  window.bridgeCanStageLocalM6=bytes=>bytes instanceof ArrayBuffer&&localExamples.some(m=>m.bytes===bytes.byteLength);
  window.bridgeStageLocalM6=async bytes=>{
    if(!window.bridgeCanStageLocalM6(bytes)||replaying||trialBusy||active)return;
    panel.open=true;replayFile.value='';
    const meta=localExamples.find(m=>m.bytes===bytes.byteLength);
    await stageExample(meta,()=>Promise.resolve(bytes.slice(0)));
    replayButton.scrollIntoView({block:'nearest'});
  };
  window.bridgeCanStageM6 = (sound,owner)=>sound?.model==='MMONTAGEM' &&
    String(sound.id)===publicExample.id && String(owner)===publicExample.owner;
  window.bridgeStageM6 = async (sound,owner,getBytes) => {
    if (!window.bridgeCanStageM6(sound,owner) || replaying || trialBusy || active) return;
    panel.open = true;
    replayFile.value = '';
    await stageExample(publicExample,getBytes);
    replayButton.scrollIntoView({block:'nearest'});
  };
  function confirmTemporarySound(title) {
    return confirm('Send ' + title + ' to MONTAGE M Port 1? This replaces the current temporary sound and discards any unsaved edits. It will not Store or overwrite a saved sound. Keep monitoring volume low.');
  }
  window.bridgeSyncM6 = async (sound,owner,getBytes) => {
    if (!window.bridgeCanStageM6(sound,owner)) return;
    panel.open=true;
    const pair=selectedPair();
    if (!pair || active || replaying || trialBusy) {
      replayStatus.textContent=pair ? 'Finish or stop the current MIDI operation before syncing.' :
        'Connect MIDI and select MONTAGE M Port 1 for both input and output before syncing.';
      return;
    }
    if (!confirmTemporarySound(publicExample.title)) return;
    replayFile.value='';
    if (!await stageExample(publicExample,getBytes)) return;
    const current=selectedPair();
    if (current?.source !== pair.source || current?.target !== pair.target || active || replaying || trialBusy) {
      replayStatus.textContent='The MIDI connection or activity changed. No sound sent.';
      return;
    }
    await sendVerifiedSound(pair,replayFrames,replayTitle);
  };
  replayButton.onclick = async () => {
    const pair = selectedPair(), frames = replayFrames, title = replayTitle;
    if (!pair || !frames || active || replaying || trialBusy || !confirmTemporarySound(title)) return;
    await sendVerifiedSound(pair,frames,title,replayNativeDraft?8:3);
  };
  async function sendVerifiedSound(pair,frames,title,interval=3,requireUnique=false) {
    replaying = true;
    paintCapture();
    let sent = 0;
    const epoch = replayEpoch;
    const samePair = () => {
      const current=requireUnique ? uniquePair() : selectedPair();
      return epoch===replayEpoch && current?.source===pair.source && current?.target===pair.target;
    };
    try {
      await pair.target.open();
      for (const frame of frames) {
        if (!samePair()) throw Error('The MIDI connection changed.');
        pair.target.send(frame);
        sent++;
        if (sent % 24 === 1) replayStatus.textContent = 'Sending ' + sent + ' / ' + frames.length + ' packets…';
        await new Promise(done=>setTimeout(done,interval));
      }
      replayStatus.textContent = 'Sent ' + sent + ' packets. Check the M6 for ' + title + ' and play a few keys. No Store command sent.';
      return true;
    } catch (error) {
      replayStatus.textContent = error.message + ' Stopped after ' + sent + ' packets. Select a preset on the keyboard to clear the temporary edit buffer.';
      return false;
    } finally {
      replaying = false;
      paintCapture();
    }
  }

  function uniquePair() {
    const pair=selectedPair();
    if (!pair || [...access.inputs.values()].filter(montagePortOne).length!==1 ||
        [...access.outputs.values()].filter(montagePortOne).length!==1) return null;
    return pair;
  }
  const rubenTrial = {id:'131049',owner:'6460',title:'Ruben Salsa',
    sha:'5aaa13c648a5cae9635df898c726ef92ade891574aa06c22c9df84efe80d41d4',bytes:83983,count:1218,
    sourceSize:23055,forgeSize:72880,endpoint:'/api/experimental-ruben-audition'};
  const cjTrial={id:'75228',owner:'6460',title:'*CJ WorShip Pad*',
    sha:'4fa3aebea55cab9a4514c9e37c86a1b61813598506520344fb4eace9d7a7479a',bytes:46215,count:675,
    sourceSize:23021,forgeSize:39788,endpoint:'/api/experimental-cj-audition',
    warning:' Uses the verified library-import Super Knob link and LED behavior; undocumented original MODX settings may differ.'};
  const tutorialTrial={id:'93680',owner:'32',title:'String Creator~1',
    sha:'df2ac79e26d6807040be6a1048ef361306e9fa60644e59440ed7e7caaeb5b3b4',bytes:17418,count:261,
    sourceSize:8682,forgeSize:14969,endpoint:'/api/experimental-tutorial-audition',
    warning:' Previously verified single-Part AWM2 tutorial trial.'};
  function getTrial(sound,owner) {
    if(sound?.model!=='MODX')return null;
    return [rubenTrial,cjTrial,tutorialTrial].find(t=>String(sound.id)===t.id && String(owner)===t.owner)||null;
  }
  // A verified factory-state capture can be remembered locally. Only the
  // exact audited captures are allowed; no keyboard data is uploaded or saved.
  const cleanHashes=new Set([
    '903ae208ec630394aa420ccd0934300362ca07767c0fc72b3fed80f6b95b2a30',
    'a64ac469feb5d7da2974b469e4c131da53947d190167133c104c59871f21f8e4'
  ]);
  const cleanKey='smbridge.verifiedInit.v1';
  const cleanLabel=document.createElement('label'), cleanFile=document.createElement('input');
  const cleanNote=document.createElement('p'), cleanClear=document.createElement('button');
  cleanLabel.textContent='Optional automatic Init setup (verified capture .syx) ';
  cleanFile.type='file'; cleanFile.accept='.syx'; cleanLabel.append(cleanFile);
  cleanClear.type='button'; cleanClear.textContent='Forget verified Init';
  cleanNote.setAttribute('role','status'); panel.append(cleanLabel,cleanClear,cleanNote);
  let cleanCapture=null;
  async function sha256Hex(bytes) {
    return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
      n=>n.toString(16).padStart(2,'0')).join('');
  }
  function splitFrames(data,count) {
    const frames=[];
    for(let start=0,end;start<data.length;start=end+1) {
      end=data.indexOf(0xf7,start);
      if(end<0 || data[start]!==0xf0) throw Error('Invalid MIDI framing.');
      frames.push(data.slice(start,end+1));
    }
    if(frames.length!==count) throw Error('Unexpected packet count.');
    return frames;
  }
  // Independent client-side wire envelope for contiguous Parts 1–4.
  // It cannot contain parameter-change, Store, unexpected Parts or other model data.
  function validateGenericFrames(frames,parts) {
    if(!Number.isInteger(parts)||parts<1||parts>4)throw Error("Unexpected AWM2 Part count.");
    const expected=[];
    const add=(top,row,i,size)=>expected.push([top,row,i,0,size]);
    const family=(top,row,count,size)=>{for(let i=0;i<count;i++)add(top,row,i,size);};
    const motion=top=>{for(const [row,seqs,size] of [[6,1,4],[7,1,20],[8,8,102]])
      for(let lane=0;lane<4;lane++)for(let seq=0;seq<seqs;seq++)add(top,row,16*lane+seq,size);};
    add(4,4,0,0);add(0,0,127,6);
    [20,29,86,86,52,52,14,52,52,68,34,52,12,90,42,14].forEach((size,i)=>{if(i!==9)add(6,0,i,size);});
    add(6,0,18,20);
    for(const [row,count,size] of [[1,8,102],[2,8,19],[3,8,44],[4,8,16],[5,32,18]])family(6,row,count,size);
    motion(6);
    for(let p=0;p<parts;p++){
      [20,81,94,62,52,52,100,68,26,64].forEach((size,i)=>add(16+p,0,i,size));
      for(const [row,count,size] of [[3,8,80],[4,8,16],[5,32,18]])family(16+p,row,count,size);
      motion(16+p);
    }
    for(let p=0;p<parts;p++)[43,40,54,48,108].forEach((size,row)=>family(32+p,row,8,size));
    add(5,4,0,0);
    if(frames.length!==expected.length)throw Error('Unexpected general Sync packet inventory.');
    for(let i=0;i<frames.length;i++) {
      const f=frames[i], [a,b,c,d,size]=expected[i];
      if(f.length!==size+14||f[0]!==0xf0||f[1]!==0x43||f[2]!==0||f[3]!==0x7f||f[4]!==0x1c||
        f[7]!==0x0d||f[8]!==a||f[9]!==b||f[10]!==c||f[11]!==d||
        f[f.length-1]!==0xf7||f[5]*128+f[6]!==f.length-9||
        f.subarray(1,f.length-1).some(x=>x>127)||f.subarray(7,f.length-1).reduce((sum,x)=>sum+x,0)%128)
        throw Error('Unexpected general Sync packet address, size or checksum.');
    }
    if(Array.from(frames[1].subarray(12,18)).join(',')!=='0,1,0,2,0,0')
      throw Error('Unexpected general Sync firmware version.');
  }
  async function verifiedClean(bytes) {
    const data=new Uint8Array(bytes);
    if(data.length!==17522 || !cleanHashes.has(await sha256Hex(data))) return null;
    return splitFrames(data,263);
  }
  cleanFile.onchange=async()=>{
    if (trialBusy || replaying || active) return;
    const file=cleanFile.files[0]; if(!file)return;
    try {
      const bytes=await file.arrayBuffer();
      if (!await verifiedClean(bytes)) throw Error('This is not an independently verified Init capture.');
      if(trialBusy || replaying || active) throw Error('Finish your current MIDI operation before changing the baseline.');
      cleanCapture=bytes;
      try {localStorage.setItem(cleanKey,btoa(String.fromCharCode(...new Uint8Array(bytes))));}
      catch {cleanNote.textContent='Verified Init available for this session only.';return;}
      cleanNote.textContent='Verified Init remembered locally. Experimental Sync can prepare it automatically.';
    } catch(error) {cleanNote.textContent=error.message;}
    finally{cleanFile.value='';paintReplay();}
  };
  cleanClear.onclick=()=>{
    if(trialBusy || replaying || active)return;
    cleanCapture=null;try{localStorage.removeItem(cleanKey);}catch{}
    cleanNote.textContent='Automatic Init disabled. Manual preparation remains available.';
    paintReplay();
  };
  const restoreClean=async()=>{
    try {
      const saved=localStorage.getItem(cleanKey);
      if(!saved)return;
      const bytes=Uint8Array.from(atob(saved),c=>c.charCodeAt(0)).buffer;
      if(await verifiedClean(bytes) && !trialBusy && !cleanCapture) {
        cleanCapture=bytes;cleanNote.textContent='Verified Init remembered locally.';
        paintReplay();
      }
    } catch{/* Manual path remains available. */}
  };
  restoreClean();
  window.bridgeCanTrialRuben = (sound,owner)=>!!getTrial(sound,owner);
  window.bridgeCanCheckAwm2 = sound=>sound?.model==='MODX';
  window.bridgeTrialRuben = async (sound,owner,getBytes,getForge,reviewedSha=null) => {
    const pinned=getTrial(sound,owner);
    const trial=pinned || (window.bridgeCanCheckAwm2(sound) && {
      generic:true,title:String(sound.name||'MODX sound'),endpoint:'/api/experimental-awm2-audition',
      warning:' This is a compatibility-checked experimental AWM2 transfer, not a guaranteed hardware match.'});
    if (!trial) return;
    panel.open=true;
    const pair=uniquePair();
    if (!pair || active || replaying || trialBusy) {
      replayStatus.textContent='Connect exactly one MONTAGE M Port 1 input/output pair and finish any other MIDI operation.';
      return;
    }
    trialBusy=true;
    let epoch=++replayEpoch;
    replayFrames=null; replayTitle=''; replayFile.value='';
    paintCapture();
    const checkPair=()=>{
      const current=uniquePair();
      if (epoch!==replayEpoch || current?.source!==pair.source || current?.target!==pair.target)
        throw Error('The MIDI connection or selection changed.');
    };
    let preparedInit=false;
    try {
      replayStatus.textContent=trial.generic ? 'Checking compatibility and preparing the MODX source…' : 'Preparing the pinned MODX source and verified Forge conversion…';
      const original=await getBytes();
      if (!(original instanceof ArrayBuffer))throw Error('Invalid source data.');
      if(trial.generic){
        const parts=1+(original.byteLength-8682)/4791;
        if(Number.isInteger(parts)&&parts>4&&parts<=8)throw Error('This file size matches a '+parts+'-Part MODX AWM2 dump; general Sync is limited to Parts 1–4. Try Export .Y2L instead.');
        if(!Number.isInteger(parts)||parts<1||parts>4)throw Error('General Sync currently supports recent MODX sounds with contiguous AWM2 Parts 1–4 only.');
        Object.assign(trial,{parts,sourceSize:original.byteLength,forgeSize:14969+8273*(parts-1),bytes:17418+9599*(parts-1),count:261+138*(parts-1)});
      }else if(original.byteLength!==trial.sourceSize)throw Error('Unexpected source size.');
      const forge=await getForge(original.slice(0));
      if (!(forge instanceof ArrayBuffer) || forge.byteLength!==trial.forgeSize) throw Error(trial.generic?'This source is not a compatible pure AWM2 record.':'Unexpected Forge record size.');
      checkPair();
      let expectedSha=trial.sha;
      if(trial.generic) {
        const lengths=new ArrayBuffer(12), header=new DataView(lengths);
        header.setUint32(0,original.byteLength);header.setUint32(4,forge.byteLength);
        const preflight=await fetch('/api/experimental-awm2-check',{method:'POST',cache:'no-store',
          headers:{'Content-Type':'application/octet-stream'},body:new Blob([lengths,original,forge])});
        const result=await preflight.json().catch(()=>null);
        if(!preflight.ok)throw Error(result?.error||'Compatibility check rejected this sound.');
        if(result?.parts!==trial.parts||result?.bytes!==trial.bytes||result?.packets!==trial.count||!(/^[0-9a-f]{64}$/.test(result?.candidate_sha256||'')))
          throw Error('Unexpected compatibility response.');
        expectedSha=result.candidate_sha256;
        if(reviewedSha!==null && expectedSha!==reviewedSha)throw Error("The reviewed Sound Designer draft changed. Verify the mix again.");
        checkPair();
      }
      const autoBytes=cleanCapture?.slice(0), autoFrames=autoBytes && await verifiedClean(autoBytes);
      const manual='Select factory Init Normal (AWM2), light PART VOLUME, set Super Knob to 512, and turn monitoring volume low.';
      const automatic='The Bridge will prepare the verified factory Init in the temporary edit buffer if necessary. Turn monitoring volume low.';
      if (!confirm('Experimental '+trial.title+' audition.'+(trial.warning||'')+' Save any edits first. '+(autoFrames?automatic:manual)+
        ' This replaces the current temporary sound and discards unsaved edits, but never Stores or overwrites saved sounds. Keep the keyboard untouched until the test finishes. Continue?')) {
        replayStatus.textContent='Experimental audition cancelled. No sound sent.';
        return;
      }
      checkPair();
      replayStatus.textContent='Reading the current M6 state (no write)…';
      const baseline=await readPerformance(pair);
      if (!baseline) throw Error('Could not read the M6 starting state.');
      checkPair();
      let baselineBytes=await baseline.arrayBuffer();
      const currentClean=await verifiedClean(baselineBytes);
      if(!currentClean && !autoFrames) throw Error('Select Init Normal (AWM2), light PART VOLUME, set Super Knob to 512, or remember a verified Init capture.');
      // Validate the source-derived candidate before making ANY temporary write.
      const validationBytes=currentClean ? baselineBytes : autoBytes;
      const lengths=new ArrayBuffer(12), header=new DataView(lengths);
      [original,forge,validationBytes].forEach((v,i)=>header.setUint32(i*4,v.byteLength));
      replayStatus.textContent='Checking the exact starting state and source-derived conversion…';
      const response=await fetch(trial.endpoint,{
        method:'POST',cache:'no-store',headers:{'Content-Type':'application/octet-stream'},
        body:new Blob([lengths,original,forge,validationBytes])});
      if(!response.ok) {
        const error=await response.json().catch(()=>null);
        throw Error(error?.error || 'The experimental conversion was rejected.');
      }
      const data=new Uint8Array(await response.arrayBuffer());
      if (data.length!==trial.bytes || await sha256Hex(data)!==expectedSha) throw Error('Unexpected candidate fingerprint.');
      const frames=splitFrames(data,trial.count);
      if(trial.generic)validateGenericFrames(frames,trial.parts);
      // Re-read the current sound before any write. Don't overwrite an edited or changed sound.
      checkPair();
      replayStatus.textContent='Rechecking the M6 state before the temporary write…';
      const finalBaseline=await readPerformance(pair);
      if (!finalBaseline) throw Error('Could not recheck the M6 starting state.');
      const finalBytes=new Uint8Array(await finalBaseline.arrayBuffer()), firstBytes=new Uint8Array(baselineBytes);
      if (finalBytes.length!==firstBytes.length || finalBytes.some((v,i)=>v!==firstBytes[i]))
        throw Error('The M6 starting state changed.');
      checkPair();
      if(!currentClean) {
        replayStatus.textContent='Preparing verified Init in the temporary edit buffer…';
        preparedInit=true;
        if(!await sendVerifiedSound(pair,autoFrames,'verified Init',8,true)) return;
        checkPair();
        const prepared=await readPerformance(pair);
        checkPair();
        if(!prepared || !await verifiedClean(await prepared.arrayBuffer()))
          throw Error('Automatic Init did not recall the independently verified clean state.');
        checkPair();
      }
      if (!await sendVerifiedSound(pair,frames,trial.title,8,true)) return;
      // Readback is a diagnostic, not an assertion of audible equivalence.
      replayStatus.textContent='Temporary write finished. Reading back the Performance…';
      try {
        checkPair();
        const result=await readPerformance(pair);
        checkPair();
        if (!result) throw Error('No complete readback received.');
        const readback=new Uint8Array(await result.arrayBuffer());
        const rows=new Map();
        for(let start=0,end;start<readback.length;start=end+1) {
          end=readback.indexOf(0xf7,start);
          if(end<0 || readback[start]!==0xf0) throw Error('Invalid readback framing.');
          const frame=readback.slice(start,end+1);
          const key=Array.from(frame.subarray(8,12)).join(',');
          if(rows.has(key)) throw Error('Duplicate readback block.');
          rows.set(key,frame);
        }
        let matches=0;
        for(const frame of frames) {
          const returned=rows.get(Array.from(frame.subarray(8,12)).join(','));
          if(returned?.length===frame.length && returned.every((v,i)=>v===frame[i])) matches++;
        }
        replayStatus.textContent='Experimental write sent. Readback: '+matches+' / '+frames.length+
          ' exact blocks. Play a few keys at low volume and check '+trial.title+' and its controls. '+
          'Download capture .syx to report the result. No Store command sent.';
      } catch (error) {
        replayStatus.textContent='Experimental write sent, but readback could not be verified: '+error.message+
          ' Select a preset if anything sounds wrong. No Store command sent.';
      }
    } catch (error) {
      replayStatus.textContent=error.message+(preparedInit?' Temporary Init may have been written; '+trial.title+' was not sent. No Store command sent.':' No sound sent.');
    } finally {
      trialBusy=false;
      paintCapture();
    }
  };

  function paintCapture(message) {
    paintReplay();
    readCurrent.disabled = replaying || trialBusy || !!active || !selectedPair();
    capture.disabled = replaying || trialBusy || (!active && !input.value);
    capture.textContent = active ? 'Stop capture' : 'Start capture';
    download.disabled = !!active || !messages.length;
    captureStatus.textContent = message || (active ?
      'Listening for MONTAGE M bulk data… ' + messages.length + ' messages received.' :
      'Ready for local MIDI capture.');
  }
  function stopCapture(reason, complete = false) {
    if (!active) return;
    const wasRead = active.read === true, settle = active.settle;
    active.port.removeEventListener('midimessage', receive);
    clearTimeout(active.timer);
    active = null;
    if (wasRead && !complete) { messages = []; bytes = 0; }
    paintCapture(wasRead ?
      (complete ? 'Read complete: ' + messages.length + ' checked packets. This read did not write a sound.' : reason) :
      reason + ' ' + messages.length + ' bulk messages captured. Completeness not verified.');
    if (settle) settle(complete ? new Blob(messages) : null);
  }
  function receive(e) {
    if (!active || e.currentTarget !== active.port) return;
    const d = e.data;
    // Native MONTAGE M bulk dump: F0 43 0n 7F 1C bh bl 0D ... F7.
    if (!d || d.length < 14 || d[0] !== 0xf0 || d[1] !== 0x43 || d[2] > 0x0f ||
        d[3] !== 0x7f || d[4] !== 0x1c || d[7] !== 0x0d || d[d.length-1] !== 0xf7 ||
        d.subarray(1,d.length-1).some(b=>b>0x7f)) return;
    if (active.read) {
      const addr = Array.from(d.subarray(8,12)).join(',');
      const header = addr === '4,4,0,0', footer = addr === '5,4,0,0';
      if (!active.framed && !header) return;
      // Match the observed Device Number 1 response and validate count + checksum.
      const count = d[5] * 128 + d[6], sum = d.subarray(7,d.length-1).reduce((a,x)=>a+x,0);
      if (d[2] !== 0 || count !== d.length - 9 || sum % 128 ||
          (header && active.framed) || ((header || footer) && d.length !== 14)) {
        stopCapture('The M6 reply was incomplete or did not pass validation. No file saved.'); return;
      }
      if (header) active.framed = true;
      if (addr === '6,0,0,0' && d.length > 14) active.hasCommon = true;
      if (footer && !active.hasCommon) {
        stopCapture('The reply did not include Performance Common data. No file saved.'); return;
      }
      if (footer) {
        messages.push(d.slice());
        stopCapture('',true);
        return;
      }
    }
    if (messages.length >= 10000 || bytes + d.length > 5_000_000) {
      stopCapture('Capture limit reached; file may be incomplete.'); return;
    }
    messages.push(d.slice()); bytes += d.length;
    paintCapture();
  }
  capture.onclick = async () => {
    if (replaying || trialBusy) return;
    if (active) { stopCapture('Capture stopped.'); return; }
    const port = access?.inputs.get(input.value);
    if (!port || port.state !== 'connected') return;
    messages = []; bytes = 0;
    active = {port, timer:setTimeout(()=>stopCapture('Capture timed out.'),60000)};
    port.addEventListener('midimessage', receive);
    paintCapture('Opening the selected input…');
    try {
      await port.open();
      if (active?.port === port) paintCapture();
    } catch {
      if (active?.port === port) stopCapture('Could not open the selected MIDI input.');
    }
  };
  function readPerformance(pair) {
    if (active || replaying || !pair) return Promise.resolve(null);
    return new Promise(resolve => {
      const attempt = {port:pair.source,target:pair.target,read:true,framed:false,hasCommon:false,settle:resolve};
      messages = []; bytes = 0;
      active = attempt;
      attempt.timer = setTimeout(()=>stopCapture('No complete reply on Port 1. Check MIDI Device Number 1; do not change Receive Bulk.'),10000);
      pair.source.addEventListener('midimessage',receive);
      paintCapture('Opening the selected Port 1 pair…');
      (async () => {
        try {
          await pair.source.open();
          if (active !== attempt) return;
          await pair.target.open();
          if (active !== attempt) return;
          const now = selectedPair();
          if (now?.source !== pair.source || now?.target !== pair.target) {
            stopCapture('MIDI port changed. No request sent.'); return;
          }
          // Read-only current Performance request; never a Store or bulk write.
          pair.target.send([0xf0,0x43,0x20,0x7f,0x1c,0x0d,0x04,0x04,0x00,0x00,0xf7]);
          if (active === attempt) paintCapture();
        } catch {
          if (active === attempt) stopCapture('Could not request the current sound from the selected ports.');
        }
      })();
    });
  }
  readCurrent.onclick = async () => {
    if (active || replaying || trialBusy) return;
    await readPerformance(selectedPair());
  };
  download.onclick = () => {
    if (!active && messages.length) exportFile(new Blob(messages), 'MONTAGE-M-capture', '.syx');
  };

  function renderPorts() {
    for (const [kind, select, ports] of [['input',input,access?.inputs],['output',output,access?.outputs]]) {
      const list = Array.from(ports?.values() || []).filter(port => port.state === 'connected');
      const options = list.map(port => new Option(port.name || 'Unnamed MIDI port',port.id));
      select.replaceChildren(new Option('Select a port',''),...options);
      const want = preferred[kind];
      const montagePorts = list.filter(port => /montage[ -]?m(?:6|7|8x)?\b/i.test(port.name || ''));
      const found = findRemembered(list,want) || (want===undefined && montagePorts.length===1 ? montagePorts[0] : null);
      select.value = found?.id || '';
      if (found) preferred[kind] = portKey(found);
      select.disabled = !list.length;
      select.onchange = () => {
        const chosen = list.find(port=>port.id===select.value);
        ++replayEpoch;
        preferred[kind] = chosen ? portKey(chosen) : null;
        remember();
        renderPorts();
      };
    }
    if (active && (access?.inputs.get(input.value) !== active.port || active.port.state !== 'connected' || (active.read && selectedPair()?.target !== active.target))) {
      stopCapture('MIDI input changed or disconnected.');
    } else if (!active && !messages.length) {
      paintCapture();
    } else {
      capture.disabled = replaying || trialBusy || (!active && !input.value);
      readCurrent.disabled = replaying || trialBusy || !!active || !selectedPair();
      paintReplay();
    }
    if (access) remember();
    status.textContent = !access ? 'Not connected.' :
      input.value && output.value ? 'MIDI connected: ' + preferred.input.name + ' → ' + preferred.output.name + '.' :
      ((preferred.input && !input.value) || (preferred.output && !output.value)) ?
        'Waiting for the last MIDI ports. Reconnect the keyboard or choose different ports.' :
        'MIDI access granted. Connect your keyboard and select its ports.';
  }
  async function connectMIDI(manual=false) {
    if (access || connecting) return;
    if (typeof navigator.requestMIDIAccess !== 'function') {
      if (manual) status.textContent='Web MIDI is unavailable. Try Chrome or Edge on your Mac or PC.';
      return;
    }
    connecting=true;
    connect.disabled=true;
    try {
      access=await navigator.requestMIDIAccess({sysex:true});
      if (manual) autoEnabled = true;
      access.addEventListener('statechange',renderPorts);
      disconnect.disabled=false;
      renderPorts();
    } catch (err) {
      status.textContent=manual ? 'MIDI or SysEx permission was not granted.' : 'Click Detect MIDI ports to reconnect.';
      connect.disabled=false;
    } finally {
      connecting=false;
    }
  }
  connect.onclick=()=>{manualChoice=true;return connectMIDI(true);};
  async function restoreMIDI() {
    if (!autoEnabled || !preferred.input || !preferred.output || !navigator.permissions?.query) return;
    try {
      const permission=await navigator.permissions.query({name:'midi',sysex:true});
      if (permission.state==='granted' && autoEnabled && !manualChoice) await connectMIDI();
    } catch { /* Older browsers fall back to the manual button. */ }
  }
  disconnect.onclick=()=>{
    ++replayEpoch;
    manualChoice = true;
    autoEnabled = false;
    remember();
    stopCapture('MIDI disconnected.');
    access?.removeEventListener('statechange',renderPorts);
    access=null;
    connect.disabled=false;
    disconnect.disabled=true;
    renderPorts();
  };
  $('midi-panel').hidden=false;
  renderPorts();
  restoreMIDI();
})();
