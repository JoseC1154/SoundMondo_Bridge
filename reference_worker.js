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

function spectrum(tracks,rate,strict=false) {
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
    windows.push({power,p,k});
  }
  if (!total) return {centroid:null,pitch:null};
  const active=windows.filter(w=>w.power>=max*(strict ? .01:.1));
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

function analyze({tracks,rate,bits,length},from,to,strict=false) {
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
  Object.assign(result,spectrum(selected,rate,strict));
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
  let xx=0, yy=0, xy=0;
  for (let c=0;c<x.length;c++) {
    let dot=0;
    for (let j=Math.max(0,-shift);j<Math.min(x[c].length,y[c].length-shift);j++) {
      const a=x[c][j], b=y[c][j+shift];
      xx+=a*a; yy+=b*b; dot+=a*b;
    }
    xy+=Math.abs(dot);
  }
  return xx>0 && yy>0 && xy>=copyThreshold*Math.sqrt(xx*yy);
}

// Two rounded edge blocks allow almost three blocks of sample displacement.
// Check each lag in that window, even if the first threshold crossing moved
// under rescaling. A subset's least-squares error (free signed gain per
// channel) lower-bounds full overlap error. A copy at correlation r has
// error <= (1-r²) times total y energy. Only prune impossible lags.
function shiftedCopy(previous,current,rate) {
  const x=previous.pcm, y=current.pcm, n=x[0].length;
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
    }
    if (error>tolerance) continue;
    check(remaining-- > 0,'Too many similar alignments. Choose more distinct independent takes.');
    if (scaledCopy(x,y,lag)) return true;
  }
  return false;
}

async function exercise({takes,range,note}) {
  check(takes.length===3 && Number.isInteger(note) && note>=60 && note<=84,'Use MIDI note 60–84.');
  const summaries=[], prior=[];
  let base;
  for (const [i,file] of takes.entries()) {
    const role=['Reference','A','B'][i]+' · ';
    check(file instanceof File && file.size<=32*1024*1024,role+'Choose a WAV up to 32 MiB.');
    const audio=decode(await file.arrayBuffer());
    const {rate,bits,channels,length,tracks}=audio;
    if (!i) base={rate,bits,channels};
    const [a,b]=i ? [0,range[1]-range[0]] : range;
    check(base.rate===rate && base.bits===bits && base.channels===channels &&
      (!i || b===length),role+'Match format and trim to the exact reference frame count.');
    check(b-a>=rate*.6 && b-a<=rate*8, 'Select 0.6–8 seconds with quiet margins.');
    const pcm=tracks.map(t=>t.slice(a,b));
    const r=analyze(audio,a/rate,b/rate,true);
    check(r.peak<.999 && !r.rails && r.rms>=.001,role+'Too quiet or near clipping.');
    // Also check exact copies with shifted leading silence, using the 1% peak crossing.
    const onset=Math.min(...pcm.map(t=>t.findIndex(x=>Math.abs(x)>=.01*r.peak)).filter(i=>i>=0));
    let energy=0;
    for (const track of pcm) for (let j=0;j<track.length;j++) energy+=track[j]**2;
    const current={pcm,onset,energy};
    for (const previous of prior) {
      check(!shiftedCopy(previous,current,rate),
        role+'Duplicate or rescaled take. Choose independent performances.');
    }
    const hz=440*2**((note-69)/12);
    check(r.pitch && Math.abs(r.pitch/hz-1)<=.005,role+'Unclear pitch or wrong note. Use one steady isolated note.');
    check(r.activeBlocks && r.activeBlocks[1]-r.activeBlocks[0]>=30 &&
      r.rise>0 && r.fade>0,role+'Need one continuous note with measurable rise and fade and quiet margins.');
    if (i) for (const x of summaries) {
      check(Math.abs(x.pitch/r.pitch-1)<=.005,role+'Pitch differs. Check tuning.');
      check(x.activeBlocks.every((v,k)=>Math.abs(v-r.activeBlocks[k])<=edgeBlocks),
        role+'Note edges differ by more than 20 ms. Check alignment and hold.');
    }
    prior.push(current);
    summaries.push(r);
  }
  return summaries;
}

self.onmessage=async ({data})=>{
  try {
    if (data.takes) return self.postMessage({exercise:await exercise(data)});
    const {file,range}=data;
    check(file instanceof File && file.size<=32*1024*1024,'Choose a WAV up to 32 MiB.');
    const audio=decode(await file.arrayBuffer());
    if (data.movement===true) return self.postMessage({motion:movement(audio,range)});
    const {rate,channels,bits,length,peaks}=audio;
    self.postMessage({rate,channels,bits,length,peaks,result:range?analyze(audio,...range):null});
  } catch (error) {
    self.postMessage({error:error instanceof DOMException?'Select the file again.':error.message});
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

function movement(audio,range) {
  check(Array.isArray(range) && range.length===2);
  const {rate,tracks}=audio, r=analyze(audio,...range);
  check(!r.quiet && r.peak<.999,'Too quiet or near clipping. Choose a clean sustained passage.');
  const frames=[], hop=rate/50;
  for (let i=r.a;i+N<=r.b;i+=hop) frames.push(motionFrame(tracks,rate,i));
  const max=Math.max(...frames.map(x=>x.level));
  check(max>0,'No changing audio signal.');
  const active=x=>x.level>=.1*max;
  const first=frames.findIndex(active)+15,end=frames.length-frames.slice().reverse().findIndex(active)-15;
  check(end-first>=75,'Too short after excluding attack and release. Try a 4–12 second sustain.');
  const body=frames.slice(first,end);
  check(body.every(x=>x.level>=.02*max),'Gaps or deep dropouts. Choose one continuous sustain.');
  check(!body.some(x=>x.extreme),'Unsupported spectral extremes near zero or the sampling limit. Choose another sound.');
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
