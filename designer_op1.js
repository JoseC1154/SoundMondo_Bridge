// FILE: designer_op1.js
// Only the AX baseline and three pinned revisions.
// Shared wording only. Callers independently establish their own context.
function epToneIntent(value,follow) {
  if (value.length > 96) return null;
  const raw = value.replaceAll('’',"'");
  if (!/^[ -~]+$/.test(raw)) return null;
  const text = raw.trim().toLowerCase().replace(/ +/g,' ').replace(/[.?]$/,'')
    .replace(/^(?:please |can you |could you )/,'').replace(/,? please$/,'');
  if (follow) {
    if (/^(?:make it )?(?:warmer|rounder|less bright)$/.test(text)) return 'W';
    if (/^(?:make it )?brighter$|^(?:give it )?more bite$/.test(text)) return 'B';
  }
  const starter = /^(?:(?:i'd like|i want|give me) )?(?:a )?(warm|warmer|rounder|less bright|bright|brighter) (?:ep|electric piano)$/.exec(text);
  if (starter) return ['bright','brighter'].includes(starter[1]) ? 'B' : 'W';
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
  const history = ui('history'), sketch = ui('sketch'), goals = ui('goals');
  let context = null, selected;
  function recipe() {
    if (mode.value === 'trial') return 'R';
    if (mode.value !== 'tone' || brief.value.length > 96) return null;
    return epToneIntent(brief.value,context && context.file === source.files[0]);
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
    ui('refine').hidden = !context;
    sketch.disabled = !!pending || !brief.value.trim();
    review.disabled = !!pending || !source.files.length;
    download.disabled = !!pending || !current || !ack.checked;
  }
  function clear(message='') {
    pending?.abort();
    pending = null;
    clearTimeout(timer);
    if (current) request('X', current.ticket, '').catch(()=>{});
    current = null;
    goals.replaceChildren();
    ready.hidden = true;
    result.textContent = evidence.textContent = '';
    ack.checked = false;
    status.textContent = message;
    update();
  }
  function forget() {
    context = null;
    selected = source.files[0];
    history.textContent = '';
    brief.value = '';
    clear();
  }
  function showHistory() {
    history.textContent = 'Original: ' + context.file.name + ' · ' + context.hash.slice(0,12) +
      '… · Last reviewed: “' + context.wording + '” → ' + choices[context.choice][2] +
      ' · ' + (context.last ? 'Last download requested: ' + context.last : 'No download requested') +
      ' · Audition unconfirmed.';
  }
  ui('refine').onclick = () => {
    brief.value = '';
    clear('Try “Make it warmer” or “More bite”. Review again before downloading.');
    brief.focus();
  };
  ui('reset').onclick = () => {
    source.value = '';
    forget();
    (mode.value === 'tone' ? brief : source).focus();
  };
  function configure() {
    panel.hidden = !applicable();
    source.value = '';
    forget();
  }
  for (const event of ['input','change']) {
    for (const control of [scope, model]) control.addEventListener(event, configure);
    source.addEventListener(event, () => {
      // Allow a starter before selecting the first file, never carry a turn across files.
      if (selected && selected !== source.files[0]) forget();
      else clear();
      selected = source.files[0];
    });
    brief.addEventListener(event, () => clear());
    mode.addEventListener(event, () => {
      forget();
      ui('language').hidden = mode.value === 'trial';
      review.textContent = mode.value === 'trial' ? 'Review OP1 change' : 'Review tone';
    });
  }
  new MutationObserver(configure).observe(view, {attributes:true, attributeFilter:['hidden']});
  window.addEventListener('pagehide', () => { source.value=''; forget(); });
  ack.onchange = () => pending ? clear() : update();
  configure();

  sketch.onclick = async event => {
    if (!event.isTrusted || pending || mode.value !== 'tone' || !applicable() || panel.hidden || view.hidden) return;
    clear('Preparing listening goals…');
    const wording = brief.value;
    const help = 'Try “A warm EP with soft attack”. Use one choice per quality. No preset changes.';
    if (!/^[a-zA-Z ,.-]{1,160}$/.test(wording)) return clear(help);
    const job = pending = new AbortController();
    const timeout = setTimeout(() => job.abort(), 10000);
    update();
    try {
      const reply = await fetch('/api/ep-plan', {
        method:'POST', mode:'same-origin', redirect:'error', cache:'no-store', credentials:'omit',
        headers:{'Content-Type':'application/json'}, signal:job.signal, body:JSON.stringify({brief:wording})
      });
      check(reply.ok && reply.headers.get('Content-Type') === 'application/json');
      const r = await reply.json();
      if (pending !== job || wording !== brief.value || mode.value !== 'tone' || !applicable() || panel.hidden || view.hidden) return;
      check(!job.signal.aborted && r.schema === 'ep-listening/1' && Array.isArray(r.goals));
      if (r.status === 'clarify') return clear(help);
      check(r.status === 'listening-plan' && r.goals.length <= 9 && r.goals.every(g =>
        typeof g.choice === 'string' && typeof g.listen_for === 'string'));
      if (!r.goals.length) return clear(help);
      for (const g of r.goals) {
        const li = document.createElement('li');
        li.textContent = g.choice + ' — ' + g.listen_for;
        goals.append(li);
      }
      status.textContent = 'Listening plan only. No preset changes or match verified.';
    } catch {
      if (pending === job) clear('Local listening plan unavailable. Try again.');
    } finally {
      clearTimeout(timeout);
      if (pending === job) { pending = null; update(); }
    }
  };

  async function run(save) {
    if (pending || (save && download.disabled)) return;
    const file = source.files[0], prior = current;
    if (!save) clear();
    const choice = recipe(), wording = brief.value;
    if (!choice) return clear('Start with “Warmer EP” or “Brighter EP”. Short follow-ups need a reviewed original. Mixed requests, effects and other sounds are unsupported.');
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
        if (choice !== 'R') {
          context.last = label;
          showHistory();
        }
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
      const repeated = context?.choice === choice;
      if (choice !== 'R') {
        context = {file, hash, wording:wording.trim(), choice, last:context?.last};
        showHistory();
      }
      ready.hidden = false;
      status.textContent = (repeated ? 'Same variant as last review. Changes never stack. ' : '') + 'Exact match. One download within five minutes.';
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
