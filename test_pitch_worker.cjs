// FILE: test_pitch_worker.cjs
// Synthetic numerical probes only. No files or audio devices.
'use strict';
const assert=require('node:assert/strict');
const worker=Function('self',require('fs').readFileSync(__dirname+'/reference_worker.js','utf8')+
  ';return {analyze,pitchAdvice};')({});
let cases=0;
function probe(rate,f,kind,stereo=true,seconds=4) {
  const length=rate*seconds;
  let seed=1979;
  const tone=(t,h=1)=>Math.sin(2*Math.PI*f*t*h);
  const x=Float32Array.from({length},(_,i)=>{
    const t=i/rate-(seconds===4?1:.1), hold=seconds===4?1:seconds-.2;
    const env=.18*Math.max(0,Math.min(1,t/.08,(hold-t)/.15));
    let v=tone(t);
    if (kind==='weak') v+=.3*tone(t,2);
    if (kind==='double') v+=tone(t,2);
    if (kind==='dominant') v+=2*tone(t,2);
    if (kind==='missing') v=tone(t,2)+tone(t,3);
    if (kind==='sub') v+=.3*tone(t,.5);
    if (kind==='fifth') v+=tone(t,1.5);
    if (kind==='mixed tail' && t>.85) v+=.6*tone(t,1.5);
    if (kind==='lingering' && t<.38) v+=.6*tone(t,1.5);
    if (kind==='late mixture' && t>.58) v+=.6*tone(t,1.5);
    if (kind==='noisy edge' && t<.1) v+=.5*Math.sin(2*Math.PI*10000*t);
    if (kind==='attack' && t<.075) v+=.6*tone(t,1.5);
    if (kind==='short' && t<.04) v+=.6*tone(t,1.5);
    if (kind==='harmonic attack' && t<.18) v+=1.2*tone(t,2)*Math.min(1,(.18-t)/.09);
    if (kind==='noise') v+=((seed=Math.imul(seed,1664525)+1013904223>>>0)/2**32-.5)*2;
    if (kind==='beat') v+=tone(t,1.008);
    if (kind==='shift' && t>.4) v=tone(t,1.05);
    return env*v;
  });
  const tracks=[x];
  if (stereo) tracks.push(x.map((v,i)=>{
    const t=i/rate-1;
    if (kind==='edge split' && t<.12) return .18*Math.max(0,Math.min(1,t/.08))*tone(t,1.5);
    if (kind==='split') return .18*Math.max(0,Math.min(1,t/.08,(1-t)/.15))*tone(t,1.5);
    if (kind==='cancel') return -v;
    return v;
  }));
  const r=worker.analyze({tracks,length,rate,bits:32},0,seconds,true);
  const before=JSON.stringify(r);
  const advice=worker.pitchAdvice(tracks,rate,r);
  assert.equal(JSON.stringify(r),before);
  const match=advice.match(/≈ ([\d.]+) Hz/);
  cases++;
  return {match,r,advice};
}
for (const rate of [44100,48000]) {
  for (const f of [261.7,440,1046.5]) for (const stereo of [true,false]) {
    for (const kind of ['clean','weak','harmonic attack']) {
      const {match,r}=probe(rate,f,kind,stereo);
      assert.ok(match && Math.abs(+match[1]-f)<1);
      if (kind==='harmonic attack') assert.equal(r.pitch,null);
    }
  }
  for (const kind of ['attack','short','mixed tail','noisy edge']) {
    const {match,advice,r}=probe(rate,261.7,kind);
    assert.ok(match && Math.abs(+match[1]-261.7)<1,kind+advice);
    assert.ok(advice.includes('Other parts') && advice.includes('ranking remain unresolved'));
    assert.equal(r.pitch,null);
  }
  for (const kind of ['lingering','late mixture','edge split','double','dominant','missing','sub','fifth','noise','beat','shift','split','cancel']) {
    const {match,advice}=probe(rate,261.7,kind);
    assert.ok(!match && advice.includes('withheld'));
  }
}
assert.ok(probe(48000,440,'harmonic attack',true,8).match);
console.log(cases+' worker cases passed');
