// FILE: designer_sources.js
// Selection only. The existing panels retain sole control of review and export.
(() => {
  if (!isLocal) return;
  const roles = [
    ['original',25448,'vstpreset','c634f4aff43915ca71df817a43c9b732fe47333d1537af0c3292f3bee5c04cf2','Original EP · tone or layer'],
    ['song',48663,'song','b41dbf386dd5249ec4cfb7e299107c8341599e0b5ef54cd8e336dc86233f5e0b','AX baseline song · tone only'],
    ['warm',25448,'vstpreset','53153a4e7f3364ca8e37e2fa9892bd51e00defc95260c1388158b5d65d30ef05','Warm EP · layer only'],
    ['pad',15408,'vstpreset','f31fe7f75bfe57de1c0362a160c4eb07a128125314039feb243d3bd35da65249','Dark Atmo Pad · layer only']
  ];
  const velvet = typeof velvetRecipe === 'undefined' ? null : velvetRecipe;
  if (velvet) roles.push(['classic',velvet.size,'vstpreset',velvet.source,'Classic 80s DX7 EP · Velvet Relay']);
  const ui = id => $('sources-' + id);
  const files = ui('files'), brief = ui('brief'), list = ui('list'), status = ui('status');
  const use = ui('use'), host = ui('host'), choice = ui('choice');
  const scope = $('plan-scope'), model = $('plan-model'), view = $('view-designer');
  let generation = 0, busy = false, available = new Map(), active = null, setting = false;
  function route(value) {
    if (!/^[ -~]{1,96}$/.test(value)) return null;
    if (velvet?.matches(value)) return 'velvet';
    const text = value.toLowerCase().trim().replace(/ +/g,' ');
    if (/^(?:(?:create|make|give me|i want) )?(?:a )?warm (?:electric piano|ep) (?:with|and) (?:an )?atmospheric pad\.?$/.test(text)) return 'dusk';
    if (/^(?:(?:a )?(?:warm|warmer|rounder|less bright|bright|brighter) (?:ep|electric piano)|make the (?:ep|electric piano) (?:warmer|brighter|rounder|less bright)|give the (?:ep|electric piano) more bite)\.?$/.test(text)) return 'op1';
    return null;
  }
  function invalidate() {
    const previous = active;
    active = null;
    if (previous) $(previous+'-reset').click();
  }
  function suggest(rebuild=true) {
    use.disabled = true;
    choice.hidden = true;
    if (busy) return;
    const kind = route(brief.value);
    if (!kind) {
      status.textContent = brief.value.trim() ? 'No exact recipe. Try one description above without additional changes.' : '';
      return;
    }
    if (kind === 'velvet') {
      const entry = available.get('classic');
      status.textContent = entry ? 'Velvet Relay EP · ' + entry.label :
        'Select the exact original Classic 80s DX7 EP preset.';
      if (!entry) return;
      use.disabled = false;
      return {kind,ep:entry.file};
    }
    const layer = kind === 'dusk';
    const matches = (layer ? ['original','warm'] : ['original','song']).filter(key => available.has(key));
    if (rebuild) {
      host.replaceChildren(new Option('Select one…',''));
      for (const key of matches) host.add(new Option(available.get(key).label,key));
      if (matches.length === 1) host.value = matches[0];
    }
    choice.hidden = matches.length < 2;
    const missing = [];
    if (!matches.length) missing.push(layer ? 'original or warm EP preset' : 'original EP preset or AX baseline song');
    if (layer && !available.has('pad')) missing.push('untouched Dark Atmo Pad preset');
    if (missing.length) status.textContent = 'Still needed: ' + missing.join(' and ') + '. Choose all files together.';
    else if (!matches.includes(host.value)) status.textContent = 'Two EP sources match. Choose which one to review.';
    else {
      status.textContent = (layer ? 'Dusk Glass EP · ' : 'CFX + FM EP tone · ') +
        available.get(host.value).label + (layer ? ' + ' + available.get('pad').label : '');
      use.disabled = false;
      return {kind, ep:available.get(host.value).file, pad:layer && available.get('pad').file};
    }
  }
  async function identify(file) {
    const possible = roles.filter(([,size,ext]) => file.size === size && file.name.toLowerCase().endsWith('.'+ext));
    if (!possible.length) return null;
    const bytes = await file.arrayBuffer();
    const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),
      x => x.toString(16).padStart(2,'0')).join('');
    return possible.find(row => row[3] === hash);
  }
  async function collect() {
    const id = ++generation;
    invalidate();
    available.clear();
    list.replaceChildren();
    host.replaceChildren();
    choice.hidden = true;
    use.disabled = true;
    busy = false;
    if (files.files.length > 8) {
      files.value = '';
      status.textContent = 'Choose up to eight files together.';
      return;
    }
    const batch = Array.from(files.files);
    busy = true;
    status.textContent = 'Checking exact revisions in this tab…';
    try {
      const rows = await Promise.all(batch.map(identify));
      if (id !== generation) return;
      rows.forEach((row,i) => {
        const file = batch[i], item = document.createElement('li');
        const duplicate = row && rows.filter(other => other === row).length > 1;
        item.textContent = file.name + ' · ';
        if (!row) item.append('Unrecognized revision or format. Unavailable.');
        else if (duplicate) item.append('Duplicate revision. Choose a single copy.');
        else {
          const label = file.name + ' · ' + row[4];
          available.set(row[0],{file,label});
          const details = document.createElement('details');
          const summary = document.createElement('summary');
          summary.textContent = 'SHA-256';
          details.append(summary,row[3]);
          item.append(row[4],details);
        }
        list.append(item);
      });
      busy = false;
      suggest();
    } catch {
      if (id !== generation) return;
      busy = false;
      available.clear();
      list.replaceChildren();
      status.textContent = 'Could not check the files. Select them again.';
    }
  }
  function forget() {
    generation++;
    busy = false;
    invalidate();
    files.value = brief.value = '';
    available.clear();
    list.replaceChildren();
    host.replaceChildren();
    suggest();
  }
  function change(input,value) {
    input.value = value;
    input.dispatchEvent(new Event('change',{bubbles:true}));
  }
  function assign(input,file) {
    const transfer = new DataTransfer();
    transfer.items.add(file);
    input.files = transfer.files;
    input.dispatchEvent(new Event('input',{bubbles:true}));
    input.dispatchEvent(new Event('change',{bubbles:true}));
  }
  use.onclick = event => {
    if (!event.isTrusted || use.disabled || view.hidden) return;
    const match = suggest(false);
    if (!match) return;
    invalidate();
    const {kind,ep,pad} = match;
    setting = true;
    try {
      if (model.value !== 'MONTAGE M') change(model,'MONTAGE M');
      change(scope,kind === 'velvet' ? 'part' : pad ? 'performance' : 'modify');
      active = kind;
      if (kind === 'velvet') {
        assign($('velvet-source'),ep);
      } else if (pad) {
        assign($('dusk-host'),ep);
        assign($('dusk-pad'),pad);
      } else {
        change($('op1-mode'),'tone');
        assign($('op1-source'),ep);
      }
      const target = $(kind+'-brief');
      change(target,brief.value);
      target.focus();
      target.scrollIntoView({block:'center'});
    } catch {
      invalidate();
      status.textContent = 'Use the manual controls below to select your sources.';
    } finally { setting = false; }
  };
  files.onchange = collect;
  brief.oninput = () => { invalidate(); suggest(); };
  host.onchange = () => { invalidate(); suggest(false); };
  ui('clear').onclick = forget;
  for (const field of [scope,model]) field.addEventListener('change', () => {
    if (!setting) active = null;
  });
  new MutationObserver(() => { if (view.hidden) active = null; }).observe(view,{attributes:true,attributeFilter:['hidden']});
  window.addEventListener('pagehide',forget);
  forget();
  ui('panel').hidden = false;
})();
