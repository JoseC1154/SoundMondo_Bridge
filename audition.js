// FILE: audition.js
// SoundMondo Bridge | local supervised audition | source signature: smbridge-ay-v1
(() => {
  'use strict';
  if (!isLocal || !window.crypto?.subtle) return;
  const el = name => document.getElementById('ay-' + name);
  const hex = data => Array.from(new Uint8Array(data), x => x.toString(16).padStart(2,'0')).join('');
  const bytes = str => Uint8Array.from(str.match(/../g), x => parseInt(x,16));
  const hash = async blob => hex(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()));
  const check = (ok, message) => { if (!ok) throw Error(message); };
  const roles = ['A','A2','B'];
  let session, saved, first, epoch = 0;
  function reset(all) {
    epoch++;
    saved = null;
    el('results').hidden = true;
    el('attest').checked = false;
    el('feedback').textContent = el('summary').textContent = '';
    el('run').disabled = el('prepare').disabled = false;
    if (all) {
      session = first = null;
      el('status').textContent = 'Private comparison · Manual ESP exports required';
      el('guide').hidden = el('check').hidden = true;
      el('names').replaceChildren();
      el('wavs').value = el('prior').value = '';
      el('short').checked = false;
    }
  }
  function clear() {
    el('a').value = el('b').value = '';
    reset(true);
  }
  el('kit').hidden = false;
  clear();
  window.addEventListener('pagehide', clear);
  el('reset').onclick = clear;
  for (const id of ['a','b']) el(id).onchange = () => reset(true);
  for (const id of ['wavs','short','prior']) el(id).onchange = () => reset(false);
  el('attest').onchange = () => { if (!el('attest').checked) reset(false); };

  function download(name, data, type) {
    const link = document.createElement('a');
    link.download = name;
    link.href = URL.createObjectURL(new Blob([data], {type}));
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 30000);
  }
  async function sources() {
    const files = [el('a').files[0],el('b').files[0]];
    for (const f of files) {
      check(f && /\.y2l$/i.test(f.name) && f.size >= 64 && f.size <= 8000000 &&
        await f.slice(0,11).text() === 'YAMAHA-YSFC', 'Select two Y2L libraries with Yamaha headers.');
    }
    const [a,b] = await Promise.all(files.map(hash));
    check(a !== b,'Choose two different library revisions.');
    return a+b;
  }
  async function send(parts) {
    const response = await fetch('/api/audition', {method:'POST',mode:'same-origin',redirect:'error',
      cache:'no-store',body:new Blob(parts,{type:'application/octet-stream'})});
    const data = await response.json();
    check(response.ok, data.error || 'Local comparison unavailable.');
    return data;
  }
  el('prepare').onclick = async () => {
    reset(true);
    const id = epoch;
    el('prepare').disabled = true;
    try {
      const hashes = await sources();
      if (id !== epoch) return;
      const data = await send([bytes(hashes)]);
      if (id !== epoch) return;
      const {job,prints} = data.plan;
      check(/^[a-f0-9]{32}$/.test(job) && /^[a-f0-9]{64}$/.test(data.token) &&
        prints.length === 3 && prints.every((p,i) => p.role === roles[i] &&
          p.file === job+'-'+roles[i]+'.wav' && p.source_sha256 === hashes.slice(i===2?64:0,i===2?128:64)) &&
        await hash(new Blob([bytes(data.midi)])) === 'ad86f2fcd134df90bc572a642f0ee8911f787758341b61a949f5e15df8af8980',
        'Unexpected local plan.');
      if (id !== epoch) return;
      for (const p of prints) {
        const row = document.createElement('div'), code = document.createElement('code');
        code.textContent = p.file;
        const copy = document.createElement('button');
        copy.textContent = 'Copy ' + p.role;
        copy.onclick = async () => {
          try { await navigator.clipboard.writeText(p.file); copy.textContent = 'Copied ' + p.role; }
          catch { copy.textContent = 'Select filename to copy'; }
        };
        row.append(code,copy);
        el('names').append(row);
      }
      session = {...data,hashes};
      el('status').textContent = 'Plan ' + job.slice(0,8) + ' ready. Preparing again replaces this session.';
      el('guide').hidden = el('check').hidden = false;
    } catch (e) { if (id === epoch) el('status').textContent = e.message; }
    finally { if (id === epoch) el('prepare').disabled = false; }
  };
  el('midi').onclick = () => download('test-note.mid',bytes(session.midi),'audio/midi');
  el('plan').onclick = () => download(session.plan.job+'-plan.json', JSON.stringify({
    plan:session.plan,plan_sha256:session.token,instructions:[el('note').textContent,
      el('export').textContent,'Render A, fresh A2 and B in order using the exact print names.']
  },null,2),'application/json');
  el('save').onclick = () => download(session.plan.job+'-receipt.json',saved,'application/json');

  el('run').onclick = async () => {
    const id = ++epoch, s = session, status = el('feedback');
    el('results').hidden = true;
    saved = null;
    el('run').disabled = true;
    status.textContent = 'Checking sources and exports…';
    try {
      check(el('attest').checked,'Confirm fresh manual prints before comparing.');
      const files = Array.from(el('wavs').files);
      const waves = s.plan.prints.map(p => files.find(f => f.name === p.file));
      check(files.length === 3 && waves.every(f => f && f.size >= 44 && f.size <= 4194304),
        'Choose exactly the three planned WAV filenames, each at most 4 MiB.');
      const prior = el('prior').files[0];
      check(!prior || prior.size <= 65536,'Receipt too large.');
      const mode = Number(el('short').checked);
      check(await sources() === s.hashes,'Libraries changed. Prepare again.');
      const digests = await Promise.all(waves.map(hash));
      const sizes = new DataView(new ArrayBuffer(12));
      waves.forEach((f,i) => sizes.setUint32(i*4,f.size));
      if (id !== epoch) return;
      const result = await send([bytes(s.hashes+s.plan.job+s.token),new Uint8Array([mode,1]),sizes.buffer,...waves]);
      const r = JSON.parse(result.receipt), a = r.analysis;
      check(r.plan_sha256 === s.token && r.plan.job === s.plan.job && r.gain_authorized === false &&
        r.fresh_capture_verified === false && r.status === 'measured_only' && a.bits === 32 &&
        roles.every((k,i) => a.passes[k].wav_sha256 === digests[i]) &&
        await hash(new Blob([result.receipt])) === result.sha256,'Unexpected receipt.');
      check((!first || first === result.sha256) && (!prior || await hash(prior) === result.sha256),
        'Receipt mismatch. Check the job and use its original exports.');
      if (id !== epoch) return;
      const db = n => (n>0?'+':'')+n.toFixed(5)+' dB';
      el('summary').textContent = ['Held level · B minus A   '+db(a.B_minus_A.sustain_db),
        'Baseline repeat · A2 minus A   '+db(a.A2_minus_A.sustain_db),
        'Repeat quality · '+a.repeat_quality.replaceAll('_',' '), ...a.warnings,
        result.precision?.classification || '', 'Positive values mean higher held RMS.'].filter(Boolean).join('\n');
      first = result.sha256;
      saved = result.receipt;
      status.textContent = prior ? 'Receipt matches the remeasured exports.' : 'Three exports measured twice.';
      el('results').hidden = false;
      el('results').focus();
    } catch (e) { if (id === epoch) status.textContent = e.message; }
    finally { if (id === epoch) el('run').disabled = false; }
  };
})();
