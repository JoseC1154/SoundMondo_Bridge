// FILE: designer_op1.js
// Only the AX baseline and independently recalled OP1 revision.
(() => {
  if (!isLocal) return;
  const baseline = 'c634f4aff43915ca71df817a43c9b732fe47333d1537af0c3292f3bee5c04cf2';
  const song = 'b41dbf386dd5249ec4cfb7e299107c8341599e0b5ef54cd8e336dc86233f5e0b';
  const expected = '2b4a727b94f783319088e5761cdc62cf78b37b5fca57cf062cfad3a300ed25f9';
  const ui = id => $('op1-' + id);
  const panel = ui('panel'), scope = $('plan-scope'), model = $('plan-model');
  const source = ui('source'), status = ui('status'), review = ui('review');
  const ready = ui('ready'), ack = ui('ack'), download = ui('download');
  const result = ui('result'), evidence = ui('evidence'), view = $('view-designer');
  const page = crypto.getRandomValues(new Uint8Array(32));
  const digest = async data => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', data)),
    x => x.toString(16).padStart(2, '0')).join('');
  const applicable = () => scope.value === 'modify' && model.value === 'MONTAGE M';
  const check = (ok, msg='Verification failed. Review the original again.') => {
    if (!ok) throw Error(msg);
  };
  function request(action, ticket, bytes, signal) {
    const token = ticket ? Uint8Array.from(ticket.match(/../g), s => parseInt(s,16)) : new Uint8Array(32);
    return fetch('/api/designer-op1', {
      method:'POST', mode:'same-origin', redirect:'error', cache:'no-store', credentials:'omit',
      headers:{'Content-Type':'application/octet-stream'}, signal,
      body:new Blob([action, page, token, bytes])
    });
  }
  let current, pending, timer;
  function update() {
    review.disabled = !!pending || !source.files.length;
    download.disabled = !!pending || !current || !ack.checked;
  }
  function clear(message='') {
    pending?.abort();
    pending = null;
    clearTimeout(timer);
    if (current) request('X', current.ticket, '').catch(()=>{});
    current = null;
    ready.hidden = true;
    result.textContent = evidence.textContent = '';
    ack.checked = false;
    status.textContent = message;
    update();
  }
  function configure() {
    panel.hidden = !applicable();
    if (panel.hidden || view.hidden) source.value = '';
    clear();
  }
  for (const event of ['input','change']) {
    for (const control of [scope, model]) control.addEventListener(event, configure);
    source.addEventListener(event, () => clear());
  }
  new MutationObserver(configure).observe(view, {attributes:true, attributeFilter:['hidden']});
  window.addEventListener('pagehide', () => { source.value=''; clear(); });
  ack.onchange = () => pending ? clear() : update();
  configure();

  async function run(save) {
    if (pending || (save && download.disabled)) return;
    const file = source.files[0], prior = current;
    if (!save) clear();
    const job = pending = new AbortController();
    const timeout = setTimeout(() => job.abort(), 10000);
    const guard = () => check(pending === job && !job.signal.aborted && applicable() &&
      !panel.hidden && !view.hidden && file && source.files[0] === file &&
      (!save || (prior && prior === current && prior.file === file && ack.checked &&
        !ready.hidden && prior.visible === result.textContent + evidence.textContent)));
    update();
    status.textContent = save ? 'Rechecking the file…' : 'Checking the exact revision…';
    try {
      guard();
      const archive = /\.song$/i.test(file.name);
      const wrong = 'Use the exact AX A Baseline .song or its original 25,448-byte .vstpreset.';
      check(archive ? file.size === 48663 : /\.vstpreset$/i.test(file.name) && file.size === 25448, wrong);
      const bytes = await file.arrayBuffer();
      const hash = await digest(bytes);
      guard();
      check(hash === (archive ? song : baseline), wrong);
      const reply = await request(save ? 'D' : 'R', save ? prior.ticket : null, bytes, job.signal);
      guard();
      check(reply.ok, 'Local review unavailable or expired. Review the original again.');
      if (save) {
        check(reply.headers.get('Content-Type') === 'application/octet-stream');
        const preset = await reply.arrayBuffer();
        check(preset.byteLength === 25448 && await digest(preset) === expected);
        guard();
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([preset], {type:'application/octet-stream'}));
        a.download = 'CFX FM EP - OP1 71.vstpreset';
        current = null;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 30000);
        clear('Download requested. Review again for another copy.');
        return;
      }
      check(reply.headers.get('Content-Type') === 'application/json');
      const r = await reply.json();
      guard();
      check(r && typeof r.ticket === 'string' && /^[a-f0-9]{64}$/.test(r.ticket) &&
        r.source === hash && r.baseline === baseline && r.output === expected &&
        r.offset === 24251 && r.before === 70 && r.after === 71);
      result.textContent = file.name + ' · CFX + FM EP · Part 2 OP1 Level 70 → 71. ' +
        'All other preset bytes unchanged. This revision recalled exactly in Studio One.';
      evidence.textContent = 'Input ' + hash + ' · Baseline preset ' + baseline +
        ' · Output ' + expected + ' · 25,448 bytes · Only byte 24,251 changes (zero-based).';
      current = {file, ticket:r.ticket, visible:result.textContent + evidence.textContent};
      ready.hidden = false;
      status.textContent = 'Exact match. One download within five minutes.';
      timer = setTimeout(() => clear('Review expired. Review again.'), 300000);
    } catch (error) {
      if (pending === job) clear(job.signal.aborted ? 'Timed out. Review again.' : error.message);
    } finally {
      clearTimeout(timeout);
      if (pending === job) { pending = null; update(); }
    }
  }
  review.onclick = e => { if (e.isTrusted) run(false); };
  download.onclick = e => { if (e.isTrusted) run(true); };
})();
