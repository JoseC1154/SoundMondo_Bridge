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
    return port?.state === 'connected' &&
      /^(?:Yamaha )?MONTAGE[ -]?M(?:6|7|8x)?(?: (?:MIDI )?Port |[- ])1$/i.test(normalize(port.name)) &&
      /^(?:yamaha(?: corp\.?| corporation)?)?$/.test(normalize(port.manufacturer));
  }
  const pairHelp = 'Connect exactly one MONTAGE M Port 1 input/output pair and select both ports. Matching labels cannot confirm physical identity.';
  captureHelp.textContent += ' ' + pairHelp;
  const readHelp = 'Read current sound → wait for read complete → Download capture .syx';
  const normalize = value => (value || '').trim().toLowerCase().replace(/\s+/g,' ');
  function uniquePair() {
    const source = access?.inputs.get(input.value), target = access?.outputs.get(output.value);
    if (!montagePortOne(source) || !montagePortOne(target) ||
        [...access.inputs.values()].filter(montagePortOne).length !== 1 ||
        [...access.outputs.values()].filter(montagePortOne).length !== 1 ||
        normalize(source.name) !== normalize(target.name) ||
        normalize(source.manufacturer) !== normalize(target.manufacturer)) return null;
    return {source,target,label:source.name,maker:source.manufacturer,
      outputName:target.name,outputMaker:target.manufacturer};
  }
  function samePair(pair) {
    const now = uniquePair();
    return now?.source === pair?.source && now?.target === pair?.target &&
      now?.label === pair?.label && now?.maker === pair?.maker &&
      now?.outputName === pair?.outputName && now?.outputMaker === pair?.outputMaker;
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
  let replayFrames = null, replayEpoch = 0, operation = null, needsRead = false;
  const midiBusy = () => !!(operation || active);
  window.bridgeMidiBusy = midiBusy;
  function begin(pair) {
    operation = {pair, epoch:++replayEpoch};
    paintCapture();
  }
  function finish() {
    operation = null;
    paintCapture();
  }
  function checkPair() {
    if (operation.epoch !== replayEpoch || !samePair(operation.pair))
      throw Error('The MIDI connection or selection changed. ' + pairHelp);
  }
  // Bound individual preparation steps that cannot send MIDI, never a whole
  // transfer. The owner keeps the lock until its own finally block runs.
  async function awaitStep(start) {
    const owner = operation;
    checkPair();
    let timer;
    const interrupted = new Promise((_,reject) => {
      owner.cancelStage = () => reject(Error('MIDI ports changed. ' + pairHelp));
      timer = setTimeout(()=>reject(Error('MIDI preparation timed out.')),30000);
    });
    try {
      const result = await Promise.race([interrupted,start()]);
      if (operation !== owner) throw Error('MIDI operation superseded.');
      checkPair();
      return result;
    } finally {
      clearTimeout(timer);
      delete owner.cancelStage;
    }
  }
  function paintReplay() {
    replayFile.disabled = cleanFile.disabled = cleanClear.disabled = midiBusy();
    replayButton.disabled = midiBusy() || !replayFrames || !uniquePair();
    replayButton.textContent = replayTitle ? 'Audition ' + replayTitle : 'Audition captured sound';
  }
  const localExample = {bytes:29171,count:429,sha:verifiedFactoryHash,title:'CFX + FM EP'};
  // Exact reviewed user-owned native Performance draft. No sound bytes are bundled.
  const nativeRomance = {bytes:79975,count:1163,sha:'1c22ef7eee818d63899891f6f76f12660af01e1eda1bc20774f49a6eb03eda1b',title:'JC FM Romance',nativeDraft:true};
  const nativeStockBlend={bytes:82025,count:1191,sha:'067a60915d776cd079cb02c7926bd3c1aabb1b40adef44fb5b1940e9f8e90791',title:'JC FM Velvet Grand',nativeDraft:true};
  // The edit keeps the original embedded name and size. Only its digest identifies it.
  const joseEdit={...nativeStockBlend,sha:'f7f3d856ec996b44a055fee084dce97044faa2953ce1fc0d2efe1d5e90a915aa',label:'JC FM Velvet Grand (Jose Edit)'};
  const localExamples=[localExample,nativeRomance,nativeStockBlend,joseEdit];
  const localCandidates=size=>localExamples.filter(m=>m.bytes===size);
  const publicExample = {id:'150280',owner:'44854',bytes:15419,count:235,
    sha:'8a0d3a7cfaf5dc92d4f964ab887ad85d9415d8dfefe67489b4f5dac12d20adf7',title:'NL2 Voice'};
  let replayTitle = '', replayName = '', replayNativeDraft = false;
  async function nativeOperation(candidates, getBytes, send = false) {
    if (midiBusy() || (candidates && typeof getBytes !== 'function')) return false;
    const pair = uniquePair();
    panel.open = true;
    if (send && !pair) {
      replayStatus.textContent = pairHelp;
      return false;
    }
    begin(pair);
    try {
      if (send) {
        if (!await confirmTemporarySound(pair,candidates?.[0]?.title ?? replayTitle)) {
          replayStatus.textContent = 'Audition cancelled. No sound sent.';
          return false;
        }
        checkPair();
      }
      if (candidates) {
        replayStatus.textContent = 'Checking the exact native MONTAGE M file…';
        // Release the UI on a port change even if the fetch never settles.
        // Verification owns only local copies and cannot commit after losing the race.
        const interrupted = new Promise((_,reject) => {
          operation.cancelStage = () => reject(Error('MIDI ports changed. ' + pairHelp));
        });
        const {frames,meta} = await Promise.race([verifyExample(candidates, getBytes), interrupted]);
        delete operation.cancelStage;
        checkPair();
        replayFrames = frames;
        replayName = meta.title;
        replayTitle = meta.label ?? meta.title;
        replayNativeDraft = !!meta.nativeDraft;
        replayFile.value = '';
        replayStatus.textContent = 'Verified ' + replayTitle + '. Choose a different preset with no unsaved edits before auditioning.';
      }
      return send ? await sendVerifiedSound(pair,replayFrames,replayName,replayNativeDraft?8:3) : true;
    } catch (error) {
      replayStatus.textContent = error.message + ' No sound sent.' + (replayFrames ? ' Still staged: ' + replayTitle + '.' : '');
      return false;
    } finally {
      finish();
    }
  }
  async function verifyExample(candidates, getBytes) {
    if (!candidates.length) throw Error('This sound differs from the verified preview.');
    const data = new Uint8Array(await getBytes()).slice();
    if (!candidates.some(m=>m.bytes===data.length)) throw Error('This sound differs from the verified preview.');
    const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),
      n=>n.toString(16).padStart(2,'0')).join('');
    const meta = candidates.find(m=>m.bytes===data.length && m.sha===hash);
    if (!meta) throw Error('This sound differs from the verified preview.');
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
        if(addresses.has(key)||![0,4,5,6,16,17,18,19,20,21,22,23,33,36,37,38,39,48,50,51,54].includes(f[8]))
          throw Error('Unexpected native edit-buffer address.');
        addresses.add(key);
      }
      if(Array.from(frames[0].slice(8,12)).join(',')!=='4,4,0,0'||
          Array.from(frames[frames.length-1].slice(8,12)).join(',')!=='5,4,0,0')
        throw Error('Unexpected native edit-buffer boundaries.');
    }
    return {frames,meta};
  }
  replayFile.onchange = async () => {
    const file = replayFile.files[0];
    if (!file || midiBusy()) return;
    replayFile.value = '';
    await nativeOperation(localCandidates(file.size),()=>file.arrayBuffer());
  };
  window.bridgeCanStageLocalM6=bytes=>bytes instanceof ArrayBuffer&&localExamples.some(m=>m.bytes===bytes.byteLength);
  window.bridgeStageLocalM6=async bytes=>{
    if(!window.bridgeCanStageLocalM6(bytes)||midiBusy())return;
    await nativeOperation(localCandidates(bytes.byteLength),()=>Promise.resolve(bytes.slice(0)));
    replayButton.scrollIntoView({block:'nearest'});
  };
  window.bridgeCanStageM6 = (sound,owner)=>sound?.model==='MMONTAGEM' &&
    String(sound.id)===publicExample.id && String(owner)===publicExample.owner;
  window.bridgeStageM6 = async (sound,owner,getBytes) => {
    if (!window.bridgeCanStageM6(sound,owner) || midiBusy()) return;
    await nativeOperation([publicExample],getBytes);
    replayButton.scrollIntoView({block:'nearest'});
  };
  function destination(pair) {
    return pair.outputName + ' (' + (pair.outputMaker || 'manufacturer unavailable') + ')';
  }
  function confirmTemporarySound(pair,title) {
    return confirm('Send ' + title + ' to ' + destination(pair) + '? This replaces the current temporary sound and discards any unsaved edits. It will not Store or overwrite a saved sound. Keep monitoring volume low.');
  }
  window.bridgeSyncM6 = async (sound,owner,getBytes) => {
    if (!window.bridgeCanStageM6(sound,owner)) return false;
    return nativeOperation([publicExample],getBytes,true);
  };
  replayButton.onclick = () => replayFrames && nativeOperation(null,null,true);
  async function sendVerifiedSound(pair,frames,title,interval=3) {
    let sent = 0;
    try {
      await awaitStep(()=>pair.target.open());
      for (const frame of frames) {
        checkPair();
        if (!sent) {
          // Even a partial transfer can replace the temporary sound.
          captureOrigin = null; messages = []; bytes = 0; needsRead = true;
          paintCapture(readHelp);
        }
        pair.target.send(frame);
        sent++;
        if (sent % 24 === 1) replayStatus.textContent = 'Sending ' + sent + ' / ' + frames.length + ' packets…';
        await new Promise(done=>setTimeout(done,interval));
      }
      checkPair();
      replayStatus.textContent = 'Sent ' + sent + ' packets. Check the M6 for ' + title + ' and play a few keys. No Store command sent.';
      return true;
    } catch (error) {
      replayStatus.textContent = error.message + ' Stopped after ' + sent + ' packets. Select a preset on the keyboard to clear the temporary edit buffer.';
      return false;
    }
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
  // Independent client-side wire envelope for contiguous Parts 1–8.
  // It cannot contain parameter-change, Store, unexpected Parts or other model data.
  function validateGenericFrames(frames,parts) {
    if(!Number.isInteger(parts)||parts<1||parts>8)throw Error("Unexpected AWM2 Part count.");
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
    if (midiBusy()) return;
    const file=cleanFile.files[0]; if(!file)return;
    begin(uniquePair());
    try {
      const bytes=await file.arrayBuffer();
      if (!await verifiedClean(bytes)) throw Error('This is not an independently verified Init capture.');
      cleanCapture=bytes;
      try {localStorage.setItem(cleanKey,btoa(String.fromCharCode(...new Uint8Array(bytes))));}
      catch {cleanNote.textContent='Verified Init available for this session only.';return;}
      cleanNote.textContent='Verified Init remembered locally. Experimental Sync can prepare it automatically.';
    } catch(error) {cleanNote.textContent=error.message;}
    finally{cleanFile.value='';finish();}
  };
  cleanClear.onclick=()=>{
    if(midiBusy())return;
    cleanCapture=null;try{localStorage.removeItem(cleanKey);}catch{}
    cleanNote.textContent='Automatic Init disabled. Manual preparation remains available.';
    paintReplay();
  };
  const restoreClean=async()=>{
    try {
      const saved=localStorage.getItem(cleanKey);
      if(!saved)return;
      const bytes=Uint8Array.from(atob(saved),c=>c.charCodeAt(0)).buffer;
      if(await verifiedClean(bytes) && !midiBusy() && !cleanCapture) {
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
    if (!trial) return 'Unsupported sound. No sound sent.';
    if (midiBusy()) return 'MIDI busy. Finish or stop the current operation first.';
    panel.open=true;
    const pair=uniquePair();
    if (!pair) {
      replayStatus.textContent = pairHelp;
      return pairHelp;
    }
    begin(pair);
    let preparedInit=false;
    try {
      replayStatus.textContent=trial.generic ? 'Checking compatibility and preparing the MODX source…' : 'Preparing the pinned MODX source and verified Forge conversion…';
      const original=await awaitStep(getBytes);
      if (!(original instanceof ArrayBuffer))throw Error('Invalid source data.');
      if(trial.generic){
        const parts=1+(original.byteLength-8682)/4791;
        if(!Number.isInteger(parts)||parts<1||parts>8)throw Error('General Sync currently supports recent MODX sounds with contiguous AWM2 Parts 1–8 only.');
        Object.assign(trial,{parts,sourceSize:original.byteLength,forgeSize:14969+8273*(parts-1),bytes:17418+9599*(parts-1),count:261+138*(parts-1)});
      }else if(original.byteLength!==trial.sourceSize)throw Error('Unexpected source size.');
      const forge=await awaitStep(()=>getForge(original.slice(0)));
      if (!(forge instanceof ArrayBuffer) || forge.byteLength!==trial.forgeSize) throw Error(trial.generic?'This source is not a compatible pure AWM2 record.':'Unexpected Forge record size.');
      checkPair();
      let expectedSha=trial.sha;
      if(trial.generic) {
        const lengths=new ArrayBuffer(12), header=new DataView(lengths);
        header.setUint32(0,original.byteLength);header.setUint32(4,forge.byteLength);
        const preflight=await awaitStep(()=>fetch('/api/experimental-awm2-check',{method:'POST',cache:'no-store',
          headers:{'Content-Type':'application/octet-stream'},body:new Blob([lengths,original,forge])}));
        const result=await awaitStep(()=>preflight.json().catch(()=>null));
        if(!preflight.ok)throw Error(result?.error||'Compatibility check rejected this sound.');
        if(result?.parts!==trial.parts||result?.bytes!==trial.bytes||result?.packets!==trial.count||!(/^[0-9a-f]{64}$/.test(result?.candidate_sha256||'')))
          throw Error('Unexpected compatibility response.');
        expectedSha=result.candidate_sha256;
        if(reviewedSha!==null && expectedSha!==reviewedSha)throw Error("The reviewed Sound Designer draft changed. Verify the mix again.");
        checkPair();
      }
      const autoBytes=cleanCapture?.slice(0), autoFrames=autoBytes && await awaitStep(()=>verifiedClean(autoBytes));
      const manual='Select factory Init Normal (AWM2), light PART VOLUME, set Super Knob to 512, and turn monitoring volume low.';
      const automatic='The Bridge will prepare the verified factory Init in the temporary edit buffer if necessary. Turn monitoring volume low.';
      checkPair();
      if (!await confirm('Experimental '+trial.title+' audition to '+destination(pair)+'.'+(trial.warning||'')+' Save any edits first. '+(autoFrames?automatic:manual)+
        ' This replaces the current temporary sound and discards unsaved edits, but never Stores or overwrites saved sounds. Keep the keyboard untouched until the test finishes. Continue?')) {
        replayStatus.textContent='Experimental audition cancelled. No sound sent.';
        return replayStatus.textContent;
      }
      checkPair();
      replayStatus.textContent='Reading the current M6 state (no write)…';
      const baseline=await readPerformance(pair);
      if (!baseline) throw Error('Could not read the M6 starting state.');
      checkPair();
      const baselineBytes=await awaitStep(()=>baseline.arrayBuffer());
      const currentClean=await awaitStep(()=>verifiedClean(baselineBytes));
      if(!currentClean && !autoFrames) throw Error('Select Init Normal (AWM2), light PART VOLUME, set Super Knob to 512, or remember a verified Init capture.');
      // Validate the source-derived candidate before making ANY temporary write.
      const validationBytes=currentClean ? baselineBytes : autoBytes;
      const lengths=new ArrayBuffer(12), header=new DataView(lengths);
      [original,forge,validationBytes].forEach((v,i)=>header.setUint32(i*4,v.byteLength));
      replayStatus.textContent='Checking the exact starting state and source-derived conversion…';
      const response=await awaitStep(()=>fetch(trial.endpoint,{
        method:'POST',cache:'no-store',headers:{'Content-Type':'application/octet-stream'},
        body:new Blob([lengths,original,forge,validationBytes])}));
      if(!response.ok) {
        const error=await awaitStep(()=>response.json().catch(()=>null));
        throw Error(error?.error || 'The experimental conversion was rejected.');
      }
      const data=new Uint8Array(await awaitStep(()=>response.arrayBuffer()));
      if (data.length!==trial.bytes || await awaitStep(()=>sha256Hex(data))!==expectedSha) throw Error('Unexpected candidate fingerprint.');
      const frames=splitFrames(data,trial.count);
      if(trial.generic)validateGenericFrames(frames,trial.parts);
      // Re-read the current sound before any write. Don't overwrite an edited or changed sound.
      checkPair();
      replayStatus.textContent='Rechecking the M6 state before the temporary write…';
      const finalBaseline=await readPerformance(pair);
      if (!finalBaseline) throw Error('Could not recheck the M6 starting state.');
      const finalBytes=new Uint8Array(await awaitStep(()=>finalBaseline.arrayBuffer())), firstBytes=new Uint8Array(baselineBytes);
      if (finalBytes.length!==firstBytes.length || finalBytes.some((v,i)=>v!==firstBytes[i]))
        throw Error('The M6 starting state changed.');
      checkPair();
      if(!currentClean) {
        replayStatus.textContent='Preparing verified Init in the temporary edit buffer…';
        preparedInit=true;
        if(!await sendVerifiedSound(pair,autoFrames,'verified Init',8)) return replayStatus.textContent;
        checkPair();
        const prepared=await readPerformance(pair);
        checkPair();
        if(!prepared || !await awaitStep(async()=>verifiedClean(await prepared.arrayBuffer())))
          throw Error('Automatic Init did not recall the independently verified clean state.');
        checkPair();
      }
      if (!await sendVerifiedSound(pair,frames,trial.title,8)) return replayStatus.textContent;
      // Readback is a diagnostic, not an assertion of audible equivalence.
      replayStatus.textContent='Temporary write finished. Reading back the Performance…';
      try {
        checkPair();
        const result=await readPerformance(pair);
        checkPair();
        if (!result) throw Error('No complete readback received.');
        const readback=new Uint8Array(await awaitStep(()=>result.arrayBuffer()));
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
      finish();
    }
    return replayStatus.textContent;
  };

  let lastBusy = false, captureOrigin = null;
  function discardReplacedCapture() {
    if (!captureOrigin) return;
    const {pair,port} = captureOrigin;
    if (pair ? samePair(pair) : access?.inputs.get(input.value) === port && port.state === 'connected') return;
    captureOrigin = null;
    messages = []; bytes = 0;
    captureStatus.textContent = 'MIDI ports changed. Previous capture discarded.';
    download.disabled = true;
  }
  function paintCapture(message) {
    paintReplay();
    readCurrent.disabled = midiBusy() || !uniquePair();
    capture.disabled = !!operation || (!active && !input.value);
    capture.textContent = active ? 'Stop capture' : 'Start capture';
    download.disabled = midiBusy() || needsRead || !messages.length;
    if (message || active || !captureStatus.textContent)
      captureStatus.textContent = message || (active ?
        'Listening for MONTAGE M bulk data… ' + messages.length + ' messages received.' :
        'Ready for local MIDI capture.');
    if (!active && needsRead && !captureStatus.textContent.includes(readHelp))
      captureStatus.textContent += ' ' + readHelp;
    if (lastBusy !== midiBusy()) {
      lastBusy = midiBusy();
      window.bridgeUpdateMidiActions?.();
    }
  }
  function stopCapture(reason, complete = false) {
    if (!active) return;
    const wasRead = active.read === true, settle = active.settle;
    active.port.removeEventListener('midimessage', receive);
    clearTimeout(active.timer);
    captureOrigin = messages.length && (!wasRead || complete)
      ? {pair:active.pair,port:active.port} : null;
    active = null;
    if (wasRead && complete) needsRead = false;
    if (wasRead && !complete) { messages = []; bytes = 0; }
    paintCapture(wasRead ?
      (complete ? 'Read complete: ' + messages.length + ' checked packets. This read did not write a sound.' : reason) :
      reason + ' ' + messages.length + ' bulk messages captured. Completeness not verified.');
    discardReplacedCapture();
    if (settle) settle(complete && captureOrigin ? new Blob(messages) : null);
  }
  function receive(e) {
    if (!active || e.currentTarget !== active.port) return;
    if (active.read) {
      // Drop early or already-queued events. A synchronous mock may respond
      // inside send(), but must not complete the read if send() then throws.
      if (!active.requested || e.timeStamp < active.requestedAt) return;
      if (active.pending) {
        active.pending.push({currentTarget:e.currentTarget,data:e.data,timeStamp:e.timeStamp});
        return;
      }
    }
    const d = e.data;
    // Native MONTAGE M bulk dump: F0 43 0n 7F 1C bh bl 0D ... F7.
    if (!d || d.length < 14 || d[0] !== 0xf0 || d[1] !== 0x43 || d[2] > 0x0f ||
        d[3] !== 0x7f || d[4] !== 0x1c || d[7] !== 0x0d || d[d.length-1] !== 0xf7 ||
        d.subarray(1,d.length-1).some(b=>b>0x7f)) return;
    if (active.read) {
      if (active.epoch !== replayEpoch || !samePair(active.pair)) return stopCapture('MIDI ports changed.');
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
    if (operation) return;
    if (active) { stopCapture('Capture stopped.'); return; }
    const port = access?.inputs.get(input.value);
    if (!port || port.state !== 'connected') return;
    captureOrigin = null; messages = []; bytes = 0;
    const attempt = active = {port,pair:uniquePair(),timer:setTimeout(()=>stopCapture('Capture timed out.'),60000)};
    port.addEventListener('midimessage', receive);
    paintCapture('Opening the selected input…');
    try {
      await port.open();
      if (active === attempt) paintCapture();
    } catch {
      if (active === attempt) stopCapture('Could not open the selected MIDI input.');
    }
  };
  function readPerformance(pair) {
    if (active || !pair) return Promise.resolve(null);
    return new Promise(resolve => {
      const attempt = {port:pair.source,pair,epoch:replayEpoch,read:true,framed:false,hasCommon:false,settle:resolve};
      captureOrigin = null; messages = []; bytes = 0;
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
          if (attempt.epoch !== replayEpoch || !samePair(pair)) {
            stopCapture('MIDI port changed. No request sent.'); return;
          }
          // Read-only current Performance request; never a Store or bulk write.
          attempt.pending = [];
          attempt.requestedAt = globalThis.performance?.now() ?? 0;
          attempt.requested = true;
          pair.target.send([0xf0,0x43,0x20,0x7f,0x1c,0x0d,0x04,0x04,0x00,0x00,0xf7]);
          const pending = attempt.pending;
          attempt.pending = null;
          for (const event of pending) {
            if (active !== attempt) break;
            receive(event);
          }
          if (active === attempt) paintCapture();
        } catch {
          if (active === attempt) stopCapture('Could not request the current sound from the selected ports.');
        }
      })();
    });
  }
  readCurrent.onclick = async () => {
    if (midiBusy()) return;
    await readPerformance(uniquePair());
  };
  download.onclick = () => {
    discardReplacedCapture();
    if (!midiBusy() && !needsRead && messages.length) exportFile(new Blob(messages), 'MONTAGE-M-capture', '.syx');
  };

  function renderPorts() {
    for (const [kind, select, ports] of [['input',input,access?.inputs],['output',output,access?.outputs]]) {
      const list = Array.from(ports?.values() || []).filter(port => port.state === 'connected');
      const options = list.map(port => new Option(port.name || 'Unnamed MIDI port',port.id));
      select.replaceChildren(new Option('Select a port',''),...options);
      const want = preferred[kind];
      const montagePorts = list.filter(montagePortOne);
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
    discardReplacedCapture();
    // A transient extra pair must invalidate pending work even if it disappears.
    // Opening a connected port can itself fire statechange without changing the pair.
    if (operation && !samePair(operation.pair)) ++replayEpoch;
    if (operation && operation.epoch !== replayEpoch) operation.cancelStage?.();
    if (active && (access?.inputs.get(input.value) !== active.port || active.port.state !== 'connected' ||
        (active.read && active.epoch !== replayEpoch) || (active.pair && !samePair(active.pair)))) {
      stopCapture('MIDI ports changed or disconnected.');
    } else {
      paintCapture();
    }
    if (access) remember();
    status.textContent = !access ? 'Not connected.' :
      uniquePair() ? 'MIDI connected: ' + preferred.input.name + ' → ' + preferred.output.name + '.' :
      ((preferred.input && !input.value) || (preferred.output && !output.value)) ?
        'Waiting for the last MIDI ports. ' + pairHelp :
        pairHelp;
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
