// FILE: test_review_edges.cjs
// Phase-continuous changes on isolated mathematical notes, never a map decision.
'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict');
function load(path) {
  return Function('self',fs.readFileSync(path,'utf8')+';return sampleNote')({});
}
const src=fs.readFileSync(__dirname+'/reference_worker.js','utf8');
const review=Function('self',src+';return harmonicReview')({});
const current=load(__dirname+'/reference_worker.js');
const prior=process.argv[2] && load(process.argv[2]);
let tested=0;
for (const rate of [44100,48000]) {
  const length=2*rate, hz=440*2**(-9/12);
  for (const duration of [.005,.015]) for (const delta of [1,2**(1/12)-1]) {
    for (const start of [0,1.144,2-duration]) for (let phase=0;phase<4;phase++) {
      const x=Float32Array.from({length},(_,i)=>{
        const t=i/rate;
        const a=2*Math.PI*(phase/4+hz*(t+delta*Math.min(duration,Math.max(0,t-start))));
        return .3*(Math.sin(a)+1.4*Math.exp(-1.6*t)*Math.sin(2*a)+.15*Math.sin(3*a));
      });
      const audio={rate,length,tracks:[x],channels:1,bits:32};
      const sample=current(audio,30);
      if (prior) assert.deepEqual(sample,prior(audio,30));
      assert.equal(sample.hz,null);
      assert.equal(review(audio,sample),null,JSON.stringify({rate,duration,delta,start,phase}));
      tested++;
    }
  }
}
console.log(tested,'edge cases withheld. Compared with prior worker:',!!prior);
