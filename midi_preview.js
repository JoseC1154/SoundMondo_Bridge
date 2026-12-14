// SoundMondo Bridge | MIDI port preview | source signature: smbridge-midi-preview-v1
(() => {
  if (!isLocal) return;
  const status = $('midi-status'), connect = $('midi-connect'), disconnect = $('midi-disconnect');
  const input = $('midi-in'), output = $('midi-out');
  let access, preferred = {};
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
    access?.removeEventListener('statechange',renderPorts);
    access=null;
    connect.disabled=false;
    disconnect.disabled=true;
    renderPorts();
  };
  $('midi-panel').hidden=false;
  renderPorts();
})();
