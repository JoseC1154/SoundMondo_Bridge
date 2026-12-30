// FILE: test_movement_worker.cjs
// Synthetic trace and audio probes. Load the same worker the browser runs.
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const worker=Function('self',fs.readFileSync(__dirname+'/reference_worker.js','utf8')+
  '\nreturn {motionTrace,movement};')({});
let count=0;
for (const phase of [0,.5,1.6,3,4.7]) {
  for (const [hz,n,expected] of [
    [.36,375,false],[.38,375,false],[.3999,550,false],[.4,550,true],
    [.401,550,true],[.41,550,true],[.8,188,false],[.8,189,true],
    [1,150,false],[1,151,true],[2.37,275,true],[7.999,180,true],
    [8,140,true],[8.0001,140,false],[8.1,80,false],[8.1,375,false],
    [9,250,false],[20,250,false]
  ]) {
    const values=Array.from({length:n},(_,j)=>.65+.25*Math.sin(phase+2*Math.PI*hz*j/50));
    const t=worker.motionTrace(values,.08);
    assert.equal(t.kind==='periodic',expected,JSON.stringify({phase,hz,n,rate:t.rate}));
    if (expected) {
      assert.ok(Math.abs(t.rate-hz)<.006);
      if (hz<.42 || hz>7.98 || hz*(n-1)/50<3.1) assert.equal(t.confidence,'tentative');
    } else assert.equal(t.rate,undefined);
    count++;
  }
}
for (const rate of [44100,48000]) {
  for (const f of [2,3,4,rate/2-2,rate/2-3,rate/2-4,110,440]) {
    const length=rate*3;
    const tracks=[Float32Array.from({length},(_,i)=>.35*Math.sin(2*Math.PI*i*f/rate))];
    const measure=()=>worker.movement({rate,length,bits:32,tracks},[0,3]);
    if (f===110 || f===440) assert.equal(measure().level.kind,'steady');
    else assert.throws(measure,/spectral extremes/);
    count++;
  }
}
console.log(count+' synthetic worker probes passed');
