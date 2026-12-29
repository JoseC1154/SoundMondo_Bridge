// FILE: designer_op1.js
// Only the AX baseline and three pinned revisions.
(() => {
  if (!isLocal) return;
  const baseline = 'c634f4aff43915ca71df817a43c9b732fe47333d1537af0c3292f3bee5c04cf2';
  const song = 'b41dbf386dd5249ec4cfb7e299107c8341599e0b5ef54cd8e336dc86233f5e0b';
  const trial = '2b4a727b94f783319088e5761cdc62cf78b37b5fca57cf062cfad3a300ed25f9';
  const ui = id => $('op1-' + id);
  const panel = ui('panel'), scope = $('plan-scope'), model = $('plan-model');
  const source = ui('source'), status = ui('status'), review = ui('review');
  const ready = ui('ready'), ack = ui('ack'), download = ui('download');
  const result = ui('result'), evidence = ui('evidence'), view = $('view-designer');
  const mode = ui('mode'), brief = ui('brief');
  const choices = {
    W: [64, '53153a4e7f3364ca8e37e2fa9892bd51e00defc95260c1388158b5d65d30ef05', 'Warmer',
        'A rounder electric piano attack with less high-frequency energy on firm notes. It may sound slightly louder.'],
    B: [76, 'e73f17b3be1491c2320af6e0197f431f46ac27e445360b0fb3829d1ad791fe8b', 'Brighter',
        'More bite and high-frequency energy on firm notes. The measured level was slightly lower.'],
    R: [71, trial, 'OP1 71', 'Original one-step trial. Exact Studio One recall verified. Tone change unmeasured.']
  };
  function recipe() {
    if (mode.value === 'trial') return 'R';
    if (mode.value !== 'tone' || brief.value.length > 96 || !/^[ -~]+$/.test(brief.value)) return null;
    const text = brief.value.trim().toLowerCase().replace(/ +/g,' ').replace(/\.$/,'');
    for (const instrument of ['ep','electric piano']) {
      for (const word of ['warmer','rounder','less bright','brighter','more bite']) {
        const phrases = [word+' '+instrument, instrument+' '+word];
        if (word === 'more bite') phrases.push('give the '+instrument+' more bite', instrument+' with more bite');
        else phrases.push('make the '+instrument+' '+word);
        if (phrases.includes(text)) return word === 'brighter' || word === 'more bite' ? 'B' : 'W';
      }
    }
    return null;
  }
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
    brief.addEventListener(event, () => clear());
    mode.addEventListener(event, () => {
      clear();
      ui('language').hidden = mode.value === 'trial';
      review.textContent = mode.value === 'trial' ? 'Review OP1 change' : 'Review tone';
    });
  }
  new MutationObserver(configure).observe(view, {attributes:true, attributeFilter:['hidden']});
  window.addEventListener('pagehide', () => { source.value=''; clear(); });
  ack.onchange = () => pending ? clear() : update();
  configure();

  async function run(save) {
    if (pending || (save && download.disabled)) return;
    const file = source.files[0], prior = current;
    if (!save) clear();
    const choice = recipe(), wording = brief.value;
    if (!choice) return clear('Choose one EP tone, for example “Warmer EP” or “Brighter EP”. Other instruments, effects and combined requests are unsupported.');
    const [level, expected, label, description] = choices[choice];
    const job = pending = new AbortController();
    const timeout = setTimeout(() => job.abort(), 10000);
    const guard = () => check(choice === recipe() && wording === brief.value && pending === job && !job.signal.aborted && applicable() &&
      !panel.hidden && !view.hidden && file && source.files[0] === file &&
      (!save || (prior && prior === current && prior.choice === choice && prior.wording === wording && prior.file === file && ack.checked &&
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
      const reply = await request(save ? 'D' : choice, save ? prior.ticket : null, bytes, job.signal);
      guard();
      check(reply.ok, 'Local review unavailable or expired. Review the original again.');
      if (save) {
        check(reply.headers.get('Content-Type') === 'application/octet-stream');
        const preset = await reply.arrayBuffer();
        check(preset.byteLength === 25448 && await digest(preset) === expected);
        guard();
        const a = document.createElement('a');
        a.href = URL.createObjectURL(new Blob([preset], {type:'application/octet-stream'}));
        a.download = 'CFX FM EP - ' + label + '.vstpreset';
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
        r.offset === 24251 && r.before === 70 && r.after === level);
      result.textContent = file.name + ' · CFX + FM EP · ' + label + ' · ' + description +
        (choice === 'R' ? '' : ' Based on prior ESP tests of this preset. No automatic gain adjustment.');
      evidence.textContent = 'Part 2 OP1 Level 70 → ' + level + '. All other preset bytes unchanged. Input '  + hash + ' · Baseline preset ' + baseline +
        ' · Output ' + expected + ' · 25,448 bytes · Only byte 24,251 changes (zero-based).';
      current = {file, choice, wording, ticket:r.ticket, visible:result.textContent + evidence.textContent};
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
