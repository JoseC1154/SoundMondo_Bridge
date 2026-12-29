// FILE: attack_export.js
// Local single-Part export only. Never adds a Library entry or starts Sync.
(() => {
  if (!isLocal) return;
  const panel = $('attack-panel'), file = $('attack-source'), create = $('attack-create');
  const note = $('attack-status'), files = $('attack-files'), brief = $('plan-brief');
  const phrase = 'soften the keyboard attack';
  const eligible = () => $('plan-scope').value === 'part' && $('plan-model').value === 'MONTAGE M' &&
    brief.value.trim().toLowerCase() === phrase;
  const selected = () => file.files[0];
  let pending, ready;
  function reset() {
    pending?.abort();
    pending = ready = null;
    files.hidden = true;
    panel.hidden = $('plan-scope').value !== 'part';
    if (panel.hidden) file.value = '';
    const valid = selected()?.size === 8682 && /\.syx$/i.test(selected().name);
    create.disabled = !eligible() || !valid;
    note.textContent = !eligible() ? 'Select MONTAGE M and enter the exact description to create a draft.' :
      !valid ? 'Select one 8,682-byte MODX .syx file.' : 'Ready to check locally.';
  }
  for (const el of [$('plan-form'), file]) {
    el.addEventListener('input',reset);
    el.addEventListener('change',reset);
  }
  window.addEventListener('pagehide',reset);
  reset();

  async function hash(data) {
    const bytes = new Uint8Array(await crypto.subtle.digest('SHA-256',data));
    return Array.from(bytes,x=>x.toString(16).padStart(2,'0')).join('');
  }
  async function request(signal,parts,binary=false) {
    const response = await fetch('/api/attack-export',{
      method:'POST',mode:'same-origin',redirect:'error',cache:'no-store',signal,
      headers:{'Content-Type':'application/octet-stream'},body:new Blob(parts)
    });
    const size = Number(response.headers.get('Content-Length'));
    if (!response.ok || !Number.isInteger(size) || size <= 0 ||
        (binary ? size !== 8682 : size > 1024) ||
        response.headers.get('Content-Type') !== (binary?'application/octet-stream':'application/json')) throw Error();
    return binary ? response.arrayBuffer() : response.json();
  }
  function forge(signal,bytes,name,library) {
    signal.throwIfAborted();
    const id = crypto.randomUUID(), type = library ? 'attack-library' : 'legacy-dpfm';
    const copy = bytes.slice(0);
    return new Promise((resolve,reject)=>{
      const timer = setTimeout(fail,20000);
      function clear() {
        clearTimeout(timer);
        window.removeEventListener('message',receive);
        signal.removeEventListener('abort',fail);
      }
      function fail() { clear(); reject(Error()); }
      function receive(e) {
        if (e.source !== frame.contentWindow || e.data?.id !== id || e.data.type !== type+'-result') return;
        clear();
        if (!(e.data.bytes instanceof ArrayBuffer) || e.data.bytes.byteLength !== 14969) return fail();
        if (library) {
          const lib = e.data.library;
          if (!(lib instanceof ArrayBuffer) || lib.byteLength < 38951 || lib.byteLength > 38989) return fail();
        }
        // Keep private copies. Other window message listeners can retain the event.
        resolve({bytes:e.data.bytes.slice(0),library:library ? e.data.library.slice(0) : null});
      }
      signal.addEventListener('abort',fail);
      window.addEventListener('message',receive);
      try { frame.contentWindow.postMessage({type,id,name,bytes:copy},'*',[copy]); }
      catch { fail(); }
    });
  }

  create.onclick = async () => {
    if (create.disabled || pending || !eligible()) return;
    reset();
    if (create.disabled) return;
    const source = selected(), controller = pending = new AbortController(), signal = controller.signal;
    const timer = setTimeout(()=>controller.abort(),60000);
    function current() {
      signal.throwIfAborted();
      if (pending !== controller || source !== selected() || !eligible()) throw Error();
    }
    create.disabled = true;
    note.textContent = 'Checking source layout…';
    try {
      const raw = await source.arrayBuffer(), sha = await hash(raw);
      const parts = ['part/MONTAGE M/'+phrase+'/',sha,raw];
      const meta = await request(signal,parts);
      current();
      if (meta?.source !== sha || typeof meta.name !== 'string' || !/^[ -~]{1,20}$/.test(meta.name) ||
          typeof meta.glide !== 'boolean' || !Number.isInteger(meta.assignments) ||
          meta.assignments < 0 || meta.assignments > 32) throw Error();
      if (!confirm('Create a separate draft of '+meta.name+'?\nSHA-256 '+sha+
          '\nI am authorized to use this source. Add 4 attack steps to each enabled Element.'+
          (meta.glide ? '\nTurn Common Portamento OFF for normal keyboard playing.' : '')+
          (meta.assignments ? '\nI reviewed all '+meta.assignments+' inherited assignments, including quiet layers, and intend to keep them.' : '')+
          '\nCancel if unsure. No MIDI.')) {
        note.textContent = 'Cancelled. No draft created.';
        return;
      }
      current();
      note.textContent = 'Checking the source conversion and building a separate draft…';
      const original = await forge(signal,raw,meta.name,false);
      parts.push(new Uint8Array([+meta.glide,+!!meta.assignments]),original.bytes);
      const draft = await request(signal,parts,true);
      current();
      if (draft.byteLength !== 8682) throw Error();
      note.textContent = 'Checking the fresh library record and every converted payload…';
      const result = await forge(signal,draft,meta.name,true);
      const receipt = await request(signal,[...parts,draft,result.bytes,result.library]);
      if (receipt?.schema !== 'attack-export/2' || receipt.library !== await hash(result.library) || receipt.source !== sha ||
          receipt.draft !== await hash(draft) || receipt.draft === sha ||
          receipt.original_record !== await hash(original.bytes) || receipt.record !== await hash(result.bytes) ||
          receipt.record === receipt.original_record || receipt.glide_off !== meta.glide ||
          !Number.isInteger(receipt.elements) || receipt.elements < 1 || receipt.elements > 8 ||
          !Array.isArray(receipt.quiet) || receipt.quiet.length >= receipt.elements ||
          !receipt.quiet.every(i=>Number.isInteger(i) && i>=1 && i<=8)) throw Error();
      current();
      ready = {source,draft,library:result.library};
      files.hidden = false;
      note.textContent = 'Conversion diff checked for '+meta.name+' · '+receipt.elements+' attack changes (+4)'+
        (meta.glide ? ' · Common Portamento off' : '')+
        (receipt.quiet.length ? ' · Check zero-level Elements '+receipt.quiet.join(', ')+' with their controls.' : '')+
        ' · Draft SHA-256 '+receipt.draft;
    } catch {
      if (pending === controller) note.textContent = 'Draft unavailable. Check the source, recipe compatibility and local Forge converter. No downloads enabled.';
    } finally {
      clearTimeout(timer);
      if (pending === controller) { pending = null; create.disabled = !eligible(); }
    }
  };
  for (const [id,key,extension] of [['attack-syx','draft','.syx'],['attack-y2l','library','.Y2L']]) {
    $(id).onclick = () => {
      if (!ready || pending || !eligible() || ready.source !== selected()) return reset();
      exportFile(ready[key],'Soft attack draft',extension);
    };
  }
})();
