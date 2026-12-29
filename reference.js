// FILE: reference.js
// SoundMondo Bridge | local reference inspector | source signature: smbridge-reference-ui-v2
(() => {
  'use strict';
  if (!isLocal || !window.Worker) return;
  const el=k=>document.getElementById('ref-'+k);
  const file=el('file'), start=el('start'), end=el('end'), status=el('status');
  const canvas=el('wave'), ctx=canvas.getContext('2d');
  let worker, overview;

  function cancel() {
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
