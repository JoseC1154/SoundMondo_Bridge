// FILE: designer_lab.js
// Fixed teaching examples. No device state, file access or writer.
(() => {
  'use strict';
  const el = name => document.getElementById('lab-' + name);
  const lab = document.getElementById('lab');
  const buttons = lab.querySelectorAll('.lab-bar button[aria-controls]');
  for (const button of buttons) button.onclick = () => {
    const open = button.getAttribute('aria-expanded') === 'false';
    for (const b of buttons) {
      const active = open && b === button;
      b.setAttribute('aria-expanded', String(active));
      document.getElementById(b.getAttribute('aria-controls')).hidden = !active;
    }
  };

  // sample_kitchen.mapping • inclusive limits, high strikes at the top.
  const zones = [[48,48,54], [60,55,66], [72,67,72]];
  const bands = [[120,101,127], [80,61,100], [40,1,60]];
  const keys = [];
  for (let note = 48; note <= 72; note++) {
    if ([1,3,6,8,10].includes(note % 12)) {
      keys.at(-1).className = 'sharp';
      continue;
    }
    const key = document.createElement('i');
    if (!(note % 12)) key.textContent = note;
    key.dataset.note = note;
    el('keys').append(key);
    keys.push(key);
  }
  const tiles = [];
  for (const [strike, soft, loud] of bands) {
    const label = document.createElement('span');
    label.textContent = soft + '–' + loud;
    el('grid').append(label);
    for (const [root, low, high] of zones) {
      const tile = document.createElement('button');
      tile.type = 'button';
      tile.textContent = root + ' · ' + strike;
      const description = 'Root ' + root + ' · strike ' + strike + ' • notes ' + low + '–' + high + ' · velocity ' + soft + '–' + loud;
      tile.setAttribute('aria-label', description);
      tile.onclick = () => {
        for (const b of tiles) b.setAttribute('aria-pressed', String(tile === b));
        for (const k of keys) k.classList.toggle('lit', +k.dataset.note === root);
        el('cell').textContent = description;
      };
      tiles.push(tile);
      el('grid').append(tile);
    }
  }
  tiles[4].onclick();
  function cost() {
    const n = Number(el('size').value);
    el('cost').textContent = [1,9,45,180,1056].includes(n)
      ? n + (n === 1 ? ' take' : ' takes') + ' · ' + (176400*n).toLocaleString('en-US') + ' bytes · ' + 2.5*n + ' s estimated'
      : 'Choose a listed scenario.';
  }
  el('size').onchange = cost;
  cost();

  // DX subset of Yamaha Data List H0 • ordinary and key-specific list IDs.
  const targets = new Map([
    ['AWM2', [['Element cutoff',85,9], ['Element level',60,2]]],
    ['FM-X', [['Operator output',106,26], ['Filter cutoff',102,17]]],
    ['AN-X', [['Oscillator output',136,39], ['Filter cutoff',142,42]]]
  ]);
  const destinations = () => [...(targets.get(el('engine').value) || []), ['Part volume',55,null]];
  function propose() {
    const engine = el('engine').value, source = el('source').value, slot = el('slot').value;
    const row = destinations().find(r => r[0] === el('target').value);
    const out = el('result');
    out.textContent = 'Choose a listed combination. Assignment blocked.';
    if (!row || !targets.has(engine) || !['m6_channel','external_channel','external_poly'].includes(source)
        || !['1','2','3','4'].includes(slot)) return;
    const poly = source === 'external_poly', id = row[poly ? 2 : 1];
    const scope = poly ? 'Per note • key set ' : 'Shared across the channel • Part row ';
    const reason = id === null ? 'Unavailable • Part volume has no listed direct per-note destination.'
      : 'Documented destination ' + id + ' (Data List H0). ' +
        (!poly && slot === '1' ? 'Blocked by conflict • preserve the existing Part row.'
          : 'Blocked by incomplete inventory • check occupancy, destinations, curves and Scenes first.');
    const heading = document.createElement('h3');
    heading.textContent = engine + ' · ' + row[0];
    const idea = row[0].endsWith('cutoff') ? 'Explore a change in brightness.'
      : row[0] === 'Operator output' ? 'The algorithm determines how tone or level might change.'
      : 'Explore a level change while holding the note.';
    out.replaceChildren(heading, scope + slot + '. ' + reason + (id === null ? '' : ' ' + idea));
  }
  function rebuild() {
    el('target').replaceChildren(...destinations().map(([label]) => new Option(label, label)));
    propose();
  }
  el('engine').onchange = rebuild;
  for (const id of ['source','target','slot']) el(id).onchange = propose;
  rebuild();
  // Rounded held RMS change in dB from pressure_response's rising fixture.
  for (const db of [0,1,2,3,4,0]) {
    const bar = document.createElement('span');
    bar.style.height = (22 + db * 10) + 'px';
    bar.textContent = db ? '+' + db : '0';
    el('trace').append(bar);
  }
  lab.hidden = false;

  if (!isLocal || !window.Worker) return;
  const rights=el('rights'), file=el('file'), root=el('root'), run=el('run'), report=el('report');
  root.add(new Option('No comparison',''));
  for (let n=0;n<=127;n++) {
    const note=['C','C♯','D','D♯','E','F','F♯','G','G♯','A','A♯','B'][n%12];
    root.add(new Option(n+' · '+note+(Math.floor(n/12)-1),String(n)));
  }
  let job, timer;
  function reset(message) {
    clearTimeout(timer);
    if (job) job.terminate();
    job=null;
    report.textContent=message;
    file.disabled=!rights.checked;
    run.disabled=file.disabled || !file.files.length;
  }
  function discard() {
    rights.checked=false;
    file.value='';
    root.value='';
    reset('Confirm your rights to choose a WAV.');
  }
  function describe(s,expected) {
    const db=x=>x ? (20*Math.log10(x)).toFixed(2) : '−∞';
    const lines=[
      (s.bits===32?'Float32':'PCM'+s.bits)+' · '+s.rate+' Hz · '+(s.channels===1?'Mono':'Stereo')+
        ' · '+(s.length/s.rate).toFixed(3)+' s · '+s.length+' frames',
      'Whole file · peak '+db(s.peak)+' dBFS · RMS '+db(s.rms)+' dBFS',
      s.rails ? 'Possible clipping · '+s.rails+' samples at or beyond full scale.' :
        !s.peak ? 'Digital silence.' : s.rms<.001 ? 'Very quiet · below −60 dBFS RMS.' : 'No full-scale samples detected.'
    ];
    if (s.tooLong) lines.push('Pitch withheld. The active span exceeds the continuous pitch check. Try a shorter WAV with 1–2 seconds of one isolated, steady note.');
    else if (!s.hz) lines.push('Pitch withheld. Try a clean, steady note for at least one second, without layers or clipping.');
    else {
      const midi=69+12*Math.log2(s.hz/440);
      lines.push('Stable estimate · '+s.hz.toFixed(2)+' Hz · nearest MIDI '+Math.round(midi)+' (A4 = 440 Hz). Harmonics can mislead by an octave.');
      if (expected!=='') {
        const cents=(midi-Number(expected))*100;
        lines.push((Math.round(midi)!==Number(expected)?'Check root · ':'')+
          (cents>0?'+':'')+cents.toFixed(1)+' cents from MIDI '+expected+'.');
      }
    }
    return lines.join('\n');
  }
  rights.onchange=()=>rights.checked ? reset('Choose a WAV and optionally select its expected root.') : discard();
  file.onchange=root.onchange=()=>reset(file.files.length?'Ready to analyze.':'Choose a WAV.');
  el('clear').onclick=()=>{ discard(); rights.focus(); };
  run.onclick=()=>{
    const selected=file.files[0], expected=root.value;
    if (!rights.checked || !selected || job) return;
    if (!/\.wav$/i.test(selected.name) || selected.size<44 || selected.size>32*1024*1024)
      return reset('Choose a valid .wav file up to 32 MiB.');
    reset('Checking samples…');
    run.disabled=true;
    try {
      const worker=job=new Worker('/reference_worker.js');
      const finish=message=>{
        if (worker!==job) return;
        if (!rights.checked || selected!==file.files[0] || root.value!==expected) return discard();
        reset(message);
      };
      timer=setTimeout(()=>finish('Analysis timed out. Try a shorter note.'),15000);
      worker.onmessage=({data})=>finish(data.sample ? describe(data.sample,expected) : data.error || 'Analysis unavailable.');
      worker.onerror=worker.onmessageerror=()=>finish('Analysis unavailable. Select the WAV again.');
      worker.postMessage({sampleNote:true,file:selected});
    } catch { reset('Local worker unavailable.'); }
  };
  const observer=new MutationObserver(()=>{ if (el('map').hidden || lab.closest('[hidden]')) discard(); });
  for (const panel of [el('map'),lab.closest('.view')]) observer.observe(panel,{attributeFilter:['hidden']});
  window.addEventListener('pagehide',discard);
  discard();
  el('note').hidden=false;
})();
