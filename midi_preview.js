// SoundMondo Bridge | MIDI port preview | source signature: smbridge-midi-preview-v3
(() => {
  if (!isLocal) return;
  const status = $('midi-status'), connect = $('midi-connect'), disconnect = $('midi-disconnect');
  const input = $('midi-in'), output = $('midi-out');
  let access, preferred = {};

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
  function paintCapture(message) {
    readCurrent.disabled = !!active || !selectedPair();
    capture.disabled = !active && !input.value;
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
    if (active) return;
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
      const montagePorts = list.filter(port => /montage[ -]?m(?:6|7|8x)?\b/i.test(port.name || ''));
      if (list.some(port=>port.id===preferred[kind])) select.value=preferred[kind];
      else if (!preferred[kind] && montagePorts.length===1) select.value=preferred[kind]=montagePorts[0].id;
      select.disabled=!list.length;
      select.onchange=()=>{ preferred[kind]=select.value; renderPorts(); };
    }
    if (active && (access?.inputs.get(input.value) !== active.port || active.port.state !== 'connected' || (active.read && selectedPair()?.target !== active.target))) {
      stopCapture('MIDI input changed or disconnected.');
    } else if (!active && !messages.length) {
      paintCapture();
    } else {
      capture.disabled = !active && !input.value;
      readCurrent.disabled = !!active || !selectedPair();
    }
    status.textContent = !access ? 'Not connected. No sound data written.' :
      input.value && output.value ? 'Input and output detected. No sound data written.' :
      'MIDI access granted. Connect your keyboard and select its ports. No sound data written.';
  }
  connect.onclick=async()=>{
    if (typeof navigator.requestMIDIAccess !== 'function') {
      status.textContent='Web MIDI is unavailable. Try Chrome or Edge on your Mac or PC.'; return;
    }
    connect.disabled=true;
    try {
      access=await navigator.requestMIDIAccess({sysex:true});
      access.addEventListener('statechange',renderPorts);
      disconnect.disabled=false;
      renderPorts();
    } catch (err) {
      status.textContent='MIDI or SysEx permission was not granted. No sound data written.';
      connect.disabled=false;
    }
  };
  disconnect.onclick=()=>{
    stopCapture('MIDI disconnected.');
    access?.removeEventListener('statechange',renderPorts);
    access=null;
    connect.disabled=false;
    disconnect.disabled=true;
    renderPorts();
  };
  $('midi-panel').hidden=false;
  renderPorts();
})();
