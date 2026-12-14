// SoundMondo Bridge | collection UI | source signature: smbridge-collection-v2
(() => {
  if (!isLocal) return;
  const entries = [], collection = $('collection'), notice = $('library-status');
  const mergeFrame = $('merge-frame'), limit = 32, maxBytes = 5_000_000;
  let busy = false, nextId = 0;
  function action(label, run) {
    const button = document.createElement('button');
    button.type = 'button';
    button.textContent = label;
    button.onclick = run;
    return button;
  }
  function render(message) {
    collection.replaceChildren();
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
  async function fetchSound(entry) {
    const query = new URLSearchParams({user:entry.uid,sound:entry.sid,page:entry.page});
    return (await request('/api/sysex?' + query)).arrayBuffer();
  }
  window.addBridgeActions = (row,sound,uid,page) => {
    const entry = {name:sound.name,uid,sid:sound.id,page,key:'sound:' + sound.id};
    const addButton = action('Add to Library', () => {
      if (busy) return;
      render(add(entry) ? undefined : entry.name + ' is already queued, or the ' + limit + '-item limit was reached.');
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
      const sync = action('Sync preview',async () => {
        sync.disabled = true;
        try { await window.bridgeStageM6(sound,uid,()=>fetchSound(entry)); }
        finally { sync.disabled = false; }
      });
      row.append(sync);
    }
  };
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
  $('export-library').onclick = async () => {
    if (busy || !entries.length) return;
    busy = true;
    const name = $('collection-name').value.trim().replace(/\.y2l$/i,'') || 'SoundMondo Collection';
    render('Preparing collection…');
    let current = '';
    try {
      const inputs = [], seen = new Set();
      for (const [index, entry] of entries.entries()) {
        current = entry.name;
        notice.textContent = 'Converting ' + (index+1) + ' / ' + entries.length + ': ' + current;
        const bytes = entry.bytes ? entry.bytes.slice(0) : await fetchSound(entry);
        const digest = await crypto.subtle.digest('SHA-256', bytes);
        const key = Array.from(new Uint8Array(digest)).join(',');
        if (seen.has(key)) continue;
        seen.add(key);
        const converted = await callFrame(frame,'convert','converted',{name:entry.name,bytes},[bytes]);
        inputs.push({bytes:converted.bytes});
      }
      current = '';
      notice.textContent = 'Building one library…';
      await loadMerger();
      const result = await callFrame(mergeFrame,'merge','merged',{inputs},inputs.map(x => x.bytes));
      exportFile(result.bytes,name);
      notice.textContent = 'Downloaded one .Y2L library with ' + result.names.length + ' performance(s)' +
        (result.names.length < entries.length ? ' (duplicate SysEx skipped).' : '.');
    } catch (err) { notice.textContent = (current ? current + ': ' : '') + err.message + ' No library was downloaded.'; }
    finally { busy = false; mergeFrame.src = 'about:blank'; render(notice.textContent); }
  };
  $('library-builder').hidden = false;
  render();
})();
