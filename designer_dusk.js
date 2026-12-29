// FILE: designer_dusk.js
// One local two-source preset. Independent of plans, OP1 trials and MIDI.
(() => {
  if (!isLocal) return;
  const base = 'c634f4aff43915ca71df817a43c9b732fe47333d1537af0c3292f3bee5c04cf2';
  const warm = '53153a4e7f3364ca8e37e2fa9892bd51e00defc95260c1388158b5d65d30ef05';
  const donor = 'f31fe7f75bfe57de1c0362a160c4eb07a128125314039feb243d3bd35da65249';
  const output = '1ffe8dffdf4303053e3efe835299597b76a9764e035d181d4a64f2d339a1552c';
  const ui = id => $('dusk-' + id);
  const panel = ui('panel'), view = $('view-designer'), scope = $('plan-scope'), model = $('plan-model');
  const host = ui('host'), pad = ui('pad'), brief = ui('brief'), auth = ui('auth');
  const status = ui('status'), result = ui('result'), evidence = ui('evidence'), ready = ui('ready');
  const review = ui('review'), ack = ui('ack'), download = ui('download');
  const page = crypto.getRandomValues(new Uint8Array(32));
  const digest = async bytes => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)),
    n => n.toString(16).padStart(2,'0')).join('');
  const validTicket = t => typeof t === 'string' && /^[0-9a-f]{64}$/.test(t);
  const visible = () => !view.hidden && scope.value === 'performance' && model.value === 'MONTAGE M';
  const assert = (ok, msg='Review unavailable or changed. Check both originals and review again.') => {
    if (!ok) throw Error(msg);
  };
  let current, pending, expiry;
  function request(action, ticket, parts, signal) {
    const token = ticket ? Uint8Array.from(ticket.match(/../g), x => parseInt(x,16)) : new Uint8Array(32);
    return fetch('/api/designer-dusk', {
      method:'POST', mode:'same-origin', credentials:'omit', cache:'no-store', redirect:'error',
      headers:{'Content-Type':'application/octet-stream'}, signal, keepalive:action === 'X',
      body:new Blob([action,page,token,...parts])
    });
  }
  const revoke = ticket => request('X',ticket,[]).catch(()=>{});
  function update() {
    review.disabled = !!pending || !brief.value.trim() || !host.files.length || !pad.files.length || !auth.checked;
    download.disabled = !!pending || !current || !ack.checked || !auth.checked;
  }
  function clear(message='') {
    pending?.abort();
    pending = null;
    clearTimeout(expiry);
    if (current) revoke(current.ticket);
    current = null;
    ready.hidden = true;
    ack.checked = false;
    result.textContent = evidence.textContent = '';
    status.textContent = message;
    update();
  }
  function reset() {
    host.value = pad.value = brief.value = '';
    auth.checked = false;
    panel.hidden = !visible();
    clear();
  }
  for (const event of ['input','change']) {
    for (const field of [host,pad,brief,auth]) field.addEventListener(event, () => {
      if (field === host || field === pad) auth.checked = false;
      clear();
    });
    for (const field of [scope,model]) field.addEventListener(event,reset);
  }
  new MutationObserver(reset).observe(view,{attributes:true,attributeFilter:['hidden']});
  window.addEventListener('pagehide',reset);
  ui('reset').onclick = reset;
  ack.onchange = () => pending ? clear() : update();
  reset();

  async function run(save) {
    if (!visible() || panel.hidden || (save ? download.disabled : review.disabled)) return;
    if (!save) clear();
    const prior = current, text = brief.value, h = host.files[0], p = pad.files[0];
    const phrase = /^(?:(?:create|make|give me|i want) )?(?:a )?warm (?:electric piano|ep) (?:with|and) (?:an )?atmospheric pad\.?$/;
    if (!/^[ -~]{1,96}$/.test(text) || !phrase.test(text.trim().toLowerCase().replace(/ +/g,' ')))
      return clear('Only this recipe is supported. Try “Create a warm electric piano with an atmospheric pad”.');
    const job = pending = new AbortController();
    const timer = setTimeout(() => job.abort(),10000);
    const guard = () => assert(pending === job && !job.signal.aborted && visible() && !panel.hidden &&
      auth.checked && h && p && h === host.files[0] && p === pad.files[0] && text === brief.value &&
      (!save || (prior && current === prior && prior.h === h && prior.p === p && prior.text === text &&
        ack.checked && !ready.hidden && prior.display === result.textContent + evidence.textContent)));
    update();
    status.textContent = save ? 'Rechecking both sources…' : 'Checking sources and assembling in memory…';
    let received;
    try {
      guard();
      const wrongHost = 'Select the exact original CFX + FM EP or Warmer .vstpreset.';
      const wrongPad = 'Select the exact untouched Dark Atmo Pad .vstpreset.';
      assert(h.size === 25448 && /\.vstpreset$/i.test(h.name),wrongHost);
      assert(p.size === 15408 && /\.vstpreset$/i.test(p.name),wrongPad);
      const [a,b] = await Promise.all([h.arrayBuffer(),p.arrayBuffer()]);
      const bytes = new TextEncoder().encode(text);
      const [ha,hb,ht] = await Promise.all([digest(a),digest(b),digest(bytes)]);
      guard();
      assert(ha === base || ha === warm,wrongHost);
      assert(hb === donor,wrongPad);
      const response = await request(save?'D':'A',prior?.ticket,[bytes,a,b],job.signal);
      assert(response.ok);
      if (save) {
        assert(response.headers.get('Content-Type') === 'application/octet-stream');
        const data = await response.arrayBuffer();
        assert(data.byteLength === 22320 && await digest(data) === output);
        guard();
        const link = document.createElement('a');
        link.href = URL.createObjectURL(new Blob([data],{type:'application/octet-stream'}));
        link.download = 'Dusk Glass EP.vstpreset';
        current = null;
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href),30000);
        clear('Download requested. Audition still required. Review again for another copy.');
        return;
      }
      assert(response.headers.get('Content-Type') === 'application/json');
      const r = await response.json();
      assert(validTicket(r.ticket));
      received = r.ticket;
      guard();
      assert(r.host === ha && r.pad === hb && r.brief === ht && r.output === output);
      result.textContent = '“' + text + '” · Dusk Glass EP · ' + h.name +
        (ha === base ? ' (original → warm)' : ' (warm)') + ' + ' + p.name;
      evidence.textContent = 'Host ' + ha + ' · Pad ' + hb + ' · Draft ' + output + ' · 22,320 bytes';
      current = {ticket:received,h,p,text,display:result.textContent + evidence.textContent};
      received = null;
      ready.hidden = false;
      status.textContent = 'Exact pair and draft checked. Approve one download within five minutes.';
      expiry = setTimeout(() => clear('Review expired. Review both sources again.'),300000);
    } catch (e) {
      if (received) revoke(received);
      if (pending === job) clear(job.signal.aborted ? 'Review timed out. Try again.' : e.message);
    } finally {
      clearTimeout(timer);
      if (pending === job) { pending = null; update(); }
    }
  }
  review.onclick = e => { if (e.isTrusted) run(false); };
  download.onclick = e => { if (e.isTrusted) run(true); };
})();
