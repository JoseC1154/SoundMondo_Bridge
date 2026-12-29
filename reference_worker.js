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

function spectrum(tracks,rate) {
  const length=tracks[0].length, hz=rate/N;
  const count=Math.min(32,1+Math.floor((length-N)/(N/2)));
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
  const active=windows.filter(w=>w.power>=max*.1);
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
    if (fundamental>=.6*power && harmonic>=.9*power && below<=.02*power) estimates.push(f);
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

function analyze({tracks,rate,bits,length},from,to) {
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
  Object.assign(result,spectrum(selected,rate));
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

self.onmessage=async ({data:{file,range}})=>{
  try {
    check(file instanceof File && file.size<=32*1024*1024,'Choose a WAV up to 32 MiB.');
    const audio=decode(await file.arrayBuffer());
    const {rate,channels,bits,length,peaks}=audio;
    self.postMessage({rate,channels,bits,length,peaks,result:range?analyze(audio,...range):null});
  } catch (error) {
    self.postMessage({error:error instanceof DOMException?'Select the file again.':error.message});
  }
};
