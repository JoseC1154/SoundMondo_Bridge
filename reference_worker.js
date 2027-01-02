// FILE: reference_worker.js
// SoundMondo Bridge | local reference measurements | source signature: smbridge-reference-worker-v2
'use strict';

function check(ok, reason='Invalid WAV structure.') {
  if (!ok) throw Error(reason);
}

function decode(buffer) {
  const v=new DataView(buffer), n=v.byteLength;
  const tag=i=>String.fromCharCode(...new Uint8Array(buffer,i,4));
  const u16=i=>v.getUint16(i,true), u32=i=>v.getUint32(i,true);
  check(n>=44 && n<=32*1024*1024 && tag(0)==='RIFF' && tag(8)==='WAVE' && u32(4)===n-8);
  let format,rate,bits,channels,stride,start,length,fact,chunks=0;
  for (let i=12;i<n;) {
    check(++chunks<=128 && i+8<=n);
    const key=tag(i), size=u32(i+4), p=i+8;
    i=p+size+(size&1);
    check(i<=n);
    if (key==='fmt ') {
      check(!format && (size===16 || (size===18 && !u16(p+16))));
      format=u16(p); channels=u16(p+2); rate=u32(p+4); bits=u16(p+14);
      stride=channels*bits/8;
      check([44100,48000].includes(rate) && [1,2].includes(channels) &&
        ((format===1 && [16,24].includes(bits)) || (format===3 && bits===32)),
        'Use mono or stereo PCM16, PCM24 or float32 at 44.1 or 48 kHz.');
      check(u16(p+12)===stride && u32(p+8)===rate*stride);
    } else if (key==='data') {
      check(format && !start && size && size%stride===0);
      start=p; length=size/stride;
    } else if (key==='fact') {
      check(fact===undefined && size===4);
      fact=u32(p);
    } else if (key==='LIST') check(size>=4);
  }
  check(start && (fact===undefined || fact===length));
  check(length>=rate/5 && length<=60*rate,'Choose a WAV lasting 0.2 to 60 seconds.');
  const tracks=Array.from({length:channels},()=>new Float32Array(length));
  const peaks=new Float32Array(600);
  let p=start;
  for (let i=0;i<length;i++) {
    const bin=Math.floor(i*peaks.length/length);
    for (const x of tracks) {
      const value=bits===16 ? v.getInt16(p,true)/32768 :
        bits===24 ? (u16(p)+65536*v.getInt8(p+2))/8388608 : v.getFloat32(p,true);
      check(Number.isFinite(value) && Math.abs(value)<=8,'Invalid float samples or extreme overload.');
      x[i]=value;
      peaks[bin]=Math.max(peaks[bin],Math.abs(value));
      p+=bits/8;
    }
  }
  return {rate,channels,bits,length,tracks,peaks};
}

// Accumulate one-sided channel power without phase cancellation.
const N=4096;
function addPower(x,power) {
  const re=new Float64Array(N), im=new Float64Array(N);
  const mean=x.reduce((s,v)=>s+v,0)/N;
  for (let i=0,j=0;i<N;i++) {
    re[j]=(x[i]-mean)*(.5-.5*Math.cos(2*Math.PI*i/(N-1)));
    let bit=N>>1;
    while (j&bit) { j^=bit; bit>>=1; }
    j^=bit;
  }
  for (let width=2;width<=N;width*=2) {
    for (let k=0;k<width/2;k++) {
      const a=-2*Math.PI*k/width,c=Math.cos(a),s=Math.sin(a);
      for (let i=k;i<N;i+=width) {
        const j=i+width/2,u=c*re[j]-s*im[j],v=c*im[j]+s*re[j];
        re[j]=re[i]-u; im[j]=im[i]-v;
        re[i]+=u; im[i]+=v;
      }
    }
  }
  for (let k=1;k<=N/2;k++) power[k]+=(re[k]**2+im[k]**2)*(k===N/2?1:2);
}

function spectrum(tracks,rate,strict=false,starts) {
  const length=tracks[0].length, hz=rate/N;
  const count=Math.min(strict?192:32,1+Math.floor((length-N)/(N/2)));
  const windows=[];
  let total=0,moment=0,max=0;
  for (let i=0;i<count;i++) {
    const p=new Float64Array(N/2+1);
    const begin=Math.round((length-N)*i/(count-1));
    for (const x of tracks) addPower(x.subarray(begin,begin+N),p);
    let power=0,k=1;
    for (let j=1;j<p.length;j++) {
      power+=p[j]; moment+=p[j]*j*hz;
      if (p[j]>p[k]) k=j;
    }
    max=Math.max(max,power); total+=power;
    windows.push({power,p,k,begin});
  }
  if (!total) return {centroid:null,pitch:null};
  const active=windows.filter(w=>w.power>=max*(strict ? .01:.1));
  if (starts) for (const w of active) starts.push(w.begin);
  const estimates=[];
  for (const {p,k,power} of active) {
    if (k<6 || k>155) continue;
    const l=Math.log(p[k-1]), m=Math.log(p[k]), r=Math.log(p[k+1]);
    const f=hz*(k+.5*(l-r)/(l-2*m+r));
    if (!(f>=80 && f<=1600)) continue;
    let fundamental=0,harmonic=0,below=0;
    for (let j=1;j<p.length;j++) {
      const h=Math.round(j*hz/f);
      if (Math.abs(j*hz-f)<=2*hz) fundamental+=p[j];
      if (h>=1 && h<=20 && Math.abs(j*hz-h*f)<=2*hz) harmonic+=p[j];
      if (j*hz<f-2*hz) below+=p[j];
    }
    if (fundamental>=.6*power && harmonic>=(strict ? .98:.9)*power && below<=(strict ? .005:.02)*power) estimates.push(f);
  }
  const stable=estimates.length>=3 && estimates.length===active.length &&
    Math.max(...estimates)<=1.01*Math.min(...estimates);
  return {centroid:moment/total,pitch:stable?estimates.reduce((s,v)=>s+v)/estimates.length:null};
}

function edge(env) {
  if (env.slice(0,3).some(v=>v>=.05)) return null;
  const start=env.findIndex(v=>v>=.1), end=env.findIndex(v=>v>=.9);
  for (let i=start+1;i<=end;i++) if (env[i]<env[i-1]-.1) return null;
  return (end-start)*10;
}

function analyze({tracks,rate,bits,length},from,to,strict=false,starts,deferSpectrum=false) {
  check(Number.isFinite(from) && Number.isFinite(to) && from>=0 && to<=length/rate+.0000005,
    'Enter times within the recording.');
  const a=Math.round(from*rate), b=Math.round(to*rate);
  check(b<=length && b-a>=rate/5 && b-a<=rate*12,'Select 0.2 to 12 seconds in increasing order.');
  const selected=tracks.map(t=>t.subarray(a,b)), step=rate/100, env=[];
  let sum=0,peak=0,rails=0;
  for (let i=0;i<b-a;i+=step) {
    const stop=Math.min(i+step,b-a);
    let energy=0;
    for (const t of selected) for (let j=i;j<stop;j++) {
      const x=t[j];
      peak=Math.max(peak,Math.abs(x));
      energy+=x*x;
      if (x<=-1 || x>=(bits===32?1:1-2**(1-bits))) rails++;
    }
    sum+=energy;
    if (stop-i===step) env.push(Math.sqrt(energy/(step*tracks.length)));
  }
  const rms=Math.sqrt(sum/((b-a)*tracks.length)), high=Math.max(...env);
  const result={a,b,rms,peak,rails,quiet:rms<1e-4,rise:null,fade:null,centroid:null,pitch:null};
  if (result.quiet || !high) return result;
  if (!deferSpectrum) Object.assign(result,spectrum(selected,rate,strict,starts));
  if (rails) { result.pitch=null; return result; }
  const norm=env.map(v=>v/high);
  const first=norm.findIndex(v=>v>=.1);
  const last=norm.length-1-norm.slice().reverse().findIndex(v=>v>=.1);
  if (last-first>=9 && norm.slice(first,last+1).every(v=>v>=.05)) {
    result.activeBlocks=[first,last];
    result.rise=edge(norm);
    const tail=selected.every(t=>t.subarray(env.length*step).every(x=>Math.abs(x)<high*.1));
    if (tail) result.fade=edge(norm.reverse());
  }
  return result;
}

// A stricter one-note exercise only. Never retain PCM after returning the three summaries.
const edgeBlocks=2, copyThreshold=.99999999;
function scaledCopy(x,y,shift=0) {
  let xx=0, yy=0, xy=0, proportional=true;
  for (let c=0;c<x.length;c++) {
    let dot=0, ax=0, by=0;
    for (let j=Math.max(0,-shift);j<Math.min(x[c].length,y[c].length-shift);j++) {
      const a=x[c][j], b=y[c][j+shift];
      ax+=a*a; by+=b*b; dot+=a*b;
    }
    // Independent signed gains, with every channel required at the same lag.
    if (!(ax>0 && by>0 && Math.abs(dot)>=copyThreshold*Math.sqrt(ax*by)))
      proportional=false;
    xx+=ax; yy+=by; xy+=Math.abs(dot);
  }
  // Retain the pooled veto too, including nearly silent channels.
  return proportional || (xx>0 && yy>0 && xy>=copyThreshold*Math.sqrt(xx*yy));
}

// Two rounded edge blocks allow almost three blocks of sample displacement.
// Check each lag in that window, even if the first threshold crossing moved
// under rescaling. A subset's least-squares error (free signed gain per
// channel) lower-bounds full overlap error. A copy at correlation r has
// error <= (1-r²) times total y energy. Only prune impossible lags.
function shiftedCopy(previous,current,rate) {
  const y=current.pcm;
  return orderedCopy(previous,current,rate,y) ||
    (y.length===2 && orderedCopy(previous,current,rate,[y[1],y[0]]));
}

function orderedCopy(previous,current,rate,y) {
  const x=previous.pcm, n=x[0].length;
  const limit=(edgeBlocks+1)*(rate/100);
  const crossing=current.onset-previous.onset;
  if (scaledCopy(x,y) || (crossing && Math.abs(crossing)<=limit && scaledCopy(x,y,crossing))) return true;
  const tolerance=(1-copyThreshold**2+1e-12)*current.energy;
  let remaining=12;
  for (let lag=-limit;lag<=limit;lag++) {
    if (!lag || lag===crossing) continue;
    const start=Math.max(0,-lag), span=n-Math.abs(lag);
    let error=0;
    for (let c=0;c<x.length;c++) {
      let xx=0, yy=0, xy=0;
      // 128 disjoint groups across the overlap. Minimum span is 0.57 s.
      for (let i=0;i<128;i++) {
        const offset=start+Math.floor(i*span/128);
        for (let j=offset;j<offset+8;j++) {
          const a=x[c][j], b=y[c][j+lag];
          xx+=a*a; yy+=b*b; xy+=a*b;
        }
      }
      error+=xx ? Math.max(0,yy-xy*xy/xx) : yy;
      if (error>tolerance) break;
    }
    if (error>tolerance) continue;
    check(remaining-- > 0,'Too many similar alignments. Choose more distinct independent takes.');
    if (scaledCopy(x,y,lag)) return true;
  }
  return false;
}

// Same overlapping grid and -20 dB active power boundary as strict spectrum.
// Never pick a channel, fit the declared key or divide a higher peak by two.
function stereoConsensus(pcm,rate,r,starts) {
  const fail=reason=>({reason});
  const readings=[];
  if (!starts.length || starts.at(-1)-starts[0]<.45*rate)
    return fail('Stereo hold too short. Hold for at least one second.');
  for (const [i,a] of starts.entries()) {
    if (i && a-starts[i-1]>=N) return fail('Interrupted stereo hold.');
    const pair=pcm.map(t=>t.subarray(a,a+N));
    const [l,right]=pair;
    const channels=[l,right,l.map((v,j)=>(v+right[j])/2)].map(x=>pitchEvidence(x,rate));
    const strongest=Math.max(...channels.map(c=>c.power));
    if (channels.some(c=>c.power<.04*strongest))
      return fail('Weak channel or cancellation in mono.');
    if (channels.some(c=>!c.peak))
      return fail('Unstable period in left, right or mono.');
    if (channels.some(c=>Math.abs(c.period/channels[0].period-1)>.002))
      return fail('Stereo periods disagree. Check tuning or layers.');
    for (const c of channels) {
      if (Math.abs(c.peak/c.period-1)>.003 || c.fundamental<.52 ||
          (c.fundamental<.60 && c.third<.05) ||
          c.harmonic<.98 || c.below>.005)
        return fail('Harmonic, octave or noise evidence is unclear.');
      readings.push(c.period,c.peak);
    }
  }
  const low=Math.min(...readings), high=Math.max(...readings);
  if (high>low*1.004) return fail('Stereo estimates drift across the note.');
  const hz=readings.sort((a,b)=>a-b)[readings.length>>1];
  if (r.pitch && Math.abs(r.pitch/hz-1)>.003) return fail('Pooled peak and stereo estimates disagree.');
  return {hz,low,high};
}

async function exercise({takes,range,note}) {
  check(takes.length===3 && Number.isInteger(note) && note>=60 && note<=84,'Use MIDI note 60–84.');
  const summaries=[], prior=[];
  const names=['Reference','A','B'];
  let base, refusal, timing;
  // Finish input, copy and envelope checks before computing spectra or advice.
  for (const [i,file] of takes.entries()) {
    const role=names[i]+' · ';
    check(file instanceof File && file.size<=32*1024*1024,role+'Choose a WAV up to 32 MiB.');
    const audio=decode(await file.arrayBuffer());
    const {rate,bits,channels,length,tracks}=audio;
    if (!i) base={rate,bits,channels};
    const [a,b]=i ? [0,range[1]-range[0]] : range;
    check(base.rate===rate && base.bits===bits && base.channels===channels &&
      (!i || b===length),role+'Match format and trim to the exact reference frame count.');
    check(b-a>=rate*.6 && b-a<=rate*8, 'Select 0.6–8 seconds with quiet margins.');
    const pcm=tracks.map(t=>t.slice(a,b));
    const r=analyze(audio,a/rate,b/rate,true,null,true);
    check(r.peak<.999 && !r.rails && r.rms>=.001,role+'Too quiet or near clipping.');
    // Also check exact copies with shifted leading silence, using the 1% peak crossing.
    const onset=Math.min(...pcm.map(t=>t.findIndex(x=>Math.abs(x)>=.01*r.peak)).filter(i=>i>=0));
    let energy=0;
    for (const track of pcm) for (let j=0;j<track.length;j++) energy+=track[j]**2;
    const current={pcm,onset,energy};
    for (const previous of prior) {
      check(!shiftedCopy(previous,current,rate),
        role+'Unranked. Duplicate or rescaled take. Choose independent performances.');
    }
    check(r.activeBlocks && r.activeBlocks[1]-r.activeBlocks[0]>=30 &&
      r.rise>0 && r.fade>0,role+'Unranked. Need one continuous note with measurable rise and fade and quiet margins. Hold a steady pitch.');
    prior.push(current);
    summaries.push(r);
  }

  // Evaluate both audible edges across every pair, independently of pitch.
  const issues=[];
  for (const [k,label] of ['start','end'].entries()) {
    const blocks=summaries.map(r=>r.activeBlocks[k]);
    const early=Math.min(...blocks), late=Math.max(...blocks);
    if (late-early>edgeBlocks)
      issues.push(names[blocks.indexOf(late)]+' sounds '+(late-early)*10+' ms later than '+
        names[blocks.indexOf(early)]+' at the '+label+'.');
  }
  if (issues.length) timing='Unranked. Note edges differ by more than 20 ms. '+issues.join(' ')+
    ' Match the start, hold length and release. Use the same pedal and leave quiet space at both ends. Sound tails can differ even with identical key timing.';

  const {rate,channels}=base;
  for (const [i,r] of summaries.entries()) {
    const role=names[i]+' · ', {pcm}=prior[i], starts=[];
    Object.assign(r,spectrum(pcm,rate,true,starts));
    if (refusal) continue; // Only collect the remaining eligible centroids.
    const hz=440*2**((note-69)/12);
    const stereo=channels===2 ? stereoConsensus(pcm,rate,r,starts) : null;
    const pitch=r.pitch ?? stereo?.hz;
    if (stereo?.reason || !pitch || Math.abs(pitch/hz-1)>.005 ||
        (stereo && (stereo.low<hz*.995 || stereo.high>hz*1.005))) {
      if (timing) {
        refusal=role+(pitch && !stereo?.reason ? 'Pitch falls outside the entered note’s range. Check tuning and octave.' :
          'Pitch could not be confirmed. Re-record a steady single note without doubling or modulation. Check both channels if using stereo.');
        break;
      }
      refusal=role+'Unranked. Unclear pitch or wrong note. '+(stereo?.reason ? stereo.reason+' ' : stereo ? 'Frequency range outside the declared tolerance. ' : '')+
        (r.pitch && Math.abs(r.pitch/hz-1)<=.005 ?
          'No ranking. Re-record one dry note with both channels clear.' : pitchAdvice(pcm,rate,r));
      if (channels===1) break;
      continue;
    } else if (stereo) {
      r.stereo=stereo;
      r.pitch=pitch;
    }
    if (i) for (const x of summaries.slice(0,i)) {
      if (!(Math.abs(x.pitch/r.pitch-1)<=.005) ||
          (stereo && Math.max(x.stereo.high,stereo.high)>1.005*Math.min(x.stereo.low,stereo.low))) {
        refusal=role+(timing?'':'Unranked. ')+'Pitch differs between takes. No ranking. Re-record at the same tuning.';
        break;
      }
    }
    if (refusal && (timing || channels===1)) break;
  }
  if (timing) throw Error(timing+(refusal?' '+refusal:''));
  if (refusal && channels===1) throw Error(refusal);
  if (refusal) {
    // No exercise payload, closer labels or Designer actions on refusal.
    const [ref,a,b]=summaries;
    const signed=n=>(n>0?'+':'')+n.toFixed(1);
    const describe=x=>'centroid '+signed(100*(x.centroid/ref.centroid-1))+'%, rise '+
      signed(x.rise-ref.rise)+' ms, fade '+signed(x.fade-ref.fade)+' ms, RMS '+
      signed(20*Math.log10(x.rms/ref.rms))+' dB';
    throw Error(refusal+' Descriptive differences only. Pitch can change these measures. '+
      'A minus reference · '+describe(a)+'. B minus reference · '+describe(b)+'.');
  }
  return summaries;
}

// Sample Kitchen only. Legacy offline consumers retain their reply shape.
const sampleProtocol='sk-note/1', analyzerBuild='note-2';
self.onmessage=async ({data})=>{
  const stamp=data.sampleNote===true && data.requestId!==undefined
    ? {protocol:sampleProtocol,analyzer:analyzerBuild,requestId:data.requestId} : {};
  try {
    if (stamp.protocol && data.protocol!==sampleProtocol)
      return self.postMessage({...stamp,error:'Incompatible sample protocol.'});
    if (data.loopReview===true) return self.postMessage({loop:await reviewLoop(data)});
    if (data.takes) return self.postMessage({exercise:await exercise(data)});
    const {file,range}=data;
    check(file instanceof File && file.size<=32*1024*1024,'Choose a WAV up to 32 MiB.');
    if (data.sampleNote===true) {
      const buffer=await file.arrayBuffer();
      const audio=decode(buffer);
      const sample=sampleNote(audio,data.mapCheck===true ? 30 : 20);
      // The decoder validated fmt and data. Exact minimal length excludes
      // metadata and extended fmt. Odd mono PCM24 has a RIFF pad byte.
      const size=audio.length*audio.channels*(audio.bits/8);
      const plain=buffer.byteLength===44+size+(size&1) &&
        (audio.bits===16 || (audio.bits===24 && audio.length<=30*audio.rate));
      const original=plain ? buffer : null;
      if (plain && data.mapCheck===true && !sample.hz) markedCrop(audio,sample);
      const reply={...stamp,sample,peaks:audio.peaks,original};
      // Optional inspector evidence only. Never populate sample.hz or longAdvice here.
      if (data.reviewNote===true && !sample.hz && !sample.longAdvice)
        reply.review=harmonicReview(audio,sample);
      return self.postMessage(reply,plain ? [buffer] : []);
    }
    const audio=decode(await file.arrayBuffer());
    if (data.movement===true) return self.postMessage({motion:movement(audio,range,data.demo===true)});
    const {rate,channels,bits,length,peaks}=audio;
    self.postMessage({rate,channels,bits,length,peaks,result:range?analyze(audio,...range):null});
  } catch (error) {
    self.postMessage({...stamp,error:error instanceof DOMException?'Select the file again.':error.message});
  }
};

// Separate sustained-texture probe. One 4096-sample Hann spectrum every 20 ms.
function motionFrame(tracks,rate,i) {
  const p=new Float64Array(N/2+1),hz=rate/N;
  for (const t of tracks) addPower(t.subarray(i,i+N),p);
  let power=0,moment=0,k=1;
  for (let j=1;j<p.length;j++) {
    power+=p[j]; moment+=p[j]*j*hz;
    if (p[j]>p[k]) k=j;
  }
  // The positive and negative lobes overlap near DC and Nyquist. A steady
  // carrier there can look like an envelope oscillating at twice its offset.
  const edgePower=p[1]+p[2]+p[3]+p[N/2]+p[N/2-1]+p[N/2-2]+p[N/2-3];
  const frame={extreme:edgePower>.25*power,level:Math.sqrt(power),center:power?moment/power:0,pitch:null};
  if (!power || k<9 || k>114) return frame;
  const l=Math.log(p[k-1]), m=Math.log(p[k]), r=Math.log(p[k+1]);
  const f=hz*(k+.5*(l-r)/(l-2*m+r));
  if (!(f>=110 && f<=1200)) return frame;
  let fundamental=0,harmonic=0;
  for (let j=1;j<p.length;j++) {
    const h=Math.round(j*hz/f);
    if (h<1 || h>20 || Math.abs(j*hz-h*f)>2*hz) continue;
    harmonic+=p[j];
    if (h===1) fundamental+=p[j];
  }
  if (fundamental>=.65*power && harmonic>=.99*power) frame.pitch=f;
  return frame;
}

function motionTrace(values,threshold) {
  const sorted=values.slice().sort((a,b)=>a-b), n=values.length;
  const low=sorted[Math.floor(.05*n)], high=sorted[Math.floor(.95*n)];
  const out={values,low,high,kind:'steady'};
  if (high-low<threshold) return out;
  // Fit offset + sine + cosine, including incomplete cycles. A raw Fourier
  // projection biases peaks near three cycles and depends on starting phase.
  function score(f,start,end) {
    const size=end-start, w=2*Math.PI*f/50;
    let c=0,s=0,y=0,cc=0,ss=0,cs=0,yc=0,ys=0,yy=0;
    for (let j=start;j<end;j++) {
      const a=Math.cos(w*j), b=Math.sin(w*j), v=values[j];
      c+=a; s+=b; y+=v; cc+=a*a; ss+=b*b; cs+=a*b;
      yc+=v*a; ys+=v*b; yy+=v*v;
    }
    cc-=c*c/size; ss-=s*s/size; cs-=c*s/size;
    yc-=y*c/size; ys-=y*s/size; yy-=y*y/size;
    const det=cc*ss-cs*cs;
    return det>0 && yy>0 ? Math.min(1,(ss*yc*yc+cc*ys*ys-2*cs*yc*ys)/(det*yy)):0;
  }
  let best=0,peak=0;
  function tryRate(f) {
    if (f<=0 || f>=25) return;
    const fit=score(f,0,n);
    if (fit>best) { best=fit; peak=f; }
  }
  // Search the entire 50 Hz trace band before deciding eligibility.
  for (let k=1;k<1250;k++) tryRate(k/50);
  for (const step of [.002,.0002,.00002,.000002]) {
    const center=peak;
    for (let k=-10;k<=10;k++) tryRate(center+k*step);
  }
  const mid=Math.floor(n/2), span=(n-1)/50;
  const boundary=peak<.42 || peak>7.98 || peak*span<3.1;
  // Never use the two-decimal display value to count cycles.
  if (peak>=.4 && peak<=8 && peak*span>=3 &&
      best>=(boundary ? .95 : .72) && Math.min(score(peak,0,mid),score(peak,mid,n))>=.55) {
    return {...out,kind:'periodic',rate:Number(peak.toFixed(2)),
      confidence:boundary?'tentative':best>=.9?'strong':'moderate'};
  }
  const early=values.slice(0,mid),late=values.slice(mid);
  const avg=x=>x.reduce((a,b)=>a+b)/x.length;
  const delta=(avg(late)-avg(early))/(high-low);
  const middle=avg(values.slice(Math.floor(n/3),Math.ceil(2*n/3)));
  const ends=[avg(values.slice(0,Math.floor(n/5))),avg(values.slice(-Math.floor(n/5)))];
  out.kind=middle>Math.max(...ends)+.4*(high-low)?'arch':
    middle<Math.min(...ends)-.4*(high-low)?'dip':delta>.3?'up':delta<-.3?'down':'variable';
  return out;
}

// Microphone only. Never join separated sounds into an artificial sustain.
// A quiet trough lasts at least 60 ms. Use every onset, never a best subset.
function gesture(frames,max,rate,track) {
  const events=[];
  let begin=-1, quiet=0;
  for (let i=0;i<frames.length;i++) {
    if (begin<0) {
      if (frames[i].level>=.24*max) begin=i;
    } else {
      quiet=frames[i].level<.10*max ? quiet+1 : 0;
      if (quiet===3) {
        events.push([begin,i-2]);
        begin=-1;
        quiet=0;
      }
    }
  }
  if (begin>=0) events.push([begin,frames.length-quiet]);
  if (events.length<2) return null;
  const retry=' No reliable burst rate. Try four evenly spaced hums with small gaps over 3–5 seconds.';
  check(events.length>=4 && events.length<=24,'Too few or too many separate sounds.'+retry);
  const gaps=events.slice(1).map(([i],j)=>i-events[j][0]);
  const mean=(events.at(-1)[0]-events[0][0])/gaps.length;
  check(mean*gaps.length>=63 && gaps.every(g=>g>=13 && g<=65 && Math.abs(g-mean)<=.15*mean),
    'Spacing is uneven or the pattern is too short.'+retry);
  for (const [start,end] of events) {
    const body=frames.slice(start,end);
    const high=Math.max(...body.map(x=>x.level));
    check(body.length>=7 && body.length<=50 && !body.some(x=>x.extreme),
      'A sound is too short, long or outside the usable range.'+retry);
    // Two separated, energetic, independently voiced windows per burst.
    const strong=[];
    for (let j=start;j<end;j++) if (frames[j].level>=.65*high) strong.push(j);
    const a=strong[Math.floor(strong.length*.2)], b=strong[Math.floor(strong.length*.8)];
    check(b-a>=3,'Bursts are too brief.'+retry);
    for (const j of [a,b]) {
      const offset=j*rate/50;
      const c=pitchEvidence(track.subarray(offset,offset+N),rate);
      check(c.peak && c.harmonic>=.85 && c.fundamental>=.1,
        'Too much noise or unclear voicing.'+retry);
    }
  }
  return {gesture:true,count:events.length,rate:Number((50/mean).toFixed(1))};
}

function movement(audio,range,demo=false) {
  check(Array.isArray(range) && range.length===2);
  const {rate,tracks}=audio, r=analyze(audio,...range);
  check(!r.quiet && r.peak<.999,'Too quiet or near clipping. Choose a clean sustained passage.');
  const frames=[], hop=rate/50;
  for (let i=r.a;i+N<=r.b;i+=hop) frames.push(motionFrame(tracks,rate,i));
  const max=Math.max(...frames.map(x=>x.level));
  check(max>0,'No changing audio signal.');
  if (demo) {
    check(tracks.length===1 && r.a===0 && r.b===audio.length && audio.length>=2.5*rate,
      'Try a 3–5 second demonstration.');
    const bursts=gesture(frames,max,rate,tracks[0]);
    if (bursts) return bursts;
  }
  const active=x=>x.level>=.1*max;
  const first=frames.findIndex(active)+15,end=frames.length-frames.slice().reverse().findIndex(active)-15;
  check(end-first>=75,demo?'Too little sustained sound. Try a connected “wah” or four separate hums over 3–5 seconds.':'Too short after excluding attack and release. Try a 4–12 second sustain.');
  const body=frames.slice(first,end);
  check(body.every(x=>x.level>=.02*max),demo?'Pauses were too brief to separate. Try a connected “wah” or four separate hums over 3–5 seconds.':'Gaps or deep dropouts. Choose one continuous sustain.');
  check(!body.some(x=>x.extreme),'Unsupported spectral extremes near zero or the sampling limit. Choose another sound.');
  if (demo) {
    // Screen continuous broadband noise too. Only the demo uses this veto.
    let voiced=0;
    for (let i=0;i<7;i++) {
      const j=first+Math.floor((i+.5)*body.length/7);
      const c=pitchEvidence(tracks[0].subarray(j*hop,j*hop+N),rate);
      if (c.peak && c.harmonic>=.85 && c.fundamental>=.1) voiced++;
    }
    check(voiced>=4,'Unclear voicing or noise. Try a short hum in a quieter spot.');
  }
  const f=body.map(x=>x.pitch);
  const reliable=f.every(Boolean) && Math.max(...f)/Math.min(...f)<1.15 &&
    f.every((v,i)=>!i || Math.abs(v/f[i-1]-1)<.025);
  // Divide out pitch only for a continuous, dominant harmonic track.
  const tone=body.map(x=>x.center/(reliable?x.pitch:1));
  const edgeRise=frames[first-15].level<.6*body[0].level;
  const edgeFall=frames[end+14].level<.6*body[body.length-1].level;
  return {edgeRise,edgeFall,start:(r.a+N/2+first*hop)/rate,end:(r.a+N/2+(end-1)*hop)/rate,
    level:motionTrace(body.map(x=>x.level/max),.08),
    tone:motionTrace(tone,.08*tone.reduce((a,b)=>a+b)/tone.length),
    pitch:reliable?motionTrace(f.map(v=>1200*Math.log2(v/f[0])),12):null};
}

// Shared evidence for stereo consensus and rejection diagnostics. No requested note, patch metadata or candidate labels.
// YIN cumulative mean normalized difference, independent of the spectral peak.
function periodHz(x,rate) {
  const width=3072, d=new Float64Array(602);
  let total=0;
  for (let lag=1;lag<=601;lag++) {
    let sum=0;
    for (let j=0;j<width;j++) sum+=(x[j]-x[j+lag])**2;
    total+=sum;
    d[lag]=total?sum*lag/total:1;
    const i=lag-1;
    if (i>=30 && d[i]<.1 && d[i]<d[i-1] && d[i]<=d[i+1]) {
      const offset=.5*(d[i-1]-d[i+1])/(d[i-1]+d[i+1]-2*d[i]);
      return rate/(i+offset);
    }
  }
  return null;
}

function pitchEvidence(x,rate) {
  const p=new Float64Array(N/2+1), bin=rate/N;
  addPower(x,p);
  let power=0,k=1;
  for (let j=1;j<p.length;j++) {
    power+=p[j];
    if (p[j]>p[k]) k=j;
  }
  const period=periodHz(x,rate);
  const missing={power,period,peak:null};
  if (!period || period<80 || period>1400 || k<6 || k>=N/2) return missing;
  const l=Math.log(p[k-1]), m=Math.log(p[k]), r=Math.log(p[k+1]);
  const peak=bin*(k+.5*(l-r)/(l-2*m+r));
  if (!Number.isFinite(peak)) return missing;
  let harmonic=0,fundamental=0,below=0,third=0;
  for (let j=1;j<p.length;j++) {
    const f=j*bin, h=Math.round(f/period);
    if (f<period-2*bin) below+=p[j];
    if (h>=1 && h<=20 && Math.abs(f-h*period)<=2*bin) {
      harmonic+=p[j];
      if (h===1) fundamental+=p[j];
      if (h===3) third+=p[j];
    }
  }
  return {power,period,peak,third:third/power,harmonic:harmonic/power,fundamental:fundamental/power,below:below/power};
}

function pitchAdvice(pcm,rate,r) {
  const retry='No ranking. Re-record one dry, isolated note with a steady hold, quiet margins and no doubling or modulation. Check tuning and octave.';
  const cause=r.pitch?'Strict pitch differs from the entered note. ':'The full note failed the strict spectral stability check. ';
  const refuse=why=>cause+why+' Estimate withheld. '+retry;
  if (!r.activeBlocks) return refuse('No continuous hold was isolated.');
  const [first,last]=r.activeBlocks;
  const start=first*rate/100, length=(last+1-first)*rate/100;
  if (length<rate*.5) return refuse('The sustained sound is too short. Hold for at least one second.');
  const stereo=pcm.length===2, periods=[], peaks=[], edges=[];
  let upper=false, uncertain=false, conflict=false;
  // Precommit to a continuous interior. Never search for a favorable subclip.
  // Cap edge exclusions so a long hold cannot hide seconds of disagreement.
  const left=Math.min(.2*length,.2*rate), right=Math.min(.3*length,.3*rate);
  const count=Math.min(192,1+Math.ceil(length/(N/2)));
  for (let i=0;i<count;i++) {
    const offset=Math.round((i+.5)/count*(length-1));
    const interior=offset>=left && offset<=length-right;
    const a=Math.min(pcm[0].length-N,Math.max(0,start+offset-N/2));
    const frames=pcm.map(x=>x.subarray(a,a+N));
    if (stereo) frames.push(frames[0].map((v,j)=>(v+frames[1][j])/2));
    const channels=frames.map(x=>pitchEvidence(x,rate));
    const max=Math.max(...channels.map(c=>c.power));
    if (!max || max<.01*(r.rms*N)**2) return refuse('Weak or interrupted sustain.');
    if (stereo && channels.some(c=>c.power<.01*max))
      return refuse('Weak channel or cancellation in mono. Check stereo phase.');
    const valid=channels.filter(c=>c.peak);
    if (valid.length && (valid.length!==channels.length ||
        valid.some(c=>Math.abs(c.period/valid[0].period-1)>.005)))
      return refuse('Left, right and mono disagree. Check stereo layers and phase.');
    if (!valid.length) {
      if (interior) return refuse('No stable period throughout the sustain. Check for noise or layers.');
      conflict=true;
      continue;
    }
    for (const c of channels) {
      const h=Math.round(c.peak/c.period);
      if (!interior) {
        edges.push(c.period);
        if (h<1 || h>20 || Math.abs(c.peak/(h*c.period)-1)>.01 || c.harmonic<.95 || c.below>.02)
          conflict=true;
        continue;
      }
      if (h>1) upper=true;
      if (c.fundamental<.6 || c.below>.005 || c.harmonic<.98 || Math.abs(c.peak/c.period-1)>.005)
        uncertain=true;
      periods.push(c.period);
      peaks.push(c.peak);
    }
  }
  if (upper) return refuse('A higher peak dominates part of the sustain. The fundamental or octave is ambiguous.');
  if (uncertain) return refuse('Weak fundamental, layered sound or unclear sustain spectrum.');
  periods.sort((a,b)=>a-b);
  const hz=(periods[Math.floor((periods.length-1)/2)]+periods[Math.floor(periods.length/2)])/2;
  if (!hz || periods.concat(peaks).some(x=>Math.abs(x/hz-1)>.005))
    return refuse('Sustain estimates disagree across windows.');
  if (edges.some(x=>Math.abs(x/hz-1)>.01)) conflict=true;
  return cause+'During the stable sustain, observed periodicity ≈ '+hz.toFixed(1)+' Hz. '+
    (stereo?'Left, right and mono':'Mono spectrum and period')+' agree in that interval. '+
    (conflict?'Other parts of the note conflict with this observation. ':'')+
    'Weak octave layers can resemble harmonics. Note identity and ranking remain unresolved. '+retry;
}

// Only HG's 1.25 s stereo crops. Infer the root from raw L/R/sum evidence,
// never the filename, requested key or a receipt. The ordinary gate runs first.
function markedCrop(audio,s) {
  const {tracks,length,rate,bits,channels}=audio;
  if (length!==55125 || rate!==44100 || channels!==2 || ![16,24].includes(bits) ||
      s.rails || s.peak>=.999 || s.rms===0) return;
  const quiet=s.rms<.001;
  if (quiet && bits!==24) return;
  const views=[...tracks,tracks[0].map((v,i)=>(v+tracks[1][i])/2)];
  let first=length,last=0,minContrast=Infinity;
  for (const x of views) {
    let peak=0, tail=0, body=0;
    for (let i=0;i<length;i++) {
      peak=Math.max(peak,Math.abs(x[i]));
      if (i<44 || i>=rate+512) {
        if (Math.abs(x[i])>.0001) return;
        tail+=x[i]**2;
      } else if (i>=rate*.15 && i<rate*.95) body+=x[i]**2;
      if (Math.abs(x[i])>.001) { first=Math.min(first,i); last=Math.max(last,i); }
    }
    // Contrast to the quiet margins, capped by a one-LSB floor. Not measured SNR.
    const contrast=10*Math.log10((body/(.8*rate))/Math.max(2**(2-2*bits),tail/(length-rate-512+44)));
    if (contrast<42 || peak<=.001 || x.findIndex(v=>Math.abs(v)>.01*peak)>132) return;
    minContrast=Math.min(minContrast,contrast);
  }
  if (last-first<.94*rate || last-first>1.01*rate) return;
  const count=1+Math.ceil((last-first+1-N)/(N/2)), periods=[], failures=[];
  for (let j=0;j<count;j++) {
    const start=first+Math.round(j*(last-first+1-N)/(count-1));
    const rows=views.map(x=>pitchEvidence(x.subarray(start,start+N),rate));
    const floor=Math.max(.01*Math.max(...rows.map(r=>r.power)),.001*(s.rms*N)**2);
    for (const r of rows) {
      if (!r.peak || r.power<floor || r.fundamental<.9 ||
          Math.abs(r.peak/r.period-1)>.003) return;
      periods.push(r.period);
    }
    if (rows.some(r=>r.harmonic<.98 || r.below>.01)) {
      const center=(start+N/2)/rate;
      if (quiet || j<2 || j>=count-2 || j-(failures.at(-1)??-10)<3 ||
          ![.35,.65].some(t=>Math.abs(center-t)<.024)) return;
      failures.push(j);
    }
  }
  if ((!quiet && !failures.length) || failures.length>2 ||
      Math.max(...periods)/Math.min(...periods)>=1.005) return;
  const hz=periods.sort((a,b)=>a-b)[Math.floor(periods.length/2)];
  const root=Math.round(69+12*Math.log2(hz/440));
  if (![48,60,72].includes(root) || Math.abs(1200*Math.log2(hz/440)-100*(root-69))>3) return;
  // Match the ordered harmonic pair and both dips from zone_evidence/tags.py.
  // Fit phase and scale on a clean interval, then require the same waveform
  // through both tapers, both markers and the silent margins. No source edits.
  const pairs=[];
  for (let a=2;a<=9;a++) for (let b=a+1;b<=9;b++) pairs.push([a,b]);
  const omega=2*Math.PI*440*2**((root-69)/12)/rate;
  const sides=[];
  for (const x of tracks) {
    const partials=[];
    for (let h=1;h<=9;h++) {
      let u=0,v=0;
      for (let j=0;j<N;j++) {
        const i=8192+j, t=h*omega*i, y=x[i]*(1-Math.cos(2*Math.PI*j/N))*2/N;
        u+=y*Math.cos(t); v+=y*Math.sin(t);
      }
      partials.push({h,u,v,amp:Math.hypot(u,v)});
    }
    const base=partials.shift();
    const [a,b]=partials.sort((p,q)=>q.amp-p.amp);
    if (Math.abs(a.amp/base.amp-.12)>.015 || Math.abs(b.amp/base.amp-.09)>.015) return;
    const code=pairs.findIndex(([m,n])=>m===a.h && n===b.h);
    if (code<0 || Math.floor((code%9)/3)!==(root-48)/12) return;
    const depths=[.18+.1*Math.floor(code*7%30/6),.14+.1*(code*7%6)];
    const marker=(i,offset)=>{
      const t=(i-offset)/rate, k=t<.5?0:1, d=t-(k ? .65 : .35);
      return Math.abs(d)<.022 ? 1-depths[k]*Math.cos(Math.PI*d/.044)**2 : 1;
    };
    const model=new Float64Array(length);
    for (const {h,u,v} of [base,a,b])
      for (let i=0;i<rate+132;i++) model[i]+=u*Math.cos(h*omega*i)+v*Math.sin(h*omega*i);
    // Align the generator's 1.5 ms attack and 6 ms release independently
    // of the marker fit. Require one common shift for the whole note.
    const edge=t=>Math.max(0,Math.min(1,t/(rate*.0015),(rate-t)/(rate*.006)));
    let offset=0, best=Infinity;
    for (let shift=44;shift<=132;shift++) {
      let error=0;
      for (let i=44;i<200;i++) error+=(x[i]-model[i]*edge(i-shift))**2;
      for (let i=rate-265;i<rate+132;i++) error+=(x[i]-model[i]*edge(i-shift))**2;
      if (error<best) { best=error; offset=shift; }
    }
    const analysis=x.slice();
    for (let i=0;i<length;i++) {
      const gain=marker(i,offset), taper=edge(i-offset);
      if (!taper && Math.abs(x[i])>.0001) return;
      if (Math.abs(x[i]-gain*taper*model[i])>.008*base.amp) return;
      analysis[i]/=gain;
    }
    sides.push({analysis,code,offset});
  }
  const [l,r]=sides;
  if (Math.abs(l.offset-r.offset)>44 ||
      !(l.code<9 && r.code===l.code || l.code>=9 && l.code<18 && r.code===l.code+9)) return;
  if (quiet) {
    s.quietMarker={hz,contrastDb:Math.floor(minContrast)};
    return;
  }
  // Recheck the same full crop with only the known modulation removed
  // on scratch arrays. Keep raw level, PCM and raw median period.
  const checked=sampleNote({...audio,tracks:sides.map(x=>x.analysis)});
  if (checked.hz && Math.abs(checked.hz/hz-1)<.001) {
    s.hz=hz;
    s.markerHint={root,strike:40*(l.code%3+1),layout:l.code<9?'mono':'stereo'};
  }
}

// Sample Kitchen • whole-file levels and a conservative, independent pitch hint.
function sampleNote({rate,channels,bits,length,tracks},budget=20) {
  let peak=0, energy=0, rails=0, first=length, last=-1;
  const high=bits===32 ? 1 : 1-2**(1-bits);
  for (const track of tracks) {
    for (let i=0;i<length;i++) {
      const v=track[i];
      peak=Math.max(peak,Math.abs(v));
      energy+=v*v;
      if (v<=-1 || v>=high) rails++;
      if (Math.abs(v)>.001) {
        first=Math.min(first,i);
        last=Math.max(last,i);
      }
    }
  }
  const rms=Math.sqrt(energy/(length*channels));
  const result={rate,channels,bits,length,peak,rms,rails,hz:null};
  // Cover both edges and overlap every frame by at least half a window.
  // Never stretch the hop to fit a long active span into the CPU budget.
  const count=1+Math.ceil((last-first+1-N)/(N/2));
  const extended=count>48;
  if (extended) result.tooLong=true;
  if (extended && length>budget*rate) return {...result,overBudget:true};
  if (rails || rms<.001 || last-first<.6*rate) return result;

  // Long hints may decay far below the initial strike. Require an absolute
  // Hann-weighted floor in every frame, retaining per-view balance checks.
  const floor=extended ? (.0002*N)**2 : .001*(rms*N)**2;
  const periods=[];
  for (let j=0;j<count;j++) {
    const start=first+Math.round(j*(last-first+1-N)/(count-1));
    const frames=tracks.map(t=>t.subarray(start,start+N));
    if (channels===2) frames.push(frames[0].map((x,i)=>(x+frames[1][i])/2));
    const rows=frames.map(x=>pitchEvidence(x,rate));
    const max=Math.max(...rows.map(r=>r.power));
    for (const r of rows) {
      if (!r.peak || r.power<Math.max(.01*max,floor) ||
          r.harmonic<.98 || r.fundamental<.7 || r.below>.01 ||
          Math.abs(r.peak/r.period-1)>.008) return result;
      periods.push(r.period);
    }
  }
  if (Math.max(...periods)/Math.min(...periods)<1.005) {
    const hz=periods.sort((a,b)=>a-b)[Math.floor(periods.length/2)];
    if (!extended) result.hz=hz;
    else {
      // Short rectangular checks catch transitions at Hann edges too.
      const views=tracks.slice();
      if (channels===2) views.push(tracks[0].map((x,i)=>(x+tracks[1][i])/2));
      if (views.every(x=>localCycles(x,rate,hz,first,last)))
        result.longAdvice={hz,first,end:last+1,count};
    }
  }
  return result;
}

// Check every 10 ms (or two periods), >=50% overlap, anchored at both
// boundaries. A changed octave is periodic at the old period too, so
// additionally require substantial disagreement at half a period.
function localCycles(x,rate,hz,first,last) {
  const lag=rate/hz, width=Math.ceil(Math.max(rate/100,2*lag));
  const stop=last+1-width-Math.ceil(lag);
  const count=Math.ceil((stop-first)/Math.floor(width/2));
  for (let j=0;j<=count;j++) {
    const start=first+Math.round(j*(stop-first)/count);
    for (const delay of [lag,lag/2]) {
      const d=Math.floor(delay), frac=delay-d;
      let power=0, diff=0;
      for (let i=start;i<start+width;i++) {
        const a=x[i], b=x[i+d]*(1-frac)+(frac ? x[i+d+1]*frac : 0);
        power+=a*a+b*b;
        diff+=(a-b)**2;
      }
      if (!(power>0) || (delay===lag ? diff>.02*power : diff<power)) return false;
    }
  }
  return true;
}

// Secondary evidence for a changing harmonic envelope. Independent of the
// declared key. Only inspect 1–6 s files, at most 140 windows × three views.
function harmonicReview({rate,tracks,length,channels},{rms,rails}) {
  if (length<rate || length>6*rate || rails || rms<.001) return null;
  let first=length,last=-1;
  for (const x of tracks) {
    const i=x.findIndex(v=>Math.abs(v)>.001);
    if (i<0) return null;
    first=Math.min(first,i);
    last=Math.max(last,x.findLastIndex(v=>Math.abs(v)>.001));
  }
  const span=last+1-first;
  if (span<.8*rate) return null;
  const views=tracks.slice();
  if (channels===2) views.push(tracks[0].map((v,i)=>(v+tracks[1][i])/2));
  const steps=Math.ceil((span-N)/(N/2)), periods=[];
  let anchor=null, start=0, end=0, varying=false;
  for (let j=0;j<=steps;j++) {
    const at=first+Math.round(j*(span-N)/steps);
    const rows=views.map(x=>pitchEvidence(x.subarray(at,at+N),rate));
    const floor=Math.max((.0002*N)**2,.01*Math.max(...rows.map(r=>r.power)));
    let clear=true;
    for (const r of rows) {
      if (!r.peak || r.period<120 || r.period>550 || r.power<floor ||
          r.harmonic<.98 || r.below>.01 || r.fundamental+r.third<.15) return null;
      const h=Math.round(r.peak/r.period);
      if (h<1 || h>4 || Math.abs(r.peak/(h*r.period)-1)>.008) return null;
      if (h!==1 || r.fundamental<.7) clear=false;
      periods.push(r.period);
    }
    if (!clear) {
      varying=true;
      anchor=null;
    } else {
      if (anchor===null) anchor=at;
      if (at+N-anchor>end-start) { start=anchor; end=at+N; }
    }
  }
  if (!varying || end-start<.6*rate || Math.max(...periods)/Math.min(...periods)>=1.005) return null;
  const hz=periods.sort((a,b)=>a-b)[Math.floor(periods.length/2)];
  if (!views.every(x=>reviewCycles(x,rate,hz,first,last))) return null;
  return {hz,start,end};
}

// Separate from the strict assignment test. Retain full-period continuity
// after the first attack window and require odd partials throughout.
function reviewCycles(x,rate,hz,first,last) {
  const lag=rate/hz, width=Math.ceil(Math.max(rate/100,2*lag));
  // The first and last cycles have little weight in a Hann window. Check
  // their best local lag in both directions, allowing an amplitude ramp.
  for (const dir of [1,-1]) {
    const edge=dir===1 ? first : last;
    let best=-1, period=0;
    for (let d=Math.floor(.92*lag);d<=Math.ceil(1.08*lag);d++) {
      let aa=0,bb=0,ab=0;
      for (let i=0;i<Math.round(lag);i++) {
        const a=x[edge+dir*i], b=x[edge+dir*(i+d)];
        aa+=a*a; bb+=b*b; ab+=a*b;
      }
      const correlation=ab/Math.sqrt(aa*bb);
      if (correlation>best) { best=correlation; period=d; }
    }
    if (best<.8 || Math.abs(period-lag)>Math.max(1,.015*lag)) return false;
  }
  const span=last+1-width-Math.ceil(lag)-first;
  const steps=Math.ceil(span/Math.floor(width/2));
  let attack=0;
  for (let j=0;j<=steps;j++) {
    const start=first+Math.round(j*span/steps);
    for (const delay of [lag,lag/2]) {
      const d=Math.floor(delay), frac=delay-d;
      let power=0, diff=0;
      for (let i=start;i<start+width;i++) {
        const a=x[i], b=x[i+d]*(1-frac)+(frac ? x[i+d+1]*frac : 0);
        power+=a*a+b*b;
        diff+=(a-b)**2;
      }
      if (!(power>0)) return false;
      if (delay===lag) {
        if (diff>(j===0 ? .1 : .02)*power) return false;
        if (j<6) attack+=diff/power;
      } else if (diff<.25*power) return false;
    }
  }
  return attack/6<=.02;
}

// Sample Kitchen. Mirror the screening and seam tests in loop_advisory.py.
// Work on a structured clone of the already inspected WAV. No rendering.
async function reviewLoop({original,start,stop}) {
  check(original instanceof ArrayBuffer && original.byteLength<=44+30*48000*6);
  const {tracks,rate,channels,bits,length:frames}=decode(original);
  const size=frames*channels*bits/8, bytes=new Uint8Array(original);
  check([16,24].includes(bits) && frames<=30*rate && bytes.length===44+size+(size&1)
    && (!(size&1) || bytes.at(-1)===0),'Use plain PCM16 or PCM24 up to 30 seconds.');
  check(Number.isInteger(start) && Number.isInteger(stop) && start>=0 && stop<=frames &&
    stop-start>=rate*.6 && stop-start<=rate*4,'Select 0.6 to 4 seconds of steady sustain.');
  const hash=async data=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',data)),
    b=>b.toString(16).padStart(2,'0')).join('');
  const reasons=new Set(), candidates=[], w=rate/25;
  const result={schema:'sk-loop-review/1',source_sha256:await hash(bytes),
    pcm_sha256:await hash(bytes.subarray(44,44+size)),frames,channels,bits,rate,
    sustain:[start,stop],window_radius:w,status:'withheld',candidates,
    normalization:false,loop_inserted:false,source_authenticated:false,audition_required:true};
  function energy(x) {
    let sum=0;
    for(let i=0;i<x.length;i++) sum+=x[i]*x[i];
    return Math.sqrt(sum/x.length);
  }
  function similarity(x,y) {
    let xy=0,xx=0,yy=0;
    for(let i=0;i<x.length;i++) {
      xy+=x[i]*y[i]; xx+=x[i]*x[i]; yy+=y[i]*y[i];
    }
    return xy/Math.max(1e-20*x.length,Math.sqrt(xx*yy));
  }
  // Direct normalized correlation, at most 1,921 lags over 24,000 frames.
  function period(x) {
    const y=x.subarray(0,rate/2);
    let a=1,b=similarity(y.subarray(1),y.subarray(0,-1));
    for(let k=1;k<=Math.floor(rate/25);k++) {
      const c=similarity(y.subarray(k+1),y.subarray(0,-k-1));
      if(b>a && b>=c && b>=.98)
        return k<Math.floor(rate/1200)?null:k+.5*(a-c)/(a-2*b+c);
      a=b; b=c;
    }
    return null;
  }
  function screen(x) {
    const power=energy(x);
    const reject=why=>{ reasons.add(why); return null; };
    if(power<.001) return reject('quiet_or_silent');
    let sum=0,peak=0,step=0;
    for(let i=0;i<x.length;i++) {
      sum+=x[i]; peak=Math.max(peak,Math.abs(x[i]));
      if(i) step=Math.max(step,Math.abs(x[i]-x[i-1]));
    }
    if(Math.abs(sum/x.length)>.05*power) return reject('dc_or_unstable');
    if(peak>4*power || step>.6*power) return reject('sharp_transient');
    const width=rate*.15, levels=[energy(x.subarray(-width))];
    for(let i=0;i+width<=x.length;i+=Math.floor(width/2)) levels.push(energy(x.subarray(i,i+width)));
    if(Math.min(...levels)<.9*Math.max(...levels)) return reject('decay_or_unsteady');
    const p=period(x);
    if(!p) return reject('weak_periodicity');
    for(const cycles of [1,5]) {
      const lag=p*cycles, n=Math.floor(lag), f=lag-n, block=rate/50;
      const residual=new Float64Array(x.length-n-1);
      for(let i=0;i<residual.length;i++) {
        residual[i]=x[i]-((1-f)*x[i+n]+f*x[i+n+1]);
        if(Math.abs(residual[i])>.22*power) return reject('transient_or_unstable_period');
      }
      if(energy(residual.subarray(-block))>.045*power) return reject('transient_or_unstable_period');
      for(let i=0;i+block<=residual.length;i+=block)
        if(energy(residual.subarray(i,i+block))>.045*power) return reject('transient_or_unstable_period');
    }
    return p;
  }
  if(tracks.some(x=>x.some(v=>Math.abs(v)>=.999))) reasons.add('clipped_or_near_rail');
  if(reasons.size) return {...result,reasons:[...reasons]};
  const body=tracks.map(x=>x.subarray(start,stop));
  const periods=result.period_frames=body.map(screen);
  if(channels===2) {
    const width=rate/10;
    result.stereo_similarity=similarity(...body);
    let min=similarity(...body.map(x=>x.subarray(-width)));
    for(let i=0;i+width<=stop-start;i+=width/2)
      min=Math.min(min,similarity(...body.map(x=>x.subarray(i,i+width))));
    result.minimum_stereo_similarity=min;
    if(min<.5) reasons.add('phase_or_channel_disagreement');
    if(periods.every(Boolean) && Math.max(...periods)/Math.min(...periods)>1.0005)
      reasons.add('period_disagreement');
  }
  if(reasons.size) return {...result,reasons:[...reasons].sort()};
  const p=periods.reduce((a,b)=>a+b)/channels, a=start+rate/10;
  const round=n=>n%1===.5 && Math.floor(n)%2===0 ? Math.floor(n) : Math.round(n);
  for(const fraction of [.45,.62,.79]) {
    const b=a+round(round((stop-start)*fraction/p)*p);
    if(b+w>stop || a+w>b-w) continue;
    const rows=tracks.map(x=>{
      const left=x.subarray(a-w,a+w),right=x.subarray(b-w,b+w);
      const diff=Float64Array.from(left,(v,i)=>v-right[i]);
      return {value_error_fs:x[a]-x[b],slope_error_fs:(x[a+1]-x[a])-(x[b+1]-x[b]),
        wrap_step_fs:x[a]-x[b-1],similarity:similarity(left,right),
        relative_error:energy(diff)/energy(right),level_delta_db:20*Math.log10(energy(left)/energy(right))};
    });
    if(rows.every(r=>r.similarity>=.995 && r.relative_error<=.10 && Math.abs(r.level_delta_db)<=.5))
      candidates.push({start:a,end_exclusive:b,channels:rows});
  }
  const worst=c=>Math.max(...c.channels.map(r=>r.relative_error));
  candidates.sort((a,b)=>worst(a)-worst(b));
  if(candidates.length) result.status='review_only';
  else reasons.add('no_common_seam');
  return {...result,reasons:[...reasons]};
}
