// FILE: designer_velvet.js
// CG: one ESP VST3 revision only. No file transport or persistent state.
const velvetRecipe = (() => {
  'use strict';
  const source = '734b1c69295a5426253b004b317e5ba06ba30f6c0dd978d6c37a98c4edf44480';
  const output = '74d972d0edad6570c4837b7a7cfe75e8384aea07d97e012fabe047e334f49d4e';
  const size = 14048;
  const edits = [[13586,80,72],[6963,12,21]];
  const hash = async bytes => Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
    n => n.toString(16).padStart(2,'0')).join('');
  function matches(value) {
    if (typeof value !== 'string' || !/^[ -~]{1,96}$/.test(value)) return false;
    const text = value.trim().toLowerCase().replace(/ +/g,' ');
    return /^(?:(?:make|create|give me|i want) )?(?:a )?mellow (?:electric piano|ep) with (?:a )?softer tine attack and (?:a )?spacious hall\.?$/.test(text);
  }
  function check(ok, message='Verification failed. Review the original again.') {
    if (!ok) throw Error(message);
  }
  async function build(input) {
    const wrong = 'Choose the exact original Classic 80s DX7 EP .vstpreset.';
    check(input instanceof Uint8Array && input.length === size, wrong);
    const original = new Uint8Array(input);
    check(await hash(original) === source, wrong);
    const draft = original.slice();
    for (const [at,before,after] of edits) {
      check(at >= 0 && at < size && draft[at] === before && after !== before && after >= 0 && after <= 127);
      draft[at] = after;
    }
    check(await hash(draft) === output);
    const restored = draft.slice();
    for (const [at,before,after] of edits) {
      check(restored[at] === after);
      restored[at] = before;
    }
    check(restored.every((byte,i) => byte === original[i]) && await hash(restored) === source);
    return draft;
  }
  // Local Node qualification returns hashes only, never a file or draft bytes.
  const info = Object.freeze({source,output,size,matches});
  if (typeof module !== 'undefined' && module.exports && typeof window === 'undefined') {
    module.exports = {...info, inspect:async bytes => ({source,output:await hash(await build(bytes)),size})};
    return info;
  }
  if (!isLocal) return info;
  const ui = id => $('velvet-'+id);
  const scope = $('plan-scope'), model = $('plan-model'), view = $('view-designer');
  const panel = ui('panel'), brief = ui('brief'), file = ui('source'), auth = ui('auth');
  const status = ui('status'), review = ui('review'), ready = ui('ready'), receipt = ui('receipt');
  const ack = ui('ack'), save = ui('download');
  const visible = () => !view.hidden && scope.value === 'part' && model.value === 'MONTAGE M';
  let epoch = 0, busy = false, approval, timer;
  function update() {
    review.disabled = busy || !file.files.length || !brief.value.trim() || !auth.checked;
    save.disabled = busy || !approval || !auth.checked || !ack.checked;
    ui('audition').disabled = save.disabled;
  }
  function clear(message='') {
    epoch++;
    clearTimeout(timer);
    busy = false;
    approval = null;
    ready.hidden = true;
    ack.checked = false;
    receipt.textContent = '';
    status.textContent = message;
    update();
  }
  function reset() {
    panel.hidden = !visible();
    file.value = brief.value = '';
    auth.checked = false;
    clear();
  }
  for (const event of ['input','change']) {
    for (const control of [scope,model]) control.addEventListener(event,reset);
    for (const control of [brief,file,auth]) control.addEventListener(event,() => {
      if (control === file) auth.checked = false;
      clear();
    });
  }
  ack.onchange = () => busy ? clear() : update();
  ui('reset').onclick = reset;
  new MutationObserver(reset).observe(view,{attributes:true,attributeFilter:['hidden']});
  window.addEventListener('pagehide',reset);
  reset();

  async function run(download, audition=false) {
    if (busy || !visible() || panel.hidden || (download ? save.disabled : review.disabled)) return;
    if (!download) clear();
    const id = epoch, text = brief.value, selected = file.files[0], prior = approval;
    if (!matches(text)) return clear('Specify both the softer tine attack and spacious hall. Other requests need a separate plan.');
    const guard = () => check(epoch === id && visible() && !panel.hidden && auth.checked &&
      brief.value === text && selected && selected === file.files[0] &&
      (!download || (prior && approval === prior && !ready.hidden && ack.checked &&
        prior.selected === selected && prior.text === text && prior.receipt === receipt.textContent &&
        performance.now() < prior.until)));
    busy = true;
    update();
    status.textContent = 'Checking the exact source and draft in this browser…';
    try {
      guard();
      check(selected.size === size && /\.vstpreset$/i.test(selected.name),
        'Select the original 14,048-byte Classic 80s DX7 EP .vstpreset.');
      const draft = await build(new Uint8Array(await selected.arrayBuffer()));
      guard();
      if (download) {
        const link = document.createElement('a');
        link.download = 'Velvet Relay EP.vstpreset';
        const candidate = new File([draft],link.download,{type:'application/octet-stream'});
        if (audition) {
          check(typeof prepareVelvetAudition === 'function','Local audition unavailable.');
          check(prepareVelvetAudition(selected,candidate), 'Clear the existing Sound Match session first, then review again.');
        }
        link.href = URL.createObjectURL(candidate);
        clear('Download requested. Audition separately. Review again for another copy.');
        link.click();
        setTimeout(() => URL.revokeObjectURL(link.href),30000);
        return;
      }
      receipt.textContent = '“' + text + '” · ' + selected.name + ' → Velvet Relay EP.vstpreset';
      ui('hashes').textContent = 'Original ' + source + ' · Draft ' + output;
      approval = {selected,text,receipt:receipt.textContent,until:performance.now()+300000};
      timer = setTimeout(() => clear('Review expired. Review again.'),300000);
      ready.hidden = false;
      status.textContent = 'Exact source and two changes verified. Approve one download within five minutes.';
    } catch (error) {
      if (epoch === id) clear(error.message);
    } finally {
      if (epoch === id) { busy = false; update(); }
    }
  }
  review.onclick = event => { if (event.isTrusted) run(false); };
  ui('audition').onclick = event => { if (event.isTrusted) run(true,true); };
  save.onclick = event => { if (event.isTrusted) run(true); };
  return info;
})();
