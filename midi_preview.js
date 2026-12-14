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
  captureHelp.textContent = 'Capture is local and receive-only. Use a factory Performance with no unsaved edits.';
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
  let replayFrames = null, replaying = false, replayEpoch = 0;
  function paintReplay() {
    replayFile.disabled = replaying || !!active;
    replayButton.disabled = replaying || !!active || !replayFrames || !selectedPair();
    replayButton.textContent = replayTitle ? 'Audition ' + replayTitle : 'Audition captured sound';
  }
  const localExample = {bytes:29171,count:429,sha:verifiedFactoryHash,title:'CFX + FM EP'};
  const publicExample = {id:'150280',owner:'44854',bytes:15419,count:235,
    sha:'8a0d3a7cfaf5dc92d4f964ab887ad85d9415d8dfefe67489b4f5dac12d20adf7',title:'NL2 Voice'};
  let replayTitle = '';
  async function stageExample(meta, getBytes) {
    if (replaying || active) return false;
    const seq = ++replayEpoch;
    replayFrames = null;
    replayTitle = '';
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
      replayFrames = frames;
      replayTitle = meta.title;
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
    await stageExample(localExample,()=>file.arrayBuffer());
  };
  window.bridgeCanStageM6 = (sound,owner)=>sound?.model==='MMONTAGEM' &&
    String(sound.id)===publicExample.id && String(owner)===publicExample.owner;
  window.bridgeStageM6 = async (sound,owner,getBytes) => {
    if (!window.bridgeCanStageM6(sound,owner) || replaying || active) return;
    panel.open = true;
    replayFile.value = '';
    await stageExample(publicExample,getBytes);
    replayButton.scrollIntoView({block:'nearest'});
  };
  function confirmTemporarySound(title) {
    return confirm('Send ' + title + ' to MONTAGE M Port 1? This replaces the current temporary sound and discards any unsaved edits. It will not Store or overwrite a saved sound.');
  }
  window.bridgeSyncM6 = async (sound,owner,getBytes) => {
    if (!window.bridgeCanStageM6(sound,owner)) return;
    panel.open=true;
    const pair=selectedPair();
    if (!pair || active || replaying) {
      replayStatus.textContent=pair ? 'Finish or stop the current MIDI operation before syncing.' :
        'Connect MIDI and select MONTAGE M Port 1 for both input and output before syncing.';
      return;
    }
    if (!confirmTemporarySound(publicExample.title)) return;
    replayFile.value='';
    if (!await stageExample(publicExample,getBytes)) return;
    const current=selectedPair();
    if (current?.source !== pair.source || current?.target !== pair.target || active || replaying) {
      replayStatus.textContent='The MIDI connection or activity changed. No sound sent.';
      return;
    }
    await sendVerifiedSound(pair,replayFrames,replayTitle);
  };
  replayButton.onclick = async () => {
    const pair = selectedPair(), frames = replayFrames, title = replayTitle;
    if (!pair || !frames || active || replaying || !confirmTemporarySound(title)) return;
    await sendVerifiedSound(pair,frames,title);
  };
  async function sendVerifiedSound(pair,frames,title) {
    replaying = true;
    paintCapture();
    let sent = 0;
    const epoch = replayEpoch;
    const samePair = () => {
      const current=selectedPair();
      return epoch===replayEpoch && current?.source===pair.source && current?.target===pair.target;
    };
    try {
      await pair.target.open();
      for (const frame of frames) {
        if (!samePair()) throw Error('The MIDI connection changed.');
        pair.target.send(frame);
        sent++;
        if (sent % 24 === 1) replayStatus.textContent = 'Sending ' + sent + ' / ' + frames.length + ' packets…';
        await new Promise(done=>setTimeout(done,3));
      }
      replayStatus.textContent = 'Sent ' + sent + ' packets. Check the M6 for ' + title + ' and play a few keys. No Store command sent.';
    } catch (error) {
      replayStatus.textContent = error.message + ' Stopped after ' + sent + ' packets. Select a preset on the keyboard to clear the temporary edit buffer.';
    } finally {
      replaying = false;
      paintCapture();
    }
  }

  function paintCapture(message) {
    paintReplay();
    readCurrent.disabled = replaying || !!active || !selectedPair();
    capture.disabled = replaying || (!active && !input.value);
    capture.textContent = active ? 'Stop capture' : 'Start capture';
    download.disabled = !!active || !messages.length;
    captureStatus.textContent = message || (active ?
      'Listening for MONTAGE M bulk data… ' + messages.length + ' messages received.' :
      'Ready for local MIDI capture.');
  }
  function stopCapture(reason, complete = false) {
    if (!active) return;
    const wasRead = active.read === true;
    active.port.removeEventListener('midimessage', receive);
    clearTimeout(active.timer);
    active = null;
    if (wasRead && !complete) { messages = []; bytes = 0; }
    paintCapture(wasRead ?
      (complete ? 'Read complete: ' + messages.length + ' checked packets. Nothing written to the keyboard.' : reason) :
      reason + ' ' + messages.length + ' bulk messages captured. Completeness not verified.');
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
    if (replaying) return;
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
  readCurrent.onclick = async () => {
    if (active || replaying) return;
    const pair = selectedPair();
    if (!pair) return;
    const attempt = {port:pair.source,target:pair.target,read:true,framed:false,hasCommon:false};
    messages = []; bytes = 0;
    active = attempt;
    attempt.timer = setTimeout(()=>stopCapture('No complete reply on Port 1. Check MIDI Device Number 1; do not change Receive Bulk.'),10000);
    pair.source.addEventListener('midimessage',receive);
    paintCapture('Opening the selected Port 1 pair…');
    try {
      await pair.source.open();
      if (active !== attempt) return;
      await pair.target.open();
      if (active !== attempt) return;
      const now = selectedPair();
      if (now?.source !== pair.source || now?.target !== pair.target) {
        stopCapture('MIDI port changed. No request sent.'); return;
      }
      // One MONTAGE M bulk request for the current Performance edit buffer.
      // No parameter change, bulk write, program change, or Store message.
      pair.target.send([0xf0,0x43,0x20,0x7f,0x1c,0x0d,0x04,0x04,0x00,0x00,0xf7]);
      if (active === attempt) paintCapture();
    } catch {
      if (active === attempt) stopCapture('Could not request the current sound from the selected ports.');
    }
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
      capture.disabled = replaying || (!active && !input.value);
      readCurrent.disabled = replaying || !!active || !selectedPair();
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
