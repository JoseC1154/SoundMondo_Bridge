// FILE: demonstrate.js
// Session-only Sound Match demonstration. No playback, persistence or source handoff.
(() => {
  'use strict';
  if (!isLocal || window.top!==window) return;
  const el=id=>document.getElementById('demo-'+id);
  const panel=el('panel'), view=document.getElementById('view-sound-match');
  const status=el('status'), output=el('result'), record=el('record');
  const available=window.isSecureContext && navigator.mediaDevices?.getUserMedia &&
    window.AudioContext && window.AudioWorkletNode && window.Worker;
  const unsupported='This browser needs microphone access and AudioWorklet. You can still inspect a WAV below.';
  let current=null, motion=null;
  function state(name,message) {
    panel.dataset.state=name;
    el('elapsed').textContent='';
    status.textContent=available ? message : unsupported;
    record.disabled=!available || !!current;
    el('stop').disabled=name!=='recording';
    el('cancel').disabled=!current;
  }
  function report() {
    el('intent').replaceChildren();
    output.replaceChildren();
    if (!motion) return;
    function add(text) {
      const line=document.createElement('p');
      line.textContent=text;
      output.append(line);
    }
    if (!['level','pitch','tone'].some(k=>el(k).checked)) {
      add(motion.gesture?'No result selected for display. Choose Volume / rhythm to see your separated sounds.':
        'No result selected for display. Choose Volume / rhythm, Pitch sway or Brightness above.');
      if (el('other').checked) add('Listening note only · '+(el('note').value.trim() || 'Describe the change above.'));
      return;
    }
    if (motion.gesture) {
      if (el('level').checked) {
        add('Volume / rhythm · '+motion.count+' distinct bursts, about '+motion.rate+
          ' per second. Low confidence · no tempo or effect inferred.');
        // Hand off the checked listening axis only, without a rate or a
        // sustained-cycle classification. Designer still requires a choice.
        if (typeof designerFit!=='undefined') designerFit?.offer('demo',{level:'variable'});
      }
      if (el('pitch').checked || el('tone').checked)
        add('What should we follow? Select Volume / rhythm for separated sounds. For pitch or brightness, try one connected “wah”.');
      if (el('other').checked) add('Listening note only · '+(el('note').value.trim() || 'Describe the change above.'));
      return;
    }
    const describe=(key,label,up,down)=>{
      if (!el(key).checked) return;
      const t=motion[key];
      if (!t) return add('Pitch withheld · Try a single clearer note. Noise or layers can hide pitch.');
      const description={steady:'little sustained change',up,down,arch:up+' then '+down,
        dip:down+' then '+up,variable:'varies without a clear cycle',
        periodic:'about '+t.rate+' per second · '+t.confidence+' repetition evidence'};
      add(label+' · '+description[t.kind]);
    };
    describe('pitch','Pitch sway','rises','falls');
    describe('level','Volume pulse','swells','fades');
    describe('tone','Brightness','gets brighter','gets darker');
    if (el('other').checked) add('Listening note only · '+(el('note').value.trim() || 'Describe the change above.'));

    // Only checked movement categories. No traces, rates, audio or listening note.
    const observed={};
    for (const id of ['level','pitch','tone']) {
      if (el(id).checked && motion[id]) observed[id]=motion[id].kind;
    }
    if (Object.keys(observed).length && typeof designerFit!=='undefined')
      designerFit?.offer('demo',observed);
    if (el('level').checked && motion.level.kind==='variable')
      add('What should we follow? For a pulse, try four short “mm” sounds with gaps. For a tone change, choose Brightness.');
    add('Sustain '+motion.start.toFixed(2)+'–'+motion.end.toFixed(2)+' s. Rates require three cycles at 0.4–8 per second. Pitch can shift brightness. No tempo or effect inferred.');
  }
  panel.hidden=false;
  state('idle','Microphone off.');
  panel.querySelector('fieldset').oninput=()=>{
    el('extra').hidden=!el('other').checked;
    if (el('extra').hidden) el('note').value='';
    report();
  };
  const visible=()=>!document.hidden && !view.hidden && panel.open && panel.isConnected;
  function release(job) {
    clearTimeout(job.timer);
    clearInterval(job.clock);
    if (job.node) {
      job.node.onprocessorerror=null;
      job.node.port.onmessage=job.node.port.onmessageerror=null;
      job.node.port.close();
      job.node.disconnect();
    }
    job.source?.disconnect();
    job.stream?.getTracks().forEach(track=>{
      if (job.interrupted) track.removeEventListener('ended',job.interrupted);
      if (job.gap) track.removeEventListener('mute',job.gap);
      track.stop();
    });
    if (job.ctx) {
      job.ctx.onstatechange=null;
      job.ctx.close().catch(()=>{});
    }
    job.node=job.source=job.stream=job.ctx=job.samples=null;
  }
  function end(job,message) {
    if (job!==current) return;
    current=null;
    if (job) {
      release(job);
      job.worker?.terminate();
      job.worker=null;
    }
    state('idle',message);
  }
  function clear(keepAspects=false) {
    end(current,'Microphone off. Demonstration cleared.');
    motion=null;
    el('intent').replaceChildren();
    output.replaceChildren();
    if (keepAspects!==true) for (const key of ['level','pitch','tone']) el(key).checked=false;
    el('other').checked=false;
    el('note').value='';
    el('extra').hidden=true;
  }
  // Encode the actual Web Audio samples. Keep the same File and validation
  // boundary as the reference inspector, including rate, peak and gap checks.
  function wav(job) {
    const size=job.count*4, bytes=new ArrayBuffer(44+size), v=new DataView(bytes);
    const tag=(i,s)=>[...s].forEach((c,j)=>v.setUint8(i+j,c.charCodeAt(0)));
    const u32=(i,x)=>v.setUint32(i,x,true), u16=(i,x)=>v.setUint16(i,x,true);
    tag(0,'RIFF'); u32(4,36+size); tag(8,'WAVE'); tag(12,'fmt ');
    u32(16,16); u16(20,3); u16(22,1); u32(24,job.rate); u32(28,4*job.rate);
    u16(32,4); u16(34,32); tag(36,'data'); u32(40,size);
    for (let i=0;i<job.count;i++) v.setFloat32(44+4*i,job.samples[i],true);
    return new File([bytes],'demo.wav',{type:'audio/wav'});
  }
  function finish(job) {
    if (!job || current!==job || !job.samples) return;
    if (!visible()) return clear();
    if (job.ctx.currentTime-job.started-job.count/job.rate>.5) return job.gap();
    const duration=job.count/job.rate;
    const meta=duration.toFixed(3)+' s · '+job.count+' frames · '+job.rate+' Hz mono float32 (browser rate). ';
    if (duration<2.5) return end(job,'Too short. No analysis. Recording deleted. Try 3–5 seconds with brief gaps. '+meta);
    const fail=()=>end(job,'Analysis unavailable. Recording discarded.');
    try {
      const file=wav(job);
      release(job);
      state('analyzing',meta+'Microphone off. Checking movement…');
      const worker=job.worker=new Worker('/reference_worker.js');
      job.timer=setTimeout(fail,10000);
      worker.onerror=worker.onmessageerror=fail;
      worker.onmessage=({data})=>{
        if (job!==current) return;
        if (!visible()) return clear();
        end(job,data.error ? 'No measurement. Recording deleted. '+data.error+' '+meta :
          meta+'Analysis complete. Recording deleted for privacy. Measurements kept in this tab. Choose what to follow above.');
        if (!data.error) {
          motion=data.motion;
          for (const id of ['level','pitch','tone']) if (motion[id]) delete motion[id].values;
          report();
        }
      };
      worker.postMessage({file,range:[0,duration],movement:true,demo:true});
    } catch { fail(); }
  }
  record.onclick=async event=>{
    if (!event.isTrusted || !visible() || current || !available) return;
    motion=null;
    el('intent').replaceChildren();
    output.replaceChildren();
    const job=current={count:0};
    const fail=()=>end(job,'Recording unavailable or interrupted. Check microphone access and try again.');
    state('starting','Preparing local capture…');
    job.timer=setTimeout(fail,30000);
    try {
      const ctx=job.ctx=new AudioContext();
      job.rate=ctx.sampleRate;
      if (![44100,48000].includes(job.rate))
        return end(job,'Unsupported browser rate. Use 44.1 or 48 kHz, or inspect a WAV below.');
      await Promise.all([ctx.resume(),ctx.audioWorklet.addModule('/demo_capture.js')]);
      if (job!==current || !visible() || !document.hasFocus()) return end(job,'Canceled.');
      state('waiting','Waiting for microphone permission. Cancel discards any late grant.');
      const stream=await navigator.mediaDevices.getUserMedia({video:false,audio:{
        autoGainControl:false,noiseSuppression:false,echoCancellation:false,channelCount:1}});
      if (job!==current || !visible() || !document.hasFocus()) {
        stream.getTracks().forEach(track=>track.stop());
        return end(job,'Canceled.');
      }
      job.stream=stream;
      const tracks=stream.getAudioTracks();
      if (tracks.length!==1 || tracks[0].readyState!=='live' || ctx.state!=='running') return fail();
      if (tracks[0].getSettings().autoGainControl===true)
        return end(job,'Automatic gain is active. Use a clean WAV instead.');
      job.gap=()=>end(job,'Capture interrupted. Missing audio frames or muted input. No analysis. Recording deleted. Check the microphone connection and retry with this tab in front.');
      if (tracks[0].muted) return job.gap();
      tracks[0].addEventListener('mute',job.gap,{once:true});
      job.interrupted=fail;
      tracks[0].addEventListener('ended',fail,{once:true});
      ctx.onstatechange=()=>{ if (ctx.state!=='running') fail(); };
      job.source=ctx.createMediaStreamSource(stream);
      job.node=new AudioWorkletNode(ctx,'demo-capture',{
        numberOfInputs:1,numberOfOutputs:0,channelCount:1,channelCountMode:'explicit'});
      job.samples=new Float32Array(12*job.rate);
      job.node.onprocessorerror=fail;
      job.node.port.onmessageerror=job.gap;
      job.node.port.onmessage=({data})=>{
        if (job!==current || !job.samples) return;
        if (!visible()) return clear();
        if (!data || data.gap || !Number.isSafeInteger(data.frame) || data.frame<0 || data.offset!==job.count ||
            (job.count && data.frame!==job.firstFrame+job.count) ||
            !(data.block instanceof Float32Array) || !data.block.length ||
            data.block.length>job.samples.length-job.count) return job.gap();
        if (!job.count) job.firstFrame=data.frame;
        job.samples.set(data.block,job.count);
        job.count+=data.block.length;
        if (job.count===job.samples.length) finish(job);
      };
      job.started=ctx.currentTime;
      job.source.connect(job.node);
      clearTimeout(job.timer);
      job.timer=setTimeout(()=>finish(job),12000);
      state('recording','Recording · Try a “wah” or four short hums. Stop after 3–5 seconds when comfortable. Automatic stop at 12 seconds.');
      job.clock=setInterval(()=>{
        if (current!==job || !job.samples) return;
        if (!visible() || !document.hasFocus()) return clear();
        el('elapsed').textContent=' · '+Math.floor(job.count/job.rate)+' / 12 s';
      },250);
    } catch (error) {
      if (error.name==='NotAllowedError') end(job,'Microphone permission denied. You can inspect a WAV instead.');
      else fail();
    }
  };
  el('stop').onclick=()=>finish(current);
  el('cancel').onclick=()=>end(current,'Canceled. Audio discarded.');
  el('clear').onclick=()=>clear(true);
  new MutationObserver(()=>{ if (view.hidden) clear(); }).observe(view,{attributes:true,attributeFilter:['hidden']});
  panel.addEventListener('toggle',()=>{ if (!panel.open) clear(); });
  document.addEventListener('visibilitychange',()=>{ if (document.hidden) clear(); });
  window.addEventListener('pagehide',clear);
  window.addEventListener('blur',()=>{ if (current?.samples) clear(); });
})();
