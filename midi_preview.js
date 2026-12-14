// SoundMondo Bridge | MIDI port preview | source signature: smbridge-midi-preview-v2
(() => {
  if (!isLocal) return;
  const status = $('midi-status'), connect = $('midi-connect'), disconnect = $('midi-disconnect');
  const input = $('midi-in'), output = $('midi-out');
  let access, preferred = {};

  const panel = $('midi-panel');
  const captureStatus = document.createElement('p');
  captureStatus.setAttribute('role', 'status');
  const capture = document.createElement('button'), download = document.createElement('button');
  capture.type = download.type = 'button';
  capture.textContent = 'Start capture';
  download.textContent = 'Download capture .syx';
  const captureHelp = document.createElement('small');
  captureHelp.textContent = 'Capture is local and receive-only. Use a factory Performance with no unsaved edits.';
  panel.append(captureHelp, captureStatus, capture, download);
  let active = null, messages = [], bytes = 0;
  function paintCapture(message) {
    capture.disabled = !active && !input.value;
    capture.textContent = active ? 'Stop capture' : 'Start capture';
    download.disabled = !!active || !messages.length;
    captureStatus.textContent = message || (active ?
      'Listening for MONTAGE M bulk data… ' + messages.length + ' messages received.' :
      'No data sent to the keyboard.');
  }
  function stopCapture(reason) {
    if (!active) return;
    active.port.removeEventListener('midimessage', receive);
    clearTimeout(active.timer);
    active = null;
    paintCapture(reason + ' ' + messages.length + ' bulk messages captured. Completeness not verified.');
  }
  function receive(e) {
    if (!active || e.currentTarget !== active.port) return;
    const d = e.data;
    // Native MONTAGE M bulk dump: F0 43 0n 7F 1C bh bl 0D ... F7.
    if (!d || d.length < 14 || d[0] !== 0xf0 || d[1] !== 0x43 || d[2] > 0x0f ||
        d[3] !== 0x7f || d[4] !== 0x1c || d[7] !== 0x0d || d[d.length-1] !== 0xf7 ||
        d.subarray(1,d.length-1).some(b=>b>0x7f)) return;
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
    if (active && (access?.inputs.get(input.value) !== active.port || active.port.state !== 'connected')) {
      stopCapture('MIDI input changed or disconnected.');
    } else if (!active && !messages.length) {
      paintCapture();
    } else {
      capture.disabled = !active && !input.value;
    }
    status.textContent = !access ? 'Not connected. No MIDI sent.' :
      input.value && output.value ? 'Input and output detected. No MIDI sent.' :
      'MIDI access granted. Connect your keyboard and select its ports. No MIDI sent.';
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
      status.textContent='MIDI or SysEx permission was not granted. No MIDI sent.';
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
