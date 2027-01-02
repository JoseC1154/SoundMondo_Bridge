// FILE: designer_lab.js
// Local WAV inspection, trim, session map and fixed planning examples.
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
  const tiles = [], cells=new Map();
  let chooseCell;
  for (const [strike, soft, loud] of bands) {
    const label = document.createElement('span');
    label.textContent = soft + '–' + loud;
    el('grid').append(label);
    for (const [root, low, high] of zones) {
      const tile = document.createElement('button');
      tile.type = 'button';
      const separator = document.createElement('i');
      separator.textContent = ' · ';
      tile.append(String(root),separator,String(strike));
      const description = 'Root ' + root + ' · strike ' + strike + ' • notes ' + low + '–' + high + ' · velocity ' + soft + '–' + loud;
      tile.setAttribute('aria-label', description);
      tile.onclick = () => {
        for (const b of tiles) b.setAttribute('aria-pressed', String(tile === b));
        for (const k of keys) k.classList.toggle('lit', +k.dataset.note === root);
        el('cell').textContent = description;
        chooseCell?.(tile,root,strike);
      };
      cells.set(tile,{root,velocity:strike,notes:[low,high],velocities:[soft,loud]});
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
  // Release labels of the executing scripts, independent of the server startup snapshot.
  const uiBuild='map-3', analyzerBuild='note-2', protocol='sk-note/1';
  const validation=el('validation') || document.createElement('p');
  if (!el('validation')) {
    validation.setAttribute('role','status');
    el('note').append(validation);
  }
  function version(status) {
    validation.textContent='Sample UI '+uiBuild+' · '+status+' · Git revision unknown here.';
  }
  const reload='Restart the updated local Bridge and reload this tab without cache.';
  const unavailable='Local analyzer unavailable. '+reload;
  const timeout='WAV analysis timed out after 15 seconds. Retry locally or use a shorter take.';
  const incompatible='Analyzer version or protocol mismatch. '+reload;
  const invalidReply='Incomplete analyzer response. '+reload;
  version('Analyzer unknown until a WAV check');
  function noteRequest() {
    version('Analyzer unknown · expecting '+protocol);
    return {sampleNote:true,protocol,requestId:crypto.randomUUID()};
  }
  const shape=(obj,keys,optional=[])=>obj && typeof obj==='object' && !Array.isArray(obj) &&
    keys.every(k=>Object.hasOwn(obj,k)) && Object.keys(obj).every(k=>keys.includes(k)||optional.includes(k));
  const pitchHz=x=>Number.isFinite(x) && x>=80 && x<=1400;
  const windows=span=>1+Math.ceil((span-4096)/2048);
  // Verify basic facts from the exact plain PCM used for assignment. Spectral
  // decisions remain the local worker's responsibility. Never modify the WAV.
  function pcmFacts(buffer,s,bins,mapCheck) {
    const v=new DataView(buffer), stride=s.channels*s.bits/8, size=stride*s.length;
    const u=i=>v.getUint16(i,true), d=i=>v.getUint32(i,true);
    if (buffer.byteLength!==44+size+(size&1) || d(0)!==0x46464952 || d(4)!==buffer.byteLength-8 ||
        d(8)!==0x45564157 || d(12)!==0x20746d66 || d(16)!==16 || u(20)!==1 ||
        u(22)!==s.channels || d(24)!==s.rate || d(28)!==stride*s.rate ||
        u(32)!==stride || u(34)!==s.bits || d(36)!==0x61746164 || d(40)!==size) return false;
    const peaks=new Float32Array(600), high=1-2**(1-s.bits);
    let first=s.length,end=0,energy=0,rails=0;
    for (let c=0;c<s.channels;c++) {
      let p=44+c*s.bits/8;
      for (let i=0;i<s.length;i++,p+=stride) {
        const x=s.bits===16?v.getInt16(p,true)/32768:(u(p)+65536*v.getInt8(p+2))/8388608;
        const bin=Math.floor(i*600/s.length);
        peaks[bin]=Math.max(peaks[bin],Math.abs(x));
        energy+=x*x;
        if (x<=-1 || x>=high) rails++;
        if (Math.abs(x)>.001) { first=Math.min(i,first); end=Math.max(i+1,end); }
      }
    }
    const span=end-first,a=s.longAdvice;
    return rails===s.rails && Math.sqrt(energy/(s.length*s.channels))===s.rms &&
      peaks.every((p,i)=>p===bins[i]) && !!s.tooLong===(windows(span)>48) &&
      !!s.overBudget===(!!s.tooLong && s.length>(mapCheck?30:20)*s.rate) &&
      (s.hz===null || span-1>=.6*s.rate) && (!a || (a.first===first && a.end===end));
  }
  function evidence(data,req,input) {
    const {sample:s,review:r,peaks,original}=data;
    if (!shape(data,['requestId','protocol','analyzer','sample','peaks','original'],['review']) ||
        !shape(s,['rate','channels','bits','length','peak','rms','rails','hz'],
          ['tooLong','overBudget','longAdvice','quietMarker','markerHint']) ||
        ![16,24,32].includes(s.bits) || ![44100,48000].includes(s.rate) || ![1,2].includes(s.channels) ||
        !Number.isInteger(s.length) || s.length<s.rate/5 || s.length>60*s.rate ||
        !Number.isInteger(s.rails) || s.rails<0 || s.rails>s.length*s.channels ||
        ![s.peak,s.rms].every(v=>Number.isFinite(v) && v>=0) || s.peak>(s.bits===32?8:1) ||
        s.rms>s.peak*(1+1e-9) || s.rms<s.peak/Math.sqrt(s.length*s.channels)*(1-1e-9) ||
        !ArrayBuffer.isView(peaks) || Object.prototype.toString.call(peaks)!=='[object Float32Array]' ||
        peaks.length!==600 || !peaks.every(x=>Number.isFinite(x) && x>=0) || Math.max(...peaks)!==s.peak)
      return false;
    const size=s.length*s.channels*s.bits/8;
    const plain=(s.bits===16 || (s.bits===24 && s.length<=30*s.rate)) && input.size===44+size+(size&1);
    if (input.size<44+size+(size&1) || (plain ?
        Object.prototype.toString.call(original)!=='[object ArrayBuffer]' || original.byteLength!==input.size :
        original!==null)) return false;
    const {quietMarker:q,markerHint:m,longAdvice:a}=s;
    if (('tooLong' in s && s.tooLong!==true) || ('overBudget' in s && (!s.tooLong || s.overBudget!==true)) ||
        (s.hz!==null && (!pitchHz(s.hz) || s.tooLong)) ||
        ((s.hz || a || r) && (s.rails || s.rms<.001 || s.overBudget || s.length<.6*s.rate)) ||
        ('review' in data)!==!!(req.reviewNote && !s.hz && !a)) return false;
    if ('review' in data && r!==null && (!shape(r,['hz','start','end']) || q || r.hz<120 ||
        r.hz>550 || !Number.isFinite(r.hz) || !Number.isInteger(r.start) || !Number.isInteger(r.end) ||
        r.start<0 || r.end>s.length || r.end-r.start<.6*s.rate || s.length<s.rate || s.length>6*s.rate))
      return false;
    if ('longAdvice' in s && (!shape(a,['hz','first','end','count']) || !s.tooLong || !pitchHz(a.hz) ||
        !Number.isInteger(a.first) || !Number.isInteger(a.end) || a.first<0 || a.end>s.length ||
        a.count!==windows(a.end-a.first) || a.count<=48)) return false;
    if ('markerHint' in s || 'quietMarker' in s) {
      if (!req.mapCheck || !plain || s.length!==55125 || s.rate!==44100 || s.channels!==2 ||
          s.rails || s.peak<=.001 || s.peak>=.999 || s.tooLong) return false;
      if ('quietMarker' in s && (!shape(q,['hz','contrastDb']) || s.hz!==null || s.bits!==24 ||
          s.rms>=.001 || !Number.isInteger(q.contrastDb) || q.contrastDb<42 || q.contrastDb>138)) return false;
      const hz=q?q.hz:s.hz;
      if (!pitchHz(hz)) return false;
      const note=69+12*Math.log2(hz/440), root=Math.round(note);
      if (![48,60,72].includes(root) || Math.abs(note-root)>.03 ||
          ('markerHint' in s && (!shape(m,['root','strike','layout']) || q || m.root!==root ||
            ![40,80,120].includes(m.strike) || !['mono','stereo'].includes(m.layout)))) return false;
    }
    return !plain || pcmFacts(original,s,peaks,req.mapCheck);
  }
  function replyIssue(data,req,input) {
    if (data?.protocol!==protocol || data.analyzer!==analyzerBuild) {
      version('Analyzer unknown or incompatible · expected '+analyzerBuild+' / '+protocol);
      return incompatible;
    }
    if (data.requestId!==req.requestId) {
      version('Analyzer unknown · stale reply');
      return 'Stale analyzer reply. '+reload;
    }
    const s=data.sample;
    if (typeof data.error==='string' && !s && !data.original) {
      version('Analyzer '+analyzerBuild+' · '+protocol+' compatible');
      // Do not display arbitrary error strings, file paths or stack traces.
      const known=['Invalid WAV structure.','Use mono or stereo PCM16, PCM24 or float32 at 44.1 or 48 kHz.',
        'Choose a WAV lasting 0.2 to 60 seconds.','Invalid float samples or extreme overload.','Select the file again.'];
      return known.includes(data.error) ? data.error : 'Analyzer failed. Check the WAV format and retry.';
    }
    let valid=false;
    try { valid=evidence(data,req,input); } catch { /* malformed structured clone */ }
    if (!valid) {
      version('Analyzer unknown · invalid reply');
      return invalidReply;
    }
    version('Analyzer '+analyzerBuild+' · '+protocol+' compatible');
    return '';
  }
  let job, timer, edit;
  const trim=el('trim'), start=el('start'), end=el('end'), save=el('save');
  const wave=el('wave'), ctx=wave.getContext('2d');
  let trimURL=null, trimTimer;
  function revokeTrim() {
    clearTimeout(trimTimer);
    if (trimURL) URL.revokeObjectURL(trimURL);
    trimURL=null;
  }
  // Optional sustain review uses the current immutable analysis snapshot only.
  const loopRun=el('loop-run'), loopClear=el('loop-clear'), choice=el('loop-choice');
  const loopStatus=el('loop-status'), loopSave=el('loop-save');
  let pendingLoop=null, loopReview=null, loopURL=null, loopTimer;
  const reasons={
    clipped_or_near_rail:'Possible clipping anywhere in the file.',
    quiet_or_silent:'A channel is too quiet.', dc_or_unstable:'Offset or uneven waveform.',
    sharp_transient:'A sharp change interrupts the sustain.',
    decay_or_unsteady:'The sound fades or swells too much.',
    weak_periodicity:'No clear repeating cycle.',
    transient_or_unstable_period:'The cycle changes during the selection.',
    phase_or_channel_disagreement:'Left and right do not follow each other closely enough.',
    period_disagreement:'The channel cycles differ.', no_common_seam:'No close join across all channels.'
  };
  function releaseLoopURL() {
    clearTimeout(loopTimer);
    if(loopURL) URL.revokeObjectURL(loopURL);
    loopURL=null;
  }
  function suitable(range) {
    return range && edit.sample.length<=30*edit.sample.rate &&
      range.b-range.a>=.6*edit.sample.rate && range.b-range.a<=4*edit.sample.rate;
  }
  function resetLoop() {
    releaseLoopURL();
    if(pendingLoop) {
      clearTimeout(pendingLoop.timer);
      pendingLoop.worker.terminate();
    }
    pendingLoop=loopReview=null;
    loopRun.disabled=loopClear.disabled=loopSave.disabled=choice.disabled=true;
    choice.replaceChildren(new Option('Choose a join',''));
    choice.value='';
    loopStatus.textContent='';
  }
  function currentLoop(op) {
    const r=selection();
    return op && op.edit===edit && suitable(r) && r.a===op.a && r.b===op.b;
  }
  function selectedJoin() {
    if(!currentLoop(loopReview) || !/^[0-2]$/.test(choice.value)) return null;
    return loopReview.result.candidates[Number(choice.value)];
  }
  loopClear.onclick=()=>{
    paint();
    loopStatus.textContent='Review cleared. Original and map unchanged.';
    loopRun.focus();
  };
  loopRun.onclick=event=>{
    const r=selection();
    if(!event.isTrusted || !suitable(r) || pendingLoop || loopRun.disabled) return;
    const hadFocus=document.activeElement===loopRun;
    resetLoop();
    draw(r);
    loopClear.disabled=false;
    if(hadFocus) loopClear.focus();
    loopStatus.textContent='Comparing cycles locally…';
    try {
      const worker=new Worker('/reference_worker.js');
      const op=pendingLoop={edit,worker,...r};
      const finish=result=>{
        if(pendingLoop!==op) return;
        if(!currentLoop(op)) return resetLoop();
        clearTimeout(op.timer);
        worker.terminate();
        pendingLoop=null;
        loopRun.disabled=false;
        if(!result) {
          loopStatus.textContent='Review unavailable. Check the original WAV format and try a shorter range.';
          return;
        }
        if(result.status!=='review_only') {
          loopStatus.textContent='No suggestion. '+result.reasons.map(k=>reasons[k]).join(' ')+
            ' Try a steadier range or keep the sound as a one-shot.';
          return;
        }
        loopReview={edit,...r,result};
        result.candidates.forEach((c,i)=>choice.add(new Option(
          'Join '+(i+1)+' · '+c.start+' → '+c.end_exclusive+' frames',String(i))));
        choice.disabled=false;
        loopStatus.textContent='Choose a join to compare the original waveform at both points.';
      };
      op.timer=setTimeout(()=>finish(null),15000);
      worker.onmessage=e=>finish(e.data.loop);
      worker.onerror=worker.onmessageerror=()=>finish(null);
      // No transfer list. Trim and map continue to own their source bytes.
      worker.postMessage({loopReview:true,original:edit.original,start:r.a,stop:r.b});
    } catch {
      paint();
      loopStatus.textContent='Local worker unavailable.';
    }
  };
  choice.onchange=()=>{
    releaseLoopURL();
    if(!currentLoop(loopReview)) return paint();
    const c=selectedJoin(), rate=edit.sample.rate;
    loopSave.disabled=!c;
    draw(selection(),c);
    if(!c) {
      loopStatus.textContent='Choose a join to inspect.';
      return;
    }
    const time=n=>(n/rate).toFixed(5)+' s';
    loopStatus.textContent=[
      'Proposed only · mint lines on the original · start '+c.start+' ('+time(c.start)+
      '), end '+c.end_exclusive+' excluded ('+time(c.end_exclusive)+').',
      'Repeat length '+time(c.end_exclusive-c.start)+'. Smaller differences mean a closer join.',
      ...c.channels.map((row,i)=>(c.channels.length===1?'Mono':i?'Right':'Left')+
        ' · neighborhood error '+(100*row.relative_error).toFixed(3)+'% · jump '+
        (100*Math.abs(row.wrap_step_fs)).toFixed(3)+'% of full scale · difference from natural continuation '+
        (100*Math.abs(row.value_error_fs)).toFixed(3)+'% of full scale.'),
      ...(c.channels.some(row=>Math.abs(row.value_error_fs)>.001)?
        ['There is a step away from the natural waveform. Listen for a click.']:[]),
      'Unverified by ear. No audio changed.'
    ].join('\n');
  };
  loopSave.onclick=event=>{
    if(!event.isTrusted || loopSave.disabled || !selectedJoin()) return;
    releaseLoopURL();
    const metadata={...loopReview.result,selected_index:Number(choice.value),scope:'untrusted advisory only'};
    const link=document.createElement('a');
    loopURL=URL.createObjectURL(new Blob([JSON.stringify(metadata)],{type:'application/json'}));
    try {
      link.href=loopURL;
      link.download='Loop-review-'+crypto.randomUUID()+'.json';
      link.click();
    } finally { loopTimer=setTimeout(releaseLoopURL,1000); }
  };
  function forgetTrim() {
    resetLoop();
    revokeTrim();
    edit=null;
    trim.hidden=el('range').hidden=save.disabled=true;
    start.value=end.value='';
    el('bands').replaceChildren();
    trim.querySelector('details').open=false;
    el('span').textContent=el('limit').textContent='';
    ctx.clearRect(0,0,wave.width,wave.height);
  }
  function selection() {
    if (!edit || ![16,24].includes(edit.sample.bits) || !edit.original || !rights.checked || job || run.disabled ||
        file.files[0]!==edit.selected || root.value!==edit.expected ||
        trim.closest('[hidden]') || ![start,end].every(i=>/^[0-9]{1,7}$/.test(i.value))) return null;
    const {length,rate}=edit.sample;
    const a=Number(start.value), b=Number(end.value);
    if (b>length || b-a<rate/5) return null;
    return {a,b};
  }
  function paint() {
    resetLoop();
    revokeTrim();
    if (!edit) return;
    const {length,rate}=edit.sample, range=selection();
    save.disabled=!range || range.b-range.a===length;
    const seconds=n=>(n/rate).toFixed(5)+' s';
    el('span').textContent=range ?
      seconds(range.a)+' → '+seconds(range.b)+' · '+(range.b-range.a)+' frames · '+
      seconds(range.b-range.a)+(save.disabled?' · Shorten the range to download.':'') :
      'Use whole frame numbers within the file and keep at least '+rate/5+' frames.';
    loopRun.disabled=!suitable(range);
    if(loopRun.disabled) loopStatus.textContent=length>30*rate ?
      'Use a WAV up to 30 seconds.' : 'Select 0.6 to 4 seconds above.';
    draw(range);
  }
  function draw(range,join) {
    const {length}=edit.sample;
    ctx.clearRect(0,0,wave.width,wave.height);
    edit.peaks.forEach((v,i)=>{
      ctx.fillStyle=range && i*length<range.b*600 && (i+1)*length>range.a*600 ? '#ff98c0' : '#a297ac';
      const h=Math.min(80,v*80);
      ctx.fillRect(i*2,80-h,2,2*h);
    });
    if (range) {
      ctx.fillStyle='#fff';
      for (const n of [range.a,range.b]) ctx.fillRect(Math.min(1198,Math.floor(n*1200/length)),0,2,160);
    }
    if(join) {
      ctx.fillStyle='#60ffd1';
      for(const n of [join.start,join.end_exclusive])
        ctx.fillRect(Math.min(1197,Math.floor(n*1200/length)),0,3,160);
    }
  }
  function fullRange() {
    if (!edit) return;
    start.value='0';
    end.value=String(edit.sample.length);
    paint();
  }
  function showTrim(data,selected,expected) {
    const {sample,peaks,original}=data;
    if (!sample || !peaks) return;
    edit={sample,peaks,original,selected,expected,reviewOnly:!!data.review};
    trim.hidden=false;
    const {length,rate}=sample;
    for (let i=0;i<10;i++) {
      const peak=Math.max(...peaks.subarray(i*60,i*60+60));
      const line=document.createElement('div');
      const boundary=j=>(Math.ceil(length*j/10)/rate).toFixed(3);
      line.textContent=boundary(i)+'–'+boundary(i+1)+' s · '+
        (peak ? (20*Math.log10(peak)).toFixed(2)+' dBFS' : 'silence');
      el('bands').append(line);
    }
    el('range').hidden=!original;
    el('limit').textContent=original ?
      'PCM'+sample.bits+' · frames 0 to '+length+' · keep at least 0.2 s. Enter new boundaries below.' :
      'Analysis only. Trimming requires a plain 44-byte WAV header and PCM16 or PCM24 (up to 30 s for PCM24).';
    fullRange();
    refreshMap();
  }
  start.oninput=end.oninput=paint;
  el('full').onclick=fullRange;
  // Copy complete interleaved frames from the same validated snapshot as the graph.
  function trimPCM({original,sample},a,b) {
    const stride=sample.channels*(sample.bits/8), size=(b-a)*stride;
    // Copy only the header in JS. Blob snapshots the selected byte view.
    const header=new DataView(original.slice(0,44));
    header.setUint32(4,36+size+(size&1),true);
    header.setUint32(40,size,true);
    const frames=new Uint8Array(original,44+a*stride,size);
    // Odd mono PCM24 requires one new zero byte outside the data chunk.
    return new Blob([header,frames,new Uint8Array(size&1)],{type:'audio/wav'});
  }
  save.onclick=event=>{
    const range=selection();
    if (!event.isTrusted || !range || range.b-range.a===edit.sample.length) return;
    const {a,b}=range;
    revokeTrim();
    const link=document.createElement('a');
    trimURL=URL.createObjectURL(trimPCM(edit,a,b));
    try {
      link.href=trimURL;
      link.download='Sample-Trim-'+a+'-'+b+'-'+crypto.randomUUID()+'.wav';
      link.click();
    } finally { trimTimer=setTimeout(revokeTrim,1000); }
  };
  file.addEventListener('cancel',discard);
  function reset(message) {
    forgetTrim();
    deselect();
    refreshMap();
    clearTimeout(timer);
    if (job) job.terminate();
    job=null;
    buttonsState();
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
  function describe(s,expected,review) {
    const db=x=>x ? (20*Math.log10(x)).toFixed(2) : '−∞';
    const lines=[
      (s.bits===32?'Float32':'PCM'+s.bits)+' · '+s.rate+' Hz · '+(s.channels===1?'Mono':'Stereo')+
        ' · '+(s.length/s.rate).toFixed(3)+' s · '+s.length+' frames',
      'Whole file · peak '+db(s.peak)+' dBFS · RMS '+db(s.rms)+' dBFS',
      s.rails ? 'Possible clipping · '+s.rails+' samples at or beyond full scale.' :
        !s.peak ? 'Digital silence.' : s.rms<.001 ? 'Very quiet · below −60 dBFS RMS.' : 'No full-scale samples detected.'
    ];
    if (s.quietMarker) {
      lines.push('Manual review only · quiet diagnostic pattern near '+s.quietMarker.hz.toFixed(2)+
        ' Hz. Body at least '+s.quietMarker.contrastDb+' dB above the quiet margins. Below the level floor. Assignment blocked.');
    } else if (review) {
      const midi=69+12*Math.log2(review.hz/440);
      lines.push('Manual review only · possible '+review.hz.toFixed(2)+' Hz · nearest MIDI '+Math.round(midi)+
        '. Harmonic balance varies. Pitch unverified. Assignment blocked.');
      if (expected!=='' && Math.abs(midi-Number(expected))>.35)
        lines.push('Check the declared root. It differs from this estimate.');
      lines.push('Check the octave by ear. Inspect the steady section near '+
        (review.start/s.rate).toFixed(2)+'–'+(review.end/s.rate).toFixed(2)+
        ' s. Reanalyze a separate dry take before assigning. Quiet margins and brief changes may be missed.');
    } else if (s.longAdvice) {
      const a=s.longAdvice;
      lines.push('Pitch hint only · '+a.hz.toFixed(2)+' Hz across '+a.count+' overlapping windows ('+
        (a.first/s.rate).toFixed(4)+'–'+(a.end/s.rate).toFixed(4)+' s). Quiet margins at or below −60 dBFS peak are unverified. Brief changes or octave errors can escape detection. No root or velocity verified. Mapping requires a separate root check.');
    } else if (s.overBudget) lines.push('Pitch withheld. Try a shorter WAV or declare a map root before analysis for up to 30 seconds.');
    else if (s.tooLong) lines.push('Pitch withheld. No continuous, reliable pitch across the active span.');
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
    if (s.markerHint) lines.push('Diagnostic pitch hint · two marked dips matched. Check the original and strike. No source or routing verified.');
    if (!s.quietMarker && !s.hz && !s.longAdvice && !review && !s.overBudget)
      lines.push('Below 80 Hz is outside the pitch check. Map roots are MIDI 48, 60 and 72.');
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
      const req={...noteRequest(),reviewNote:true,mapCheck:['48','60','72'].includes(expected)}, worker=job=new Worker('/reference_worker.js');
      buttonsState();
      const finish=(message,data)=>{
        if (worker!==job) return;
        if (message===timeout || message===unavailable) version('Analyzer unknown · no reply');
        if (!rights.checked || selected!==file.files[0] || root.value!==expected) return discard();
        reset(message);
        if (data) showTrim(data,selected,expected);
      };
      timer=setTimeout(()=>finish(timeout),15000);
      const selectedBytes=selected.arrayBuffer().catch(()=>null);
      let received=false;
      worker.onmessage=async ({data})=>{
        if (received || worker!==job) return;
        received=true;
        const bytes=await selectedBytes;
        if (worker!==job) return;
        const issue=replyIssue(data,req,selected);
        if (issue) return finish(issue);
        if (data.original && (!bytes || !sameBytes(bytes,data.original)))
          return finish('WAV bytes changed during analysis. Select the original again.');
        finish(describe(data.sample,expected,data.review),data);
      };
      worker.onerror=worker.onmessageerror=()=>finish(unavailable);
      worker.postMessage({...req,file:selected});
    } catch { reset(unavailable); }
  };
  // Each assigned entry references the transferred analysis snapshot directly.
  const mapLimit=64*1024*1024;
  const pitch=s=>s.hz ?? s.longAdvice?.hz;
  // Format already matches. Exclude header and any mono PCM24 RIFF pad.
  function duplicate(a,b) {
    if (a.sample.length!==b.sample.length) return false;
    const size=a.sample.length*a.sample.channels*a.sample.bits/8;
    const x=new Uint8Array(a.original,44,size), y=new Uint8Array(b.original,44,size);
    for (let i=0;i<size;i++) if (x[i]!==y[i]) return false;
    return true;
  }
  let slots=new Map();
  const attest=el('attest'), assign=el('assign');
  let target=null;
  const bytes=n=>n.toLocaleString('en-US')+' bytes';
  function summary({name,sample:s}) {
    const level=x=>(20*Math.log10(x)).toFixed(2);
    return name+' · PCM'+s.bits+' · '+s.rate+' Hz · '+(s.channels===1?'mono':'stereo')+
      ' · '+(s.length/s.rate).toFixed(3)+' s · '+s.length+' frames · pitch hint '+pitch(s).toFixed(2)+' Hz · peak '+
      level(s.peak)+' dBFS · RMS '+level(s.rms)+' dBFS · no full-scale samples';
  }
  function blockReason() {
    if (!target) return 'Select a tile to inspect or assign it.';
    if (!edit || job || !rights.checked || edit.selected!==file.files[0] ||
        edit.expected!==root.value || lab.closest('[hidden]') || el('map').hidden)
      return 'Analyze an authorized WAV above, then select its tile.';
    return assignmentError(edit,target,slots);
  }
  function assignmentError(entryToCheck,target,map) {
    const {original,sample:s,expected}=entryToCheck;
    if (s.length>30*s.rate) return 'Use a note up to 30 seconds.';
    if ((s.bits===24 || s.length>2*s.rate) && !['48','60','72'].includes(expected))
      return 'For PCM24 or notes over 2 seconds, declare root 48, 60 or 72 above and analyze again. Otherwise use plain PCM16 up to 2 seconds.';
    if (!original || ![16,24].includes(s.bits)) return 'Use a plain PCM16 or PCM24 WAV without extra chunks.';
    const hz=pitch(s);
    if (s.rails) return 'No reliable level. Possible clipping. Check the original recording.';
    if (s.quietMarker || s.rms<.001) return 'No reliable level. Silent or below −60 dBFS RMS. Check the source.';
    if (!Number.isFinite(hz) || hz<=0)
      return 'No reliable pitch. Check the clean, steady portion of this note and its octave.';
    if (expected!=='' && Number(expected)!==target.root)
      return 'Expected MIDI root differs from this tile. Check the root above.';
    if (Math.abs(1200*Math.log2(hz/440)-100*(target.root-69))>35)
      return 'Estimated pitch is outside ±35 cents of this root. Check the note.';
    if (s.markerHint && (s.markerHint.root!==target.root ||
        s.markerHint.strike!==(target.strike ?? target.velocity)))
      return 'Diagnostic pattern differs from this tile. Check the root and strike.';
    let total=original.byteLength;
    for (const [tile,entry] of map) {
      if (entry.sample.rate!==s.rate || entry.sample.channels!==s.channels || entry.sample.bits!==s.bits)
        return 'Match the sample rate, channel count and bit depth, or clear the map first.';
      if (tile!==target.tile) total+=entry.original.byteLength;
      if (total>mapLimit) return '64 MiB session limit. Remove a note or use a shorter take.';
      if (duplicate(entryToCheck,entry))
        return 'Identical PCM already assigned. Choose a distinct recording.';
    }
    return '';
  }
  function deselect() {
    target=null;
    for (const tile of tiles) tile.setAttribute('aria-pressed','false');
    for (const key of keys) key.classList.remove('lit');
    el('cell').textContent='Choose a root and strike below the recording check.';
  }
  function refreshMap() {
    cancelProject();
    exportStatus.textContent='';
    attest.checked=false;
    assign.disabled=true;
    let total=0, pcm=0;
    for (const tile of tiles) {
      const entry=slots.get(tile);
      tile.classList.toggle('filled',!!entry);
      if (entry) {
        total+=entry.original.byteLength;
        pcm+=entry.sample.length*entry.sample.channels*entry.sample.bits/8;
      }
      tile.setAttribute('aria-description',entry?'Assigned':'Missing');
    }
    el('total').textContent=slots.size+'/9 filled · '+(9-slots.size)+' missing · '+
      bytes(total)+' WAV · '+bytes(pcm)+' raw PCM · '+bytes(mapLimit-total)+' available. '+
      (slots.size===9?'Ready for mapping review only. Verify each take by ear.':'Map incomplete.');
    profile.value='mono';
    placement.value='local-linux-preview';
    showFit();
    el('fingerprint').textContent=slots.size===9 ? 'Download the portable ZIP to see its SHA-256.' : '';
    const current=target && slots.get(target.tile);
    el('stored').textContent=current?'Assigned · '+summary(current):target?'Empty slot.':'';
    el('remove').hidden=!current;
    el('empty').disabled=!slots.size;
    const assigned=current && current.original===edit?.original;
    const reason=assigned ? 'Saved in this session. Analyze another recording above to continue.' : blockReason();
    attest.parentElement.hidden=!!reason;
    assign.hidden=!!reason;
    attest.disabled=!!reason;
    assign.textContent=current?'Replace with original':'Assign original';
    el('candidate').textContent=edit?.reviewOnly && target && reason
      ? 'Manual review only. This take cannot be assigned. Check the pitch report above.'
      : reason || 'Incoming · '+summary({name:edit.selected.name,sample:edit.sample});
    el('declaration').textContent=reason?'Select an eligible recording to confirm.':
      'I authorize '+(current?'replacing this slot with':'assigning')+' this original at MIDI '+
      target.root+', strike '+target.strike+'.';
  }
  chooseCell=(tile,root,strike)=>{
    target={tile,root,strike};
    refreshMap();
  };
  attest.onchange=()=>{ assign.disabled=!attest.checked || !!blockReason(); };
  assign.onclick=event=>{
    if (!event.isTrusted || !attest.checked || assign.disabled || blockReason()) return;
    slots.set(target.tile,{expected:edit.expected,name:edit.selected.name.slice(0,255),sample:edit.sample,original:edit.original});
    refreshMap();
    target.tile.focus();
  };
  el('remove').onclick=event=>{
    if (!event.isTrusted || !target || !slots.has(target.tile)) return;
    slots.delete(target.tile);
    refreshMap();
    target.tile.focus();
  };
  el('empty').onclick=event=>{
    if (event.isTrusted && slots.size && confirm('Remove every note from the session map? Your files stay unchanged.')) {
      slots.clear();
      deselect();
      refreshMap();
      tiles[4].focus();
    }
  };
  function closeSession() {
    clearProject();
    slots.clear();
    discard();
  }
  el('session').hidden=false;
  const observer=new MutationObserver(()=>{ if (el('map').hidden || lab.closest('[hidden]')) closeSession(); });
  for (const panel of [el('map'),lab.closest('.view')]) observer.observe(panel,{attributeFilter:['hidden']});
  window.addEventListener('pagehide',closeSession);
  // Local metadata only. Rebuild the canonical document from fresh worker
  // results before committing a replacement. No manifest-supplied paths.
  const project=el('json'), wavs=el('wavs'), consent=el('consent');
  const resume=el('resume'), download=el('export'), progress=el('progress');
  const portable=el('zip'), exportStatus=el('zip-status');
  const profile=el('profile'), placement=el('placement'), checkMap=el('check-map');
  const result=el('check-result'), approve=el('approve'), remote=el('remote'), simulate=el('simulate');
  let operation=null, review=null, expiry;
  const fixturePins={
    mono:['6e77fe4cf8daa480164e785bcaa8173409f55b604a8354588c1fbd133716e2e4',
          '4584592361709141c3a13ab0cf969d9b8f6bf42d3c1b7a508c42feb905ef902d',801795],
    stereo:['ccbe262c0f1f1f6e4f5a4cd8d069e551aa988ba221aeb50348e7550f03effce7',
            '83a3d519a9505a3a0ffb0760daac4e6dc4e8ae097b94c37e9d97f874a77025c8',1596207]
  };
  const exchange=el('exchange'), request=el('request'), info=el('request-info');
  const receipt=el('receipt'), library=el('library'), ticket=el('ticket');
  const compare=el('compare'), comparison=el('comparison');
  let pending=null, revision=0;
  function resetComparison() {
    revision++;
    comparison.textContent='';
  }
  ticket.oninput=receipt.onchange=library.onchange=resetComparison;
  function resetExchange() {
    pending=null;
    resetComparison();
    exchange.hidden=el('return').hidden=true;
    request.hidden=request.disabled=false;
    ticket.value=receipt.value=library.value=info.textContent=el('command').textContent='';
  }
  function pinned() {
    return currentReview() && review.worker==='local-linux-preview' &&
      review.hash===fixturePins[review.profile][0];
  }
  request.onclick=async event=>{
    if (!event.isTrusted || !pinned() || request.disabled || request.hidden) return;
    const active=review, issued=Date.now();
    request.disabled=true;
    try {
      const doc={schema:'sk-diagnostic-request/1',id:crypto.randomUUID(),profile:active.profile,
        capability:active.capability,worker:active.worker,archive_sha256:active.hash,
        destination:'separate-private-X7L/no-overwrite/no-install',output:'SK_Nine.X7L',
        expected_sha256:fixturePins[active.profile][1],issued_ms:issued,expires_ms:issued+600000,
        execution_authorized:false};
      const hash=await checksum(doc);
      if (active!==review || !pinned()) return;
      const link=document.createElement('a');
      link.download=doc.id+'.json';
      const url=URL.createObjectURL(new Blob([canonical(doc)],{type:'application/json'}));
      try { link.href=url; link.click(); }
      finally { setTimeout(()=>URL.revokeObjectURL(url),1000); }
      if (active!==review || !pinned()) return;
      clearReview('Keep this map open. Changing it clears this check. No execution approved.');
      pending={doc,hash};
      exchange.hidden=el('return').hidden=false;
      request.hidden=true;
      info.textContent=doc.profile+' · approve before '+new Date(doc.expires_ms).toISOString()+
        ' · request SHA-256 '+hash+'. Place the downloaded JSON in the prepared private Linux kit. '+
        'From the trusted checkout run the command below. Check this digest before approving. '+
        'Return the files and comparison ticket from the same successful run.';
      el('command').textContent='python3 -B -m experiments.sample_kitchen.diagnostic_exchange '+link.download;
    } catch {
      if (active===review) info.textContent='Could not prepare the diagnostic request.';
    } finally {
      if (active===review) request.disabled=false;
    }
  };
  compare.onclick=async event=>{
    if (!event.isTrusted || !pending || compare.disabled) return;
    const {doc,hash}=pending, rev=++revision, code=ticket.value;
    const meta=receipt.files[0], output=library.files[0];
    const current=()=>rev===revision && pending?.doc===doc && ticket.value===code &&
      meta===receipt.files[0] && output===library.files[0] && !lab.closest('[hidden]') && !el('map').hidden;
    compare.disabled=true;
    comparison.textContent='Checking local bytes…';
    try {
      const size=fixturePins[doc.profile][2];
      verify(/^[a-f0-9]{64}$/.test(code) && meta && meta.size>0 && meta.size<=4096 &&
        output && output.size===size);
      const raw=await meta.arrayBuffer();
      verify(current() && await digest(raw)===code);
      const text=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(raw);
      const id=JSON.parse(text).ticket;
      verify(typeof id==='string' && /^[a-f0-9]{64}$/.test(id) &&
        text===canonical({schema:'sk-diagnostic-receipt/1',request_sha256:hash,ticket:id,
          profile:doc.profile,destination:doc.destination,output:doc.output,sha256:doc.expected_sha256,
          bytes:size,playback_verified:false}));
      verify(current() && await digest(await output.arrayBuffer())===doc.expected_sha256);
      if (current()) comparison.textContent='Receipt and pinned library bytes match this request. Origin, freshness and playback are unverified.';
    } catch {
      if (current()) comparison.textContent='No verified byte match. Check the terminal ticket, receipt and library for this request.';
    } finally { compare.disabled=false; }
  };
  function clearReview(message='') {
    resetExchange();
    clearTimeout(expiry);
    review=null;
    approve.checked=remote.checked=false;
    simulate.disabled=el('rehearsal').hidden=true;
    result.textContent=message;
  }
  function fitError() {
    if (slots.size!==9) return 'Save a partial JSON project. Fill all nine slots for portable export and review.';
    const entries=[...slots.values()];
    const wrong=test=>entries.some(({sample})=>test(sample));
    if (wrong(s=>s.bits!==16 || s.rate!==44100))
      return 'Portable SFZ export only. The converter reduces PCM24 to 16 bits and resamples 48 kHz to 44.1 kHz. Your originals stay unchanged.';
    if (!['mono','stereo'].includes(profile.value) ||
        !['local-linux-preview','remote-linux-preview'].includes(placement.value)) return 'Choose a supported profile and placement.';
    const channels=profile.value==='stereo'?2:1;
    if (wrong(s=>s.channels!==channels)) return 'Portable SFZ export only with this profile. Select the matching mono or stereo profile to review.';
    if (entries.some(({sample:s,original})=>s.length*channels*2>2646000 ||
        original.byteLength!==44+s.length*channels*2))
      return 'Portable SFZ export only. Use plain WAVs up to 15 seconds stereo or 30 seconds mono.';
    return '';
  }
  function showFit() {
    el('fit').textContent=fitError() || 'Format fits the experimental 44.1 kHz '+profile.value+
      ' PCM16 profile. Check originals before rehearsal.';
    buttonsState();
  }
  profile.onchange=placement.onchange=()=>{
    if (operation?.preview) operation.cancelled=true;
    clearReview();
    showFit();
  };
  function currentReview() {
    return review && performance.now()<review.deadline && review.profile===profile.value &&
      review.worker===placement.value && !fitError() && !lab.closest('[hidden]') && !el('map').hidden;
  }
  approve.onchange=remote.onchange=()=>{
    simulate.disabled=!(currentReview() && approve.checked &&
      remote.checked===(review.worker==='remote-linux-preview'));
  };
  simulate.onclick=event=>{
    if (!event.isTrusted || !currentReview() || simulate.disabled || !approve.checked ||
        remote.checked!==(review.worker==='remote-linux-preview')) return;
    clearReview('Approval rehearsed once. Nothing sent, converted or installed.');
  };
  el('revoke').onclick=()=>clearReview('Review cancelled.');

  const zipSelected=()=>/\.zip$/i.test(project.files[0]?.name || '');
  function buttonsState() {
    checkMap.disabled=!!operation || !!job || !!fitError();
    resume.disabled=!!operation || !!job || !consent.checked || project.files.length!==1 ||
      (zipSelected() ? !!wavs.files.length : !wavs.files.length);
    portable.disabled=!!operation || !!job || slots.size!==9;
    download.disabled=!!operation || !!job || !slots.size;
  }
  function cancelProject() {
    clearReview();
    if (operation) {
      operation.cancelled=true;
      operation.stop?.();
      if (!operation.archive) progress.textContent='Cancelled. No project loaded.';
    }
    buttonsState();
  }
  function clearProject() {
    project.value=wavs.value='';
    wavs.disabled=false;
    consent.checked=false;
    progress.textContent='';
    cancelProject();
  }
  for (const input of [project,wavs]) {
    input.onchange=()=>{
      consent.checked=false;
      wavs.disabled=zipSelected();
      if (wavs.disabled) wavs.value='';
      progress.textContent=wavs.disabled?'ZIP selected. Confirm permission to check its WAVs locally.':'';
      cancelProject();
    };
    input.addEventListener('cancel',clearProject);
  }
  consent.onchange=cancelProject;
  el('cancel').onclick=clearProject;
  class ProjectIssue extends Error {}
  const verify=(ok,message='Invalid or modified project. Choose the unchanged JSON download.')=>{
    if (!ok) throw new ProjectIssue(message);
  };
  function safeName(name) {
    return typeof name==='string' && name.length<=255 && /\.wav$/i.test(name) &&
      !/[\\/:\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]/.test(name);
  }
  async function digest(buffer) {
    const hash=await crypto.subtle.digest('SHA-256',buffer);
    return Array.from(new Uint8Array(hash),v=>v.toString(16).padStart(2,'0')).join('');
  }
  function describeSlot(tile,entry,sha256) {
    const {sample:s,name,original}=entry;
    verify(safeName(name),'Use a simple WAV basename up to 255 characters.');
    return {...cells.get(tile),name,sha256,bytes:original.byteLength,encoding:'PCM'+s.bits,
      rate:s.rate,channels:s.channels,frames:s.length,pitch_hint_hz:Number(pitch(s).toFixed(2)),
      rights:'user-declared',source:'whole-selected-wav',processing_history:null};
  }
  const documentFor=rows=>({schema:'sk-session-map/1',abstract_only:true,
    library_files:[],slots:rows});
  const canonical=doc=>JSON.stringify(doc,null,2)+'\n';
  const checksum=doc=>digest(new TextEncoder().encode(canonical(doc)));
  function displayName(name) {
    return String(name).split(/[\\/:]/).pop().replace(/[\p{C}\p{Zl}\p{Zp}]/gu,'?').slice(-100);
  }
  function sameBytes(a,b) {
    const other=new Uint8Array(b);
    return a.byteLength===b.byteLength && new Uint8Array(a).every((v,i)=>v===other[i]);
  }
  function readTake(op,input,bytes) {
    return new Promise((resolve,reject)=>{
      let worker, timer, done=false;
      const finish=(message,data)=>{
        if (done) return;
        done=true;
        clearTimeout(timer);
        worker?.terminate();
        if (message===timeout || message===unavailable) version('Analyzer unknown · no reply');
        op.stop=null;
        if (message) reject(new ProjectIssue(message));
        else resolve(data);
      };
      try {
        const req={...noteRequest(),mapCheck:true};
        worker=new Worker('/reference_worker.js');
        op.stop=()=>finish('Cancelled.');
        timer=setTimeout(()=>finish(timeout),15000);
        worker.onerror=worker.onmessageerror=()=>finish(unavailable);
        worker.onmessage=({data})=>{
          if (done || op.cancelled) return;
          if (data?.requestId===req.requestId && Object.prototype.toString.call(data.original)==='[object ArrayBuffer]' && !sameBytes(bytes,data.original))
            return finish('WAV hash changed during analysis. Select the original again.');
          const issue=replyIssue(data,req,input);
          if (issue) return finish(issue);
          if (!data.original) return finish('Use plain PCM16 or PCM24 WAV with no extra chunks.');
          finish('',data);
        };
        worker.postMessage({...req,file:input});
      } catch { finish(unavailable); }
    });
  }
  // Bounded ZIP32, stored entries only. Names are generated ASCII constants.
  // Fixed DOS date 1980-01-01. Keep WAV views separate to avoid concatenating PCM.
  function archiveParts(files) {
    const table=Uint32Array.from({length:256},(_,n)=>{
      for (let bit=0;bit<8;bit++) n=(n>>>1)^((n&1)?0xedb88320:0);
      return n;
    });
    const parts=[], directory=[], encoder=new TextEncoder();
    let offset=0, size=0;
    for (const [name,data] of files) {
      const path=encoder.encode(name);
      let crc=0xffffffff;
      for (let i=0;i<data.length;i++) crc=(crc>>>8)^table[(crc^data[i])&255];
      const local=new Uint8Array(30), h=new DataView(local.buffer);
      h.setUint32(0,0x04034b50,true);
      h.setUint16(4,20,true);
      h.setUint16(12,33,true);
      h.setUint32(14,~crc,true);
      h.setUint32(18,data.length,true);
      h.setUint32(22,data.length,true);
      h.setUint16(26,path.length,true);
      const central=new Uint8Array(46), c=new DataView(central.buffer);
      c.setUint32(0,0x02014b50,true);
      c.setUint16(4,20,true);
      central.set(local.subarray(4),6);
      c.setUint32(42,offset,true);
      parts.push(local,path,data);
      directory.push(central,path);
      offset+=30+path.length+data.length;
      size+=46+path.length;
    }
    const end=new DataView(new ArrayBuffer(22));
    end.setUint32(0,0x06054b50,true);
    end.setUint16(8,files.length,true);
    end.setUint16(10,files.length,true);
    end.setUint32(12,size,true);
    end.setUint32(16,offset,true);
    return [...parts,...directory,new Uint8Array(end.buffer)];
  }
  function storedArchive(files) {
    return new Blob(archiveParts(files),{type:'application/zip'});
  }
  function regionText(rows) {
    return rows.slice().sort((a,b)=>a.root-b.root || a.velocity-b.velocity)
      .map(r=>'<region> sample='+r.name+' pitch_keycenter='+r.root+
        ' lokey='+r.notes[0]+' hikey='+r.notes[1]+
        ' lovel='+r.velocities[0]+' hivel='+r.velocities[1]).join('\n')+'\n';
  }
  const cellName=cell=>'SK'+cell.root+'v'+cell.velocity+'.wav';
  // Like moss.archive: consume only contiguous stored data and regenerate
  // all headers, CRCs, directory offsets and EOCD. Never extract paths.
  function openArchive(buffer) {
    const bytes=new Uint8Array(buffer), view=new DataView(buffer);
    const valid=ok=>verify(ok,'Use the unchanged Sample Kitchen ZIP or select JSON and matching WAVs separately.');
    const entries=[], seen=new Set(), names=new Set(tiles.map(t=>cellName(cells.get(t))));
    const decoder=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true});
    let pos=0,total=0,manifest=null,sfz=null;
    while (pos+30<=bytes.length && view.getUint32(pos,true)===0x04034b50) {
      const n=view.getUint16(pos+26,true), size=view.getUint32(pos+18,true);
      const start=pos+30+n;
      valid(entries.length<11 && n>0 && n<=20 && start+size<=bytes.length &&
        view.getUint32(pos+6,true)===0 && view.getUint16(pos+28,true)===0 &&
        view.getUint32(pos+22,true)===size);
      const name=decoder.decode(bytes.subarray(pos+30,start)), data=bytes.subarray(start,start+size);
      valid(!seen.has(name) && size>0);
      seen.add(name);
      if (names.has(name)) {
        total+=size;
        valid(size>=44 && size<=8640044 && total<=mapLimit);
      } else if (name==='SK_Nine.sfz') {
        valid(size<=4096);
        sfz=decoder.decode(data);
      } else {
        valid(!manifest && ['SK_Nine.json','Project.json','Partial.json'].includes(name) && size<=32768);
        manifest=name;
      }
      entries.push([name,data]);
      pos=start+size;
    }
    const waves=entries.filter(([name])=>names.has(name));
    valid(manifest && waves.length && (manifest!=='Partial.json' || waves.length<9) &&
      (manifest!=='SK_Nine.json' || waves.length===9) && (!sfz || manifest==='SK_Nine.json'));
    let offset=0;
    for (const part of archiveParts(entries)) {
      // Payloads are already slices at these positions. Compare every other byte.
      if (part.buffer===buffer) valid(part.byteOffset===offset);
      else valid(part.every((v,i)=>v===bytes[offset+i]));
      offset+=part.length;
    }
    valid(offset===bytes.length);
    return {raw:decoder.decode(entries.find(([n])=>n===manifest)[1]),sfz,
      inputs:waves.map(([name,data])=>new File([data],name,{type:'audio/wav'}))};
  }
  // Shared byte-for-byte ZIP builder. The review never creates a download URL.
  async function buildArchive(op) {
    const sides=new Set();
    const rows=[], files=[], checked=new Map();
    for (const tile of tiles) {
      const cell=cells.get(tile), entry=slots.get(tile);
      verify(entry && !assignmentError(entry,cell,checked));
      checked.set(tile,entry);
      const name=cellName(cell);
      const hash=await digest(entry.original);
      if (op.cancelled) return;
      const row=describeSlot(tile,{...entry,name},hash);
      if (op.preview) {
        verify(Math.abs(1200*Math.log2(row.pitch_hint_hz/440)-100*(row.root-69))<=35,
          'Rounded pitch hint exceeds the profile limit.');
        if (row.channels===2) {
          const src=new Uint8Array(entry.original,44), side=new Uint8Array(row.frames*2);
          for (const offset of [0,2]) {
            for (let i=0,j=offset;i<side.length;i+=2,j+=4) {
              side[i]=src[j]; side[i+1]=src[j+1];
            }
            const id=await digest(side);
            if (op.cancelled) return;
            verify(!sides.has(id),'Stereo review requires 18 distinct channels. A channel repeats.');
            sides.add(id);
          }
        }
      }
      rows.push(row);
      files.push([name,new Uint8Array(entry.original)]);
    }
    const body=documentFor(rows);
    const metadata_sha256=await checksum(body);
    if (op.cancelled || job || lab.closest('[hidden]') || el('map').hidden ||
        checked.size!==9 || [...checked].some(([t,e])=>slots.get(t)!==e)) return;
    const sfz=regionText(rows);
    const encoder=new TextEncoder();
    files.push(['SK_Nine.sfz',encoder.encode(sfz)],
      ['SK_Nine.json',encoder.encode(canonical({...body,metadata_sha256}))]);
    return storedArchive(files);
  }
  checkMap.onclick=async event=>{
    if (!event.isTrusted || operation || job || checkMap.disabled || fitError() ||
        lab.closest('[hidden]') || el('map').hidden) return;
    clearReview('Checking originals locally…');
    const op=operation={preview:true}, selected=profile.value, worker=placement.value;
    buttonsState();
    try {
      const archive=await buildArchive(op);
      if (!archive || op.cancelled) return;
      verify(archive.size<=24*1024*1024,'Archive exceeds 24 MiB.');
      const hash=await digest(await archive.arrayBuffer());
      if (op.cancelled || selected!==profile.value || worker!==placement.value ||
          lab.closest('[hidden]') || el('map').hidden) return;
      const capability=(selected==='stereo'?'FR':'FD-v2')+'/linux-amd64/ConvertWithMoss-22.2.0/44100-'+selected+'-PCM16';
      review={worker,profile:selected,hash,capability,deadline:performance.now()+120000};
      exchange.hidden=!pinned();
      result.textContent='Preview only · '+worker+' · '+capability+' · nine WAVs · 2 min to rehearse · ZIP SHA-256 '+hash;
      el('remote-label').hidden=worker!=='remote-linux-preview';
      el('rehearsal').hidden=false;
      expiry=setTimeout(()=>clearReview('Review expired. Check originals again.'),120000);
    } catch (error) {
      if (!op.cancelled) clearReview(error instanceof ProjectIssue?error.message:'Cannot check originals.');
    } finally {
      operation=null;
      buttonsState();
    }
  };
  portable.onclick=async event=>{
    if (!event.isTrusted || operation || job || slots.size!==9 || portable.disabled ||
        lab.closest('[hidden]') || el('map').hidden) return;
    if (!confirm('Include all nine original WAVs in a separate ZIP? Confirm you have permission to export them. Keep the archive private unless licensed to share.')) return;
    clearReview();
    const op=operation={archive:true};
    buttonsState();
    exportStatus.textContent='Checking nine assigned originals…';
    try {
      const archive=await buildArchive(op);
      if (!archive || op.cancelled) return;
      const link=document.createElement('a');
      link.download='SK_Nine-'+crypto.randomUUID()+'.zip';
      const url=URL.createObjectURL(archive);
      try { link.href=url; link.click(); }
      finally { setTimeout(()=>URL.revokeObjectURL(url),1000); }
      exportStatus.textContent='ZIP download requested. Your map is unchanged.';
      // Keep optional fingerprinting separate from the download. A map change
      // cancels the operation and clears the prior digest.
      try {
        const hash=await digest(await archive.arrayBuffer());
        if (!op.cancelled) el('fingerprint').textContent='Requested ZIP SHA-256 · '+hash;
      } catch {
        if (!op.cancelled) el('fingerprint').textContent='ZIP hash unavailable. Verify the saved file separately.';
      }
    } catch {
      exportStatus.textContent='Could not build the archive. Check the map and available memory.';
    } finally {
      if (op.cancelled) exportStatus.textContent='';
      operation=null;
      buttonsState();
    }
  };
  async function projectAction(event,restore) {
    if (!event.isTrusted || operation || job || (restore?resume:download).disabled) return;
    clearReview();
    const op=operation={};
    buttonsState();
    const json=project.files[0], zipped=restore && zipSelected();
    const selected=restore && wavs.files.length<=9 ? Array.from(wavs.files) : [];
    const previous=restore ? slots.size : 0;
    let context='', fallback=zipped?'Check the original portable ZIP.':'Could not verify this project.';
    const check=()=>verify(!op.cancelled && !lab.closest('[hidden]') && !el('map').hidden &&
      (!restore || (consent.checked && project.files.length===1 && project.files[0]===json &&
        selected.length===wavs.files.length && selected.every((f,i)=>wavs.files[i]===f))),'Cancelled.');
    try {
      check();
      if (!restore) {
        progress.textContent='Hashing assigned WAVs…';
        const rows=[];
        for (const tile of tiles) {
          const entry=slots.get(tile);
          if (!entry) continue;
          const hash=await digest(entry.original);
          check();
          rows.push(describeSlot(tile,entry,hash));
        }
        const body=documentFor(rows);
        const metadata_sha256=await checksum(body);
        check();
        const link=document.createElement('a');
        link.download='Sample-Project-'+crypto.randomUUID()+'.json';
        const url=URL.createObjectURL(new Blob([canonical({...body,metadata_sha256})],{type:'application/json'}));
        try { link.href=url; link.click(); }
        finally { setTimeout(()=>URL.revokeObjectURL(url),1000); }
        progress.textContent='JSON download requested. Keep your WAV files.';
        return;
      }
      let inputs=selected, raw, sfz;
      if (zipped) {
        verify(!selected.length && json.size>0 && json.size<=mapLimit+40960,
          'Select one Sample Kitchen ZIP with at most 64 MiB of WAVs.');
        progress.textContent='Checking ZIP structure and checksums locally…';
        const buffer=await json.arrayBuffer();
        check();
        verify(buffer.byteLength===json.size);
        ({inputs,raw,sfz}=openArchive(buffer));
      } else {
        verify(json && /\.json$/i.test(json.name) && json.size>0 && json.size<=32768 &&
          inputs.length>=1 && inputs.length<=9,'Choose one project up to 32 KiB and 1–9 WAVs.');
        raw=new TextDecoder('utf-8',{fatal:true,ignoreBOM:true}).decode(await json.arrayBuffer());
        check();
      }
      for (const f of inputs) {
        context=displayName(f.name)+' · ';
        verify(safeName(f.name) && f.size>=44 && f.size<=8640044,'Check this WAV name and size.');
      }
      context='';
      verify(inputs.reduce((sum,f)=>sum+f.size,0)<=mapLimit,'Check WAV names and sizes. Maximum 64 MiB total.');
      const doc=JSON.parse(raw);
      verify(doc?.schema==='sk-session-map/1' && Array.isArray(doc.slots) &&
        doc.slots.length===inputs.length,'Check the project version and select exactly one WAV per saved slot.');
      // Bound depth before pretty printing any input. Only the two inclusive
      // ranges may contain arrays. Reject aliases for an occupied cell early.
      const byHash=new Map(), occupied=new Set();
      for (const row of doc.slots) {
        verify(row && !Array.isArray(row) && typeof row==='object' &&
          Object.keys(row).length<=16 && Object.entries(row).every(([key,v])=>
            key==='notes' || key==='velocities'
              ? Array.isArray(v) && v.length===2 && v.every(Number.isInteger)
              : v===null || typeof v==='string' || Number.isFinite(v)));
        const tile=tiles.find(t=>cells.get(t).root===row.root && cells.get(t).velocity===row.velocity);
        verify(tile && !occupied.has(tile) && safeName(row.name) && typeof row.sha256==='string' &&
          /^[a-f0-9]{64}$/.test(row.sha256) && !byHash.has(row.sha256));
        occupied.add(tile);
        byHash.set(row.sha256,{row,tile});
      }
      const body=documentFor(doc.slots);
      const metadata_sha256=await checksum(body);
      check();
      verify(raw===canonical({...body,metadata_sha256}),'Project checksum or format changed. Use the original download.');
      const staged=new Map(), records=new Map();
      for (const input of inputs) {
        const label=displayName(input.name)+' · ';
        const slot=row=>'MIDI '+row.root+', velocity '+row.velocity+' · ';
        const named=doc.slots.filter(r=>r.name===input.name);
        context=label+(named.length===1?'Expected by name: '+slot(named[0]):'');
        progress.textContent='Checking WAV '+(staged.size+1)+' of '+inputs.length+' · '+context;
        fallback='Could not read or hash the selected file. Select it again.';
        const rawInput=await input.arrayBuffer();
        check();
        const hash=await digest(rawInput);
        check();
        const match=byHash.get(hash);
        verify(match,'WAV hash mismatch. Choose the unchanged original.');
        const {row,tile}=match;
        context=label+slot(row);
        verify(!staged.has(tile),'Duplicate WAV. Select each original once.');
        progress.textContent='Checking '+context+'analyzing locally…';
        const {original,sample}=await readTake(op,input,rawInput);
        check();
        verify(await digest(original)===hash,'WAV hash changed during analysis. Select the original again.');
        check();
        if (zipped) verify(row.name===input.name && input.name===cellName(cells.get(tile)),
          'ZIP filenames must match their assigned roots and strikes.');
        const entry={name:input.name,original,sample,expected:String(row.root)};
        const reason=assignmentError(entry,{tile,root:row.root,velocity:row.velocity},staged);
        verify(!reason,reason);
        staged.set(tile,entry);
        const measured=describeSlot(tile,{...entry,name:row.name},hash);
        verify(canonical(measured)===canonical(row),'Saved format or measurements differ. Check the project and analyzer versions.');
        records.set(tile,measured);
        context='';
        fallback='Could not verify this project.';
      }
      // Exact serialization rejects duplicate/unknown keys, invalid metadata,
      // altered measurements and noncanonical JSON without trusting any of it.
      const rows=tiles.filter(t=>records.has(t)).map(t=>records.get(t));
      verify(raw===canonical({...documentFor(rows),metadata_sha256}));
      check();
      if (zipped && sfz!==null) verify(sfz===regionText(rows),'The SFZ differs from the verified map.');
      if (previous && !confirm('Replace '+previous+' assigned notes with '+staged.size+' checked notes? Your WAV files stay unchanged.')) {
        progress.textContent='Cancelled. Map unchanged.';
        return;
      }
      check();
      slots=staged;
      operation=null;
      clearProject();
      discard();
      progress.textContent='Reopened '+slots.size+' matching WAVs. Review the declared roots and strikes.';
    } catch (error) {
      if (!op.cancelled) {
        const message=error instanceof ProjectIssue ? error.message : fallback;
        progress.textContent=context+message+' Map unchanged.';
      }
    } finally {
      operation=null;
      buttonsState();
    }
  }
  download.onclick=e=>projectAction(e,false);
  resume.onclick=e=>projectAction(e,true);
  discard();
  el('note').hidden=false;
})();
