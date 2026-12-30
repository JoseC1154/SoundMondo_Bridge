// FILE: test_short_gesture.cjs
// Offline numerical probes, no playback, files of audio or microphone.
'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs');
const source=name=>fs.readFileSync(__dirname+'/'+name,'utf8');
const movement=Function('self',source('reference_worker.js')+';return movement')({});
let cases=0;
function sample(rate,starts,kind='voiced',seconds=3.4) {
  const length=Math.round(rate*seconds);
  let seed=4;
  const x=Float32Array.from({length},(_,i)=>{
    const t=i/rate;
    const noise=(seed=(Math.imul(seed,1664525)+1013904223)>>>0)/2**32-.5;
    const phase=2*Math.PI*185*t+.35*Math.sin(2*Math.PI*4*t);
    const tone=Math.sin(phase)+.25*Math.sin(2*phase);
    if (kind==='room') return .25*noise*(1+.5*Math.sin(4*Math.PI*t));
    if (kind==='connected') return .3*Math.sin(phase)*(1+.4*Math.sin(4*Math.PI*t));
    if (kind==='wah') return .3*Math.sin(phase)+.19*Math.sin(Math.PI*t/seconds)*Math.sin(4*phase);
    if (kind==='silence') return 0;
    const duration=kind==='click'?.03:.31;
    const j=starts.findIndex(s=>t>=s && t<s+duration);
    if (j<0) return .002*noise;
    const env=Math.min(1,(t-starts[j])/.05,(starts[j]+duration-t)/.08);
    return env*(kind==='clip'?1.8:.31-.025*(j%3))*(kind==='noise'?noise:tone)+.002*noise;
  });
  return {rate,tracks:[x],bits:32,length};
}
for (const rate of [44100,48000]) {
  const regular=[.25,.85,1.45,2.05,2.65];
  function probe(starts,kind,seconds=3.4,demo=true) {
    cases++;
    return movement(sample(rate,starts,kind,seconds),[0,seconds],demo);
  }
  for (const onsets of [regular,[.21,.84,1.43,2.06],[.1,.6,1.1,1.6,2.1,2.6]]) {
    const g=probe(onsets);
    assert.equal(g.count,onsets.length);
    assert.deepEqual(Object.keys(g).sort(),['count','gesture','rate']);
    assert.ok(Math.abs(g.rate-(onsets.length-1)/(onsets.at(-1)-onsets[0]))<.08);
  }
  assert.throws(()=>probe(regular,'voiced',3.4,false),/Gaps/);
  for (const v of [regular.slice(0,3),[.1,.55,1.5,2,2.6],[.1,.6,1.1,2.1,2.6]])
    assert.throws(()=>probe(v),/No reliable burst rate/);
  for (const k of ['noise','room','click','clip','silence']) assert.throws(()=>probe(regular,k));
  assert.throws(()=>probe(regular,'voiced',2.4));
  assert.equal(probe([],'connected',3).level.rate,2);
  assert.equal(probe([],'wah',3).tone.kind,'arch');
}
const vm=require('node:vm');
for (const fault of ['missing','jump','repeat']) {
  const messages=[];
  const context={sampleRate:44100,currentFrame:0,AudioWorkletProcessor:class {
    port={postMessage:(m,transfer)=>messages.push(structuredClone(m,{transfer}))};
  },registerProcessor:(name,C)=>context.capture=new C()};
  vm.runInNewContext(source('demo_capture.js'),context);
  const send=(frame,ok=true)=>{
    context.currentFrame=frame;
    return context.capture.process(ok?[[new Float32Array(128)]]:[[]]);
  };
  assert.ok(send(0) && send(1024) && send(1152));
  assert.equal(messages.length,2);
  assert.equal(messages[1].offset,128);
  assert.equal(send(fault==='jump'?1408:fault==='repeat'?1152:1280,fault!=='missing'),false);
  assert.equal(messages.at(-1).gap,true);
  cases++;
}
console.log(cases+' gesture and continuity probes passed');
