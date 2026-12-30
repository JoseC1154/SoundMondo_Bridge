// FILE: audition.js
// SoundMondo Bridge | local supervised audition | source signature: smbridge-ay-v1
const prepareVelvetAudition = (() => {
  'use strict';
  if (!isLocal || !window.crypto?.subtle) return;
  const el = name => document.getElementById('ay-' + name);
  const hex = data => Array.from(new Uint8Array(data), x => x.toString(16).padStart(2,'0')).join('');
  const bytes = str => Uint8Array.from(str.match(/../g), x => parseInt(x,16));
  const hash = async blob => hex(await crypto.subtle.digest('SHA-256', await blob.arrayBuffer()));
  const check = (ok, message) => { if (!ok) throw Error(message); };
  const roles = ['A','A2','B'];
  // A digest binds bytes, not their origin. Accept only the local measured-only schema.
  function fields(obj, names) {
    const keys = names.split(' ');
    return obj && typeof obj === 'object' && !Array.isArray(obj) &&
      Object.keys(obj).length === keys.length && keys.every(k => Object.hasOwn(obj,k));
  }
  const range = (x,lo,hi) => Number.isFinite(x) && x >= lo && x <= hi;
  const count = (x,lo,hi) => Number.isInteger(x) && range(x,lo,hi);
  // Full precision JSON. Allow 1e-8 dB or 1e-12 unit roundoff only for derived
  // identities. Never round the independent acceptance limits.
  const close = (x,y,tolerance=1e-12) => Math.abs(x-y) <= tolerance;
  const linear = db => db === null ? 0 : 10 ** (db/20);
  function validatePass(p, studio) {
    const block = (v,min,max) => count(v,min,max) && v % 10 === 0;
    check(range(p.peak_dbfs,-60,-1) && p.peak_dbfs < -1 &&
      range(p.headroom_db,1,60) && close(p.headroom_db,-p.peak_dbfs,1e-8) &&
      range(p.sustain_dbfs,-60,p.peak_dbfs+1e-12) &&
      (p.preroll_dbfs === null || range(p.preroll_dbfs,-960,p.sustain_dbfs-30+1e-12)) &&
      range(p.rms_dbfs,p.sustain_dbfs+10*Math.log10(38400/(studio?287998:288000))-1e-8,p.peak_dbfs+1e-12) &&
      range(p.crest_db,0,p.peak_dbfs-p.rms_dbfs+1e-8) &&
      // Crest uses the post-onset peak. A manual pre-roll spike can set the full-file peak.
      (p.preroll_dbfs !== null || close(p.crest_db,p.peak_dbfs-p.rms_dbfs,1e-8)),
      'Inconsistent peak, headroom, noise or RMS level.');
    check(block(p.onset_ms,2000,2100) && block(p.attack90_ms,0,5890) &&
      block(p.tail_above_minus20_ms,0,4900) && range(p.centroid_hz,0,24000) &&
      range(p.upper_harmonic_power_share,0,1) && range(p.side_power_share,0,1) &&
      (p.flags.length === 0 || (p.flags.length === 1 && p.flags[0] === 'weak_expected_fundamental')),
      'Unexpected timing, spectral share or signal flags.');
    if (studio) check(p.actual_frames === 383998 && p.fact_frames === 383998 &&
      p.actual_seconds === 383998/48000 && p.final_block_frames === 478 &&
      range(p.onset_1pct_ms,2000,2020) && Number.isInteger(p.onset_1pct_ms*48),
      'Unexpected Studio One duration or note window.');
  }
  function validatePrecision(p,passes) {
    const n = 383998*2, epsilon = 2**-23;
    const full = x => Math.hypot(linear(x.rms_dbfs)*Math.sqrt(287998/383998),
      linear(x.preroll_dbfs)*Math.sqrt(96000/383998));
    check(fields(p,'classification max_abs_difference residual_rms baseline_rms residual_to_baseline_rms ' +
      'relative_rms_limit max_float32_steps changed_samples samples_beyond_one_step') &&
      count(p.changed_samples,1,n) && count(p.samples_beyond_one_step,0,p.changed_samples) &&
      count(p.max_float32_steps,1,0xffffffff) && (p.max_float32_steps > 1) === (p.samples_beyond_one_step > 0) &&
      p.relative_rms_limit === epsilon && range(p.baseline_rms,Number.MIN_VALUE,1) &&
      close(p.baseline_rms,full(passes.A)) &&
      range(p.max_abs_difference,Number.MIN_VALUE,linear(passes.A.peak_dbfs)+linear(passes.A2.peak_dbfs)+1e-12) &&
      range(p.residual_rms,Number.MIN_VALUE,p.max_abs_difference) &&
      p.residual_rms >= p.max_abs_difference/Math.sqrt(n)*(1-1e-12) &&
      p.residual_rms <= p.max_abs_difference*Math.sqrt(p.changed_samples/n)*(1+1e-12) &&
      Math.abs(full(passes.A2)-p.baseline_rms) <= p.residual_rms+1e-12 &&
      range(p.residual_to_baseline_rms,Number.MIN_VALUE,2/p.baseline_rms) &&
      close(p.residual_to_baseline_rms,p.residual_rms/p.baseline_rms,p.residual_to_baseline_rms*1e-12),
      'Inconsistent repeat precision measurements.');
    const small = !p.samples_beyond_one_step && p.residual_rms <= epsilon*p.baseline_rms;
    check(p.classification === (small ? 'precision-scale numerical difference' :
      'unresolved shape or level variation'), 'Unexpected repeat precision assessment.');
  }
  function evidence(r, plan, designer, studio, precision) {
    const a = r.analysis, c = r.comparison;
    check(fields(r,'schema status plan plan_sha256 analysis authenticated source_loaded_verified ' +
      'event_timing_verified fresh_capture_verified gain_authorized' + (designer ? ' comparison' : '')) &&
      r.authenticated === false && r.source_loaded_verified === false && r.event_timing_verified === false &&
      r.fresh_capture_verified === false && r.gain_authorized === false && r.status === 'measured_only' &&
      fields(a,'status declared_evidence assumed_protocol repeat_quality warnings engine_verified ' +
        'hardware_verified parameter_change_verified programmatic_control_verified passes bits ' +
        'B_minus_A A2_minus_A repeat_control' +
        (studio ? ' mode declared_frames declared_seconds spectral_windows' : '')) &&
      a.declared_evidence === 'operator-attested' && plan.required_evidence === a.declared_evidence &&
      JSON.stringify(a.assumed_protocol) === JSON.stringify(plan.protocol) &&
      a.engine_verified === false && a.hardware_verified === false &&
      a.parameter_change_verified === false && a.programmatic_control_verified === false &&
      (!designer || (fields(c,'scope repeat_precision musical_match_verified verdict frames midi_sha256') &&
        c.scope === 'plan and repeat checks only' && c.musical_match_verified === false)) &&
      (studio ? a.mode === 'studio-one-383998/1' && a.declared_frames === 384000 &&
        a.declared_seconds === 8 && a.spectral_windows === 'complete-only' &&
        ['precision-scale numerical difference','unresolved shape or level variation'].includes(precision?.classification)
        : precision === null), 'Unexpected receipt provenance.');
    const shape = ['envelope','spectrum','time_frequency','stereo'];
    check(fields(a.passes,'A A2 B'), 'Missing pass details.');
    for (const k of ['A2','B']) {
      const delta = a[k+'_minus_A'], base = a.passes.A, pass = a.passes[k];
      check(fields(delta,'absolute_post_onset_level_db sustain_db peak_db onset_ms normalized') &&
        fields(delta.normalized,shape.join(' ')) && shape.every(key => range(delta.normalized[key],0,1)) &&
        delta.normalized.spectrum <= delta.normalized.time_frequency+1e-12 &&
        close(delta.normalized.stereo,Math.abs(pass.side_power_share-base.side_power_share)) &&
        range(delta.absolute_post_onset_level_db,0,69) &&
        close(delta.absolute_post_onset_level_db,Math.abs(pass.rms_dbfs-base.rms_dbfs),1e-8) &&
        range(delta.peak_db,-59,59) && close(delta.peak_db,pass.peak_dbfs-base.peak_dbfs,1e-8) &&
        range(delta.sustain_db,-59,59) && close(delta.sustain_db,pass.sustain_dbfs-base.sustain_dbfs,1e-8),
        k+' differences disagree with individual measurements.');
      check(count(delta.onset_ms,-20,20) && delta.onset_ms === pass.onset_ms-base.onset_ms,
        k+' onset must agree with the passes and be within 20 ms of A.');
      if (k === 'A2') check(Math.abs(delta.sustain_db) <= .5 &&
        Math.abs(pass.sustain_dbfs-base.sustain_dbfs) <= .5, 'Baseline repeat drift exceeds 0.5 dB.');
    }
    const changed = shape.filter(k => a.A2_minus_A.normalized[k] > 1e-10);
    const warnings = changed.length ? ['Baseline repeat differs in ' + changed.join(', ') +
      '. Review A2_minus_A before interpreting B. Repeatability is unverified.'] : [];
    check(a.repeat_quality === (changed.length ? 'indeterminate' : 'no_shape_delta_detected') &&
      JSON.stringify(a.warnings) === JSON.stringify(warnings),
      'Unexpected repeat assessment.');
    for (const pass of Object.values(a.passes)) {
      check(fields(pass,'rms_dbfs peak_dbfs crest_db attack90_ms tail_above_minus20_ms centroid_hz ' +
        'upper_harmonic_power_share side_power_share flags headroom_db sustain_dbfs preroll_dbfs ' +
        'onset_ms pcm_sha256 wav_sha256 source_sha256' +
        (studio ? ' actual_frames fact_frames actual_seconds final_block_frames onset_1pct_ms' : '')) &&
        Array.isArray(pass.flags) && ['pcm_sha256','wav_sha256','source_sha256'].every(k =>
          typeof pass[k] === 'string' && /^[a-f0-9]{64}$/.test(pass[k])), 'Unexpected pass details.');
      validatePass(pass,studio);
    }
    if (studio) validatePrecision(precision,a.passes);
  }
  function validateResult(result,s,designer,mode,digests) {
    check(fields(result,'receipt sha256 precision') && typeof result.receipt === 'string' &&
      result.receipt.length <= 65536 && typeof result.sha256 === 'string' &&
      /^[a-f0-9]{64}$/.test(result.sha256),'Unexpected comparison response.');
    // Count raw member names too. JSON.parse alone silently replaces duplicate keys.
    let members = 0;
    const r = JSON.parse(result.receipt,(_,value) => {
      if (value && typeof value === 'object' && !Array.isArray(value)) members += Object.keys(value).length;
      return value;
    });
    check(members === (result.receipt.match(/"\s*:/g) || []).length,'Duplicate receipt fields.');
    const a = r.analysis;
    evidence(r,s.plan,designer,mode,result.precision);
    check(JSON.stringify(r.plan) === JSON.stringify(s.plan) &&
      r.schema === (mode ? 'daw-studio-one-receipt/1' : 'daw-receipt/1') &&
      a.status === 'comparable' && a.repeat_control === 'measured' &&
      roles.every((k,i) => a.passes[k].source_sha256 === s.plan.prints[i].source_sha256 &&
        Number.isFinite(a.passes[k].peak_dbfs) && a.passes[k].peak_dbfs < -1) &&
      r.plan_sha256 === s.token && r.plan.job === s.plan.job && a.bits === 32 &&
      roles.every((k,i) => a.passes[k].wav_sha256 === digests[i]) &&
      ['pcm_sha256','wav_sha256'].every(key => new Set(roles.map(k => a.passes[k][key])).size === 3),'Unexpected receipt.');
    const matched = a.repeat_quality === 'no_shape_delta_detected' && !a.warnings.length &&
      (!mode || result.precision?.classification === 'precision-scale numerical difference');
    if (designer) check(r.comparison?.musical_match_verified === false &&
      r.comparison.repeat_precision === (mode ? result.precision.classification : null) &&
      r.comparison.frames === (mode ? 383998 : 384000) &&
      r.comparison.midi_sha256 === 'ad86f2fcd134df90bc572a642f0ee8911f787758341b61a949f5e15df8af8980' &&
      r.comparison.verdict === (matched ? 'matched' : 'needs-review'), 'Unexpected comparison verdict.');
    return {a,matched};
  }
  let pair, session, saved, first, epoch = 0;
  function reset(all) {
    epoch++;
    saved = null;
    el('save').disabled = true;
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
    pair = null;
    el('pair').hidden = true;
    el('manual').hidden = false;
    el('identities').textContent = '';
    el('heading').textContent = '1 · Choose your libraries';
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
    if (pair) {
      const [a,b] = pair;
      check(a.size === velvetRecipe.size && b.size === velvetRecipe.size &&
        await hash(a) === velvetRecipe.source && await hash(b) === velvetRecipe.output,
        'Preset mismatch. Clear session and review the original again.');
      return velvetRecipe.source + velvetRecipe.output;
    }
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
      if (pair) el('identities').textContent = '';
      const hashes = await sources();
      if (id !== epoch) return;
      const data = await send([bytes(hashes)]);
      if (id !== epoch) return;
      const {job,prints,protocol} = data.plan;
      check(fields(data.plan,'schema job required_evidence protocol channel bpm meter normalization dither offline prints') &&
        fields(protocol,'note velocity sustain_pedal start_ms end_ms duration_ms rate channels') &&
        data.plan.schema === 'daw-plan/1' && data.plan.required_evidence === 'operator-attested' &&
        data.plan.bpm === 120 && data.plan.channel === 1 && data.plan.meter === '4/4' &&
        data.plan.offline === true && data.plan.normalization === false && data.plan.dither === false &&
        protocol.note === 60 && protocol.velocity === 80 && protocol.sustain_pedal === false &&
        protocol.start_ms === 2000 && protocol.end_ms === 3000 && protocol.duration_ms === 8000 &&
        protocol.rate === 48000 && protocol.channels === 2 &&
        await hash(new Blob([JSON.stringify(data.plan)])) === data.token,
        'Unexpected Studio One settings or plan digest.');
      check(/^[a-f0-9]{32}$/.test(job) && /^[a-f0-9]{64}$/.test(data.token) &&
        prints.length === 3 && prints.every((p,i) => fields(p,'role file source_sha256') && p.role === roles[i] &&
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
      if (pair) el('identities').textContent = 'A / A2 · ' + pair[0].name + ' · ' + hashes.slice(0,64) +
        ' · B · ' + pair[1].name + ' · ' + hashes.slice(64);
      el('status').textContent = 'Plan ' + job.slice(0,8) + ' ready. Preparing again replaces this session.';
      el('guide').hidden = el('check').hidden = false;
    } catch (e) { if (id === epoch) el('status').textContent = e.message; }
    finally { if (id === epoch) el('prepare').disabled = false; }
  };
  el('midi').onclick = () => download('test-note.mid',bytes(session.midi),'audio/midi');
  el('plan').onclick = () => download(session.plan.job+'-plan.json', JSON.stringify({
    plan:session.plan,plan_sha256:session.token,instructions:[...(pair ? [el('load').textContent] : []),el('note').textContent,
      el('export').textContent,'Render A, fresh A2 and B in order using the exact print names.']
  },null,2),'application/json');
  el('save').onclick = () => {
    if (saved && session && !el('results').hidden)
      download(session.plan.job+'-receipt.json',saved,'application/json');
  };

  el('run').onclick = async () => {
    const id = ++epoch, s = session, status = el('feedback');
    el('results').hidden = true;
    saved = null;
    el('save').disabled = true;
    el('run').disabled = true;
    el('summary').textContent = '';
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
      check(await sources() === s.hashes,'Sources changed. Prepare again.');
      const digests = await Promise.all(waves.map(hash));
      const sizes = new DataView(new ArrayBuffer(12));
      waves.forEach((f,i) => sizes.setUint32(i*4,f.size));
      if (id !== epoch) return;
      const result = await send([bytes(s.hashes+s.plan.job+s.token),new Uint8Array([mode,pair ? 2 : 1]),sizes.buffer,...waves]);
      const {a,matched} = validateResult(result,s,!!pair,mode,digests);
      check(await hash(new Blob([result.receipt])) === result.sha256,'Unexpected receipt digest.');
      check((!first || first === result.sha256) && (!prior || await hash(prior) === result.sha256),
        'Receipt mismatch. Check the job and use its original exports.');
      if (id !== epoch) return;
      const db = n => (n>0?'+':'')+n.toFixed(5)+' dB';
      const verdict = !pair ? 'Measurement only · MIDI timing unverified' : matched ?
        'Matched · plan and repeat checks passed' : 'Needs review · baseline repeat differs';
      el('summary').textContent = [verdict,
        '48 kHz stereo float32 · ' + (mode ? '383,998' : '384,000') + ' frames · all sample peaks below −1 dBFS',
        'Operator-attested only. The digest checks file integrity. Source loading, freshness, MIDI execution and playability are unverified.',
        'Held level · B minus A   '+db(a.B_minus_A.sustain_db),
        'Baseline repeat · A2 minus A   '+db(a.A2_minus_A.sustain_db),
        'Repeat quality · '+a.repeat_quality.replaceAll('_',' '), ...a.warnings,
        result.precision?.classification || '', 'Positive values mean higher held RMS.'].filter(Boolean).join('\n');
      first = result.sha256;
      saved = result.receipt;
      el('save').disabled = false;
      status.textContent = prior ? 'Receipt matches the remeasured exports.' : 'Three exports measured twice.';
      el('results').hidden = false;
      el('results').focus();
    } catch (e) { if (id === epoch) status.textContent = 'Needs review · ' + e.message; }
    finally { if (id === epoch) el('run').disabled = false; }
  };

  // Keep an approved, immutable pair separate from the editable Y2L inputs.
  return (original,candidate) => {
    if (pair || session || el('prepare').disabled || el('a').files.length || el('b').files.length) return false;
    pair = Object.freeze([original,candidate]);
    el('manual').hidden = true;
    el('pair').hidden = false;
    el('heading').textContent = '1 · Velvet Relay EP comparison';
    document.querySelector('.nav-btn[data-view="sound-match"]').click();
    el('prepare').click();
    el('kit').scrollIntoView({block:'start'});
    return true;
  };
})();
