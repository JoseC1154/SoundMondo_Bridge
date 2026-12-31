// FILE: test_stereo_worker.cjs
// Original mathematical test signals. No recordings, playback or external input.
'use strict';
const assert=require('node:assert/strict');
const {analyze,stereoConsensus,pitchAdvice,shiftedCopy}=Function('self',require('node:fs')
  .readFileSync(__dirname+'/reference_worker.js','utf8')+';return {analyze,stereoConsensus,pitchAdvice,shiftedCopy}')({});
let count=0;
for (const rate of [44100,48000]) for (const hz of [261.63,440,1046.5]) {
  function tone(f,second=.7,third=.5,phase=0) {
    return Float32Array.from({length:rate},(_,i)=>{
      const t=i/rate, x=t*2*Math.PI*f+phase;
      return .2*Math.max(0,Math.min(1,(t-.1)/.15,(.9-t)/.25))*
        (Math.sin(x)+second*Math.sin(2*x)+third*Math.sin(3*x));
    });
  }
  const left=tone(hz), right=tone(hz,.74,.45,.25);
  function check(tracks,accept=false) {
    const starts=[];
    const r=analyze({tracks,rate,bits:32,length:rate},0,1,true,starts);
    const verdict=stereoConsensus(tracks,rate,r,starts);
    if (accept) {
      // The original pooled gate refuses. Advisory still withholds, even
      // though the independent three-channel gate qualifies these tones.
      assert.equal(r.pitch,null);
      assert.match(pitchAdvice(tracks,rate,r),/Estimate withheld/);
      assert.ok(Math.abs(verdict.hz-hz)<.4, JSON.stringify({hz,rate,verdict}));
    } else assert.ok(verdict.reason,JSON.stringify({hz,rate,verdict}));
    count++;
  }
  check([left,right],true);
  check([right,left],true);
  check([left,left.map(v=>-v)]);
  check([left,right.map(v=>v*.05)]);
  check([left,tone(hz*1.0035)]);
  check([left,tone(hz*1.05946)]);
  check([left,tone(hz*2)]);
  for (const x of [tone(hz,.87,0),tone(hz,1.5,.1)]) check([x,x]);
}
console.log(count+' stereo decisions passed');

// Synthetic independent channel gains, either order and a shared sample lag.
let copies=0, controls=0;
for (const rate of [44100,48000]) {
  const limit=3*rate/100;
  function tone(phase,third) {
    return Float32Array.from({length:rate},(_,i)=>{
      const t=i/rate, x=t*Math.PI*880+phase;
      const gain=.2*Math.max(0,Math.min(1,(t-.1)/.15,(.9-t)/.25));
      return gain*(Math.sin(x)+.7*Math.sin(2*x)+third*Math.sin(3*x));
    });
  }
  const original=[tone(0,.5),tone(.25,.45)];
  function take(pcm) {
    const energy=pcm.reduce((s,t)=>s+t.reduce((a,v)=>a+v*v,0),0);
    const peak=pcm.reduce((s,t)=>t.reduce((a,v)=>Math.max(a,Math.abs(v)),s),0);
    const onset=Math.min(...pcm.map(t=>t.findIndex(v=>Math.abs(v)>=peak*.01)));
    return {pcm,onset,energy};
  }
  const source=take(original);
  for (const swap of [false,true]) for (const left of [-1,1]) for (const right of [-1,1]) {
    const order=swap?[original[1],original[0]]:original;
    for (const lag of [-limit,-117,0,73,limit]) {
      const copy=take(order.map((t,c)=>t.map((_,i)=>(t[i-lag]??0)*(c?.55*right:left))));
      assert.ok(shiftedCopy(source,copy,rate));
      assert.ok(shiftedCopy(copy,source,rate));
      copies+=2;
    }
    // One genuinely different channel must defeat the proportional test.
    const altered=[original[0],tone(.25,.46)];
    if (swap) altered.reverse();
    assert.equal(shiftedCopy(source,take(altered.map((t,c)=>t.map(v=>v*(c?.55*right:left)))),rate),false);
    controls++;
  }
}
console.log(copies+' transformed copies rejected, '+controls+' independent-channel controls retained');
