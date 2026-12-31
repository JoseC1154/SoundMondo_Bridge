// FILE: reference.js
// SoundMondo Bridge | local reference inspector | source signature: smbridge-reference-ui-v2
(() => {
  'use strict';
  if (!isLocal || !window.Worker) return;
  const el=k=>document.getElementById('ref-'+k);
  const file=el('file'), start=el('start'), end=el('end'), status=el('status');
  const canvas=el('wave'), ctx=canvas.getContext('2d');
  let worker, overview;

  const candidate=el('candidate'), offset=el('offset'), confirm=el('confirm'), output=el('comparison');
  // Movement is independent of either comparison. A new comparison or
  // changed attestation retires its handoff, including any pending offer.
  let intentVersion=0;
  function retireIntent() {
    intentVersion++;
    el('intent').replaceChildren();
  }
  let comparison;
  function invalidate() {
    retireIntent();
    comparison?.terminate();
    comparison=null;
    output.textContent='';
  }
  function drop() {
    invalidate();
    candidate.value='';
    offset.value='0';
    confirm.checked=false;
  }
  function issue(r) {
    if (r.rails || r.peak>=.999) return 'possible clipping or near full scale.';
    if (r.rms<.001) return 'silent or too quiet. Use at least −60 dBFS RMS.';
    if (!r.pitch) return 'ambiguous pitch. Try one steady note with less noise.';
    if (!r.activeBlocks) return 'choose one continuous note.';
    return '';
  }
  function compare(a,b) {
    const x=a.result,y=b.result;
    if (a.rate!==b.rate || a.channels!==b.channels || a.bits!==b.bits || x.b-x.a!==y.b-y.a)
      return 'Match sample rate, channels, encoding and frame count.';
    if (issue(y)) return 'Candidate · '+issue(y);
    if (Math.max(x.pitch,y.pitch)>1.01*Math.min(x.pitch,y.pitch))
      return 'Estimated pitches differ by more than 1%. Match the note.';
    if (x.activeBlocks.some((v,i)=>Math.abs(v-y.activeBlocks[i])>5))
      return 'Note boundaries differ by more than 50 ms. Check alignment and hold.';
    const signed=(n,d)=>Number(n.toFixed(d))>0?'+'+n.toFixed(d):n.toFixed(d);
    const level=v=>(20*Math.log10(v)).toFixed(2);
    const windowText=r=>r.a+'–'+r.b;
    const timing=(u,v)=>u && v?u+' → '+v+' ms ('+signed(v-u,0)+' ms)':'Unresolved or below 10 ms';
    const shift=y.centroid-x.centroid;
    return [
      'Reference → candidate · differences are candidate minus reference',
      'Frames '+windowText(x)+' → '+windowText(y)+' (end excluded) · '+a.rate+' Hz',
      'Estimated pitch '+x.pitch.toFixed(1)+' → '+y.pitch.toFixed(1)+' Hz',
      'RMS '+level(x.rms)+' → '+level(y.rms)+' dBFS ('+signed(20*Math.log10(y.rms/x.rms),2)+' dB)',
      'Peak '+level(x.peak)+' → '+level(y.peak)+' dBFS',
      'Centroid '+x.centroid.toFixed(1)+' → '+y.centroid.toFixed(1)+' Hz ('+signed(shift,1)+' Hz)',
      'Rise · '+timing(x.rise,y.rise),
      'Fade · '+timing(x.fade,y.fade)
    ].join('\n');
  }
  candidate.onchange=offset.oninput=()=>{ invalidate(); confirm.checked=false; };
  confirm.onchange=invalidate;
  el('drop').onclick=()=>{ drop(); candidate.focus(); };
  el('pair').onsubmit=e=>{
    e.preventDefault();
    invalidate();
    const ref=overview, file=candidate.files[0], from=offset.valueAsNumber;
    if (!ref?.result || el('result').hidden) return;
    const r=ref.result;
    if (issue(r)) { output.textContent='Reference · '+issue(r); return; }
    if (!file || !file.size || file.size>32*1024*1024) {
      output.textContent='Choose a nonempty candidate WAV up to 32 MiB.';
      return;
    }
    if (!Number.isFinite(from) || from<0) { output.textContent='Enter a nonnegative start.'; return; }
    if (!confirm.checked) { output.textContent='Confirm the matched recording conditions first.'; return; }
    const job=comparison=new Worker('/reference_worker.js');
    output.textContent='Checking candidate…';
    job.onerror=()=>{
      if (comparison!==job) return;
      invalidate();
      output.textContent='Comparison unavailable. Reload the local Bridge.';
    };
    job.onmessage=({data})=>{
      if (comparison!==job) return;
      invalidate();
      output.textContent=data.error?'Candidate · '+data.error:compare(ref,data);
    };
    const first=Math.round(from*ref.rate);
    job.postMessage({file,range:[first/ref.rate,(first+r.b-r.a)/ref.rate]});
  };

  // Separate from the permissive one-pair inspector. Each row is operator-labelled.
  const form=el('exercise'), attest=el('attest'), message=el('fit-status'), advice=el('advice');
  const node=(tag,text)=>{ const n=document.createElement(tag); n.textContent=text; return n; };
  const rows=['A','B'].map(name=>{
    const section=node('fieldset','');
    section.append(node('legend','Candidate '+name));
    function control(label,tag,type) {
      const field=document.createElement(tag), wrap=node('label',label+' ');
      if (type) field.type=type;
      field.id='ref-'+name+'-'+(type || 'recipe');
      wrap.append(field);
      section.append(wrap);
      return field;
    }
    const wav=control('Isolated WAV','input','file');
    wav.accept='.wav,audio/wav';
    const velocity=control('Velocity · 1–127','input','number');
    velocity.min=1; velocity.max=127;
    const recipe=control('Recipe I auditioned (optional)','select');
    for (const [key,label] of [['','Other or unknown'],['W','Warmer CFX + FM EP'],
      ['B','Brighter CFX + FM EP'],['pad','Dusk Glass'],['hall','Velvet Relay']])
      recipe.add(new Option(label,key));
    el('takes').append(section);
    return {name,wav,velocity,recipe};
  });
  let fit;
  function dismiss() {
    retireIntent();
    fit?.terminate();
    fit=null;
    message.textContent='';
    advice.replaceChildren();
  }
  function empty() {
    dismiss();
    form.reset();
  }
  function revise(event) {
    dismiss();
    if (event.target!==attest) attest.checked=false;
    for (const {wav,recipe,velocity} of rows) {
      if (event.target===wav) { recipe.value=''; velocity.value=''; }
    }
  }
  for (const type of ['input','change']) form.addEventListener(type,revise);
  el('forget').onclick=empty;
  document.getElementById('sources-files').addEventListener('collectionreset',revise);
  const view=document.getElementById('view-sound-match');
  new MutationObserver(()=>{ if (view.hidden) { stopMotion(); dismiss(); attest.checked=false; } })
    .observe(view,{attributes:true,attributeFilter:['hidden']});

  function report(results) {
    const table=node('table',''), header=node('tr','');
    table.append(node('caption','Candidate minus reference · closest absolute difference per row'));
    for (const label of ['Measure','Reference','Δ A','Δ B','Closer']) header.append(node('th',label));
    table.append(header);
    const db=x=>20*Math.log10(x);
    for (const [label,metric,step] of [
      ['Brightness · centroid Hz',r=>r.centroid,1],
      ['Rise · ms',r=>r.rise,10],['Fade · ms',r=>r.fade,10],
      ['Crest · dB',r=>db(r.peak/r.rms),.1],
      ['Level · RMS dBFS',r=>db(r.rms),0]
    ]) {
      const [ref,a,b]=results.map(metric);
      const diff=[a-ref,b-ref], row=node('tr','');
      const digits=step>=1 ? 0 : 1;
      const round=v=>Number(v.toFixed(digits));
      const gap=Math.abs(round(diff[0]))-Math.abs(round(diff[1]));
      row.append(node('th',label),node('td',ref.toFixed(digits)));
      for (const d of diff) row.append(node('td',(round(d)>0?'+':'')+round(d).toFixed(digits)));
      row.append(node('td',!step?'Excluded':Math.abs(gap)<=step+1e-9?'Close':gap<0?'A':'B'));
      table.append(row);
    }
    advice.append(table,node('p','Positive means brighter, longer or higher on that measure. Crest compares peak to RMS within one note. Close means within one display step (1 Hz, 10 ms or 0.1 dB), not a hearing threshold. Listen for tradeoffs. No overall score.'));
    for (const {name,recipe,wav} of rows) {
      const key=recipe.value;
      const row=node('p',name+' · '+wav.files[0].name+' · '+recipe.selectedOptions[0].text+' ');
      if (key && typeof designerFit!=='undefined' && designerFit?.eligible(key)) {
        const open=node('button','Suggest '+name+' in Designer');
        open.type='button';
        open.onclick=e=>{
          if (open.isConnected && attest.checked && !view.hidden && recipe.value===key)
            designerFit.open(key,e);
        };
        row.append(open);
      } else if (key) {
        const source=key==='hall' ? 'the original Classic 80s DX7 EP' :
          key==='pad' ? 'the original or warm CFX + FM EP preset plus untouched Dark Atmo Pad' :
          'the original CFX + FM EP preset or AX baseline song';
        row.append('Select '+source+' in Designer, one copy per role, then compare again.');
      }
      advice.append(row);
    }
    advice.append(node('p','Suggestions replace the Designer brief and clear prior review. Review the selected sources and audition the draft separately.'));
  }
  form.onsubmit=e=>{
    e.preventDefault();
    dismiss();
    if (view.hidden || !overview?.result || el('result').hidden) return;
    const note=el('note').valueAsNumber, v=el('velocity').valueAsNumber;
    const takes=[file.files[0],...rows.map(r=>r.wav.files[0])];
    const fail=reason=>{
      dismiss();
      message.textContent=reason.includes('Unranked.') ? reason : reason+' Unranked.';
    };
    if (!attest.checked) return fail('Confirm the recording conditions first.');
    if (!Number.isInteger(note) || note<60 || note>84) return fail('Enter the shared MIDI note, 60–84.');
    if (!Number.isInteger(v) || v<1 || v>127 || rows.some(r=>r.velocity.valueAsNumber!==v))
      return fail('Enter the same known velocity for all three takes, 1–127.');
    if (takes.some(f=>!f || !f.size || f.size>32*1024*1024)) return fail('Choose three WAVs up to 32 MiB each.');
    const job=fit=new Worker('/reference_worker.js');
    message.textContent='Checking the three takes…';
    job.onerror=()=>{ if (job===fit) fail('Analysis unavailable. Reload the local Bridge.'); };
    job.onmessage=({data})=>{
      if (job!==fit) return;
      dismiss();
      if (data.error) return fail(data.error);
      if (!attest.checked || view.hidden) return;
      message.textContent='Note '+note+' · velocity '+v+' · one take each. Compare by ear before choosing.';
      if (data.exercise[0].stereo) {
        message.textContent+=' Left, right and mono agree. Observed frequency ranges (Hz) · '+
          data.exercise.map(({stereo:s},i)=>['Reference','A','B'][i]+' '+s.low.toFixed(1)+'–'+s.high.toFixed(1)).join(', ')+
          '. These are estimate spreads. Octave layers can resemble harmonics. Note identity remains unverified.';
      }
      report(data.exercise);
    };
    job.postMessage({takes,note,range:[overview.result.a,overview.result.b]});
  };

  let motionJob,deadline;
  const traces=el('traces'), probe=el('motion');
  function stopMotion() {
    retireIntent();
    clearTimeout(deadline);
    motionJob?.terminate();
    motionJob=null;
    probe.removeAttribute('aria-disabled');
    traces.replaceChildren();
  }
  function trace(label,t,words,unit) {
    const [up,down]=words;
    const phrase={steady:'little sustained change',up,down,arch:up+' then '+down,dip:down+' then '+up,
      variable:'varies',periodic:'about '+t.rate+' per second · '+t.confidence+' repetition evidence'};
    const range=t.low.toFixed(2)+' to '+t.high.toFixed(2)+' '+unit;
    traces.append(node('p',label+' · '+phrase[t.kind]+
      (['steady','periodic'].includes(t.kind)?'':' · no reliable repeat rate')+' · '+range));
    const plot=document.createElement('canvas');
    plot.width=800; plot.height=64;
    plot.style.cssText='display:block;width:100%;height:48px;background:#101725;border-radius:6px';
    plot.setAttribute('aria-hidden','true');
    const c=plot.getContext('2d');
    c.strokeStyle='#87c0ff'; c.lineWidth=2;
    const min=Math.min(...t.values), span=Math.max(...t.values)-min;
    t.values.forEach((v,i)=>c.lineTo(799*i/(t.values.length-1),t.kind==='steady'?32:60-56*(v-min)/span));
    c.stroke();
    traces.append(plot);
  }
  probe.onclick=()=>{
    if (motionJob) return;
    stopMotion();
    const r=overview?.result;
    if (view.hidden || !r || el('result').hidden) return;
    const version=intentVersion;
    const job=motionJob=new Worker('/reference_worker.js');
    // Keep keyboard focus during work without taking it back if the user moves.
    probe.setAttribute('aria-disabled','true');
    traces.textContent='Following the sustain…';
    const fail=()=>{ if (job===motionJob) { stopMotion(); traces.textContent='Movement analysis unavailable.'; } };
    deadline=setTimeout(fail,10000);
    job.onerror=fail;
    job.onmessage=({data})=>{
      if (job!==motionJob) return;
      const current=version===intentVersion;
      stopMotion();
      if (data.error) { traces.textContent=data.error; return; }
      const m=data.motion;
      traces.append(node('p','Sustain '+m.start.toFixed(2)+'–'+m.end.toFixed(2)+' s · 300 ms trimmed at each active edge. Lines scale separately and flatten below threshold. Ranges show the middle 90%.'));
      if (m.edgeRise || m.edgeFall) {
        const edge=m.edgeRise && m.edgeFall?'rise and fall':m.edgeRise?'rise':'fall';
        traces.append(node('p','Edge '+edge+' · possible attack or release. Only the interior counts toward repetition.'));
      }
      trace('Level pulse',m.level,['swells','fades'],'relative to peak window');
      trace('Tone',m.tone,['gets brighter','gets darker'],m.pitch?'× pitch (relative centroid)':'Hz centroid');
      if (m.pitch) trace('Pitch sway',m.pitch,['rises','falls'],'cents from first window');
      else traces.append(node('p','Pitch withheld · possible noise, layers or unclear fundamental. Pitch changes can also shift the tone line.'));
      traces.append(node('p','Looks for at least three cycles at 0.4–8 per second. Slow attacks, releases or beating can affect these estimates. No LFO, engine or tempo sync inferred.'));
      if (current && !view.hidden && el('panel').open && typeof designerFit!=='undefined')
        designerFit?.offer('ref',{level:m.level.kind,tone:m.tone.kind,pitch:m.pitch?.kind});
    };
    job.postMessage({file:file.files[0],range:[r.a/overview.rate,r.b/overview.rate],movement:true});
  };

  function cancel() {
    stopMotion();
    empty();
    drop();
    worker?.terminate();
    worker=null;
    el('result').hidden=true;
    el('metrics').replaceChildren();
    el('warning').textContent='';
  }
  function reset() {
    cancel();
    overview=null;
    start.value=end.value=status.textContent=el('format').textContent='';
    el('selection').hidden=true;
    ctx.clearRect(0,0,canvas.width,canvas.height);
  }
  function clear() { reset(); file.value=''; }
  function draw() {
    if (!overview) return;
    const {rate,length,peaks}=overview;
    const a=start.valueAsNumber*rate/length,b=end.valueAsNumber*rate/length;
    const scale=Math.max(.001,...peaks);
    ctx.clearRect(0,0,1200,100);
    for (let i=0;i<peaks.length;i++) {
      const t=i/peaks.length, h=Math.max(1,peaks[i]/scale*48);
      ctx.fillStyle=t>=a && t<b?'#87c0ff':'#52627a';
      ctx.fillRect(i*2,50-h,1.8,h*2);
    }
    ctx.fillStyle='white';
    for (const t of [a,b]) if (t>=0 && t<=1) ctx.fillRect(Math.min(1198,t*1200),0,2,100);
  }
  function show(r,rate) {
    const db=v=>v?(20*Math.log10(v)).toFixed(2)+' dBFS':'−∞ dBFS';
    const time=v=>v===null?'Unresolved':v===0?'<10 ms':v+' ms';
    const freq=v=>v===null?'Unresolved':v.toFixed(1)+' Hz';
    for (const [name,value] of [['RMS level',db(r.rms)],['Sample peak',db(r.peak)],
      ['Spectral centroid',freq(r.centroid)],['Likely fundamental',freq(r.pitch)],
      ['Attack rise · 10–90%',time(r.rise)],['Tail fade · 90–10%',time(r.fade)]]) {
      const pair=document.createElement('div'),dt=document.createElement('dt'),dd=document.createElement('dd');
      dt.textContent=name; dd.textContent=value;
      pair.append(dt,dd);
      el('metrics').append(pair);
    }
    const notes=[];
    if (r.rails) notes.push('Possible clipping · '+r.rails+' channel samples at or beyond full scale.');
    else if (r.peak>=.999) notes.push('Near full scale.');
    if (r.quiet) notes.push(r.peak?'Below −80 dBFS RMS. Choose a stronger passage.':'Digital silence.');
    else {
      if (!r.pitch) notes.push('Pitch withheld. Try one steady, unclipped note.');
      if (r.rise===null || r.fade===null) notes.push('For timing, include quiet space before and after one note.');
    }
    el('warning').textContent=notes.join(' ');
    el('result').hidden=false;
    status.textContent='Measured '+((r.b-r.a)/rate).toFixed(3)+' s · frames '+r.a+' to '+r.b+' (end excluded).';
  }
  function run(range) {
    cancel();
    const selected=file.files[0];
    if (!selected || !selected.size || selected.size>32*1024*1024) {
      status.textContent='Choose a nonempty WAV up to 32 MiB.';
      return;
    }
    status.textContent=range?'Analyzing selection…':'Reading WAV…';
    const job=worker=new Worker('/reference_worker.js');
    job.onerror=()=>{
      if (worker!==job) return;
      cancel();
      status.textContent='Analysis unavailable. Reload the local Bridge.';
    };
    job.onmessage=({data})=>{
      if (worker!==job) return;
      cancel();
      if (data.error) { status.textContent=data.error; return; }
      overview=data;
      const duration=data.length/data.rate;
      if (!range) {
        start.value='0';
        end.value=Math.min(duration,12).toFixed(6);
        start.max=end.max=duration.toFixed(6);
        el('format').textContent=duration.toFixed(6)+' s · '+data.rate+' Hz · '+
          (data.channels===1?'Mono':'Stereo')+' · '+(data.bits===32?'Float32':'PCM'+data.bits);
        el('selection').hidden=false;
        status.textContent='Choose the interval in seconds, then analyze.';
      } else show(data.result,data.rate);
      draw();
    };
    job.postMessage({file:selected,range});
  }
  clear();
  el('panel').addEventListener('toggle',()=>{ if (!el('panel').open) retireIntent(); });
  el('panel').hidden=false;
  file.onchange=()=>{ reset(); if (file.files.length) run(null); };
  for (const field of [start,end]) field.oninput=()=>{
    cancel(); draw(); status.textContent='Selection changed. Analyze again.';
  };
  el('form').onsubmit=e=>{
    e.preventDefault();
    run([start.valueAsNumber,end.valueAsNumber]);
  };
  el('clear').onclick=()=>{ clear(); file.focus(); };
  window.addEventListener('pagehide',clear);
})();
